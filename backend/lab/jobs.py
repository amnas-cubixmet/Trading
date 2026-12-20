"""Single research consumer. Transactions claim and publish, never compute."""

import hashlib
import json
import threading
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .. import review, store
from ..market import features
from ..research import Ollama
from .agents import registry, research
from .models import REGISTRY

router = APIRouter(prefix="/api/v1/research", tags=["Research"])
pulse = 0
advisors = threading.BoundedSemaphore(1)


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    datasets: list[str] = Field(min_length=1, max_length=8)


def init():
    with store.transaction() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS studies(
          id INTEGER PRIMARY KEY, created REAL NOT NULL, started REAL, ended REAL,
          state TEXT NOT NULL, inputs TEXT NOT NULL, origin TEXT NOT NULL,
          output TEXT, problem TEXT)""")
        db.execute(
            "CREATE TABLE IF NOT EXISTS lab_options(id INTEGER PRIMARY KEY, auto INTEGER NOT NULL)"
        )
        db.execute("INSERT OR IGNORE INTO lab_options VALUES(1,0)")
        db.execute(
            "UPDATE studies SET state='queued',started=NULL WHERE state='running'"
        )


def inputs(db, names):
    manifest = []
    for n in names:
        row = db.execute(
            """SELECT digest,json_array_length(bars),json_extract(bars,'$[0].instrument'),
         json_extract(bars,'$[0].provider'),json_extract(bars,'$[#-1].time'),
         json_extract(bars,'$[#-1].received') FROM markets WHERE name=?""",
            (n,),
        ).fetchone()
        if not row or row[1] < 121 or row[3] not in ("Upstox", "Kite"):
            raise ValueError("Use verified histories with 121 or more sessions")
        if any(r["instrument"] == row[2] for r in manifest):
            raise ValueError("Select one snapshot per instrument")
        manifest.append(
            dict(
                name=n,
                digest=row[0],
                count=row[1],
                instrument=row[2],
                provider=row[3],
                through=row[4],
                received=row[5],
            )
        )
    return json.dumps(manifest)


def enqueue(db, names, origin):
    payload = inputs(db, names)
    previous = db.execute(
        "SELECT id FROM studies WHERE inputs=? AND state IN ('queued','running')",
        (payload,),
    ).fetchone()
    if previous:
        return previous[0]
    if (
        db.execute("SELECT count(*) FROM studies WHERE state='queued'").fetchone()[0]
        >= 8
    ):
        raise ValueError("Research queue full")
    return db.execute(
        "INSERT INTO studies(created,state,inputs,origin) VALUES(?,'queued',?,?)",
        (time.time(), payload, origin),
    ).lastrowid


@router.post("/runs", status_code=202)
def submit(x: Study):
    with store.transaction() as db:
        return {"id": enqueue(db, x.datasets, "manual")}


class Auto(BaseModel):
    enabled: bool


@router.post("/automation")
def automation(x: Auto):
    with store.transaction() as db:
        db.execute("UPDATE lab_options SET auto=? WHERE id=1", (x.enabled,))
    return x


def collect(db):
    if not db.execute("SELECT auto FROM lab_options").fetchone()[0]:
        return
    if (
        db.execute("SELECT count(*) FROM studies WHERE state='queued'").fetchone()[0]
        >= 8
    ):
        return
    row = db.execute("""SELECT name FROM markets m WHERE json_array_length(bars)>=121
        AND NOT EXISTS(SELECT 1 FROM studies WHERE json_extract(inputs,'$[0].name')=m.name)
        ORDER BY rowid DESC LIMIT 1""").fetchone()
    if row:
        enqueue(db, [row[0]], "automatic")


def process():
    with store.transaction() as db:
        if (
            db.execute("SELECT count(*) FROM studies WHERE state='queued'").fetchone()[
                0
            ]
            < 8
        ):
            review.follow_up(db)
        collect(db)
        job = db.execute(
            "SELECT id,inputs FROM studies WHERE state='queued' ORDER BY id LIMIT 1"
        ).fetchone()
        if not job:
            return
        key, payload = job
        db.execute(
            "UPDATE studies SET state='running',started=? WHERE id=?",
            (time.time(), key),
        )
    try:
        sets = {}
        for m in json.loads(payload):
            with store.transaction() as db:
                raw = db.execute(
                    "SELECT bars FROM markets WHERE name=?", (m["name"],)
                ).fetchone()[0]
            if hashlib.sha256(raw.encode()).hexdigest() != m["digest"]:
                raise ValueError("Dataset checksum mismatch")
            rows = json.loads(raw)
            if any(
                b["instrument"] != m["instrument"]
                or b["provider"] != m["provider"]
                or b["classification"] != "HISTORICAL"
                for b in rows
            ):
                raise ValueError("Source metadata mismatch")
            sets[m["instrument"]] = features(rows, 8, 21)
        output = json.dumps(research(sets), allow_nan=False)
        status, problem = "complete", None
    except Exception as exc:
        output = None
        status = "failed"
        problem = str(exc)[:120] if isinstance(exc, ValueError) else type(exc).__name__
    with store.transaction() as db:
        db.execute(
            "UPDATE studies SET state=?,ended=?,output=?,problem=? WHERE id=?",
            (status, time.time(), output, problem, key),
        )


def worker(done):
    global pulse
    while not done.wait(0.8):
        try:
            pulse = time.monotonic()
            process()
        except Exception:
            pulse = 0
            done.wait(3)


@router.get("/runs")
def dashboard():
    with store.transaction() as db:
        db.row_factory = store.sqlite3.Row
        runs = [
            dict(r)
            for r in db.execute("""select id,created,started,ended,state,origin,problem,
          json_extract(inputs,'$[0].instrument') instrument from studies order by id desc limit 50""")
        ]
        audit = [
            dict(r)
            for r in db.execute("select * from decisions order by id desc limit 40")
        ]
        auto = bool(db.execute("select auto from lab_options").fetchone()[0])
    return dict(
        runs=runs,
        skills=registry(),
        models=[dict(name=n, method=m[1]) for n, m in REGISTRY.items()],
        online=time.monotonic() - pulse < 15 and pulse > 0,
        automatic=auto,
        decisions=audit,
    )


@router.get("/runs/{key}")
def detail(key: int):
    with store.transaction() as db:
        row = db.execute(
            "SELECT state,inputs,output,problem,(SELECT detail FROM cycles WHERE name='panel-'||studies.id) FROM studies WHERE id=?",
            (key,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Unknown study")
    return dict(
        id=key,
        state=row[0],
        inputs=json.loads(row[1]),
        result=json.loads(row[2]) if row[2] else None,
        problem=row[3],
        panel=json.loads(row[4]) if row[4] else None,
    )


class Panel(BaseModel):
    models: list[str] = Field(min_length=1, max_length=3)


@router.post("/runs/{key}/panel")
def panel(key: int, x: Panel):
    study = detail(key)
    r = study["result"]
    if not r:
        raise ValueError("Study incomplete")
    if not advisors.acquire(False):
        raise HTTPException(409, "Model review already active")
    reports = []
    try:
        client = Ollama()
        try:
            for index, name in enumerate(dict.fromkeys(x.models)):
                role = ["Evidence summary", "Counterargument", "Data quality"][index]
                started = time.monotonic()
                try:
                    review = client.review(
                        name,
                        dict(
                            role=role,
                            instrument=study["inputs"][0]["instrument"],
                            through=study["inputs"][0]["through"],
                            evidence=r["statistics"],
                            validation=r["assessment"],
                            strategy=r["discovery"]["candidates"][0],
                        ),
                    )
                    try:
                        audit = client.audit(name, r["indicators"])
                    except Exception:
                        audit = None
                    reports.append(
                        dict(
                            audit=audit,
                            model=name,
                            role=role,
                            usage=client.usage,
                            structure="Accepted",
                            **review.model_dump(),
                            seconds=time.monotonic() - started,
                        )
                    )
                except Exception:
                    try:
                        audit = client.audit(name, r["indicators"])
                    except Exception:
                        audit = None
                    reports.append(
                        dict(
                            audit=audit,
                            model=name,
                            role=role,
                            seconds=time.monotonic() - started,
                            structure="Rejected",
                            problem="Unavailable or invalid output",
                        )
                    )
        finally:
            client.client.close()
    finally:
        advisors.release()
    facts = study["inputs"][0]
    return dict(
        study=key,
        timestamp=time.time(),
        reports=reports,
        instrument=facts["instrument"],
        source=facts["provider"],
        asof=facts["through"],
        freshness="HISTORICAL",
        evidence=r["statistics"],
        strategy=r["discovery"]["candidates"][0],
        risk=r["assessment"]["issues"],
        uncertainty="Unverified model interpretation. No forward performance inferred.",
        conclusion="NO VALID SIGNAL"
        if r["assessment"]["issues"]
        or not all(x.get("audit") and x["audit"]["matched"] == 3 for x in reports)
        else "Research only",
    )


def local_panels(done):
    """Automatic studies only. Model failure cannot block a quote, order or study."""
    while not done.wait(10):
        try:
            with store.transaction() as db:
                row = db.execute("""select id from studies where state='complete' and origin in ('automatic','post-trade')
                    and (select auto from lab_options where id=1)=1 and not exists
                    (select 1 from cycles where name='panel-'||studies.id) order by id desc limit 1""").fetchone()
            if not row:
                continue
            client = Ollama()
            try:
                models = client.models()[:3]
            finally:
                client.client.close()
            if not models:
                done.wait(50)
                continue
            result = panel(row[0], Panel(models=models))
            if done.is_set():
                return
            with store.transaction() as db:
                db.execute(
                    "insert or ignore into cycles values(?,?,?)",
                    (
                        "panel-" + str(row[0]),
                        time.time(),
                        json.dumps(result, allow_nan=False),
                    ),
                )
        except Exception:
            done.wait(50)
