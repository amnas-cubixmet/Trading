"""Long-only minimum variance research on overlapping dates."""

import numpy as np


def simplex(z):
    u = np.sort(z)[::-1]
    t = (np.cumsum(u) - 1) / np.arange(1, len(z) + 1)
    return np.maximum(z - t[np.flatnonzero(u > t)[-1]], 0)


def allocation(sets):
    series = {
        name: {b["time"]: b["close"] for b in bars} for name, bars in sets.items()
    }
    days = sorted(set.intersection(*(set(s) for s in series.values())))
    if len(days) < 100:
        raise ValueError("Need 100 shared sessions for allocation")
    prices = np.array([[s[d] for s in series.values()] for d in days], float)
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
        return dict(
            volatility=float(100 * returns.std(ddof=1) * np.sqrt(252)),
            total=float(100 * ((1 + returns).prod() - 1)),
        )

    return dict(
        weights=dict(zip(series, (w * 100).tolist())),
        trainThrough=days[cut],
        end=days[-1],
        testSessions=len(test),
        optimised=stats(w),
        equal=stats(equal),
    )
