"""Isolated V3 contract tests. No network or user account."""

from datetime import datetime

import pytest

from backend import live
from backend.quote_pb2 import Packet


def batch():
    s = live.Stream()
    s.healthy = lambda: True
    s.items = [
        dict(key=k, exchange="NSE", kind="EQ", freshnessMs=500) for k in ["A", "B"]
    ]
    s.classification = lambda _: "LIVE"
    s.connected = s.armed = True
    frame = Packet(type=1, ts=100000)
    for key in ["A", "B"]:
        node = frame.feeds[key].full.equity
        node.price.ltp = node.price.cp = 100
        node.price.ltt = 100000
        node.volume = 100
        node.book.levels.add(bid=99, ask=101, bidQty=10, askQty=10)
    return s, frame


def test_bad_last_quote_cannot_trigger_first_order():
    s, frame = batch()
    emitted = []
    s.evaluate = emitted.append
    frame.feeds["B"].full.equity.volume = -1
    with pytest.raises(ValueError):
        s.consume(frame, 100)
    assert not emitted and not s.quotes


def test_complete_batch_precedes_selection_and_clock_limits_restart_warmup():
    s, frame = batch()
    observed = []
    s.evaluate = lambda q: observed.append((q["key"], len(s.quotes)))
    s.consume(frame, 100)
    s.consume(frame, 100.1)
    assert observed == [("A", 2), ("B", 2)] and s.duplicates == 2
    original = s.windows["B"]
    frame.ts = 100600
    frame.feeds["B"].full.equity.price.ltt = 100600
    s.consume(frame, 100.6)
    assert original is not s.windows["B"] and s.gaps == 1
    frame.ts = 100700
    frame.feeds["A"].full.equity.price.ltt = 100700
    frame.feeds["B"].full.equity.price.ltt = 100700
    frame.feeds["B"].full.equity.volume = 10
    s.consume(frame, 100.7)
    assert not s.armed and len(observed) == 3
    status = Packet(type=2)
    status.market.status["NSE_EQ"] = 0
    s.consume(status, 101)
    assert not s.windows
    s.disconnect()
    assert not s.packet_count and not s.connected and not s.status


def test_receipt_precedes_exchange_or_nonfinite():
    for bad in (100.1, float("nan"), float("inf")):
        assert (
            live.classify(dict(ltt=bad, received=100, stream=True), True, True, 101)
            == "STALE"
        )


def test_reconnect_drops_state_and_redacts_transport_errors(monkeypatch):
    s, frame = batch()
    s.evaluate = lambda q: None
    s.consume(frame, 100)

    class FakeResponse:
        def __init__(self, data):
            self.data = data

        def json(self):
            return dict(data=self.data)

    def request(url, token=None):
        if url.endswith("holidays"):
            return FakeResponse([])
        return FakeResponse(
            dict(authorized_redirect_uri="wss://feed.upstox.com/?sensitive")
        )

    def connect(*args, **kw):
        raise TimeoutError("wss://feed.upstox.com/?sensitive")

    monkeypatch.setattr(live, "get", request)
    monkeypatch.setattr(live, "connect", connect)
    monkeypatch.setattr(s.cancel, "wait", lambda delay: s.cancel.set())
    s.loop(s.items, "private", s.cancel)
    assert not s.connected and not s.armed and not s.quotes and not s.windows
    assert s.failure == "Feed timeout" and s.reconnects == 1
    assert "sensitive" not in s.info


def test_dated_session_cannot_be_reused(monkeypatch):
    s = live.Stream()
    t = datetime(2026, 12, 18, 10, tzinfo=live.IST)
    monkeypatch.setattr(live, "now", lambda: t)
    monkeypatch.setattr(live.time, "time", lambda: t.timestamp())
    item = dict(exchange="NSE", key="A")
    assert s.classification(item) == "DISCONNECTED"
    s.connected = True
    s.quotes["A"] = dict(ltt=t.timestamp(), received=t.timestamp(), stream=True)
    assert s.classification(item) == "UNAVAILABLE"
    s.status["NSE_EQ"] = 2
    s.calendar["NSE"] = t.date()
    assert s.classification(item) == "LIVE"
    s.calendar["NSE"] = t.replace(day=17).date()
    assert s.classification(item) != "LIVE"


def test_readonly_observation_proves_clock_progress_and_rejects_recovery_gap():
    from scripts.verify_feed import Incomplete, Observation

    day = datetime(2026, 12, 18, 10, tzinfo=live.IST)
    stamp = day.timestamp()

    def snapshot(t):
        q = dict(
            key="NSE_EQ|T",
            exchange="NSE",
            kind="EQ",
            provider="Upstox",
            classification="LIVE",
            stream=True,
            freshnessMs=3000,
            ltt=t,
            received=t,
            providerTime=t,
            volume=1000,
            ltp=10,
            depth=[dict(bid=10, ask=10.01, bidQty=1, askQty=2)],
        )
        transport = dict(
            connected=True,
            connectedAt=stamp - 10,
            lastPacket=t,
            received=1,
            requested=1,
            packets=10 + int(t - stamp),
            calendars={"NSE": str(day.date())},
            segments={"NSE_EQ": 2},
            retries=0,
            resets=0,
        )
        return dict(armed=False, sampledAt=t, transport=transport, quotes=[q])

    probe = Observation()
    probe.observe(snapshot(stamp), stamp)
    probe.observe(snapshot(stamp), stamp + 1)
    with pytest.raises(Incomplete):
        probe.result()
    probe.observe(snapshot(stamp + 2), stamp + 2)
    assert "3 checks" in probe.result()
    for changes in [
        {"retries": 1},
        {"connected": False},
        {"requested": 2},
        {"resets": 1},
        {"segments": {}},
    ]:
        data = snapshot(stamp + 3)
        data["transport"].update(changes)
        with pytest.raises(Incomplete):
            probe.observe(data, stamp + 3)
    with pytest.raises(Incomplete):
        probe.observe(snapshot(stamp + 3), stamp + 6)
    with pytest.raises(Incomplete):
        probe.observe(dict(snapshot(stamp + 3), armed=True), stamp + 3)
