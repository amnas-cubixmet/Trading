"""Causal daily features and independent walk-forward forecasters."""

import numpy as np


def samples(bars):
    c, h, low, v = (
        np.asarray([b[k] for b in bars], float)
        for k in ("close", "high", "low", "volume")
    )
    ret = np.diff(c) / c[:-1]
    rows = []
    for i in range(20, len(c)):
        rows.append(
            [
                ret[i - 1],
                c[i] / c[i - 5] - 1,
                c[i] / c[i - 20] - 1,
                ret[i - 20 : i].std(),
                (h[i] - low[i]) / c[i],
                np.log1p(v[i]) - np.log1p(v[i - 20 : i].mean()),
            ]
        )
    return np.asarray(rows), ret[20:]


def ridge(x, y, q):
    return y.mean() + q @ np.linalg.solve(
        x.T @ x + 10 * np.eye(x.shape[1]), x.T @ (y - y.mean())
    )


def neighbours(x, y, q):
    return np.array(
        [
            y[np.argsort(((x - row) ** 2).sum(axis=1), kind="stable")[:15]].mean()
            for row in q
        ]
    )


def drift(x, y, q):
    return np.full(len(q), y.mean())


def trend(x, y, q):
    return q[:, 1] * y.std()


def reversal(x, y, q):
    return -q[:, 0] * y.std()


REGISTRY = {
    "Drift": (drift, "Expanding mean benchmark"),
    "Ridge": (ridge, "Six factors · L2 penalty 10"),
    "Neighbours": (neighbours, "15 nearest standardised observations"),
    "Trend agent": (trend, "Relative five-session momentum"),
    "Reversal agent": (reversal, "Relative one-session reversal"),
}


def predict(fn, x, y, q):
    sd = x.std(axis=0)
    scale = np.where(sd < 1e-10, 1, sd)
    return fn((x - x.mean(axis=0)) / scale, y, (q - x.mean(axis=0)) / scale)


def evaluate(bars):
    x, y = samples(bars)
    start = len(y) * 3 // 5
    if start < 60:
        raise ValueError("At least 121 sessions required")
    result = []
    for name, (fn, method) in REGISTRY.items():
        pred = []
        for i in range(start, len(y), 20):
            pred.extend(predict(fn, x[:i], y[:i], x[i : min(i + 20, len(y))]))
        actual = y[start:]
        pred = np.asarray(pred)
        err = pred - actual
        active = (pred != 0) & (actual != 0)
        result.append(
            dict(
                name=name,
                method=method,
                n=len(pred),
                scored=int(active.sum()),
                hit=float(
                    np.mean(np.sign(pred[active]) == np.sign(actual[active])) * 100
                )
                if active.any()
                else None,
                maeBP=float(abs(err).mean() * 10000),
                rmseBP=float(np.sqrt(np.mean(err**2)) * 10000),
                lastEstimateBP=float(predict(fn, x[:-1], y, x[-1:])[0] * 10000),
            )
        )
    return result
