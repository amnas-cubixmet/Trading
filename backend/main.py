import asyncio
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import budget, kite, provider, stocks
from . import store as st
from .engine import REPLAY_VERSION, Config, report, run
from .intel import contracts, service
from .lab import jobs
from .lab.stress import scenarios
from .live import stream
from .research import Ollama, compare
from .technical import indicators

origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
prefix = "/api/v1"
heartbeat = 0
fault = False
compute = threading.BoundedSemaphore(1)


def worker(done):
    global heartbeat, fault
    next_tick = 0
    while not done.wait(0.15):
        try:
            stream.watchdog()
            with st.transaction() as db:
                if not db.execute("select 1 from state").fetchone():
                    heartbeat = time.monotonic()
                    continue
                s = st.read(db)
                if fault and s["status"] == "Running":
                    st.halt(db, s, "Fault")
                elif s["status"] == "Running" and time.monotonic() >= next_tick:
                    st.tick(db, s)
                    next_tick = time.monotonic() + 1 / s["speed"]
                heartbeat = time.monotonic()
        except Exception:
            fault = True
            try:
                with st.transaction() as db:
                    st.halt(db, st.read(db), "Fault")
            except Exception:
                pass
            done.wait(1)


@asynccontextmanager
async def lifespan(app):
    global heartbeat, fault
    st.ROOT.mkdir(exist_ok=True, parents=True, mode=0o700)
    lock = sqlite3.connect(st.ROOT / "leader.db", timeout=0)
    lock.execute("begin exclusive")
    st.boot()
    jobs.init()
    stream.healthy = lambda: health()["worker"]
    fault = False
    heartbeat = time.monotonic()
    done = threading.Event()
    t = threading.Thread(target=worker, args=(done,), daemon=True)
    t.start()
    research_thread = threading.Thread(target=jobs.worker, args=(done,), daemon=True)
    research_thread.start()
    scanner = threading.Thread(target=stocks.background, args=(done,), daemon=True)
    scanner.start()
    threading.Thread(target=service.scanner, args=(done,), daemon=True).start()
    threading.Thread(target=jobs.local_panels, args=(done,), daemon=True).start()
    try:
        yield
    finally:
        stream.disconnect()
        done.set()
        await asyncio.to_thread(t.join)
        await asyncio.to_thread(research_thread.join)
        lock.close()


app = FastAPI(title="Trading OS", version="1.1", lifespan=lifespan)
app.include_router(jobs.router)
app.include_router(service.router)
app.include_router(contracts.router)
app.include_router(stocks.router)
app.post(prefix + "/kite/history", tags=["Market data"])(kite.history)


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method == "POST":
        if (
            req.headers.get("origin") not in origins
            or req.headers.get("x-trading") != "paper"
        ):
            return JSONResponse({"detail": "Local session required"}, 403)
        if (
            not req.headers.get("content-length", "").isdigit()
            or int(req.headers["content-length"]) > 2000000
        ):
            return JSONResponse({"detail": "Request too large"}, 413)
    response = await call_next(req)
    response.headers["X-Request-ID"] = uuid.uuid4().hex
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Trading"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.exception_handler(ValueError)
async def invalid(req, e):
    return JSONResponse({"detail": str(e)[:120]}, 422)


@app.get(prefix + "/health")
def health():
    return dict(
        worker=time.monotonic() - heartbeat < 3 and not fault,
        fault=fault,
        mode="Paper only",
        kiteEnabled=os.getenv("TRADING_ENABLE_KITE") == "1",
    )


@app.get(prefix + "/state")
def state():
    with st.transaction() as db:
        if not db.execute("select 1 from state").fetchone():
            return dict(unavailable=True, version=None, **health())
        s = st.read(db)
        data = st.rows(db, s["symbol"], s["config"])
        return dict(
            **s,
            **health(),
            bars=data[: s["i"]],
            indicators=indicators(data[: s["i"]]),
            total=len(data),
            report=report(s, data),
            markets=[
                dict(symbol=n, source=src, count=k, last=d)
                for n, src, k, d in db.execute(
                    "select name,source,json_array_length(bars),json_extract(bars,'$[#-1].time') from markets"
                )
            ],
            log=db.execute(
                "select at,event,bar from audit order by rowid desc limit 50"
            ).fetchall(),
            notes=db.execute(
                "select at,note from notes where session=? order by rowid desc",
                (s["session"],),
            ).fetchall(),
            archive=db.execute(
                "select id,at,kind,json_extract(body,'$.symbol') from archive order by id desc limit 50"
            ).fetchall(),
        )


@app.websocket("/ws/system")
async def events(ws: WebSocket):
    if ws.headers.get("origin") not in origins:
        return await ws.close()
    await ws.accept()
    try:
        while True:
            with st.transaction() as db:
                version = db.execute(
                    "select max(json_extract(body,'$.version')) from state"
                ).fetchone()[0]
            await ws.send_json(dict(version=version, **health()))
            await asyncio.sleep(0.55)
    except (WebSocketDisconnect, OSError):
        pass


class Command(BaseModel):
    action: Literal["start", "pause", "step", "recover", "cancel", "reset", "note"]
    session: str
    version: str
    symbol: str = ""
    config: Config = Config()
    start: int = Field(100, ge=1, le=5000)
    speed: int = Field(1, ge=1, le=5)
    test_id: int = 0
    note: str = Field("", max_length=1000)


@app.post(prefix + "/control")
def command(x: Command):
    with stream.lock:
        return apply_command(x)


def apply_command(x: Command):
    global fault
    if x.action in ("start", "step", "reset") and stream.armed:
        raise ValueError("Pause live paper before replay")
    with st.transaction() as db:
        if not db.execute("select 1 from state").fetchone():
            raise ValueError("DATA UNAVAILABLE")
        s = st.read(db)
        if s["session"] != x.session or (
            x.action not in ("pause", "note") and s["version"] != x.version
        ):
            raise HTTPException(409, "State changed. Refresh and retry.")
        if x.action == "note" and x.note.strip():
            db.execute(
                "insert into notes values(?,?,?)", (time.time(), s["session"], x.note)
            )
        elif x.action == "recover" and s["status"] in ("Stopped", "Fault"):
            st.verify(db, s)
            if (
                time.monotonic() - heartbeat > 3
                or db.execute("pragma quick_check").fetchone()[0] != "ok"
            ):
                raise ValueError("Health check failed")
            fault = False
            s["status"] = (
                "Complete"
                if s["i"] == len(st.rows(db, s["symbol"], s["config"]))
                else "Paused"
            )
        elif x.action == "pause" and s["status"] == "Running":
            s["status"] = "Paused"
        elif (
            x.action == "reset"
            and s["status"] in ("Paused", "Complete")
            and health()["worker"]
        ):
            proof = db.execute(
                "select body from archive where id=? and kind='Backtest'", (x.test_id,)
            ).fetchone()
            tested = json.loads(proof[0]) if proof else {}
            current = db.execute(
                "select digest from markets where name=?", (x.symbol,)
            ).fetchone()
            if (
                not current
                or tested.get("replayVersion") != REPLAY_VERSION
                or tested.get("digest") != current[0]
                or tested.get("config") != x.config.model_dump()
                or tested.get("symbol") != x.symbol
            ):
                raise ValueError("Test this configuration first")
            if s["pending"]:
                st.finish(s, "Cancelled", "RESET")
            st.archive(db, "Paper", s)
            st.fresh(db, x.symbol, x.config.model_dump(), x.start)
            return True
        elif x.action == "cancel" and s["pending"]:
            st.finish(s, "Cancelled", "USER")
        elif (
            s["status"] == "Paused"
            and health()["worker"]
            and x.action in ("step", "start")
        ):
            st.verify(db, s)
            if x.action == "step":
                st.tick(db, s)
                return True
            s.update(status="Running", speed=x.speed)
        else:
            raise ValueError("Action unavailable in current state")
        st.save(db, s, x.action)
    return True


@app.post(prefix + "/emergency-stop")
def emergency():
    stream.disconnect()
    with st.transaction() as db:
        if db.execute("select 1 from state").fetchone():
            st.halt(db, st.read(db), "Stopped")
    return True


@app.exception_handler(RequestValidationError)
async def validation(req, e):
    return JSONResponse({"detail": e.errors()[0]["msg"][:140]}, 422)


@app.get(prefix + "/search")
def search(q: str, exchange: Literal["NSE", "BSE"]):
    return [
        a
        for a in provider.master(exchange, provider.now().date()).values()
        if q.upper() in (a["symbol"] + " " + a["name"]).upper()
    ][:30]


class History(BaseModel):
    key: str
    first: date
    last: date


@app.post(prefix + "/history")
def download(x: History):
    return provider.warehouse(*provider.history(x.key, x.first, x.last))


@app.post(prefix + "/news")
def news(source: Literal["RBI", "SEBI", "BSE", "NSE", "PIB"] = "RBI"):
    return provider.releases(source)


class Subscription(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=20)
    token: str = Field(min_length=10, max_length=5000)


@app.post(prefix + "/connect")
def connect(x: Subscription):
    stream.start(x.keys, x.token)
    return True


@app.get(prefix + "/feed")
def feed():
    return dict(
        **stream.snapshot(),
        storage=sum(p.stat().st_size for p in st.ROOT.glob("warehouse/*.parquet")),
        cooldown=max(0, round(provider.deadline - time.monotonic(), 1)),
    )


class Enable(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    capital: int = Field(ge=100, le=10000000)


@app.post(prefix + "/budget")
def preview_budget(x: Enable):
    """Read-only live subscription snapshot. No client prices or order parameters."""
    return stream.snapshot(x.capital)


class BudgetStudy(Enable):
    dataset: str = Field(min_length=1, max_length=200)


@app.post(prefix + "/budget/research")
def budget_research(x: BudgetStudy):
    """Daily capital sensitivity on a verified local snapshot. No ledger writes."""
    if not compute.acquire(False):
        raise HTTPException(409, "Research worker busy")
    try:
        return budget.historical(x.dataset, x.capital)
    finally:
        compute.release()


@app.post(prefix + "/enable")
def enable(x: Enable):
    stream.arm(x.capital)
    return True


@app.post(prefix + "/disable")
def disable():
    with stream.lock:
        stream.armed = False
    return True


@app.post(prefix + "/disconnect")
def disconnect():
    stream.disconnect()
    return True


class Experiment(BaseModel):
    symbol: str
    config: Config
    runs: int = Field(1000, ge=10, le=10000)


@app.post(prefix + "/backtests")
def test_strategy(x: Experiment):
    if not compute.acquire(False):
        raise HTTPException(409, "Research worker busy")
    try:
        cfg = x.config.model_dump()
        with st.transaction() as db:
            data = st.rows(db, x.symbol, cfg)
        if len(data) <= cfg["slow"]:
            raise ValueError("Insufficient history")
        s = run(x.symbol, cfg, data)
        s.update(compare(x.symbol, cfg, data, x.runs))
        s["replayVersion"] = REPLAY_VERSION
        s["stress"] = scenarios(s, data, x.runs)
        with st.transaction() as db:
            key = st.archive(db, "Backtest", s)
            st.save(db, st.read(db), "Backtest " + x.symbol)
        return archived(key)
    finally:
        compute.release()


@app.get(prefix + "/reports/{key}")
def archived(key: int):
    with st.transaction() as db:
        r = db.execute("select body from archive where id=?", (key,)).fetchone()
        if not r:
            raise HTTPException(404, "Report unavailable")
        return dict(**json.loads(r[0]), test_id=key)


@app.get(prefix + "/models")
def models():
    try:
        runner = Ollama()
        try:
            return runner.models()
        finally:
            runner.client.close()
    except Exception:
        raise HTTPException(503, "Ollama offline") from None


class Review(BaseModel):
    model: str = Field(max_length=120)
    live: bool = False


@app.post(prefix + "/review")
def review(x: Review):
    if x.live:
        snap = stream.snapshot()
        if (
            not snap["quotes"]
            or snap["quotes"][0]["classification"] != "LIVE"
            or not snap["indicators"]
        ):
            return {"conclusion": "NO VALID SIGNAL"}
        q = snap["quotes"][0]
        metrics = dict(
            instrument=q["key"],
            evidence=snap["indicators"],
            freshness="LIVE",
            asof=q["ltt"],
            strategy="8/21 SMA trend",
        )
    else:
        with st.transaction() as db:
            if not db.execute("select 1 from state").fetchone():
                return {"conclusion": "NO VALID SIGNAL"}
            s = st.read(db)
            rows = st.rows(db, s["symbol"], s["config"])[: s["i"]]
            if len(rows) < 35:
                return {"conclusion": "NO VALID SIGNAL"}
            metrics = dict(
                instrument=rows[-1]["instrument"],
                evidence=indicators(rows),
                freshness="HISTORICAL",
                asof=rows[-1]["time"],
                strategy=s["config"]["strategy"],
                signal=s["signal"],
            )
    try:
        runner = Ollama()
        try:
            answer = runner.review(x.model, metrics)
        finally:
            runner.client.close()
        if x.live:
            current = stream.snapshot()["quotes"]
            if (
                not current
                or current[0]["classification"] != "LIVE"
                or current[0]["key"] != q["key"]
                or time.time() - q["ltt"] > 3
            ):
                return {"conclusion": "NO VALID SIGNAL", "freshness": "STALE"}
        return dict(
            **metrics,
            source="Upstox" if x.live else rows[-1]["provider"],
            timestamp=provider.now().isoformat(),
            risk="Gaps, spread, stale input and model error",
            conclusion="Research only",
            **answer.model_dump(),
        )
    except Exception:
        raise HTTPException(503, "Model offline or invalid structured output") from None


class Chart(History):
    interval: Literal["1m", "5m", "15m", "30m", "1h", "1D", "1W", "1M"]


@app.post(prefix + "/monitor")
def monitor(x: Chart):
    return provider.monitor(x.key, x.first, x.last, x.interval)


class Extension(BaseModel):
    symbol: str


@app.post(prefix + "/extend")
def extend(x: Extension):
    return provider.extend(x.symbol)


class LocalFile(BaseModel):
    key: str
    csv: str = Field(max_length=750000)


@app.post(prefix + "/import")
def verify_csv(x: LocalFile):
    return provider.verified_file(x.key, x.csv)
