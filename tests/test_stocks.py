"""Generated bars here never cross the test's temporary database boundary."""

import json
import math
from datetime import date, datetime, timedelta

import pytest

from backend import company, live, outlook, provider, review, stocks, store
from backend.engine import Config
from backend.lab import jobs
from backend.market import features


def sample(n=300):
    rows = []
    for i in range(n):
        p = 10020 + int(math.sin(i / 10) * 400) + 3 * i
        d = str(date(2020, 1, 1) + timedelta(days=i))
        rows.append(
            dict(
                time=d,
                open=p - 10,
                low=p - 15,
                high=p + 40,
                close=p,
                volume=10000,
                exchangeTime=d + "T00:00:00+05:30",
                exchange="NSE",
                provider="Upstox",
                instrument="X",
                metadata=dict(tick=5, key="X", name="Testing Limited", symbol="TEST"),
                received="2021-03-01T00:00:00+05:30",
                classification="HISTORICAL",
                freshness="Completed session",
            )
        )
    return rows


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    jobs.init()
    with store.transaction() as db:
        store.dataset(db, "A", sample(), "isolated test")
        store.fresh(db, "A", Config().model_dump(), 100)


def test_freeze_and_tick(isolated):
    a = stocks.detail("A")
    assert all(
        k["price"] % 5 == 0 and k["time"] == a["day"] for k in a["plan"]["levels"]
    )
    assert a["plan"]["risk"] <= 2500
    assert a["classification"] == "HISTORICAL" and a["score"] == sum(
        a["checks"].values()
    )
    assert a["forecast"]["n"] >= 40
    assert stocks.detail("A") == a
    with store.transaction() as db:
        assert db.execute("select count(*) from forecasts").fetchone()[0] == 1
        assert store.read(db)["i"] == 100
        db.execute("update markets set bars='[]'")
    with pytest.raises(ValueError):
        stocks.detail("A")
    assert stocks.universe()[0]["group"] == "Insufficient data"


def test_holdout_change_never_refits():
    rows = sample()
    old = outlook.quantiles(rows, 5)
    rows[-1]["close"] += 500
    new = outlook.quantiles(rows, 5)
    assert old["quantiles"] == new["quantiles"] and old["mae"] != new["mae"]
    assert not outlook.quantiles(rows[:200], 5)["ranges"]
    rows[60]["volume"] = 0
    assert outlook.assess(features(rows, 8, 21))["plan"] is None


def test_company_matching():
    m = dict(name="Test Industries Ltd", isin="IN0000000000")
    assert company.matches("Test Industries Limited - Earnings", m)
    assert company.matches("ISIN IN0000000000", m)
    for t in [
        "Test",
        "Other Test Industries Holdings Ltd",
        "IN00000000001",
        "Test Industries Ltdx",
    ]:
        assert not company.matches(t, m)
    d = datetime.now(provider.IST)
    record = {
        "article_link": "https://upstox.com/news/item",
        "published_time": int(d.timestamp() * 1000),
        "heading": "Release",
    }
    assert not company.extract("X", "news", {"Y": [record]}, d)
    assert company.extract("X", "news", {"X": [record]}, d)[0]["impact"] == "Uncertain"
    record["published_time"] += 10000
    assert not company.extract("X", "news", {"X": [record]}, d)


def test_expired_auth_does_not_store_secrets(isolated, monkeypatch):
    def expired(url, t):
        assert t not in url
        raise ValueError("Provider HTTP 401")

    monkeypatch.setattr(provider, "get", expired)
    assert company.retrieve(
        dict(key="NSE_EQ|IN0000000000", isin="IN0000000000"), "private-token"
    ) == dict(profile="Provider HTTP 401")
    with store.transaction() as db:
        assert not db.execute("select * from company").fetchall()


def test_ranked_entry_partial_gap_exit_and_restart(isolated):
    engine = live.Stream()
    engine.items = [dict(key=k, exchange="NSE", kind="EQ") for k in ["X", "Y"]]
    states = dict(X="LIVE", Y="LIVE")
    engine.healthy = lambda: True
    engine.classification = lambda item: states[item["key"]]
    start = int(datetime(2026, 12, 18, 10, tzinfo=provider.IST).timestamp())

    def emit(key, i, price=None, bids=100, delay=0):
        engine.clock = lambda: start + i + delay
        px = price or 100 + (i // 60) * (0.05 if key == "X" else 0.10)
        engine.update(
            dict(
                key=key,
                exchange="NSE",
                ltp=px,
                tick=1,
                ltt=start + i,
                received=start + i,
                volume=100000 + 200 * i,
                depth=[dict(bid=px - 0.01, ask=px + 0.01, bidQty=bids, askQty=100)],
            )
        )

    for i in range(0, 2161, 2):
        for k in ("X", "Y"):
            emit(k, i)
    engine.arm(10000)
    emit("X", 2161)
    assert not engine.snapshot()["paper"]["fills"]
    states["X"] = "STALE"
    emit("Y", 2162)
    assert not engine.snapshot()["entryReady"] and not engine.snapshot()["paper"]["qty"]
    states["X"] = "LIVE"
    emit("Y", 2163, delay=4)
    assert not engine.snapshot()["paper"]["qty"]
    assert engine.events["Y"]["reason"] == "SIGNAL EXPIRED"
    emit("Y", 2163.5)
    s = engine.snapshot()["paper"]
    assert s["symbol"] == "Y" and s["qty"] > 1
    states["X"] = "STALE"
    emit("Y", 2164, 90, bids=1)
    reduced = engine.snapshot()["paper"]
    assert reduced["qty"] == s["qty"] - 1
    for field in ("cost", "pnl", "entry", "turnover"):
        with pytest.raises(ValueError, match="ledger mismatch"):
            live.reconcile_live({**reduced, field: reduced[field] + 1})
    with pytest.raises(ValueError, match="ledger mismatch"):
        live.reconcile_live({**reduced, "symbol": "X"})
    with pytest.raises(ValueError, match="unlinked execution"):
        live.reconcile_live({**reduced, "fills": reduced["fills"][:-1]})
    emit("Y", 2165, 91)
    new = engine.snapshot()["paper"]
    assert not new["qty"] and new["fills"][-1]["price"] < s["stop"]
    store.boot()
    live.reconcile_live(new)
    with pytest.raises(ValueError, match="ledger mismatch"):
        live.reconcile_live({**new, "trades": [new["trades"][0] + 1]})
    for field, value in [
        ("instrument", "X"),
        ("time", new["fills"][0]["time"]),
        ("fee", 0),
    ]:
        edited = [{**f} for f in new["fills"]]
        edited[-1][field] = value
        with pytest.raises(ValueError):
            live.reconcile_live({**new, "fills": edited})
    timeline = stocks.timeline(999)
    assert timeline["daily"][0]["net"] == new["cash"] - 1000000
    assert timeline["reviews"][0]["gross"] - new["fees"] == sum(new["trades"])
    assert timeline["events"][0]["action"] == "EXIT"
    with store.transaction() as db:
        store.dataset(db, "Y", [dict(r, instrument="Y") for r in sample()], "test")
        review.follow_up(db)
        review.follow_up(db)
        assert db.execute(
            "select count(*) from studies where origin='post-trade'"
        ).fetchone() == (1,)

    restarted = live.Stream()
    restarted.items = engine.items
    restarted.healthy = lambda: True
    with store.transaction() as db:
        ledger = json.loads(
            db.execute("select body from live where id=1").fetchone()[0]
        )
        ledger["orders"][0]["instrument"] = "X"
        db.execute("update live set body=? where id=1", (json.dumps(ledger),))
    with pytest.raises(ValueError, match="Invalid position transition"):
        restarted.arm(10000)
    assert not restarted.armed


def test_intraday_causality_and_costs():
    from backend.intraday import replay

    start = datetime(2026, 12, 18, 9, 15, tzinfo=provider.IST)
    bars = []
    for i in range(75):
        t = start + timedelta(minutes=i * 5)
        p = 10000 + i * 10
        bars.append(
            dict(
                time=int(t.timestamp()),
                exchangeTime=t.isoformat(),
                metadata={"tick": 5},
                open=p,
                low=p - 10,
                high=p + 15,
                close=p + 5,
                volume=100000,
                exchange="NSE",
                instrument="X",
                classification="HISTORICAL",
            )
        )
    trace = replay(bars, 300)
    assert replay(bars[:30], 300) == trace[:30]
    assert trace[20]["intent"] == "Buy" and not trace[20]["fill"]
    assert trace[21]["fill"]["price"] % 5 == 0 and trace[21]["fees"] > 0
    assert not trace[-1]["qty"]
    assert trace[-1]["cash"] == trace[-1]["equity"]
    with pytest.raises(ValueError):
        replay(bars[:2] + bars[3:], 300)


def test_stress_and_direction_validation():
    from backend.engine import run
    from backend.lab.models import calibration
    from backend.lab.stress import scenarios

    rows = features(sample(600), 8, 21)
    c = calibration(rows)
    assert c["n"] == sum(b["n"] for b in c["bins"])
    assert 0 <= c["brier"] <= 1 and 0 <= c["baseline"] <= 1
    assert calibration(rows[:150]) is None
    s = run("X", Config().model_dump(), rows)
    results = scenarios(s, rows, 10000)
    assert len(results) >= 7
    assert results[1]["median"] < results[0]["median"]
    assert all(r["p05"] <= r["median"] <= r["p95"] for r in results)
