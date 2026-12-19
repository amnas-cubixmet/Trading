"""Research-only strategy selection. Final prices are invisible to ranking."""

from ..engine import Config, report, run
from ..market import features
from ..research import bootstrap


def experiment(bars):
    n = len(bars)
    a, b = n // 2, 4 * n // 5
    candidates = []
    for strategy in ("Trend", "Breakout", "Reversion", "Momentum"):
        for fast, slow in (
            [(8, 21)] if strategy == "Reversion" else [(5, 16), (8, 21), (12, 32)]
        ):
            cfg = Config(strategy=strategy, fast=fast, slow=slow).model_dump()
            data = features(bars[:b], fast, slow)
            dev = report(run("research", cfg, data[:a]), data)
            validation = report(run("research", cfg, data, a), data)
            candidates.append(
                dict(
                    strategy=strategy,
                    fast=fast,
                    slow=slow,
                    train=dev["netPct"],
                    validation=validation["netPct"],
                    trades=validation["closed"],
                    eligible=dev["closed"] >= 1 and validation["closed"] >= 2,
                    score=validation["netPct"] - validation["maxDD"],
                )
            )
    candidates.sort(key=lambda c: (c["eligible"], c["score"]), reverse=True)
    selected = candidates[0]
    result = dict(
        candidates=candidates,
        trainEnd=bars[a - 1]["time"],
        validationEnd=bars[b - 1]["time"],
        holdout=None,
    )
    if selected["eligible"]:
        cfg = Config(
            **{k: selected[k] for k in ("strategy", "fast", "slow")}
        ).model_dump()
        data = features(bars, cfg["fast"], cfg["slow"])
        s = run("research", cfg, data, b)
        stressed = run("research", dict(cfg, slip_bp=10, fee_bp=20), data, b)
        result.update(
            holdout=report(s, data),
            stress=report(stressed, data),
            simulation=bootstrap(s, 1000),
        )
    return result
