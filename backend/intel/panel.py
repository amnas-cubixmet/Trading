"""Same-venue research only. No provider login, order, or promotion interface."""

from contextlib import closing
from importlib.metadata import version
from statistics import mean

import numpy as np

from .. import provider, stocks, store
from ..lab.agents import quality
from ..lab.models import samples

VERSION = "panel.1"
FACTORS = ("return1", "return5", "return20", "volatility20", "range", "logVolumeRatio")


def cohort(dataset):
    from .service import index_data

    digest, selected = stocks.read(dataset)
    anchor = selected[-1]
    day, venue = anchor["time"], anchor["exchange"]
    if day >= str(provider.now().date()) or venue not in ("NSE", "BSE"):
        raise ValueError("Need completed Indian cash sessions")
    with closing(store.connect()) as db:
        prices, benchmark = index_data(db, venue, day)
    if not benchmark:
        raise ValueError("Refresh the venue benchmark through the same session")
    dates = sorted(d for d in prices if d <= day)[-1250:]
    if len(dates) < 280:
        raise ValueError("Need 280+ benchmark sessions")
    candidates = {}
    for name, sha, key, end in stocks.snapshots():
        if key and key.startswith(venue + "_EQ|") and key not in candidates:
            candidates[key] = (name, sha, end)
    if len(candidates) > 32:
        raise ValueError("This local study supports up to 32 listed histories")
    accepted = {}
    rejected = []
    for key, (name, sha, end) in sorted(candidates.items()):
        if day != end:
            rejected.append(key)
            continue
        actual, series = stocks.read(name)
        series = series[-len(dates) :]
        if (
            actual != sha
            or series[-1]["exchange"] != venue
            or any(
                b["provider"] != "Upstox" or b["time"] != b["exchangeTime"][:10]
                for b in series
            )
            or any(quality(series).values())
            or [b["time"] for b in series] != dates
        ):
            rejected.append(key)
            continue
        accepted[key] = series
    if (
        len(accepted) < 3
        or anchor["instrument"] not in accepted
        or candidates[anchor["instrument"]][1] != digest
    ):
        raise ValueError(
            "Need the most recent aligned Upstox histories of at least three equities covering all benchmark sessions"
        )
    return accepted, dict(
        benchmark=benchmark,
        excluded=rejected,
        inputs={k: candidates[k][1] for k in accepted},
    )


def features(data, horizon):
    if horizon not in (1, 5, 20):
        raise ValueError("Use 1, 5 or 20 sessions")
    keys = sorted(data)
    dates = [b["time"] for b in data[keys[0]]]
    if (
        len(keys) < 3
        or len(dates) < 280
        or dates != sorted(set(dates))
        or any([b["time"] for b in bars] != dates for bars in data.values())
    ):
        raise ValueError("Incomplete session panel")
    close = np.array([[b["close"] for b in data[k]] for k in keys], float).T
    daily = close[1:] / close[:-1] - 1
    x = np.stack([samples(data[k])[0] for k in keys], axis=1)
    y = close[20 + horizon :] / close[20:-horizon] - 1
    # Forecast root mean squared returns using only observations through t.
    weights = 0.94 ** np.arange(19, -1, -1)
    windows = np.lib.stride_tricks.sliding_window_view(daily, 20, axis=0)
    ew = np.sqrt(np.average(windows**2, axis=-1, weights=weights))
    realized = np.sqrt(
        np.mean(
            np.lib.stride_tricks.sliding_window_view(daily[20:], horizon, axis=0) ** 2,
            axis=-1,
        )
    )
    if not all(np.isfinite(a).all() for a in (x, y, ew, realized)):
        raise ValueError("Non-finite factor")
    return keys, dates[20:], x, y, ew, realized


def qlib_window(keys, dates, x, y, start, stop):
    """Qlib receives only known training labels. Evaluation labels remain outside."""
    import pandas as pd
    from qlib.data.dataset import DatasetH
    from qlib.data.dataset.handler import DataHandlerLP

    index = pd.MultiIndex.from_product(
        [pd.to_datetime(dates[:stop]), keys], names=["datetime", "instrument"]
    )
    frame = pd.DataFrame(
        x[:stop].reshape(len(index), -1),
        index=index,
        columns=pd.MultiIndex.from_product([["feature"], FACTORS]),
    )
    frame[("label", "forward")] = np.r_[
        y.ravel(), np.full((stop - len(y)) * len(keys), np.nan)
    ]
    dataset = DatasetH(
        DataHandlerLP.from_df(frame),
        segments={
            "train": (dates[0], dates[len(y) - 1]),
            "test": (dates[start], dates[stop - 1]),
        },
    )
    left = dataset.prepare("train", col_set=["feature", "label"])
    right = dataset.prepare("test", col_set="feature")
    if not left.index.equals(index[: y.size]) or not right.index.equals(
        index[start * len(keys) :]
    ):
        raise ValueError("Qlib changed the session order")
    return (
        left["feature"].to_numpy(),
        left["label"].to_numpy().ravel(),
        right.to_numpy(),
    )


def fit(train, target, query, boost):
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if len(np.unique(target > 0)) < 2:
        raise ValueError("Both return directions are required")

    def scaled(model):
        return make_pipeline(StandardScaler(), model).fit(
            train, target if isinstance(model, Ridge) else target > 0
        )

    models = {
        "Unchanged": np.zeros(len(query)),
        "Mean": np.full(len(query), target.mean()),
        "Ridge": scaled(Ridge(alpha=10)).predict(query),
    }
    if boost:
        from lightgbm import LGBMRegressor
        from xgboost import XGBRegressor

        config = dict(
            n_estimators=40, max_depth=3, learning_rate=0.05, n_jobs=1, random_state=31
        )
        models["XGBoost"] = XGBRegressor(**config).fit(train, target).predict(query)
        models["LightGBM"] = (
            LGBMRegressor(
                **config,
                verbosity=-1,
                num_leaves=8,
                deterministic=True,
                force_col_wise=True,
            )
            .fit(train, target)
            .booster_.predict(query, num_threads=1)
        )
        models["Equal ensemble"] = np.mean(
            [models[m] for m in ("Ridge", "XGBoost", "LightGBM")], axis=0
        )
    p = scaled(LogisticRegression(max_iter=400)).predict_proba(query)[:, 1]
    if not all(np.isfinite(v).all() for v in [*models.values(), p]):
        raise ValueError("Non-finite estimates")
    return models, p


def assess(pred, y):
    from scipy.stats import rankdata

    mae = float(np.mean(abs(pred - y)) * 10000)
    active = (pred != 0) & (y != 0)
    high = pred == pred.max(axis=1, keepdims=True)
    excess = (y * high).sum(axis=1) / high.sum(axis=1) - y.mean(axis=1)
    a, b = [rankdata(z, axis=1) - (z.shape[1] + 1) / 2 for z in (pred, y)]
    norm = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)
    ok = norm > 0
    return dict(
        mae=mae,
        direction=float(np.mean(np.sign(pred[active]) == np.sign(y[active])) * 100)
        if active.any()
        else None,
        topExcessBP=float(excess.mean() * 10000),
        rankIC=float(np.mean((a * b).sum(axis=1)[ok] / norm[ok])) if ok.any() else None,
    )


def study(data, horizon=1, qlib=False, boost=False):
    keys, dates, x, y, ew, realized = features(data, horizon)
    # Purge every training and scoring label that touches the following block.
    n = len(dates)
    borders = [n * i // 10 for i in (6, 7, 8, 10)]
    windows = []
    for start, end in zip(borders, borders[1:]):
        cut = start - horizon
        stop = end - horizon
        if start == borders[-2]:
            stop = n
        if qlib:
            a, b, c = qlib_window(keys, dates, x, y[:cut], start, stop)
        else:
            a, b, c = (
                x[:cut].reshape(-1, len(FACTORS)),
                y[:cut].ravel(),
                x[start:stop].reshape(-1, len(FACTORS)),
            )
        preds, p = fit(a, b, c, boost)
        idx = np.arange(start, end - horizon, horizon)
        if len(idx) < 3:
            raise ValueError("Too few non-overlapping origins for this horizon")
        actual = y[idx]
        grids = {k: v.reshape(-1, len(keys)) for k, v in preds.items()}
        metrics = {k: assess(v[idx - start], actual) for k, v in grids.items()}
        prob = p.reshape(-1, len(keys))[idx - start]
        baseline = float((b > 0).mean())
        bins = np.minimum((prob * 5).astype(int), 4)
        ece = sum(
            float(
                (bins == i).mean()
                * abs(prob[bins == i].mean() - (actual[bins == i] > 0).mean())
            )
            for i in np.unique(bins)
        )
        windows.append(
            dict(
                trainThrough=dates[cut - 1 + horizon],
                first=dates[start],
                last=dates[idx[-1] + horizon],
                origins=len(idx),
                metrics=metrics,
                brier=float(np.mean((prob - (actual > 0)) ** 2)),
                baseBrier=float(np.mean((baseline - (actual > 0)) ** 2)),
                calibrationError=ece,
                ewmaErrorBP=float(abs(ew[idx] - realized[idx]).mean() * 10000),
                rollingErrorBP=float(abs(x[idx, :, 3] - realized[idx]).mean() * 10000),
            )
        )
    if windows[-1]["origins"] < 10:
        raise ValueError("Fewer than ten held-out origins")
    summary = []
    for name, last in windows[-1]["metrics"].items():
        valid = mean(w["metrics"][name]["mae"] for w in windows[:2])
        summary.append(
            dict(
                name=name,
                validation=valid,
                **last,
                changeBP=last["mae"] - valid,
                driftReview=last["mae"] > valid * 1.25,
                beatsBaselines=all(
                    w["metrics"][name]["mae"]
                    < min(w["metrics"][b]["mae"] for b in ("Mean", "Unchanged"))
                    for w in windows
                ),
            )
        )
    research = [
        v[-1]
        for k, v in grids.items()
        if k not in ("Mean", "Unchanged", "Equal ensemble")
    ]
    latest = np.mean(research, axis=0)
    ranks = []
    for i in np.argsort(-latest, kind="stable"):
        signs = [np.sign(row[i]) for row in research] + [
            np.sign(p[-len(keys) + i] - 0.5)
        ]
        ranks.append(
            dict(
                key=keys[i],
                disagree=bool(min(signs) < 0 < max(signs)),
                volatilityBP=float(ew[-1, i] * 10000),
                momentumBP=float(x[-1, i, 1] * 10000),
            )
        )
    packages = (
        ["scikit-learn", "numpy", "scipy"]
        + (["pyqlib", "pandas"] if qlib else [])
        + (["xgboost-cpu", "lightgbm"] if boost else [])
    )
    return dict(
        version=VERSION,
        windows=windows,
        comparison=summary,
        ranks=ranks,
        through=dates[-1],
        horizon=horizon,
        adapter="Qlib" if qlib else "NumPy",
        versions={k: version(k) for k in packages},
        promotion=False,
        classification="HISTORICAL",
        factors=list(FACTORS),
    )
