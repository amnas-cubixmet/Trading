"""Long-only minimum variance research on overlapping dates."""

import numpy as np


def simplex(z):
    u = np.sort(z)[::-1]
    t = (np.cumsum(u) - 1) / np.arange(1, len(z) + 1)
    return np.maximum(z - t[np.flatnonzero(u > t)[-1]], 0)


def allocation(sets):
    if len(sets) < 2:
        raise ValueError("Choose two or more histories")
    series = {
        name: {b["time"]: b["close"] for b in bars} for name, bars in sets.items()
    }
    days = sorted(set.intersection(*(set(s) for s in series.values())))
    if len(days) < 100:
        raise ValueError("Need 100 shared sessions for allocation")
    prices = np.array([[s[d] for s in series.values()] for d in days], float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("Invalid common-session close")
    r = np.diff(prices, axis=0) / prices[:-1]
    cut = len(r) * 4 // 5
    train, test = r[:cut], r[cut:]
    cov = np.cov(train.T)
    cov = 0.8 * cov + 0.2 * np.diag(np.diag(cov))
    equal = np.ones(len(series)) / len(series)
    w = equal.copy()
    step = 1 / max(np.linalg.eigvalsh(cov)[-1], 1e-12)
    for _ in range(1000):
        new = simplex(w - step * cov @ w)
        if np.max(abs(new - w)) < 1e-10:
            break
        w = new

    def stats(weights):
        returns = test @ weights
        sigma = float(returns.std(ddof=1))
        curve = np.r_[1.0, np.cumprod(1 + returns)]
        return dict(
            volatility=float(100 * sigma * np.sqrt(252)),
            total=float(100 * (curve[-1] - 1)),
            drawdown=float(100 * np.max(1 - curve / np.maximum.accumulate(curve))),
            sharpe=float(np.sqrt(252) * returns.mean() / sigma)
            if sigma > 1e-12
            else None,
        )

    def coefficient(sample, i, j):
        a = sample[:, i]
        b = sample[:, j]
        if min(a.std(), b.std()) <= 1e-12:
            return None
        return round(float(np.corrcoef(a, b)[0, 1]), 4)

    pairs = [
        dict(
            first=a,
            second=b,
            train=coefficient(train, i, j),
            holdout=coefficient(test, i, j),
        )
        for i, a in enumerate(series)
        for j, b in enumerate(series)
        if i < j
    ]

    return dict(
        weights=dict(zip(series, (w * 100).tolist())),
        trainThrough=days[cut],
        trainSessions=len(train),
        pairs=pairs,
        end=days[-1],
        testSessions=len(test),
        optimised=stats(w),
        equal=stats(equal),
    )
