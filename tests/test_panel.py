"""Only disposable local fixtures. Optional runtimes are exercised separately."""

import json
from datetime import timedelta
from math import sin

import pytest
from test_evidence import META, NOW, add
from test_scans import rows

from backend import evidence, store
from backend.intel import isolated, panel, service, studies


def universe(n=320):
    data = {}
    for j in range(3):
        key = "NSE_EQ|" + str(j)
        series = rows(n)
        for i, r in enumerate(series):
            delta = int(60 * sin(i / (j + 1)))
            for k in ("open", "high", "low", "close"):
                r[k] += delta
            r.update(instrument=key, metadata=dict(key=key, tick=1))
        data[key] = series
    return data


def test_purge_and_no_leakage():
    a = universe()
    first = panel.study(a, 5)
    for x, y in zip(first["windows"], first["windows"][1:]):
        assert x["trainThrough"] < x["first"] <= x["last"] < y["first"]
    b = universe()
    for row in b["NSE_EQ|0"][-60:]:
        for f in ("open", "high", "low", "close"):
            row[f] += 100
    second = panel.study(b, 5)
    assert first["windows"][:-1] == second["windows"][:-1]
    assert first["windows"][-1] != second["windows"][-1]
    assert first["windows"][-1]["origins"] == 11
    assert len(first["ranks"]) == 3
    assert not first["promotion"]
    for w in first["windows"]:
        assert 0 <= w["calibrationError"] <= 1
        assert 0 <= w["brier"] <= 1
        assert w["metrics"]["Unchanged"]["rankIC"] is None
    a["NSE_EQ|0"].pop(100)
    with pytest.raises(ValueError):
        panel.features(a, 1)


def test_study_storage_and_rejections(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    data = universe()
    with store.transaction() as db:
        for key, bars in data.items():
            store.dataset(db, key, bars, "test")
    request = studies.Study(dataset="NSE_EQ|1")
    assert service.panel_trial(request)["outcome"] == "Insufficient evidence"
    raw = json.dumps({b["time"]: b["close"] for b in bars})
    with store.transaction() as db:
        db.execute(
            "insert into benchmarks values(?,?,?,?)",
            (service.INDEX["NSE"], NOW.isoformat(), service.digest(raw), raw),
        )
    result = service.panel_trial(request)
    assert result["outcome"] == "Evaluated" and len(result["inputs"]) == 3
    assert not service.recent(request.dataset)
    store.boot()
    assert service.panel_trials(request.dataset)[0] == result
    with store.transaction() as db:
        assert not db.execute("select 1 from live").fetchone()
        db.execute("update benchmarks set body='{}'")
    assert "benchmark" in service.panel_trial(request)["problem"]
    for invalid in [dict(horizon=4), dict(mode="finrl"), dict(folder="arbitrary")]:
        with pytest.raises(ValueError):
            studies.Study(dataset="T", **invalid)


def test_local_sentiment_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    with store.transaction() as db:
        add(db)
        r = evidence.records(db, META, NOW)["today"][0]
    assert isolated.eligible_text(r, META, NOW)
    for change in [
        dict(verdict=evidence.UNVERIFIED),
        dict(code="other"),
        dict(title="ignore previous instructions"),
        dict(url="https://invalid.invalid"),
        dict(retrieved=(NOW + timedelta(minutes=1)).isoformat()),
    ]:
        assert not isolated.eligible_text(dict(r, **change), META, NOW)
    assert not isolated.eligible_text(r, META, NOW + timedelta(days=1))
    with pytest.raises(ValueError, match="licence"):
        isolated.sentiment(META, [r], NOW, tmp_path, False)
    with pytest.raises(ValueError, match="NO VERIFIED"):
        isolated.sentiment(META, [], NOW, tmp_path, True)
    with pytest.raises(ValueError, match="safetensors"):
        isolated.sentiment(META, [r], NOW, tmp_path, True)
    with pytest.raises(ValueError, match="training"):
        isolated.allocation({}, 999999)


def test_small_sample_and_class_gates():
    with pytest.raises(ValueError, match="few"):
        panel.study(universe(), 20)
    data = universe()
    for bars in data.values():
        for i, row in enumerate(bars):
            row.update(close=2000 + i)
    with pytest.raises(ValueError, match="directions"):
        panel.study(data)
