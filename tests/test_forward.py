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
