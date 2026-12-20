"""Stock research operates on complete, immutable history outside the replay engine."""

import hashlib
import json
import time
from contextlib import closing
from datetime import timedelta

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, SecretStr

from . import company, evidence, outlook, provider, sources
from . import store as st
from .intel import attribution, outcomes, structure
from .live import stream
from .technical import indicators

router = APIRouter(prefix="/api/v1/stocks", tags=["Stock research"])


def snapshots():
    with closing(st.connect()) as db:
        return db.execute("""select name,digest, json_extract(bars,'$[#-1].instrument'),json_extract(bars,'$[#-1].time')
            from markets order by 4 desc,rowid desc""").fetchall()


def read(name):
    with closing(st.connect()) as db:
        row = db.execute(
            "select digest,bars from markets where name=?", (name,)
        ).fetchone()
    if not row:
        raise ValueError("Unknown snapshot")
    digest, raw = row
    if hashlib.sha256(raw.encode()).hexdigest() != digest:
        raise ValueError("History integrity check failed")
    bars = st.enriched(digest, raw, 8, 21)
    key = bars[-1].get("instrument")
    if not key or any(
        b.get("provider") not in ("Upstox", "Kite")
        or b.get("instrument") != key
        or b.get("classification") != "HISTORICAL"
        or b.get("exchange") != bars[-1]["exchange"]
        or not b.get("exchangeTime")
        or not b.get("received")
        or b.get("metadata", {}).get("key", key) != key
        for b in bars
    ):
        raise ValueError("Unverified provenance")
    return digest, bars


def analysis(name):
    digest, bars = read(name)
    args = (digest, outlook.VERSION)
    with closing(st.connect()) as db:
        saved = db.execute(
            "select body from forecasts where digest=? and version=?", args
        ).fetchone()
    if not saved:
        value = dict(**outlook.assess(bars), created=provider.now().isoformat())
        with st.transaction() as db:
            db.execute(
                "insert or ignore into forecasts values(?,?,?)",
                (*args, json.dumps(value, allow_nan=False)),
            )
            saved = db.execute(
                "select body from forecasts where digest=? and version=?", args
            ).fetchone()
    return dict(**json.loads(saved[0]), dataset=name, session=digest), bars


@router.get("")
def universe():
    seen = set()
    rows = []
    for name, digest, key, day in snapshots():
        if key in seen:
            continue
        seen.add(key)
        try:
            a, _ = analysis(name)
            rows.append(
                {
                    k: a[k]
                    for k in (
                        "key",
                        "symbol",
                        "name",
                        "exchange",
                        "day",
                        "source",
                        "dataset",
                        "group",
                        "score",
                        "change",
                        "last",
                        "checks",
                        "issues",
                    )
                }
            )
        except (ValueError, KeyError, RuntimeError, TypeError, IndexError):
            rows.append(
                dict(
                    key=key,
                    symbol=key,
                    day=day,
                    dataset=name,
                    group="Insufficient data",
                    score=None,
                    issues=["DATA UNAVAILABLE"],
                )
            )
    order = ["Eligible", "Needs confirmation", "Rejected", "Insufficient data"]
    return sorted(
        rows,
        key=lambda r: (order.index(r["group"]), -(r["score"] or 0), r["symbol"] or ""),
    )


def peer_context(db, stock, info):
    """Compare only verified snapshots on the same session and venue."""
    sector = info["company"].get("profile", {}).get("data", {}).get("sector")
    seen = {stock["key"]}
    peers = []
    for name, _, key, day in snapshots():
        if key in seen or day != stock["day"]:
            continue
        seen.add(key)
        try:
            _, rows = read(name)
        except (ValueError, RuntimeError):
            continue
        if rows[-1]["exchange"] != stock["exchange"]:
            continue
        match = False
        if sector:
            other = db.execute(
                "select json_extract(body,'$.data.sector') from company where instrument=? and part='profile' order by retrieved desc limit 1",
                (key,),
            ).fetchone()
            match = bool(other and other[0] == sector)
        peers.append(
            dict(
                dataset=name,
                key=key,
                change=round(100 * (rows[-1]["close"] / rows[-2]["close"] - 1), 3),
                sameSector=match,
            )
        )
    cohort = [r["change"] for r in peers if r["sameSector"]]
    return dict(
        peers=peers,
        sector=sector,
        sectorMean=sum(cohort) / len(cohort) if cohort else None,
    )


@router.get("/detail")
def detail(dataset: str):
    a, bars = analysis(dataset)
    with closing(st.connect()) as db:
        info = company.report(
            db,
            dict(a, exchangeToken=bars[-1].get("metadata", {}).get("exchangeToken")),
            bars,
        )
        context = peer_context(db, a, info)
        health = [
            dict(
                source=r["source"],
                at=evidence.instant(r["at"]).timestamp(),
                status=r["status"],
            )
            for r in source_health(db)
        ]
    return dict(
        **a,
        bars=[
            {
                k: b[k]
                for k in (
                    "time",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    "fast",
                    "slow",
                    "exchangeTime",
                    "received",
                    "provider",
                    "exchange",
                    "instrument",
                    "classification",
                    "freshness",
                )
            }
            for b in bars
        ],
        **info,
        feeds=health,
        context=context,
        outcomes=outcomes.summary(a["key"]),
        structure=structure.study(bars, a["tick"]) if not a["issues"] else None,
    )


@router.get("/minutes")
def minutes(key: str):
    with stream.lock:
        item = next((i for i in stream.universe if i["key"] == key), None)
        w = stream.windows.get(key)
        if not item or stream.classification(item) != "LIVE" or not w:
            raise ValueError("No fresh live minute feed")
        bars = [dict(b, time=b["minute"]) for b in w.bars]
        if w.current and not w.current["partial"]:
            bars.append(dict(w.current, time=w.current["minute"]))
        return dict(
            session=w.id,
            bars=bars,
            indicators=indicators(w.bars),
            sampledAt=time.time(),
        )


@router.get("/publications")
def publications(key: str):
    with stream.lock:
        item = next((i.copy() for i in stream.universe if i["key"] == key), None)
    if not item:
        raise ValueError("Select a subscribed equity")
    with closing(st.connect()) as db:
        return evidence.records(db, item, provider.now())


class CompanyRequest(BaseModel):
    dataset: str
    token: SecretStr = Field(min_length=10, max_length=5000)


@router.post("/company")
def collect(x: CompanyRequest):
    a, _ = analysis(x.dataset)
    return company.retrieve(a, x.token.get_secret_value())


@router.get("/timeline")
def timeline(before: int = Query(default=2**62, ge=1)):
    with closing(st.connect()) as db:
        events = [
            dict(id=k, **json.loads(v))
            for k, v in db.execute(
                "select id,body from evidence where id<? order by id desc limit 100",
                (before,),
            )
        ]
        reviews = [
            json.loads(r[0])
            for r in db.execute("select body from reviews order by id desc limit 50")
        ]
        daily = [
            json.loads(r[0])
            for r in db.execute("select body from daily order by day desc limit 30")
        ]
    return dict(
        events=events,
        reviews=reviews,
        daily=daily,
        cohorts=attribution.review_groups(reviews),
    )


def cycle(name, interval, action):
    with closing(st.connect()) as db:
        last = db.execute("select at from cycles where name=?", (name,)).fetchone()
    if last and time.time() - last[0] < interval:
        return
    try:
        status = action()
    except Exception as e:
        status = str(e)[:96] if isinstance(e, ValueError) else "DATA UNAVAILABLE"
    with st.transaction() as db:
        db.execute(
            "insert or replace into cycles values(?,?,?)",
            (name, time.time(), str(status)),
        )


def background(done):
    """Warm immutable research caches. Never block quotes or the replay heartbeat."""
    from .intel.service import INDEX, maintain_index

    while not done.wait(15):
        try:
            names = snapshots()
            now = provider.now()
            if names and (now.weekday() >= 5 or now.hour < 9 or now.hour >= 16):
                cycle("automatic-backup", 86400, lambda: st.backup(now.date()))
            for source in provider.SOURCES:
                if done.is_set():
                    return
                cycle("rss-" + source, 3600, lambda: len(provider.releases(source)))
            # Extension preserves the old snapshot. The next pass sees the new name.
            for exchange in INDEX:
                latest = next(
                    (
                        d
                        for _, _, k, d in names
                        if k and k.startswith(exchange + "_EQ|")
                    ),
                    None,
                )
                if latest and str(now.date() - timedelta(days=10)) <= latest < str(
                    now.date()
                ):
                    cycle(
                        "check-calendar-" + exchange + "-" + latest,
                        3600,
                        lambda: maintain_index(exchange, latest),
                    )
            seen = set()
            for name, digest, key, day in names:
                if done.is_set():
                    return
                if key in seen:
                    continue
                seen.add(key)
                cycle(
                    "analysis-" + outlook.VERSION + digest,
                    86400,
                    lambda: analysis(name)[0]["group"],
                )
                cycle("outcomes-" + key, 3600, lambda: outcomes.settle(name))
                if (
                    key
                    and key.startswith(("NSE_EQ|", "BSE_EQ|"))
                    and str(provider.now().date() - timedelta(days=10))
                    <= day
                    < str(provider.now().date() - timedelta(days=1))
                ):
                    cycle(
                        "extend-" + key, 21600, lambda: provider.extend(name)["symbol"]
                    )
        except Exception:
            if done.wait(30):
                return


def source_health(db):
    return [
        dict(source=k, at=t, status=s, received=n, confirmed=c, matched=m)
        for k, t, s, n, c, m in db.execute("""select source,at,status,received,confirmed,matched
        from source_runs where id in (select max(id) from source_runs group by source) order by source""")
    ]


@router.get("/sources")
def source_list():
    with closing(st.connect()) as db:
        return dict(
            sources=[
                dict(name=k, enabled=sources.enabled(db, k), **v)
                for k, v in sources.REGISTRY.items()
            ],
            roles=evidence.ROLES,
            health=source_health(db),
            counts=dict(
                db.execute("select verdict,count(*) from bulletins group by verdict")
            ),
            history=db.execute(
                "select at,name,value from preferences order by id desc limit 25"
            ).fetchall(),
            latest=evidence.records(db, None, provider.now()),
        )


class Change(BaseModel):
    source: str
    enabled: bool


@router.post("/sources")
def configure(change: Change):
    if change.source not in sources.REGISTRY:
        raise ValueError("Unknown source")
    sources.set_preference("source:" + change.source, int(change.enabled))
    return True


class Clock(BaseModel):
    key: str = Field(min_length=1, max_length=80)
    milliseconds: int = Field(ge=100, le=3000, strict=True)


@router.post("/clock")
def configure_clock(change: Clock):
    with stream.lock:
        target = next((k for k in stream.items if k["key"] == change.key), None)
        if not target or stream.armed:
            raise ValueError("Disarm and select a subscribed instrument first")
        sources.set_preference("clock:" + change.key, change.milliseconds)
        target["freshnessMs"] = change.milliseconds
        stream.windows.pop(change.key, None)
    return True
