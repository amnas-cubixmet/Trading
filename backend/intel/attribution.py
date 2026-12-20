"""Descriptive performance only. No account writes or strategy selection."""

from collections import defaultdict
from math import log, sqrt
from statistics import mean, pstdev


def regimes(rows, index):
    """Each decision can use the benchmark close through its own session only."""
    labels = {}
    closes = []
    for r in rows:
        day = r["time"]
        value = index.get(day)
        if not value or value <= 0:
            closes.clear()
            continue
        closes.append(value)
        if len(closes) < 81:
            continue
        series = closes[-81:]
        returns = [log(b / a) for a, b in zip(series, series[1:])]
        recent = returns[-20:]
        sigma = pstdev(recent)
        band = sigma * sqrt(20)
        trend = (
            "Rising"
            if sum(recent) > band
            else "Falling"
            if sum(recent) < -band
            else "Range"
        )
        volatility = "higher" if sigma > pstdev(returns[:-20]) else "lower or equal"
        labels[day] = f"{trend} · {volatility} volatility"
    return labels


def summarize(label, trades):
    pnl = [r["net"] for r in trades]
    wins = [v for v in pnl if v > 0]
    losses = [v for v in pnl if v < 0]
    fees = sum(r["fees"] for r in trades)
    return dict(
        label=label,
        count=len(trades),
        wins=len(wins),
        losses=len(losses),
        flat=len(trades) - len(wins) - len(losses),
        net=sum(pnl),
        fees=fees,
        doubledFeesNet=sum(pnl) - fees,
        feeReversals=sum(t["net"] < 0 <= t["net"] + t["fees"] for t in trades),
        averageWin=round(mean(wins)) if wins else None,
        averageLoss=round(mean(losses)) if losses else None,
        expectancy=round(mean(pnl)),
        profitFactor=sum(wins) / -sum(losses) if losses else None,
        targets=sum(t.get("reason") in ("TARGET",) for t in trades),
        stops=sum(t.get("reason") in ("STOP", "STOP LOSS") for t in trades),
    )


def completed(account, labels):
    """Join the original signal date, not the next open, to each closed position."""
    groups = defaultdict(list)
    closed = remaining = fees = 0
    signal = None
    for f in account["fills"]:
        if f["side"] == "Buy":
            if remaining:
                raise ValueError("Overlapping entries in long-only history")
            signal = account["orders"][f["id"] - 1]["time"]
            remaining = f["qty"]
            fees = f["fee"]
            continue
        remaining -= f["qty"]
        fees += f["fee"]
        if remaining < 0 or not signal:
            raise ValueError("Unmatched exit in research ledger")
        if not remaining:
            groups[labels.get(signal, "Insufficient index history")].append(
                dict(net=account["trades"][closed], fees=fees, reason=f["reason"])
            )
            closed += 1
            signal = None
    if closed != len(account["trades"]) or remaining != account["qty"]:
        raise ValueError("Research ledger does not reconcile")
    return [summarize(label, group) for label, group in sorted(groups.items())]


def review_groups(reviews):
    """Use entry evidence preserved before execution. No retrospective regime fit."""
    groups = defaultdict(list)
    for r in reviews:
        original = r.get("forecast") or {}
        regime = original.get("regime") or "Unknown regime"
        ratio = original.get("relativeVolume")
        volume = (
            "Unknown volume"
            if ratio is None
            else "Volume below average"
            if ratio < 1
            else "Volume at or above average"
        )
        groups[(r.get("version") or "Unversioned", regime, volume)].append(r)
    return [summarize(" · ".join(k), trades) for k, trades in sorted(groups.items())]
