"""Fixtures are isolated from the workstation and never packaged as market data."""

import json
import math
from datetime import date, timedelta

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend import kite, main, store
from backend.lab import jobs
from backend.lab.agents import research
from backend.lab.discovery import experiment
from backend.lab.models import evaluate, samples
from backend.lab.portfolio import allocation
from backend.market import features
from backend.research import Ollama


def history(name="a", n=250, frequency=7):
    days = []
    for i in range(n):
        c = 10000 + int(500 * math.sin(i / frequency) + 12 * i)
        days.append(
            dict(
                time=str(date(2022, 1, 1) + timedelta(days=i)),
                open=c - 10,
                high=c + 30,
                low=c - 50,
                close=c,
                volume=10000 + i,
                provider="Upstox",
                classification="HISTORICAL",
                instrument=name,
                received="isolated-test",
            )
        )
    return days


@pytest.fixture
def lab(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    jobs.init()
    with store.transaction() as db:
        for name, frequency in [("a", 7), ("b", 4)]:
            store.dataset(db, name, history(name, frequency=frequency), "test only")
    return jobs.Study(datasets=["a", "b"])


def test_target_alignment():
    bars = history()
    x, y = samples(bars)
    assert len(x) == len(y) + 1
    assert y[0] == pytest.approx(bars[21]["close"] / bars[20]["close"] - 1)
    bars[21]["close"] *= 2
    x2, y2 = samples(bars)
    assert np.array_equal(x[0], x2[0]) and y[0] != y2[0]


def test_model_reproducibility():
    rows = history()
    a = evaluate(rows)
    assert len(a) == 5 and a == evaluate(rows)
    assert all(0 <= r["maeBP"] <= r["rmseBP"] + 1e-8 and r["n"] > 0 for r in a)


def test_holdout_not_ranked():
    rows = history()
    before = experiment(rows)
    rows[200:] = history(frequency=3)[200:]
    after = experiment(rows)
    assert before["candidates"] == after["candidates"]
    assert before["holdout"] != after["holdout"]


def test_weights_do_not_use_future():
    rows = {"a": history(), "b": history("b", frequency=4)}
    a = allocation(rows)
    assert (
        sum(a["weights"].values()) == pytest.approx(100)
        and min(a["weights"].values()) >= 0
    )
    rows["b"][-1]["close"] *= 3
    b = allocation(rows)
    assert a["weights"] == b["weights"] and a["equal"] != b["equal"]
    with pytest.raises(ValueError):
        allocation({"a": history(n=99), "b": history("b")})


def test_fail_closed_evidence():
    rows = history()
    rows[-1]["volume"] = 0
    result = research({"a": features(rows, 8, 21)})
    assert result["assessment"]["status"] == "NO VALID SIGNAL"
    assert "portfolio" not in result


def test_job_claim_and_manifest(lab):
    a = jobs.submit(lab)
    assert jobs.submit(lab) == a
    jobs.process()
    out = jobs.detail(a["id"])
    assert out["state"] == "complete" and len(out["inputs"]) == 2
    assert len(out["result"]["timing"]) == 6
    with store.transaction() as db:
        assert not db.execute("select * from state").fetchall()
        assert not db.execute("select * from live").fetchall()
        assert not db.execute("select * from archive").fetchall()
    with pytest.raises(ValueError):
        jobs.submit(jobs.Study(datasets=["a", "a"]))


def test_corrupt_job_isolated(lab):
    k = jobs.submit(lab)["id"]
    with store.transaction() as db:
        db.execute("update markets set bars='[]' where name='a'")
    jobs.process()
    assert jobs.detail(k)["problem"] == "Dataset checksum mismatch"


def test_opt_in_queue_and_restart(lab):
    jobs.process()
    assert not jobs.dashboard()["runs"]
    jobs.automation(jobs.Auto(enabled=True))
    for _ in range(3):
        jobs.process()
    assert len(jobs.dashboard()["runs"]) == 2
    with store.transaction() as db:
        db.execute("update studies set state='running' where id=1")
    jobs.init()
    assert jobs.detail(1)["state"] == "queued"
    jobs.process()
    assert jobs.detail(1)["state"] == "complete"


def test_model_panel_has_no_execution(lab, monkeypatch):
    k = jobs.submit(lab)["id"]
    jobs.process()

    def respond(req):
        if req.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {"name": "one"},
                        {"name": "two"},
                        {"name": "remote", "remote_host": "test"},
                    ]
                },
            )
        data = json.loads(req.content)
        assert "cash" not in data["prompt"] and "token" not in data["prompt"]
        response = {"observation": "Observation", "limitation": "Limitation"}
        if data["model"] == "two":
            response["order"] = "buy"
        return httpx.Response(200, json={"response": json.dumps(response)})

    def setup(self):
        self.client = httpx.Client(
            transport=httpx.MockTransport(respond), base_url="http://localhost"
        )

    monkeypatch.setattr(Ollama, "__init__", setup)
    result = jobs.panel(k, jobs.Panel(models=["one", "two", "remote"]))["reports"]
    assert result[0]["observation"] == "Observation"
    assert all("problem" in r for r in result[1:])
    assert jobs.dashboard()["decisions"] == []


def test_kite_transport_contract():
    x = kite.Daily(
        exchange="NSE",
        symbol="TEST",
        first=date(2022, 1, 1),
        last=date(2022, 3, 1),
        apiKey="test",
        token="private",
    )

    def handler(request):
        assert request.method == "GET" and "token" not in str(request.url)
        if request.url.path == "/instruments/NSE":
            return httpx.Response(
                200,
                text="exchange,segment,tradingsymbol,instrument_type,expiry,instrument_token\nNSE,NSE,TEST,EQ,,123",
            )
        assert request.url.path == "/instruments/historical/123/day"
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "candles": [
                        [r["time"] + "T00:00:00+0530", 5, 6, 4, 5, 100]
                        for r in history(n=40)
                    ]
                },
            },
        )

    with httpx.Client(
        transport=httpx.MockTransport(handler), base_url="https://api.kite.trade"
    ) as client:
        _, rows = kite.candles(x, client)
    assert rows[-1]["provider"] == "Kite" and rows[-1]["instrument"] == "Kite|NSE|123"
    assert "private" not in str(x)


def test_api_isolation(lab):
    with TestClient(main.app, base_url="http://localhost") as c:
        route = "/api/v1/research/runs"
        assert c.post(route, json=lab.model_dump()).status_code == 403
        headers = {"Origin": "http://localhost:3000", "X-Trading": "paper"}
        assert (
            c.post(
                route, json=dict(datasets=["a"], order="buy"), headers=headers
            ).status_code
            == 422
        )
        assert c.post(route, json=lab.model_dump(), headers=headers).status_code == 202
        assert c.get(route + "/404").status_code == 404
        assert (
            "private"
            not in c.post(
                "/api/v1/kite/history", headers=headers, json={"token": "private"}
            ).text
        )


def test_live_stream_to_ledger(lab, monkeypatch):
    from datetime import datetime

    from backend.engine import Config
    from backend.live import Stream
    from backend.provider import IST
    from backend.risk import reconcile_live

    with store.transaction() as db:
        store.fresh(db, "a", Config().model_dump(), 100)
    stream = Stream()
    stream.items = [dict(key="a", kind="EQ", exchange="NSE")]
    stream.healthy = lambda: True
    stream.classification = lambda q: "LIVE"
    start = int(datetime(2026, 12, 18, 10, 0, tzinfo=IST).timestamp())

    def push(i):
        stream.clock = lambda: start + i
        price = 100 + i // 60 * 0.05
        stream.update(
            dict(
                key="a",
                tick=1,
                ltt=start + i,
                received=start + i,
                volume=100000 + i * 200,
                exchange="NSE",
                ltp=price,
                depth=[
                    dict(bid=price - 0.01, ask=price + 0.01, bidQty=500, askQty=500)
                ],
            )
        )

    for i in range(0, 36 * 60 + 1, 2):
        push(i)
    assert len(stream.bars) == 35
    result = stream.snapshot()["ranking"][0]
    assert (
        0 <= result["intraday"]["score"] <= 100 and result["intraday"]["weight"] == 80
    )
    stream.arm(10000)
    push(2162)
    push(2162)
    assert len(jobs.dashboard()["decisions"]) == 1
    paper = stream.snapshot()["paper"]
    reconcile_live(paper)
    assert paper["qty"] > 0 and len(paper["fills"]) == 1
    assert paper["orders"][0]["evidence"]["bar"]["minute"] < start + 2162
    stream.healthy = lambda: False
    stream.watchdog()
    assert not stream.armed
    paper["cash"] += 1
    with pytest.raises(ValueError):
        reconcile_live(paper)


def test_remaining_daily_capacity():
    from backend.engine import Config, account
    from backend.risk import budget

    s = account("a", Config().model_dump())
    s.update(opening=1000000, equity=991000)
    assert not budget(s, 10000, 10, 10000)
    assert budget(s, 10000, 1, 10000)


def test_exported_contracts(tmp_path):
    from pathlib import Path

    from scripts.contracts import export

    export(tmp_path)
    for name in ["schema.sql", "registry.json", "openapi.json"]:
        assert (Path("docs") / name).read_text(encoding="utf-8") == (
            tmp_path / name
        ).read_text(encoding="utf-8")


def test_historical_correlations_and_drawdowns():
    sets = {"a": history(), "b": history("b"), "c": history("c", frequency=4)}
    for row in sets["b"]:
        row["close"] = 500
    a = allocation(sets)
    assert len(a["pairs"]) == 3
    assert a["pairs"][0]["train"] is None
    assert a["pairs"][0]["holdout"] is None
    assert a["pairs"][1]["train"] is not None
    assert 0 <= a["equal"]["drawdown"] <= 100 and a["equal"]["sharpe"] is not None
    sets["a"][-1]["close"] *= 2
    b = allocation(sets)
    assert a["weights"] == b["weights"]
    assert a["pairs"][1]["train"] == b["pairs"][1]["train"]
    assert a["pairs"][1]["holdout"] != b["pairs"][1]["holdout"]
    sets["a"][-1]["close"] = 0
    with pytest.raises(ValueError):
        allocation(sets)
