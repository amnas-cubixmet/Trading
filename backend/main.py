import asyncio
import base64
import json
import sqlite3
import tempfile
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import store as st
from .engine import Config, report, run
from .market import parse
from .research import Ollama, compare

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
            with st.transaction() as db:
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
    fault = False
    heartbeat = time.monotonic()
    done = threading.Event()
    t = threading.Thread(target=worker, args=(done,), daemon=True)
    t.start()
    try:
        yield
    finally:
        done.set()
        await asyncio.to_thread(t.join)
        lock.close()


app = FastAPI(lifespan=lifespan)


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
        mode="Historical paper only",
    )


@app.get(prefix + "/state")
def state():
    with st.transaction() as db:
        s = st.read(db)
        data = st.rows(db, s["symbol"], s["config"])
        return dict(
            **s,
            **health(),
            bars=data[: s["i"]],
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
                    "select json_extract(body,'$.version') from state"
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
    note: str = Field("", max_length=1000)


@app.post(prefix + "/control")
def command(x: Command):
    global fault
    with st.transaction() as db:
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
    with st.transaction() as db:
        st.halt(db, st.read(db), "Stopped")
    return True


class Import(BaseModel):
    symbol: str = Field(pattern=r"^[A-Z][A-Z0-9&._-]{0,24}$")
    data: str
    format: Literal["csv", "parquet"] = "csv"


@app.post(prefix + "/import")
def ingest(x: Import):
    try:
        raw = x.data
        if x.format == "parquet":
            import duckdb

            with (
                tempfile.TemporaryDirectory() as folder,
                duckdb.connect(
                    config={
                        "memory_limit": "128MB",
                        "threads": 1,
                        "autoinstall_known_extensions": "false",
                    }
                ) as con,
            ):
                f = Path(folder) / "bars.parquet"
                f.write_bytes(base64.b64decode(raw, validate=True))
                table = con.read_parquet(str(f)).limit(5001)
                if len(table.columns) != 6:
                    raise ValueError()
                table.write_csv(str(f.with_suffix(".csv")), header=True)
                raw = f.with_suffix(".csv").read_text()
        bars = parse(raw)
    except ValueError:
        raise
    except Exception:
        raise ValueError("Invalid daily OHLCV file") from None
    with st.transaction() as db:
        try:
            st.dataset(db, x.symbol, bars, "Imported " + x.format)
        except sqlite3.IntegrityError:
            raise ValueError("Use a new dataset name") from None
        st.save(db, st.read(db), "Import " + x.symbol)
    return len(bars)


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
        return json.loads(r[0])


@app.get(prefix + "/models")
def models():
    try:
        return Ollama().models()
    except Exception:
        raise HTTPException(503, "Ollama offline") from None


class Review(BaseModel):
    model: str = Field(max_length=120)


@app.post(prefix + "/review")
def review(x: Review):
    with st.transaction() as db:
        s = st.read(db)
        metrics = report(s, st.rows(db, s["symbol"], s["config"]))
    try:
        return Ollama().review(x.model, metrics)
    except Exception:
        raise HTTPException(503, "Model offline or invalid structured output") from None
