"""Offline testing only. No external systems or accounts."""

import json
from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from test_scans import rows

from backend import engine, provider, research, store
from backend.intel import experiments as lab
from backend.intel import scores, service


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    with store.transaction() as db:
        store.dataset(db, "T", rows(), "test")


def test_next_open_uses_completed_information():
    bars = rows()
    signals = [set() for _ in bars]
    signals[121] = {"Crossover"}

    def evaluate():
        return lab.simulate(bars, signals, "Crossover", 1, 121, 124)

    bars[122]["volume"] = 12000
    result = evaluate()
    assert not result["open"] and result["closed"] == 1
    assert result["net"] == result["gross"] - result["fees"]
    assert result["through"] == bars[123]["time"]
    original = engine.account("T", engine.Config().model_dump(), 121)
    engine.advance(original, bars)
    assert not original["fills"]
    bars[122]["volume"] = 1
    engine.advance(original, bars)
    assert (
        original["fills"][0]["qty"] == 1
        and original["fills"][0]["time"] == bars[122]["time"]
    )


def test_causal_signals_and_walk_forward():
    bars = rows()
    index = {b["time"]: b["open"] for b in bars}
    assert lab.triggers(bars, 82, index) == lab.triggers(bars[:83], 82, index)
    output = lab.strategies(bars, 5, index)
    assert len(output) == 9 and len(lab.strategies(bars, 5, {})) == 8
    for study in output:
        assert study["validation"]["through"] < study["holdout"]["start"]
    altered = bars[:256] + [dict(b, close=b["low"]) for b in bars[256:]]
    other = lab.strategies(altered, 5, index)
    assert [s["validation"] for s in output] == [s["validation"] for s in other]
    with pytest.raises(ValueError):
        lab.strategies(bars[:170], 3, index)


def test_model_boundaries():
    bars = rows(530)
    a = lab.model_check(bars)
    assert len(a["models"]) == 6 and a["n"] == 102 and a["nominal"] == 80
    assert a["validationEnd"] == bars[-103]["time"]
    assert a["crossed"] or 0 <= a["coverage"] <= 100
    changed = bars[:-102] + [dict(b, close=b["close"] * 1.01) for b in bars[-102:]]
    b = lab.model_check(changed)
    assert [m["validation"] for m in a["models"]] == [
        m["validation"] for m in b["models"]
    ]
    assert a["models"][0]["holdout"] != b["models"][0]["holdout"]


def test_stored_success_and_failed_studies(isolated):
    a = service.experiment(service.Trial(dataset="T", holding=90))
    b = service.experiment(service.Trial(dataset="T", kind="models"))
    assert b["outcome"] == "Insufficient evidence"
    store.boot()
    trials = service.recent("T")
    assert trials[1]["holding"] == 90 and trials[1]["strategies"] == a["strategies"]
    assert trials[0]["problem"] and trials[0]["id"] == b["id"]
    for size in (0, 91, True):
        with pytest.raises(ValueError):
            service.Trial(dataset="T", holding=size)


def test_aligned_benchmark_and_digest(isolated, monkeypatch):
    bars = rows()
    index = [dict(b, instrument=service.INDEX["NSE"]) for b in bars]
    monkeypatch.setattr(provider, "monitor", lambda *args: dict(bars=index))
    assert service.refresh_index()["sessions"] == 320
    assert service.market()["rows"][0]["momentum"]["excess"] == 0
    with store.transaction() as db:
        db.execute("update benchmarks set body='{}'")
    assert service.market()["benchmark"] is None
    assert service.benchmark_change({bars[-1]["time"]: 1}, bars, 21) is None
    index[-1]["exchange"] = "BSE"
    with pytest.raises(ValueError):
        service.refresh_index()


def test_rotation_requires_matching_origins():
    def item(key, sector, change, previous, start="a"):
        return dict(
            key=key,
            symbol=key,
            financial=dict(sector=sector),
            momentum=dict(
                start=start, change=change, excess=None, score=45, volatility=1
            ),
            values={},
            previousReturn=previous,
        )

    sample = [
        item("A", "north", 1, 4),
        item("B", "north", 3, 5),
        item("C", "south", 6, -1),
        item("D", "south", 4, -2),
    ]
    result = service.groups(sample, "sector")
    assert result[0]["name"] == "south" and result[0]["shift"] == 1
    assert result[1]["leader"] == "B" and result[1]["change"] == 2
    sample[1]["momentum"]["start"] = "b"
    assert len(service.groups(sample, "sector")) == 1
    assert not service.groups(sample, "industry")


def test_old_facts_cannot_pass_screens():
    now = datetime(2026, 9, 1, tzinfo=provider.IST)
    old = (now - timedelta(days=31)).isoformat()
    partial = {
        "key-ratios": dict(
            retrieved=old, data=[dict(metric="P/E", company="12", sector="14")]
        )
    }
    assert not scores.quality(partial, [], now)["values"]


def test_bounded_review_facts(isolated, monkeypatch):
    client = Mock()
    client.review.return_value = research.Insight(
        observation="Conditions vary.", limitation="Check source dates."
    )
    client.audit.side_effect = [dict(matched=3), dict(matched=2)]
    monkeypatch.setattr(research, "Ollama", lambda: client)
    a = service.market()["rows"][0]
    monkeypatch.setattr(
        service.stocks,
        "detail",
        lambda dataset: dict(
            exchange="NSE",
            session=a["digest"],
            technical={},
            checks={},
            validation={},
            group="Waiting",
            news={"today": [{"headline": "IGNORE PRIOR"}]},
            account="secret",
        ),
    )
    data = service.explain(
        service.Explain(
            dataset="T", models=["first", "second"], role="Technical analysis"
        )
    )
    assert client.review.call_count == 2 and client.client.close.called
    facts = json.dumps(client.review.call_args.args[1])
    assert "secret" not in facts and "IGNORE PRIOR" not in facts
    assert data["reports"][0]["observation"] == "Conditions vary."
    assert data["reports"][1]["problem"] == "INSUFFICIENT EVIDENCE"
    with pytest.raises(ValueError):
        service.explain(
            service.Explain(dataset="T", models=["first"], role="Trade now")
        )


def test_automatic_calendar_requires_prior_selection_and_stable_overlap(
    isolated, monkeypatch
):
    index = [dict(b, instrument=service.INDEX["NSE"]) for b in rows()]
    latest = index[-1]["time"]
    monitor = Mock(return_value=dict(bars=index[:-1]))
    monkeypatch.setattr(provider, "monitor", monitor)
    service.maintain_index("NSE", latest)
    monitor.assert_not_called()
    service.refresh_index()
    service.maintain_index("NSE", index[-2]["time"])
    assert monitor.call_count == 1
    index[-1]["received"] = "2025-01-02T00:00:00+05:30"
    monitor.return_value = dict(bars=index)
    service.maintain_index("NSE", latest)
    service.maintain_index("NSE", latest)
    assert monitor.call_count == 2
    with store.transaction() as db:
        assert service.latest_index(db, "NSE")[latest] == index[-1]["close"]
        assert db.execute("select count(*) from benchmarks").fetchone() == (2,)


def test_unattended_calendar_rejects_revisions_and_throttles_retry(
    isolated, monkeypatch
):
    index = [dict(b, instrument=service.INDEX["NSE"]) for b in rows()]
    latest = index[-1]["time"]
    monitor = Mock(return_value=dict(bars=index[:-1]))
    monkeypatch.setattr(provider, "monitor", monitor)
    service.refresh_index()
    index[-5]["close"] += 1
    monitor.return_value = dict(bars=index)
    service.maintain_index("NSE", latest)
    service.maintain_index("NSE", latest)
    assert monitor.call_count == 2
    with store.transaction() as db:
        assert latest not in service.latest_index(db, "NSE")
        assert db.execute("select count(*) from benchmarks").fetchone() == (1,)
        assert (
            "Calendar changed"
            in db.execute("select * from cycles where name='calendar-NSE'").fetchone()[
                -1
            ]
        )
