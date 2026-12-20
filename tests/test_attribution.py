"""Isolated performance attribution fixtures. Never read provider or user data."""

from test_scans import rows

from backend.intel import attribution, experiments


def test_no_future_labels_and_gaps():
    series = rows()
    history = {b["time"]: b["close"] for b in series}
    before = attribution.regimes(series[:190], history)
    assert len(before) == 110
    for b in series[190:]:
        history[b["time"]] *= 0.7
    after = attribution.regimes(series, history)
    assert before == {d: after[d] for d in before}
    del history[series[90]["time"]]
    missing = attribution.regimes(series, history)
    assert series[170]["time"] not in missing and series[171]["time"] in missing


def test_signal_date_and_partial_exits():
    account = dict(
        orders=[
            dict(time="decision"),
            dict(time="first"),
            dict(time="second"),
            dict(time="other"),
        ],
        fills=[
            dict(id=1, side="Buy", qty=3, fee=5),
            dict(id=2, side="Sell", qty=1, fee=4, reason="TARGET"),
            dict(id=3, side="Sell", qty=2, fee=3, reason="STOP"),
            dict(id=4, side="Buy", qty=1, fee=2),
        ],
        trades=[-5],
        qty=1,
    )
    groups = attribution.completed(
        account, dict(decision="Original", first="Later", second="Even later")
    )
    assert len(groups) == 1
    result = groups[0]
    assert result["label"] == "Original"
    assert result["fees"] == 12 and result["feeReversals"] == 1
    assert result["stops"] == 1 and not result["targets"]
    assert result["doubledFeesNet"] == -17 and result["averageWin"] is None


def test_holdout_groups_reconcile_to_closed_ledger():
    series = rows()
    for b in series:
        b["volume"] *= 1000
    strategies = experiments.strategies(
        series, 3, {b["time"]: b["close"] for b in series}
    )
    assert any(t["holdout"]["closed"] for t in strategies)
    for t in strategies:
        for part in ("validation", "holdout"):
            h = t[part]
            assert sum(c["count"] for c in h["cohorts"]) == h["closed"]
            if not h["open"]:
                assert sum(c["net"] for c in h["cohorts"]) == h["net"]
                assert sum(c["fees"] for c in h["cohorts"]) == h["fees"]


def test_reviews_separate_versions_and_missing_inputs():
    a = dict(
        version="first",
        net=100,
        fees=20,
        forecast=dict(regime="Range", relativeVolume=1),
    )
    output = attribution.review_groups(
        [a, dict(a, net=-40), dict(a, version="second"), dict(a, forecast={})]
    )
    assert len(output) == 3
    assert output[0]["expectancy"] == 30 and output[0]["profitFactor"] == 2.5
    assert output[0]["wins"] == output[0]["losses"] == 1
    assert output[1]["label"].endswith("Unknown volume")
    assert output[2]["averageLoss"] is None


def test_rule_selection_uses_only_prior_returns_and_benchmark():
    from backend.intel import regime_policy

    series = rows()
    for r in series:
        r["volume"] *= 1000
    index = {b["time"]: b["close"] for b in series}
    trial = regime_policy.study(series, 3, index)
    assert trial["plan"]["periods"][-1][1] < trial["holdoutStart"]
    assert trial["plan"]["trials"] and not trial["promotion"]
    different = series[:256] + [dict(b, close=b["low"]) for b in series[256:]]
    for r in series[256:]:
        del index[r["time"]]
    changed = regime_policy.study(different, 3, index)
    assert changed["plan"] == trial["plan"]
    assert changed["benchmarkDigest"] != trial["benchmarkDigest"]
    assert changed["missingLabels"] == 63 and not changed["holdout"]
    absent = regime_policy.study(series, 3, {})
    assert absent["outcome"] == "INSUFFICIENT EVIDENCE" and not absent["plan"]["trials"]


def test_rule_selection_requires_both_windows_and_no_tie(monkeypatch):
    from backend.intel import regime_policy

    w = dict(closed=3, net=203, fees=202, maxDD=2, open=False)
    assert regime_policy.qualify([w, w])
    for edit in (dict(closed=2), dict(open=True), dict(net=202), dict(maxDD=10)):
        assert not regime_policy.qualify([w, dict(w, **edit)])
    series = rows()
    index = {b["time"]: b["close"] for b in series}
    monkeypatch.setattr(regime_policy, "simulate", lambda *_: w)
    tied = regime_policy.study(series, 3, index)
    assert tied["plan"]["trials"] and not tied["holdout"]
    assert all(t["selected"] is None for t in tied["plan"]["trials"])


def test_rule_selection_replays_only_matching_holdout_closes(monkeypatch):
    from backend.intel import regime_policy

    series = rows()
    for r in series:
        r["volume"] *= 1000
    index = {b["time"]: b["close"] for b in series}

    def one_rule(rows, signals, name, holding, start, end, labels=None):
        if labels is None:
            assert end <= 256
            return dict(
                closed=3,
                net=301 if name == "Trend" else -50,
                fees=52,
                maxDD=1,
                open=False,
            )
        assert start == 256 and not any(signals[:start]) and not signals[-1]
        return experiments.simulate(rows, signals, name, holding, start, end, labels)

    monkeypatch.setattr(regime_policy, "simulate", one_rule)
    result = regime_policy.study(series, 1, index)
    assert set(result["matches"]) == {"Trend"}
    assert result["holdout"]["closed"] > 0
    assert result["holdout"]["start"] == series[256]["time"]
