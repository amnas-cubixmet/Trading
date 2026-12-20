"""Read-only skill registry. No access to account mutations or transports."""

from datetime import date

import numpy as np

from ..technical import indicators
from .discovery import experiment
from .models import calibration, evaluate
from .portfolio import allocation


def quality(rows):
    gaps = [
        b["time"]
        for a, b in zip(rows, rows[1:])
        if (date.fromisoformat(b["time"]) - date.fromisoformat(a["time"])).days > 5
    ]
    jumps = [
        b["time"]
        for a, b in zip(rows, rows[1:])
        if abs(b["open"] / a["close"] - 1) > 0.15
    ]
    return dict(
        gaps=gaps, largeGaps=jumps, zeroVolume=sum(b["volume"] == 0 for b in rows)
    )


def statistics(rows):
    p = np.array([b["close"] for b in rows], float)
    r = np.diff(p) / p[:-1]
    tail = np.percentile(r, 5)
    return dict(
        annualVolPct=float(r.std(ddof=1) * 100 * np.sqrt(252)),
        lowerTailPct=float(100 * tail),
        expectedShortfallPct=float(100 * r[r <= tail].mean()),
        maxDrawdownPct=float(100 * (1 - p / np.maximum.accumulate(p)).max()),
        autocorrelation=float(np.corrcoef(r[:-1], r[1:])[0, 1])
        if min(r[:-1].std(), r[1:].std()) > 1e-12
        else None,
    )


SKILLS = {
    "quality": ("Data steward", quality),
    "statistics": ("Distribution analyst", statistics),
    "indicators": ("Technical analyst", indicators),
    "models": ("Forecast evaluation", evaluate),
    "discovery": ("Strategy validator", experiment),
    "portfolio": ("Allocation analyst", allocation),
}


def registry():
    return [
        dict(id=k, agent=v[0], version=2 if k == "portfolio" else 1)
        for k, v in SKILLS.items()
    ]


def research(sets):
    import time

    primary = next(iter(sets.values()))
    result = {"timing": {}}
    for k, (_, fn) in SKILLS.items():
        if k == "portfolio" and len(sets) < 2:
            continue
        start = time.perf_counter()
        result[k] = fn(sets if k == "portfolio" else primary)
        result["timing"][k] = round(1000 * (time.perf_counter() - start), 2)
    result["calibration"] = calibration(primary)
    q = result["quality"]
    h = result["discovery"]["holdout"]
    issues = []
    if q["gaps"] or q["largeGaps"] or q["zeroVolume"]:
        issues.append("Inspect source continuity and corporate actions")
    if not h or h["closed"] < 3:
        issues.append("Insufficient closed holdout trades")
    elif result["discovery"]["stress"]["net"] <= 0:
        issues.append("Non-positive result with doubled costs")
    result["assessment"] = dict(
        status="NO VALID SIGNAL" if issues else "RESEARCH REVIEW ONLY", issues=issues
    )
    return result
