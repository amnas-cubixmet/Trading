import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from .engine import Config, account, advance, finish, report
from .market import features

ROOT = Path(os.getenv("TRADING_HOME", "data"))


def connect():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    return sqlite3.connect(ROOT / "verified.db", timeout=5)


@contextmanager
def transaction():
    db = connect()
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def dataset(db, name, bars, source):
    raw = json.dumps(bars)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    db.execute("insert into markets values(?,?,?,?)", (name, source, digest, raw))


@lru_cache(12)
def enriched(digest, raw, fast, slow):
    if hashlib.sha256(raw.encode()).hexdigest() != digest:
        raise RuntimeError("Bad data checksum")
    return features(json.loads(raw), fast, slow)


def rows(db, name, cfg):
    record = db.execute(
        "select digest,bars from markets where name=?", (name,)
    ).fetchone()
    if not record:
        raise ValueError("Unknown dataset")
    return enriched(*record, cfg["fast"], cfg["slow"])


def read(db):
    return json.loads(db.execute("select body from state where id=1").fetchone()[0])


def save(db, s, event):
    s["version"] = uuid.uuid4().hex
    db.execute("insert or replace into state values(1,?)", (json.dumps(s),))
    db.execute(
        "insert into audit values(?,?,?,?)", (time.time(), s["session"], event, s["i"])
    )


def fresh(db, name, cfg, start):
    data = rows(db, name, cfg)
    if start < cfg["slow"] or start >= len(data):
        raise ValueError("Choose a start after warm-up and before the last bar")
    s = account(name, cfg, start)
    s.update(session=uuid.uuid4().hex, speed=1, created=time.time())
    save(db, s, "New account")
    return s


def boot():
    db = connect()
    try:
        db.execute("pragma journal_mode=WAL")
        if db.execute("pragma quick_check").fetchone()[0] != "ok":
            raise RuntimeError("Database check failed")
        if db.execute("pragma user_version").fetchone()[0] > 1:
            raise RuntimeError("Unsupported schema")
        db.executescript("""
        create table if not exists state(id integer primary key,body text);
        create table if not exists markets(name text primary key,source text,digest text,bars text);
        create table if not exists audit(at real,session text,event text,bar integer);
        create table if not exists archive(id integer primary key,at real,kind text,body text);
        create table if not exists notes(at real,session text,note text);
        create table if not exists preferences(id integer primary key,at integer,name text,value integer);
        create table if not exists bulletins(id integer primary key,source text,url text,title text,summary text,published text,retrieved text,code text,ref text,updated text,fingerprint text,verdict text,reason text,unique(source,url,published,fingerprint,code,updated));
        create index if not exists bulletin_dates on bulletins(published,retrieved);
        create index if not exists bulletin_conflicts on bulletins(verdict,retrieved,url);
        create index if not exists bulletin_urls on bulletins(url,verdict,retrieved);
        create index if not exists bulletin_fingerprints on bulletins(source,fingerprint);
        create table if not exists bulletin_issuers(bulletin integer primary key references bulletins(id),
            isin text not null, directory text not null, checked text not null);
        create table if not exists source_runs(id integer primary key,source text,at text,status text,
            received integer,confirmed integer,matched integer);
        create index if not exists source_latest on source_runs(source,id);
        create table if not exists news(url text primary key,title text,published text,retrieved text);
        create table if not exists live(id integer primary key,body text);
        create table if not exists decisions(id integer primary key,at real, instrument text, exchange_time real,
            outcome text, equity integer, cash integer, qty integer, fees integer, drawdown real, order_id integer);
        create table if not exists evidence(id integer primary key,body text);
        create table if not exists reviews(id integer primary key,day text,body text);
        create table if not exists company(instrument text,part text,retrieved text,body text,primary key(instrument,part,retrieved));
        create table if not exists forecasts(digest text,version text,body text,primary key(digest,version));
        create table if not exists outcomes(instrument text,origin text,version text,body text,primary key(instrument,origin,version));
        create trigger if not exists frozen_outlook before update on forecasts begin select raise(abort,'Frozen forecast'); end;
        create trigger if not exists keep_outlook before delete on forecasts begin select raise(abort,'Frozen forecast'); end;
        create trigger if not exists frozen_actual before update on outcomes begin select raise(abort,'Frozen outcome'); end;
        create trigger if not exists keep_actual before delete on outcomes begin select raise(abort,'Frozen outcome'); end;
        create table if not exists cycles(name text primary key,at real,detail text);
        create table if not exists daily(day text primary key,body text);
        create table if not exists benchmarks(instrument text,received text,digest text,body text,primary key(instrument,received));
        create table if not exists custom_scans(key text primary key,name text,formula text,created real);
        create table if not exists research_trials(id integer primary key,at real,kind text,digest text,holding integer,outcome text,body text);
        create table if not exists scan_inputs(digest text primary key,body text);
        create table if not exists scan_runs(id integer primary key,rule text,exchange text,at real,day text,formula text,matches integer,covered integer,manifest text);
        create index if not exists run_rule on scan_runs(exchange,rule,id);
        pragma user_version=1;
        """)
    finally:
        db.close()
    with transaction() as db:
        if not db.execute("select 1 from state").fetchone():
            return
        s = read(db)
        if s["status"] == "Running":
            s["status"] = "Paused"
        verify(db, s)
        save(db, s, "Startup")


def verify(db, s):
    Config(**s["config"])
    data = rows(db, s["symbol"], s["config"])
    if not s["start"] <= s["i"] <= len(data) or s["i"] - s["start"] != len(s["curve"]):
        raise ValueError("Invalid cursor")
    cash = s["config"]["capital"] * 100
    qty = 0
    ids = set()
    for f in s["fills"]:
        if f["id"] in ids:
            raise ValueError("Duplicate fill")
        ids.add(f["id"])
        delta = f["qty"] * (1 if f["side"] == "Buy" else -1)
        qty += delta
        cash -= delta * f["price"] + f["fee"]
    if (cash, qty, cash + qty * data[s["i"] - 1]["close"]) != (
        s["cash"],
        s["qty"],
        s["equity"],
    ):
        raise ValueError("Ledger mismatch")
    return data


def tick(db, s):
    advance(s, verify(db, s))
    save(db, s, "Bar • " + s["signal"])


def halt(db, s, reason):
    if s["pending"]:
        finish(s, "Cancelled", reason)
    s["status"] = reason
    save(db, s, reason)


def archive(db, kind, s):
    data = rows(db, s["symbol"], s["config"])
    result = dict(
        **s,
        report=report(s, data),
        digest=db.execute(
            "select digest from markets where name=?", (s["symbol"],)
        ).fetchone()[0],
    )
    return db.execute(
        "insert into archive(at,kind,body) values(?,?,?)",
        (time.time(), kind, json.dumps(result)),
    ).lastrowid


def backup(day=None):
    path = ROOT / "backups"
    path.mkdir(exist_ok=True)
    target = path / (
        f"automatic-{day.weekday()}.db" if day else f"snapshot-{time.time_ns()}.db"
    )
    staging = path / (uuid.uuid4().hex + ".tmp")
    src = connect()
    dst = sqlite3.connect(staging)
    try:
        src.backup(dst, pages=256)
        if dst.execute("pragma quick_check").fetchall() != [("ok",)]:
            raise ValueError("Backup integrity check failed")
        dst.close()
        staging.replace(target)
        return target.name
    finally:
        src.close()
        dst.close()
        staging.unlink(missing_ok=True)


if __name__ == "__main__":
    import sys

    if "backup" in sys.argv:
        backup()
    else:
        boot()
