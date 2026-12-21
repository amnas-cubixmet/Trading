"""Offline strategy and model experiments. Never import the streaming account."""

from statistics import mean, pstdev

import numpy as np

from .. import engine
from ..lab.models import samples
from . import attribution

RULES = {
    "Trend": "8-session average above 21",
    "Crossover": "8-session average crosses above 21",
    "Reversion": "RSI 14 below 30",
    "Momentum": "Five-session gain above 2%",
    "Breakout": "Close exceeds the previous 20 highs",
    "Volume": "Up session on at least twice the prior 20-session mean volume",
    "VWAP": "Low tests the 20-bar typical-price VWAP and closes above it",
    "Contraction": "Five-return volatility below 20-return volatility with a five-session high",
    "Relative strength": "21-session positive excess return over the exchange benchmark",
}


def triggers(rows, i, index):
    if i < 21:
        return set()
    b = rows[i]
    prev = rows[i - 1]
    prices = [x["close"] for x in rows[i - 21 : i + 1]]
    returns = [y / x - 1 for x, y in zip(prices, prices[1:])]
    period = rows[i - 19 : i + 1]
    volume = sum(x["volume"] for x in period)
    vwap = (
        sum((x["high"] + x["low"] + x["close"]) * x["volume"] for x in period)
        / (3 * volume)
        if volume
        else 0
    )
    first = rows[i - 21]["time"]
    day = b["time"]
    checks = {
        "Trend": b["fast"] > b["slow"],
        "Crossover": prev["fast"] <= prev["slow"] and b["fast"] > b["slow"],
        "Reversion": b["rsi"] is not None and b["rsi"] < 30,
        "Momentum": b["close"] > prices[-6] * 1.02,
        "Breakout": b["close"] > max(x["high"] for x in rows[i - 20 : i]),
        "Volume": b["close"] > prev["close"]
        and b["volume"] >= 2 * mean(x["volume"] for x in rows[i - 20 : i]),
        "VWAP": b["low"] <= vwap < b["close"],
        "Contraction": pstdev(returns[-5:]) < pstdev(returns[-20:])
        and b["close"] > max(prices[-6:-1]),
        "Relative strength": first in index
        and day in index
        and prices[-1] / prices[0] > index[day] / index[first],
    }
    return {k for k, v in checks.items() if v}


def simulate(rows, signals, rule, holding, start, end, labels=None, *, capital=10000):
    cfg = engine.Config(capital=capital).model_dump()
    s = engine.account(rows[0]["instrument"], cfg, start)
    entered = None

    def decide(data, i, config, held):
        nonlocal entered
        if held:
            if entered is None:
                entered = i
            return "Sell" if i - entered + 1 >= holding else "Hold"
        entered = None
        return "Buy" if rule in signals[i] else "Wait"

    section = rows[:end]
    while s["i"] < len(section):
        engine.advance(s, section, decide, rule)
    result = engine.report(s, section)
    prices = [100 * cfg["capital"]] + [x["equity"] for x in s["curve"]]
    rets = np.diff(prices) / np.array(prices[:-1])
    exits = [f for f in s["fills"] if f["side"] == "Sell"]
    return dict(
        **result,
        through=rows[end - 1]["time"],
        cohorts=attribution.completed(s, labels or {}),
        start=rows[start]["time"],
        open=bool(s["qty"]),
        targets=sum(f["reason"] == "TARGET" for f in exits),
        stops=sum(f["reason"] == "STOP" for f in exits),
        expectancy=round(mean(s["trades"])) if s["trades"] else None,
        sharpe=round(float(np.mean(rets) / np.std(rets, ddof=1) * np.sqrt(252)), 3)
        if len(rets) > 1 and np.std(rets) > 1e-10
        else None,
    )


def strategies(rows, holding, index):
    if len(rows) < 180:
        raise ValueError("At least 180 sessions required")
    signals = [triggers(rows, i, index) for i in range(len(rows))]
    start, split = len(rows) * 3 // 5, len(rows) * 4 // 5
    results = []
    labels = attribution.regimes(rows, index)
    for name, description in RULES.items():
        if name == "Relative strength" and any(
            x["time"] not in index for x in rows[start - 21 :]
        ):
            continue
        results.append(
            dict(
                name=name,
                description=description,
                version="daily-hold.1",
                analysisVersion="regime.1",
                holding=holding,
                validation=simulate(rows, signals, name, holding, start, split, labels),
                holdout=simulate(
                    rows, signals, name, holding, split, len(rows), labels
                ),
            )
        )
    return results


def model_check(bars):
    """Fixed candidate definitions, rolling origins and an untouched terminal block."""
    if len(bars) < 521:
        raise ValueError("At least 521 completed sessions required")
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x, y = samples(bars)
    split = len(y) * 4 // 5

    def estimates(i, end):
        query = x[i:end]

        def fit(model):
            return model.fit(x[:i], y[:i]).predict(query)

        def tree(**kwargs):
            return GradientBoostingRegressor(
                n_estimators=50,
                max_depth=2,
                min_samples_leaf=15,
                random_state=31,
                **kwargs,
            )

        a = fit(make_pipeline(StandardScaler(), Ridge(alpha=10)))
        b = fit(
            RandomForestRegressor(
                n_estimators=64,
                max_depth=4,
                min_samples_leaf=15,
                random_state=31,
                n_jobs=1,
            )
        )
        c = fit(tree())
        return {
            "Unchanged": np.zeros(len(query)),
            "Mean": np.full(len(query), y[:i].mean()),
            "Ridge": a,
            "Random forest": b,
            "Gradient boosting": c,
            "Equal ensemble": (a + b + c) / 3,
        }

    start = len(y) * 3 // 5
    middle = (start + split) // 2
    left, right = estimates(start, middle), estimates(middle, split)
    final = estimates(split, len(y))

    def mae(p, t):
        return round(float(np.abs(p - t).mean() * 10000), 3)

    results = [
        dict(
            name=k,
            validation=mae(np.r_[left[k], right[k]], y[start:split]),
            holdout=mae(v, y[split:]),
        )
        for k, v in final.items()
    ]

    def quantile(alpha):
        model = GradientBoostingRegressor(
            loss="quantile",
            alpha=alpha,
            n_estimators=50,
            max_depth=2,
            min_samples_leaf=15,
            random_state=31,
        )
        return model.fit(x[:split], y[:split]).predict(x[split : len(y)])

    lower, upper = quantile(0.1), quantile(0.9)
    valid = lower < upper
    coverage = (
        float(np.mean((lower <= y[split:]) & (y[split:] <= upper)) * 100)
        if valid.all()
        else None
    )
    return dict(
        models=results,
        trainingEnd=bars[start + 20]["time"],
        validationEnd=bars[split + 20]["time"],
        n=len(y) - split,
        coverage=coverage,
        crossed=int((~valid).sum()),
        nominal=80,
    )
