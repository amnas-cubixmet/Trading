import json
import sqlite3
from contextlib import closing
from datetime import date, datetime

import pytest
from test_scans import rows

from backend import outlook, provider, risk, stocks, store
from backend.intel import outcomes, service


@pytest.fixture
def pair(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    old = rows(220)
    new = rows(221)
    for b in old:
        b["received"] = "2024-08-08T08:00:00+05:30"
    a = dict(
        key="NSE_EQ|T",
        source="Upstox",
        exchange="NSE",
        day=old[-1]["time"],
        created="2024-08-08T08:30:00+05:30",
        issues=[],
        tick=1,
        last=old[-1],
        forecast=dict(
            median=2445, ranges={"Bearish": [2400, 2430], "Bullish": [2450, 2470]}
        ),
    )
    clock = datetime(2025, 1, 2, tzinfo=provider.IST)
    index = {r["time"]: r["close"] for r in new}
    with store.transaction() as db:
        store.dataset(db, "original", old, "test")
        store.dataset(db, "later", new, "test")
        raw = json.dumps(index)
        db.execute(
            "insert into benchmarks values(?,?,?,?)",
            (service.INDEX["NSE"], clock.isoformat(), service.digest(raw), raw),
        )
        db.execute(
            "insert into forecasts select digest,?,? from markets where name='original'",
            (outlook.VERSION, json.dumps(a)),
        )
    return a, old, new, index, clock


def test_prospective(pair):
    a, old, new, index, clock = pair
    assert outcomes.match(*pair)["actual"] == new[-1]["close"]
    assert outcomes.settle("later") == 1
    assert outcomes.settle("later") == 0
    store.boot()
    assert outcomes.summary(a["key"])["n"] == 1
    assert stocks.read("original")[1][-1]["time"] == a["day"]
    for table in ["forecasts", "outcomes"]:
        with pytest.raises(sqlite3.IntegrityError), store.transaction() as db:
            db.execute("update " + table + " set body='{}'")
        with pytest.raises(sqlite3.IntegrityError), store.transaction() as db:
            db.execute("delete from " + table)


def test_no_backdating_or_revisions(pair):
    a, old, new, index, clock = pair
    assert not outcomes.match(
        dict(a, created="2024-08-08T09:15:00+05:30"), old, new, index, clock
    )
    assert not outcomes.match(a, old, new, {}, clock)
    assert not outcomes.match(
        a, old, new, index, datetime(2024, 8, 8, tzinfo=provider.IST)
    )
    new[-2]["low"] -= 1
    assert not outcomes.match(*pair)
    new[-2]["low"] += 1
    new[-1]["instrument"] = "OTHER"
    assert not outcomes.match(*pair)


def test_rotating_checked_backup(pair):
    folder = store.ROOT / "backups"
    manual = store.backup()
    first = store.backup(date(2026, 12, 13))
    assert outcomes.settle("later") == 1
    assert first == store.backup(date(2026, 12, 20))
    for name, count in [(manual, 0), (first, 1)]:
        with closing(sqlite3.connect(folder / name)) as db:
            assert db.execute("select count(*) from outcomes").fetchone() == (count,)
    assert len(list(folder.iterdir())) == 2


def test_entry_limit():
    day = date(2026, 12, 18)
    buy = dict(time="2026-12-18T10:30:00+05:30", side="Buy")
    fills = [buy] * risk.MAX_DAILY_ENTRIES
    assert risk.entry_capacity(fills[:-1] + [dict(buy, side="Sell")], day)
    assert not risk.entry_capacity(fills, day)
    assert risk.entry_capacity(fills, date(2026, 12, 21))
    assert not risk.entry_capacity([dict(buy, time="2026-12-18")], day)
    assert (
        risk.check(
            dict(fills=fills, config={}, status="Paper"),
            dict(time=day.isoformat(), classification="LIVE"),
            dict(time=day.isoformat()),
            100,
            1,
        )
        == "ENTRY_LIMIT"
    )


def test_friction_budget_and_independent_size_veto():
    from backend.engine import Config, account

    s = account("X", Config().model_dump())
    price = 12500
    qty = risk.cash_size(s, price, 5, "NSE")
    plan = risk.cash_plan(s, price, qty, 5, "NSE")
    assert 0 < qty < risk.size(s, price)
    assert 0 < plan["plannedLoss"] <= 2500
    assert plan["initialStop"] % 5 == 0 and plan["initialTarget"] % 5 == 0
    assert plan["plannedLoss"] > (price - plan["initialStop"]) * qty + plan["fees"]
    b = dict(
        open=price,
        time="2026-12-18T11:00:00+05:30",
        minute=120,
        volume=1000,
        tick=5,
        exchange="NSE",
        classification="LIVE",
    )
    prev = dict(b, minute=60, high=price, low=price, close=price)
    assert risk.check(s, b, prev, price, qty + 1) == "COST_ADJUSTED_RISK"
    assert risk.check(s, b, prev, price, qty) == "APPROVED"
    assert risk.cash_size(s, price, 5, "OTHER") == 0


def test_match_exact_entry_minute_only():
    from backend.review import residuals

    forecast = dict(close=10000, bar=60, models={"A": 80})
    bar = dict(
        close=10100,
        minute=120,
        provider="Upstox",
        instrument="X",
        classification="LIVE",
        received=179,
    )
    assert residuals("X", forecast, [bar])["errorBP"]["A"] == pytest.approx(20)
    for change in [
        dict(minute=180),
        dict(instrument="Y"),
        dict(partial=True),
        dict(classification="HISTORICAL"),
    ]:
        assert residuals("X", forecast, [dict(bar, **change)]) is None


def test_reject_depth_or_daily_conflict():
    from backend.live import decode
    from backend.quote_pb2 import Packet

    p = Packet(type=1, ts=100000)
    feed = p.feeds["NSE_EQ|A"]
    node = feed.full.equity
    node.price.ltp = node.price.cp = 100
    node.price.ltt = p.ts
    a = dict(kind="EQ", key="NSE_EQ|A")
    node.book.levels.add(bid=99.98, bidQty=4, ask=100.01, askQty=5)
    node.book.levels.add(bid=99.99, bidQty=2, ask=100.02, askQty=5)
    with pytest.raises(ValueError, match="ladder"):
        decode(feed, a, p, 100)
    node.book.levels[1].bid = 99.97
    node.ohlc.bars.add(interval="1d", open=98, high=99, low=96, close=98)
    with pytest.raises(ValueError, match="outside"):
        decode(feed, a, p, 100)


def test_price_geometry_confirmation_and_failure():
    from backend.intel.structure import study

    bars = rows(45)
    bars[-3].update(low=1800)
    bars[-9].update(low=1850)
    low = next(r for r in study(bars, 1)["swings"] if r["name"] == "Demand")
    assert low["active"] and low["low"] == 1800 and low["confirmed"] == bars[-1]["time"]
    assert low["points"][0]["price"] == 1850
    assert not any(
        s["pivot"] == bars[-3]["time"] for s in study(bars[:-1], 1)["swings"]
    )
    assert study(bars, None) is None
    level = max(b["high"] for b in bars[-22:-2])
    bars[-2].update(close=level + 5, high=level + 10)
    bars[-1].update(open=level, low=level - 1, high=level + 3, close=level + 2)
    assert study(bars, 1)["breaks"][0]["status"] == "Retested"
    bars[-1].update(close=level - 1)
    assert study(bars, 1)["breaks"][0]["status"] == "Failed"
