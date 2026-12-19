import httpx
import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from .engine import report, run


def compare(name, cfg, data, n):
    result = []
    for strategy in ("Trend", "Breakout", "Reversion", "Momentum"):
        c = dict(cfg, strategy=strategy)
        state = run(name, c, data)
        splits = [len(data) * i // 5 for i in range(2, 6)]
        windows = [
            report(run(name, c, data[:end], start), data)["netPct"]
            for start, end in zip(splits, splits[1:])
        ]
        result.append(dict(strategy=strategy, windows=windows, **report(state, data)))
    return dict(comparison=result, simulation=bootstrap(run(name, cfg, data), n))


def bootstrap(s, n):
    trades = s["trades"]
    if len(trades) < 3:
        return None
    rng = np.random.default_rng(42)
    pnl = []
    dd = []
    for i in range(0, n, 100):
        paths = rng.choice(trades, size=(min(100, n - i), len(trades))).cumsum(axis=1)
        paths = (
            np.column_stack((np.zeros(len(paths)), paths))
            + s["config"]["capital"] * 100
        )
        peaks = np.maximum.accumulate(paths, axis=1)
        dd.extend(((peaks - paths) / peaks).max(axis=1) * 100)
        pnl.extend(paths[:, -1] - paths[:, 0])
    return dict(
        runs=n,
        p05=float(np.percentile(pnl, 5)),
        median=float(np.median(pnl)),
        p95=float(np.percentile(pnl, 95)),
        dd95=float(np.percentile(dd, 95)),
        lossPct=float(np.mean(np.array(pnl) < 0) * 100),
    )


class Insight(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observation: str = Field(max_length=800, min_length=1)
    limitation: str = Field(max_length=500, min_length=1)


class Ollama:
    def __init__(self):
        self.client = httpx.Client(
            base_url="http://127.0.0.1:11434", trust_env=False, timeout=45
        )

    def models(self):
        return [
            m["name"]
            for m in self.client.get("/api/tags", timeout=2)
            .raise_for_status()
            .json()["models"]
            if not m.get("remote_host")
            and not m.get("remote_model")
            and "cloud" not in m["name"].lower()
        ]

    def review(self, model, metrics):
        if model not in self.models():
            raise ValueError("Model unavailable")
        r = self.client.post(
            "/api/generate",
            json=dict(
                model=model,
                stream=False,
                format=Insight.model_json_schema(),
                prompt="Describe technical evidence and one limitation. No advice or commands. "
                + str(metrics),
                options=dict(temperature=0, num_predict=300),
            ),
        )
        return Insight.model_validate_json(r.raise_for_status().json()["response"])
