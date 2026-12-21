"""Synthetic data is confined to temporary databases and isolated Python tests."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from test_scans import rows
from test_workstation import headers

from backend import budget, engine, live, main, provider, risk, store

STAMP = int(datetime(2026, 12, 18, 11, 0, tzinfo=provider.IST).timestamp())


@pytest.fixture
def stream(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    with store.transaction() as db:
        store.dataset(db, "History", rows(), "unit test")
        store.fresh(db, "History", engine.Config().model_dump(), 100)
    feed = live.Stream()
    feed.connected = True
    feed.healthy = lambda: True
    feed.clock = lambda: STAMP
    feed.classification = lambda i: "LIVE" if feed.connected else "DISCONNECTED"
    return feed


def add(feed, name, paise, score=20, venue="NSE", depth=500):
    key = venue + "_EQ|" + name
    meta = dict(
        key=key,
        isin=name,
        symbol=name,
        exchange=venue,
        tick=1,
        kind="EQ",
        freshnessMs=3000,
    )
    feed.items.append(meta)
    w = feed.windows[key] = live.Window()
    w.bars = [
        dict(
            close=paise,
            rsi=None,
            low=paise - 1,
            high=paise + 1,
            fast=paise,
            slow=paise - 1,
            volume=60000,
            minute=STAMP - i * 60,
            time="2026-12-18",
        )
        for i in range(35, 0, -1)
    ]
    w.evidence = dict(
        bar=STAMP - 60,
        volume=60000,
        relativeVolume=1,
        volatilityBP=10,
        fast=paise,
        slow=paise - 1,
        baseScore=score,
        momentumBP=5,
        disagreement=False,
        models={"Ridge": 2, "Neighbours": 1},
    )
    feed.quotes[key] = dict(
        **meta,
        provider="Upstox",
        stream=True,
        ltp=paise / 100,
        ltt=STAMP,
        received=STAMP,
        volume=100000,
        depth=[
            dict(ask=paise / 100, bid=(paise - 1) / 100, askQty=depth, bidQty=depth)
        ],
    )
    return key


@pytest.mark.parametrize("venue", ["NSE", "BSE"])
@pytest.mark.parametrize(
    "qty,tick,price",
    [(1, 1, 333), (1, 5, 14875), (13, 5, 3810), (700, 10, 21000), (5000, 1, 100)],
)
def test_nearest_break_even_bid_and_costs(venue, qty, tick, price):
    s, _ = budget.preview_account(None, 10000, STAMP)
    row = dict(
        key="K",
        name="K",
        entry=price,
        tick=tick,
        exchange=venue,
        ask=price - tick,
        bid=price - 2 * tick,
    )
    plan = budget.detail(s, row, qty)

    def net(bid):
        gross = risk.sell_price(bid, 5, tick) * qty
        return (
            gross
            - sum(risk.intraday_charges(gross, False, venue).values())
            - plan["required"]
        )

    be = plan["breakEven"]
    assert not be % tick and net(be) >= 0
    assert all(net(b) < 0 for b in range(price, be, tick))
    assert net(plan["initialTarget"]) == plan["netReward"]
    assert -net(plan["initialStop"]) == plan["plannedLoss"] <= plan["gapLoss"]
    assert plan["gross"] - plan["netReward"] == sum(plan["buyCharges"].values()) + sum(
        plan["targetCharges"].values()
    )


@pytest.mark.parametrize("capital", [*budget.PRESETS, 731, 10000000])
def test_cash_ceiling_includes_fees(capital):
    cash = capital * 100
    for price in (13, 578, 10000, cash):
        q = risk.affordable(cash, price, "NSE")

        def debit(n):
            return n * price + sum(
                risk.intraday_charges(n * price, True, "NSE").values()
            )

        assert debit(q) <= cash < debit(q + 1)
        assert q == 0 if price == cash else q >= 0


def test_multiple_allocations_respect_shared_risk_and_issuer(stream):
    for k, price, score in [
        ("A", 7000, 50),
        ("B", 2000, 30),
        ("C", 4000, 20),
        ("D", 1200, 18),
    ]:
        add(stream, k, price, score)
    add(stream, "C", 4100, 18, "BSE")
    add(stream, "X", 1000000, 120)
    plan = stream.snapshot(10000)["budget"]
    assert plan["status"] == "LIVE" and not plan["reason"]
    assert plan["rows"][0]["name"] == "A"
    assert any(r["reason"] == "UNAFFORDABLE INCLUDING FEES" for r in plan["rows"])
    assert [c["count"] for c in plan["comparisons"]] == [1, 2, 3, 4]
    for choice in plan["comparisons"]:
        assert choice["remaining"] + choice["required"] == plan["cash"]
        assert choice["remaining"] >= plan["reserve"]
        assert choice["plannedLoss"] <= plan["riskBudget"]
        assert choice["netReward"] == choice["gross"] - choice["costs"]
        assert len({p["name"] for p in choice["legs"]}) == choice["count"]
        assert all(
            0 < p["qty"] <= 500 and risk.adequate_reward(p) for p in choice["legs"]
        )
    assert not stream.armed
    with store.transaction() as db:
        assert not db.execute("select * from live").fetchall()


def test_small_budget_refusal_weak_setup_and_low_net_veto(stream):
    add(stream, "X", 10000)
    add(stream, "Y", 600, score=-1)
    add(stream, "Z", 500, score=100, depth=1)
    plan = stream.snapshot(100)["budget"]
    assert plan["reason"] == budget.EMPTY and not plan["comparisons"]
    by_name = {r["name"]: r for r in plan["rows"]}
    assert by_name["X"]["maxAffordable"] == 0
    assert by_name["Y"]["maxAffordable"] > 0 and not by_name["Y"]["eligible"]
    assert by_name["Z"]["reason"] == "LOW NET REWARD"
    assert not risk.adequate_reward(dict(netReward=12499, plannedLoss=10000))


def test_false_or_stale_quotes_and_missing_worker_block_all(stream):
    key = add(stream, "A", 2000)
    second = add(stream, "B", 3200)
    assert stream.snapshot(600)["budget"]["comparisons"]
    original = stream.quotes[key]
    for bad in (
        dict(ltt=STAMP - 4),
        dict(ltt=STAMP + 1),
        dict(provider="other"),
        dict(isin="B"),
        dict(kind="INDEX"),
        dict(stream=False),
        dict(depth=[]),
        dict(tick=5),
    ):
        stream.quotes[key] = dict(original, **bad)
        plan = stream.snapshot(600)["budget"]
        assert not plan["comparisons"] and not plan["rows"]
    stream.quotes[key] = original
    stream.healthy = lambda: False
    assert stream.snapshot(600)["budget"]["reason"] == budget.EMPTY
    stream.healthy = lambda: True
    stream.connected = False
    assert not stream.snapshot(600)["budget"]["rows"]
    stream.connected = True
    with store.transaction() as db:
        store.halt(db, store.read(db), "Stopped")
    assert not stream.snapshot(600)["budget"]["comparisons"]
    assert second in stream.quotes


def test_conflict_before_ranking_and_reallocation_after_exit(stream, monkeypatch):
    first = add(stream, "A", 4000, 90)
    second = add(stream, "B", 2500, 40)
    monkeypatch.setattr(
        live.evidence,
        "audit",
        lambda db, i, *a: dict(
            allowed=i["key"] != first, reason="Conflict", references=[]
        ),
    )
    plan = stream.snapshot(600)["budget"]
    leg = plan["comparisons"][0]["legs"][0]
    assert leg["key"] == second and leg["qty"] > 0
    stream.arm(600)
    stream.evaluate(stream.quotes[second])
    filled = stream.snapshot(600)
    assert (
        filled["paper"]["qty"] == leg["qty"]
        and filled["paper"]["cash"] == 60000 - leg["required"]
    )
    assert not filled["budget"]["comparisons"]
    assert not stream.snapshot(1000)["budget"]["comparisons"]
    q = stream.quotes[second]
    bid = leg["initialTarget"]
    q.update(
        ltt=STAMP + 1,
        received=STAMP + 1,
        ltp=bid / 100,
        depth=[dict(bid=bid / 100, ask=(bid + 1) / 100, bidQty=100, askQty=100)],
    )
    stream.clock = lambda: STAMP + 1
    stream.evaluate(q)
    closed = stream.snapshot(600)
    assert closed["paper"]["qty"] == 0
    assert closed["budget"]["cash"] == 60000 + leg["netReward"]
    assert closed["budget"]["expectancy"] == leg["netReward"]
    assert not closed["budget"]["comparisons"]  # no immediate same-minute re-entry
    stream.clock = lambda: STAMP + 120
    for key, window in stream.windows.items():
        stream.quotes[key].update(ltt=STAMP + 120, received=STAMP + 120)
        window.evidence.update(bar=STAMP + 60)
        window.bars[-1].update(
            minute=STAMP + 60, close=round(stream.quotes[key]["ltp"] * 100)
        )
    again = stream.snapshot(600)["budget"]
    assert again["comparisons"] and again["riskBudget"] == again["cash"] * 25 // 10000
    assert stream.snapshot(500)["budget"]["scope"] == "Comparison only"
    assert stream.snapshot()["paper"]["config"]["capital"] == 600
    with pytest.raises(ValueError, match="existing virtual capital"):
        stream.arm(500)


def test_budget_endpoints_reject_injected_data(stream, monkeypatch):
    monkeypatch.setattr(main, "stream", stream)
    with TestClient(main.app, base_url="http://localhost") as client:
        url = "/api/v1/budget"
        assert client.post(url, json={"capital": 600}).status_code == 403
        for bad in (
            {"capital": True},
            {"capital": 99},
            {"capital": 10000001},
            {"capital": 600, "ltp": 100},
            {"capital": 500.4},
        ):
            assert client.post(url, headers=headers, json=bad).status_code == 422
        result = client.post(url, headers=headers, json={"capital": 600}).json()
        assert result["budget"]["reason"] == budget.EMPTY and not result["armed"]
        study = client.post(
            url + "/research",
            headers=headers,
            json={"dataset": "History", "capital": 731},
        ).json()
        assert study["classification"] == "HISTORICAL"
        assert [t["capital"] for t in study["trials"]] == [
            100,
            500,
            600,
            731,
            1000,
            5000,
            10000,
        ]
        with store.transaction() as db:
            assert store.read(db)["i"] == 100
            assert not db.execute("select 1 from live").fetchone()


def test_thin_book_can_turn_valid_size_into_low_reward(stream):
    key = add(stream, "A", 500, depth=1)
    s, _ = budget.preview_account(None, 600, STAMP)
    s["symbol"] = key
    q = stream.quotes[key]
    assert risk.adequate_reward(
        risk.cash_plan(s, 501, risk.cash_size(s, 501, 1, "NSE"), 1, "NSE")
    )
    result = live.transact(s, q, stream.windows[key].bars)
    assert "LOW NET REWARD" in result
    assert not s["fills"] and not s["qty"] and s["cash"] == 60000


def test_affordable_share_can_exceed_protected_budget(stream):
    add(stream, "A", 8000)
    result = stream.snapshot(100)["budget"]
    assert result["rows"][0]["maxAffordable"] == 1
    assert result["rows"][0]["reason"] == "OVER CASH OR STOP RISK LIMIT"
    assert result["reason"] == budget.EMPTY
    with pytest.raises(ValueError):
        risk.break_even({}, 0, 1, "NSE", 5)
