"""Daily estimates on immutable verified snapshots. No execution dependencies."""

import math

import numpy as np

from .engine import Config, report, run
from .lab.agents import quality
from .risk import fee, size
from .selection import analysis
from .technical import indicators

VERSION = "daily-breakout.3"


def quantiles(rows, tick):
    """Scale each next-session change only by ranges observable at the origin."""
    result = dict(
        horizon="Next session close", reason="Insufficient evidence", ranges={}
    )
    if len(rows) < 221 or not tick:
        return result
    c, h, low = (
        np.asarray([b[k] for b in rows], dtype=float) for k in ("close", "high", "low")
    )
    tr = np.maximum(
        h - low,
        np.maximum(abs(h - np.r_[c[0], c[:-1]]), abs(low - np.r_[c[0], c[:-1]])),
    )
    scale = np.convolve(tr, np.ones(14) / 14, mode="valid")
    cut = (len(c) - 14) * 4 // 5
    if scale.min() <= 0:
        return result
    y = np.diff(c[13:])
    q = np.quantile(y[:cut] / scale[:cut], [0.1, 0.35, 0.5, 0.65, 0.9])
    # Frozen quantiles. Recompute the lagged scale, never refit on the holdout.
    widths = scale[cut:-1]
    actual = y[cut:]
    error = abs(actual - widths * q[2])
    coverage = float(np.mean((actual >= widths * q[0]) & (actual <= widths * q[4])))
    result.update(
        n=len(actual),
        trainEnd=rows[cut + 13]["time"],
        coverage=round(100 * coverage, 2),
        mae=round(float(error.mean())),
        baseline=round(float(abs(actual).mean())),
        quantiles=q.tolist(),
        scale=round(float(scale[-1])),
    )
    if not (
        0.68 <= coverage <= 0.92
        and q[0] < q[1] < 0 < q[3] < q[4]
        and error.mean() <= abs(actual).mean() * 1.05
    ):
        return result
    points = [round((c[-1] + k * scale[-1]) / tick) * tick for k in q[[0, 1, 3, 4]]]
    if min(points) <= 0 or len(set(points)) != 4:
        return result
    result.update(
        reason=None,
        median=round((c[-1] + q[2] * scale[-1]) / tick) * tick,
        ranges={
            k: [points[i], points[i + 1]]
            for i, k in enumerate(["Bearish", "Neutral", "Bullish"])
        },
    )
    return result


def validation(rows):
    split = len(rows) * 4 // 5
    s = run("fixed-daily-reference", Config().model_dump(), rows, split)
    stats = report(s, rows)
    wins = [n for n in s["trades"] if n > 0]
    losses = [n for n in s["trades"] if n < 0]
    exits = [
        f["reason"]
        for f in s["fills"]
        if f["side"] == "Sell" and f["reason"] in ("TARGET", "STOP")
    ]
    stats.update(
        start=rows[split]["time"],
        targets=exits.count("TARGET"),
        stops=exits.count("STOP"),
        averageGain=round(sum(wins) / len(wins)) if wins else None,
        averageLoss=round(sum(losses) / len(losses)) if losses else None,
        expectancy=round(sum(s["trades"]) / len(s["trades"])) if s["trades"] else None,
    )
    return stats


def proposal(rows, tick, capital=10000):
    """Hypothetical next-session continuation, capped by a fixed loss and allocation budget."""
    c = Config(capital=capital).model_dump()
    b = rows[-1]

    def ceil(p):
        return math.ceil(p / tick) * tick

    resistance = ceil(max(x["high"] for x in rows[-21:-1]))
    support = min(x["low"] for x in rows[-20:]) // tick * tick
    entry = ceil(max(b["high"], resistance)) + tick
    upper = ceil(entry * 1.002)
    stop = upper * (10000 - c["stop_bp"]) // 10000 // tick * tick
    if stop <= 0 or support <= 0:
        return None
    targets = [upper + n * (upper - stop) for n in range(1, 4)]
    slip = ceil((upper * c["slip_bp"] + 9999) // 10000)
    unitRisk = upper - stop + 2 * slip + 2 * fee(upper + slip, c)
    qty = min(
        size(dict(config=c, equity=capital * 100), upper + slip),
        b["volume"] // 100,
        capital * 100 * c["risk_bp"] // (10000 * unitRisk),
    )
    marks = {
        "Support": support,
        "Resistance": resistance,
        "Confirm": entry,
        "Entry cap": upper,
        "Stop": stop,
        **{f"T{i + 1}": v for i, v in enumerate(targets)},
    }
    return dict(
        levels=[dict(label=k, price=v, time=b["time"]) for k, v in marks.items()],
        quantity=qty,
        slippage=2 * slip * qty,
        cost=2 * fee((upper + slip) * qty, c),
        capital=capital,
        risk=unitRisk * qty,
        rr=round(
            (targets[1] - upper - 2 * slip - fee(upper, c) - fee(targets[1], c))
            / unitRisk,
            2,
        ),
    )


def assess(rows):
    b = rows[-1]
    prev = rows[-2]["close"]
    meta = b.get("metadata") or {}
    tick = meta.get("tick")
    tech = indicators(rows)
    q = quality(rows)
    issues = []
    if not isinstance(tick, int) or tick <= 0:
        issues.append("Missing instrument tick. Refresh the history.")
    if q["gaps"] or q["largeGaps"]:
        issues.append("Check missing sessions or a possible corporate action.")
    if q["zeroVolume"]:
        issues.append("An untraded session needs review.")
    if len(rows) < 121:
        issues.append("Fewer than 121 sessions.")
    evidence = analysis([dict(x, minute=x["time"]) for x in rows[-120:]])
    validationStats = validation(rows) if not issues else None
    plan = proposal(rows, tick) if not issues else None
    forecast = (
        quantiles(rows, tick)
        if not issues
        else dict(reason="Insufficient evidence", ranges={})
    )
    checks = {
        "8-session average above 21": b["fast"] > b["slow"],
        "Positive five-session return": evidence.get("momentumBP", 0) > 0,
        "Volume at least the prior 20-session mean": (tech["Rel. volume"] or 0) >= 1,
        "Close above the previous 20-session high": b["close"]
        > max(x["high"] for x in rows[-21:-1]),
        "14-session ATR below 4% of close": tech["ATR 14"] * 100 / b["close"] < 0.04,
        "Ridge and nearest neighbours both positive": min(
            evidence.get("models", {}).get(m, 0) for m in ("Ridge", "Neighbours")
        )
        > 0,
        "Reference trend profitable after costs with at least 3 closed holdout trades": bool(
            validationStats
            and validationStats["closed"] >= 3
            and validationStats["net"] > 0
        ),
    }
    score = sum(map(int, checks.values()))
    if issues or not plan:
        group = "Insufficient data"
    elif (
        not plan["quantity"]
        or b["volume"] < 100
        or not list(checks.values())[4]
        or score < 3
    ):
        group = "Rejected"
    elif score == len(checks):
        group = "Eligible"
    else:
        group = "Needs confirmation"
    return dict(
        key=b["instrument"],
        symbol=meta.get("symbol", b["instrument"]),
        name=meta.get("name"),
        tick=tick,
        isin=meta.get("isin"),
        exchange=b["exchange"],
        source=b["provider"],
        day=b["time"],
        received=b["received"],
        exchangeTime=b.get("exchangeTime"),
        classification="HISTORICAL",
        version=VERSION,
        group=group,
        score=score if not issues else None,
        checks=checks,
        previous=prev,
        change=round(100 * (b["close"] / prev - 1), 2),
        last=b,
        issues=issues,
        evidence=evidence,
        technical=tech,
        forecast=forecast,
        plan=plan,
        validation=validationStats,
    )
