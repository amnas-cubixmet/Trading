"""Synthetic provider boundaries only. The trading directory must stay cash-only."""

from datetime import datetime
from unittest.mock import Mock

import pytest

from backend import provider as p
from backend import store
from backend.intel import contracts as c

KEY = "NSE_INDEX|Index"
DAY = datetime(2026, 10, 9, 10, tzinfo=p.IST)
STAMP = "2026-10-08T00:00:00+05:30"
BAR = [STAMP, 10, 11, 9, 10, 123, 123]


@pytest.fixture
def ready(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    monkeypatch.setattr(p, "now", lambda: DAY)
    expiry = int(datetime(2026, 10, 22, tzinfo=p.IST).timestamp() * 1000)
    entries = [
        dict(
            exchange="NSE",
            segment="NSE_FO",
            instrument_key=f"NSE_FO|{i}",
            underlying_key=KEY,
            instrument_type=kind,
            strike_price=0 if i == 0 else 10,
            expiry=expiry,
        )
        for i, kind in enumerate(("FUT", "CE", "PE"))
    ]
    monkeypatch.setattr(p, "directory_records", lambda ex: entries)
    p.master.cache_clear()
    c.directory.cache_clear()

    def fetch(url):
        assert url.startswith("https://api.upstox.com/v3/historical-candle/")
        bar = list(BAR)
        if "%7C2/" in url:
            bar[-1] *= 2
        response = Mock()
        response.json.return_value = dict(status="success", data=dict(candles=[bar]))
        return response

    monkeypatch.setattr(p, "get", fetch)
    yield entries
    c.directory.cache_clear()
    p.master.cache_clear()


def test_separation_and_oi(ready):
    result = c.monitor(c.Inquiry(underlying=KEY))
    row = result["sessions"][0]
    assert row["ratio"] == 2 and result["strike"] == 1000
    assert row["legs"]["FUT"]["classification"] == "HISTORICAL"
    assert row["legs"]["CE"]["close"] == 1000
    for k in result["contracts"].values():
        with pytest.raises(ValueError):
            p.resolve(k)
    with pytest.raises(ValueError):
        c.Inquiry(underlying="NSE_FO|1")
    with pytest.raises(ValueError):
        c.Inquiry(underlying=KEY, order="buy")
    with pytest.raises(ValueError):
        c.monitor(c.Inquiry(underlying=KEY, strike=1200))


@pytest.mark.parametrize(
    "change",
    [
        {0: "2026-10-09T00:00:00+05:30"},
        {0: "2026-10-08T00:00:00+00:00"},
        {2: 2},
        {4: True},
        {5: -1},
        {6: -10},
    ],
)
def test_bad_candle_rejected(ready, change, monkeypatch):
    bar = list(BAR)
    for i, v in change.items():
        bar[i] = v
    obj = Mock()
    obj.json.return_value = dict(status="success", data=dict(candles=[bar]))
    monkeypatch.setattr(p, "get", lambda url: obj)
    with pytest.raises(ValueError):
        c.monitor(c.Inquiry(underlying=KEY))


def test_no_cross_session_ratio(ready, monkeypatch):
    read = c.candles

    def alter(key, day):
        snapshot = read(key, day)
        if key == "NSE_FO|2":
            return {"2026-10-07T00:00:00+05:30": snapshot[STAMP]}
        return snapshot

    monkeypatch.setattr(c, "candles", alter)
    row = c.monitor(c.Inquiry(underlying=KEY))["sessions"][0]
    assert row["ratio"] is None and row["legs"]["PE"] is None


def test_conflicting_key(ready):
    ready.append(dict(ready[-1], instrument_key="NSE_FO|7"))
    result = c.monitor(c.Inquiry(underlying=KEY))
    assert not result["strikes"] and result["sessions"][0]["ratio"] is None
