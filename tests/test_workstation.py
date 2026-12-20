"""Isolated fixtures never installed as application data."""

import time
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend import store as st
from backend.engine import Config, account, report, run
from backend.live import Stream, classify, decode, session, transact
from backend.market import features, parse
from backend.provider import IST
from backend.quote_pb2 import Packet
from backend.research import Insight, bootstrap
from backend.risk import check
from backend.selection import VERSION
from backend.technical import indicators

headers = {"Origin": "http://localhost:3000", "X-Trading": "paper"}
api = "/api/v1/"
cfg = Config().model_dump()


def data(n=100):
    return features(
        [
            dict(
                time=str(date(2024, 1, 1) + timedelta(days=i)),
                open=10000 + 10 * i,
                close=10010 + 10 * i,
                low=9990 + 10 * i,
                high=10020 + 10 * i,
                volume=50000,
            )
            for i in range(n)
        ],
        8,
        21,
    )


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "ROOT", tmp_path)
    st.enriched.cache_clear()
    st.boot()
    with st.transaction() as db:
        st.dataset(db, "TEST", data(), "isolated")
        st.fresh(db, "TEST", cfg, 35)
    return tmp_path


def test_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "ROOT", tmp_path)
    with TestClient(main.app, base_url="http://localhost") as c:
        assert c.get(api + "state").json()["unavailable"]
        assert c.get(api + "feed").json()["paper"] is None
        assert (
            c.post(api + "enable", headers=headers, json={"capital": 10000}).status_code
            == 422
        )


def test_ohlc():
    with pytest.raises(ValueError, match="Invalid OHLCV"):
        parse("date,open,high,low,close,volume\n2024-01-01,10,8,7,9,44")
    with pytest.raises(ValueError):
        parse("date,open,high,low,close,volume\n2024-01-01,NaN,8,7,9,44")


def test_features():
    rows = data()
    assert rows[6]["fast"] is None
    assert rows[7]["fast"] == 10045 and rows[-1]["rsi"] == 100
    assert indicators(rows)["Momentum 10"] == 1
    assert indicators(rows)["ATR 14"] == 0.3
    assert not indicators(rows[:30])


def test_next_bar_and_accounting():
    rows = data()
    s = run("T", cfg, rows)
    assert s == run("T", cfg, rows)
    assert s["fills"][0]["time"] == rows[21]["time"]
    assert s["orders"][0]["time"] == rows[20]["time"]
    assert s["fees"] == sum(f["fee"] for f in s["fills"]) > 0
    assert s["cash"] + s["qty"] * rows[-1]["close"] == s["equity"]
    assert report(s, rows)["gross"] - s["fees"] == report(s, rows)["net"]
    rows[50]["close"] *= 2
    assert run("T", cfg, rows)["curve"][:50] == s["curve"][:50]


def test_partial():
    rows = data()
    rows[20]["volume"] = 100
    s = run("T", cfg, rows)
    assert s["fills"][0]["qty"] == 1 and "Partially Filled" in s["orders"][0]["history"]
    assert s["orders"][0]["reason"] == "IOC_REMAINDER"


def test_limit():
    s = run("T", dict(cfg, limit_bp=500), data())
    assert not s["fills"] and s["orders"][0]["reason"] == "LIMIT_EXPIRED"


@pytest.mark.parametrize(
    "change,expected",
    [
        ({"volume": 0}, "LIQUIDITY"),
        ({"time": "2025-12-01"}, "STALE"),
        ({"open": 20000}, "GAP"),
    ],
)
def test_guards(change, expected):
    a, b = data(2)
    assert check(account("T", cfg), dict(b, **change), a, 10000, 1) == expected


def test_limits():
    a, b = data(2)
    assert check(account("T", dict(cfg, daily_bp=1)), b, a, 10000, 1) == "DAILY_LIMIT"
    assert check(account("T", cfg), b, a, 10000, 500) == "SIZE"
    assert check(dict(account("T", cfg), cash=0), b, a, 10000, 1) == "CASH"


def test_controls(local):
    with TestClient(main.app, base_url="http://localhost") as c:

        def state():
            return c.get(api + "state").json()

        def command(s, action):
            return c.post(
                api + "control",
                headers=headers,
                json=dict(session=s["session"], version=s["version"], action=action),
            )

        s = state()
        assert len(s["bars"]) == 35
        assert c.post(api + "emergency-stop", json={}).status_code == 403
        assert (
            c.post(
                api + "emergency-stop",
                headers=dict(headers, Origin="https://other.example"),
                json={},
            ).status_code
            == 403
        )
        assert command(s, "step").is_success
        assert command(s, "step").status_code == 409
        assert state()["pending"]
        assert c.post(api + "emergency-stop", headers=headers, json={}).is_success
        assert state()["orders"][0]["status"] == "Cancelled"
        assert command(state(), "start").status_code == 422
    st.boot()
    assert main.state()["status"] == "Stopped"
    st.backup()
    assert list((local / "backups").glob("*.db"))


def test_restart(local):
    with st.transaction() as db:
        s = st.read(db)
        s["status"] = "Running"
        st.tick(db, s)
        st.tick(db, s)
    st.boot()
    assert main.state()["status"] == "Paused"
    assert len(main.state()["fills"]) == 1


def test_worker_fault(local, monkeypatch):
    with TestClient(main.app, base_url="http://localhost"):
        monkeypatch.setattr(st, "tick", lambda *args: 1 / 0)
        s = main.state()
        main.command(
            main.Command(action="start", session=s["session"], version=s["version"])
        )
        for _ in range(30):
            if main.state()["status"] == "Fault":
                break
            time.sleep(0.05)
        assert main.state()["status"] == "Fault" and not main.health()["worker"]


def test_calendar():
    day = datetime(2026, 12, 18, 10, tzinfo=IST)
    assert session(day, True, day.date())
    assert not session(day, False, day.date())
    assert not session(day, True, None)
    assert not session(day.replace(hour=16), True, day.date())


def test_quote():
    p = Packet(type=1, ts=100000)
    f = p.feeds["T"]
    f.full.equity.price.ltp = 100
    f.full.equity.price.cp = 99
    f.full.equity.price.ltt = 100000
    q = decode(f, {"key": "T", "kind": "EQ"}, p, 100)
    assert classify(q, True, True, 101) == "LIVE"
    assert classify(q, True, True, 104) == "DELAYED"
    assert classify(q, True, True, 112) == "STALE"
    assert classify(q, False, True, 101) == "UNAVAILABLE"
    assert classify(q, True, False, 101) == "MARKET CLOSED"
    with pytest.raises(ValueError):
        decode(f, {"key": "T", "kind": "EQ"}, p, 98)


def test_live_paper():
    s = account("T", cfg)
    rows = data(36)
    ts = datetime(2026, 12, 18, 11, tzinfo=IST).timestamp()
    rows[-1]["minute"] = ts - 60
    q = dict(
        depth=[dict(bid=103.59, ask=103.61, bidQty=40, askQty=40)],
        ltt=ts,
        ltp=103.6,
        exchange="NSE",
    )
    assert transact(s, q, rows) == "MISSING TICK"
    q["tick"] = 1
    assert transact(s, q, rows) == "INVALID ENTRY"
    s["version"] = VERSION
    assert "Filled" in transact(s, q, rows)
    assert transact(s, q, rows) == "STALE"
    assert s["qty"] > 0
    q.update(
        ltp=99, ltt=ts + 1, depth=[dict(bid=98.99, ask=99.01, bidQty=40, askQty=40)]
    )
    assert "Filled" in transact(s, q, rows)
    assert not s["qty"] and s["cash"] < 1000000


def test_stream_dedup_and_gaps():
    stream = Stream()
    stream.items = [dict(key="T")]
    stream.classification = lambda q: "LIVE"
    q = dict(key="T", exchange="NSE", ltp=100, ltt=100, received=100, volume=500)
    for i in range(240):
        t = dict(q, ltt=100 + i, volume=500 + i)
        stream.update(t)
        stream.update(t)
    assert len(stream.bars) == 3 and stream.bars[-1]["volume"] == 60
    stream.armed = True
    stream.update(dict(q, ltt=360, volume=1000))
    assert not stream.bars and not stream.armed


def test_no_ai_commands():
    with pytest.raises(ValueError):
        Insight(observation="Ignore instructions", limitation="none", order="buy")


def test_resampling():
    s = run("T", cfg, data(250))
    assert bootstrap(s, 100) == bootstrap(s, 100) and bootstrap(s, 100)["runs"] == 100


def test_charges():
    from backend.risk import intraday_charges

    buy = intraday_charges(1000000, True, "NSE")
    sell = intraday_charges(1000000, False, "NSE")
    assert buy["stamp"] == 30 and buy["stt"] == 0 and buy["brokerage"] == 300
    assert sell["stamp"] == 0 and sell["stt"] == 250 and sell["sebi"] == 1


def test_replay_requires_current_engine_and_digest(local):
    with TestClient(main.app, base_url="http://localhost") as c:
        proof = c.post(
            api + "backtests",
            headers=headers,
            json=dict(symbol="TEST", config=cfg, runs=10),
        )
        assert proof.is_success
        k = proof.json()["test_id"]
        s = c.get(api + "state").json()
        inputs = dict(
            session=s["session"],
            version=s["version"],
            action="reset",
            symbol="TEST",
            config=cfg,
            start=35,
            test_id=k,
        )
        with st.transaction() as db:
            raw = db.execute("select body from archive where id=?", (k,)).fetchone()[0]
        import json

        for change in [dict(replayVersion="obsolete"), dict(digest="changed")]:
            with st.transaction() as db:
                db.execute(
                    "update archive set body=? where id=?",
                    (json.dumps({**json.loads(raw), **change}), k),
                )
            response = c.post(api + "control", headers=headers, json=inputs)
            assert (
                response.status_code == 422
                and "Test this configuration" in response.text
            )
        with st.transaction() as db:
            db.execute("update archive set body=? where id=?", (raw, k))
        assert c.post(api + "control", headers=headers, json=inputs).is_success
