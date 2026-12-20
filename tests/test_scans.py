"""Independent true/false and missing-value cases for each built-in rule."""

import math
from datetime import datetime, timedelta
from operator import eq, ge, gt, le, lt

import pytest

from backend import provider, store
from backend.intel import scans, scores, service
from backend.market import features


def witness(formula):
    # Solve comparisons as inequalities, independently of the production parser.
    parts = [s.strip(" ()") for s in formula.split(" AND ")]
    values = {}
    for part in parts:
        a, op, b = part.split()
        values.setdefault(a, 0)
        if b[0].isalpha():
            values.setdefault(b, 0)
    for name in (
        "close",
        "open",
        "high",
        "low",
        "sma21",
        "sma50",
        "high20",
        "low20",
        "upper_band",
        "lower_band",
        "vwap",
    ):
        if name in values:
            values[name] = 100
    checks = {"==": eq, ">": gt, "<": lt, ">=": ge, "<=": le}
    for _ in range(12):
        for part in parts:
            a, op, b = part.split()
            target = values[b] if b in values else float(b)
            if not checks[op](values[a], target):
                d = 1 if op.startswith(">") else -1 if op.startswith("<") else 0
                if b in values and any(p.split()[0] == a and p != part for p in parts):
                    values[b] = values[a] - d
                else:
                    values[a] = target + d
    return values


@pytest.mark.parametrize("key", scans.BUILTINS)
def test_registered_scan(key):
    item = scans.BUILTINS[key]
    f = item["formula"]
    values = witness(f)
    assert set(item["inputs"]) == set(values)
    assert scans.matches(f, values), (key, values)
    assert not scans.matches(f, dict.fromkeys(values, 1 if key == "dry" else 0))
    for field in values:
        assert scans.matches(f, dict(values, **{field: None})) is None
    for part in f.split(" AND "):
        field, op, other = part.strip(" ()").split()
        target = values.get(other, 0) if other.isidentifier() else float(other)
        changed = target + (-1 if op.startswith(">") else 1)
        assert not scans.matches(f, dict(values, **{field: changed}))


def test_unique_registry():
    assert (
        len(scans.BUILTINS)
        == len({r["formula"] for r in scans.BUILTINS.values()})
        == 800
    )
    assert all(r["timeframe"] == "1D" for r in scans.BUILTINS.values())


@pytest.mark.parametrize(
    "f",
    [
        "",
        "a.b > 0",
        "close > 0 OR 1",
        "close ** 2 > 0",
        "close > 1e999",
        "close > True",
        "open('file')",
        "__import__(os)",
        "close > low > 1",
        "close > 1;",
        "(close > 1) " * 50,
        "close < 1 or " + "not " * 90 + "rsi>0",
    ],
)
def test_restricted(f):
    with pytest.raises(ValueError):
        scans.parse(f)


def test_three_valued():
    f = "NOT (close < sma21 OR rsi > 70) AND volume > 0"
    assert scans.matches(f, dict(close=1, sma21=1, rsi=60, volume=1))
    assert scans.matches(f, dict(close=1, sma21=1, rsi=None, volume=1)) is None
    assert scans.matches(f, dict(close=1, sma21=1, rsi=math.nan, volume=1)) is None
    assert not scans.matches(f, dict(close=1, sma21=1, rsi=75, volume=1))


def rows(count=320):
    result = []
    for i in range(count):
        day = str((datetime(2024, 1, 1) + timedelta(days=i)).date())
        price = 2000 + i * 2 + (i % 7)
        result.append(
            dict(
                time=day,
                exchangeTime=day + "T00:00:00+05:30",
                provider="Upstox",
                instrument="NSE_EQ|T",
                exchange="NSE",
                received="2025-01-01T00:00:00+05:30",
                classification="HISTORICAL",
                metadata=dict(symbol="T", key="NSE_EQ|T", tick=1),
                volume=i + 1,
                open=price,
                low=price - 2,
                high=price + 3,
                close=price + 1,
            )
        )
    return features(result, 8, 21)


def test_sweep_restart_and_integrity(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    with store.transaction() as db:
        store.dataset(db, "A", rows(), "test")
    data = service.market()
    assert (
        data["rows"][0]["values"]["high20"]
        == max(x["high"] for x in rows()[-21:-1]) / 100
    )
    assert data["rows"][0]["values"]["quality"] is None
    assert data["rows"][0]["momentum"]["weight"] == 80
    assert service.sweep("NSE") == len(scans.BUILTINS)
    assert service.sweep("NSE") == 0
    rule = service.Rule(name="Follow", formula="close > sma21 AND NOT (rsi < 50)")
    key = service.save(rule)["id"]
    assert service.run(service.Run(rule=key, formula=rule.formula))["covered"] == 1
    store.boot()
    assert (
        next(r for r in service.registry()["scans"] if r["id"] == key)["last"]["count"]
        == 1
    )
    with store.transaction() as db:
        db.execute("update markets set bars='[]'")
    assert not service.market()["rows"]
    with pytest.raises(ValueError):
        service.run(service.Run(formula="close > 0"))


def test_momentum_and_forward():
    bars = rows()
    result = scores.momentum(bars, 21, 0, 0)
    assert (
        result["weight"] == 100
        and 0 < result["score"] <= 100
        and result["sectorExcess"] == result["change"]
    )
    assert scores.momentum(bars[:50], 63) is None
    assert scores.check_forward(bars, 21)["n"] == 12
    assert scores.momentum(bars[:-5], 21) == scores.momentum(
        (bars[:-5] + [dict(b, close=1) for b in bars[-5:]])[:-5], 21
    )


def test_fundamental_coverage_and_periods():
    now = datetime(2026, 10, 1, tzinfo=provider.IST)
    data = {
        k: dict(retrieved=now.isoformat()) for k in ("profile", "annual", "key-ratios")
    }
    data["profile"]["data"] = dict(sector="General")
    data["annual"]["data"] = [
        dict(period="Mar " + str(year), unit="crore", metric=k, value=x)
        for year, values in [(2026, [120, 25, 14]), (2025, [100, 20, 10])]
        for k, x in zip(["revenue", "operating_profit", "net_profit"], values)
    ]
    data["key-ratios"]["data"] = [
        dict(metric=k, company=v, sector=s)
        for k, v, s in [
            ("ROE", "13%", "11%"),
            ("ROCE", "12%", "10%"),
            ("P/E", "7", "9"),
        ]
    ]
    assert scores.quality(data, [], now)["score"] == 100
    assert scores.quality(data, ["disputed"], now)["score"] is None
    assert scores.quality(data, [], now + timedelta(days=31))["score"] is None
    data["profile"]["data"]["sector"] = "Banking"
    assert scores.quality(data, [], now)["score"] is None
    data["profile"]["data"]["sector"] = "General"
    data["key-ratios"]["data"][0]["company"] = "NA"
    assert scores.quality(data, [], now)["score"] is None


def test_run_reproduces_without_current_market(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    store.boot()
    with store.transaction() as db:
        store.dataset(db, "A", rows(), "test")
    x = service.Run(formula="close > 0")
    result = service.run(x)
    with store.transaction() as db:
        db.execute("update markets set bars='[]'")
    assert not service.market()["rows"]
    archived = service.archived(result["run"])
    assert archived["matches"] == result["matches"]
    assert archived["manifest"] == result["manifest"]
    with store.transaction() as db:
        db.execute("update scan_inputs set body='{}'")
    with pytest.raises(ValueError):
        service.archived(result["run"])
