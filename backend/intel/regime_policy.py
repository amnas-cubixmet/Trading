"""Chronological, abstaining daily rule selection for historical experiments only."""

import json
from collections import Counter
from hashlib import sha256

from . import attribution
from .experiments import RULES, simulate, triggers

VERSION = "regime-policy.1"
MIN_CLOSED = 3


def qualify(windows):
    """A tie abstains. Neither a return leaderboard nor a holdout result breaks it."""
    if len(windows) != 2:
        return False
    return all(
        w["closed"] >= MIN_CLOSED
        and not w["open"]
        and w["net"] > w["fees"]
        and w["maxDD"] < 10
        for w in windows
    )


def evidence(window):
    return {k: window[k] for k in ("closed", "net", "fees", "open", "maxDD")}


def freeze(rows, holding, index):
    """Receives only the prefix ending immediately before the final fifth."""
    end = len(rows)
    start = 3 * end // 4
    middle = (start + end) // 2
    labels = attribution.regimes(rows, index)
    market = [labels.get(r["time"]) for r in rows]
    current = {v for v in market[start:] if v}
    signals = [triggers(rows, i, index) for i in range(end)]
    trials = []
    for regime in sorted(current):
        # Each rule gets independent, initially flat accounts in both folds.
        masked = [
            rules if label == regime else ()
            for rules, label in zip(signals, market, strict=True)
        ]
        comparisons = []
        for name in RULES:
            windows = [
                evidence(simulate(rows, masked, name, holding, left, right))
                for left, right in ((start, middle), (middle, end))
            ]
            comparisons.append(
                dict(name=name, windows=windows, passed=qualify(windows))
            )
        passing = [c["name"] for c in comparisons if c["passed"]]
        trials.append(
            dict(
                regime=regime,
                selected=passing[0] if len(passing) == 1 else None,
                comparisons=comparisons,
            )
        )
    return dict(
        version=VERSION,
        minClosed=MIN_CLOSED,
        periods=[
            [rows[i]["time"], rows[j - 1]["time"]]
            for i, j in ((start, middle), (middle, end))
        ],
        trials=trials,
    )


def study(rows, holding, index):
    if len(rows) < 180:
        raise ValueError("At least 180 sessions required")
    split = len(rows) * 4 // 5
    dates = [r["time"] for r in rows]
    prefix = {d: index[d] for d in dates[:split] if d in index}
    plan = freeze(rows[:split], holding, prefix)
    selected = {r["regime"]: r["selected"] for r in plan["trials"] if r["selected"]}
    regimes = attribution.regimes(rows, index)
    # Only labels through each signal close enter this decision. Holding and
    # protective exits follow the existing simulation even if the regime changes.
    signals = [set() for _ in rows]
    counts = Counter()
    for i in range(split, len(rows) - 1):
        name = selected.get(regimes.get(dates[i]))
        if name and name in triggers(rows, i, index):
            signals[i].add(VERSION)
            counts[name] += 1
    aligned = [[d, index.get(d)] for d in dates]
    result = dict(
        plan=plan,
        benchmarkDigest=sha256(json.dumps(aligned).encode()).hexdigest(),
        holdoutStart=dates[split],
        through=dates[-1],
        matches=dict(counts),
        missingLabels=sum(d not in regimes for d in dates[split:-1]),
        holdout=None,
        outcome="INSUFFICIENT EVIDENCE",
        promotion=False,
    )
    if selected:
        if not counts:
            result["outcome"] = "NO VALID SIGNAL"
        else:
            result["holdout"] = simulate(
                rows, signals, VERSION, holding, split, len(rows), regimes
            )
            result["outcome"] = (
                "Evaluated" if result["holdout"]["closed"] else "NO CLOSED TRADES"
            )
    return result
