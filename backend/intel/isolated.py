"""Explicit local CLI only. Imported lazily. No access to order routing or network clients."""

import hashlib
import os
from importlib.metadata import distribution, version
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np

from .panel import features


def local_environment():
    # FinRL 0.3.7 imports its trading and vendor clients in __init__. Skip them.
    pkg = distribution("finrl")
    if pkg.version != "0.3.7":
        raise ValueError("Only FinRL 0.3.7 has been reviewed")
    file = pkg.locate_file("finrl/meta/env_stock_trading/env_stocktrading.py")
    spec = spec_from_file_location("stock_env", file)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.StockTradingEnv


def allocation(data, steps):
    if not 128 <= steps <= 50000 or steps % 32:
        raise ValueError("Use 128–50000 training steps in multiples of 32")
    import gymnasium as gym
    import pandas as pd
    import torch
    from stable_baselines3 import A2C

    torch.set_num_threads(1)
    env_type = local_environment()
    keys, dates, x, *_ = features(data, 1)
    count = len(keys)
    initial = 10000
    split = len(dates) * 4 // 5

    # Env field 'close' is the execution price. Only prior-close features reach the policy.
    def frame(first, last):
        table = pd.DataFrame(
            [
                dict(
                    tic=k,
                    date=dates[i],
                    close=data[k][20 + i]["open"] / 100,
                    blocked=int(data[k][20 + i]["volume"] <= 0),
                )
                for i in range(first, last)
                for k in keys
            ]
        )
        table.index = np.repeat(np.arange(last - first), count)
        return table

    class PriorClose(gym.Env):
        def __init__(self, first, last, bp):
            self.first = first
            self.last = last
            self.sim = env_type(
                df=frame(first, last),
                stock_dim=count,
                hmax=5,
                initial_amount=initial,
                num_stock_shares=[0] * count,
                buy_cost_pct=[bp / 10000] * count,
                sell_cost_pct=[bp / 10000] * count,
                reward_scaling=1 / initial,
                state_space=1 + 3 * count,
                action_space=count,
                tech_indicator_list=["blocked"],
                print_verbosity=10**9,
            )
            self.action_space = self.sim.action_space
            self.observation_space = gym.spaces.Box(
                -np.inf, np.inf, shape=(1 + 7 * count,), dtype=np.float32
            )

        def observe(self):
            holdings = np.array(self.sim.state[1 + count : 1 + 2 * count])
            if min(holdings) < 0 or self.sim.state[0] < -1e-6:
                raise ValueError("Invalid experimental balance")
            return np.r_[
                self.sim.state[0] / initial,
                holdings / 10,
                x[self.first + self.sim.day - 1].ravel(),
            ].astype(np.float32)

        def reset(self, *, seed=None, options=None):
            super().reset(seed=seed)
            self.sim.reset()
            return self.observe(), {}

        def step(self, action):
            # Avoid upstream's duplicate final reward on its terminal no-op.
            if self.sim.day >= self.last - self.first - 1:
                raise ValueError("End of window")
            _, reward, _, _, _ = self.sim.step(action)
            done = self.sim.day == self.last - self.first - 1
            return self.observe(), float(reward), done, False, {}

    train = PriorClose(1, split, 10)
    model = A2C("MlpPolicy", train, n_steps=32, seed=31, device="cpu", verbose=0)
    model.learn(total_timesteps=steps)

    def evaluate(bp):
        env = PriorClose(split, len(dates), bp)
        obs, _ = env.reset()
        while True:
            action, _ = model.predict(obs, deterministic=True)
            obs, _, done, _, _ = env.step(action)
            if done:
                break
        values = np.array(env.sim.asset_memory)
        ret = np.diff(values) / values[:-1]
        if not np.isfinite(ret).all():
            raise ValueError("Invalid rewards")
        return dict(
            costBP=bp,
            netPct=float(100 * (values[-1] / initial - 1)),
            maxDD=float(100 * np.max(1 - values / np.maximum.accumulate(values))),
            sharpe=float(np.sqrt(252) * ret.mean() / ret.std(ddof=1))
            if ret.std() > 1e-10
            else None,
            costINR=float(env.sim.cost),
            fills=int(np.count_nonzero(env.sim.actions_memory)),
            shares=dict(zip(keys, map(int, env.sim.state[1 + count : 1 + 2 * count]))),
        )

    baseline = np.mean(
        [data[k][-1]["open"] / data[k][20 + split]["open"] - 1 for k in keys]
    )
    return dict(
        version="finrl-a2c.1",
        algorithm="A2C",
        steps=steps,
        seed=31,
        capital=initial,
        versions={
            pkg: version(pkg)
            for pkg in ("finrl", "torch", "stable-baselines3", "gymnasium")
        },
        trainEnd=dates[split - 1],
        first=dates[split],
        through=dates[-1],
        allocation=[evaluate(bp) for bp in (10, 20, 40)],
        equalWeightGrossPct=float(100 * baseline),
        promotion=False,
        classification="HISTORICAL",
    )


def eligible_text(record, meta, now):
    from .. import evidence as e

    if (
        record["verdict"] != e.PRIMARY
        or record["source"] not in ("NSE", "BSE")
        or not record.get("code")
        or not e.accepts(record["source"], record["url"])
        or not e.identity(record, meta)
        or not e.instant(record["published"]) <= e.instant(record["retrieved"]) <= now
        or e.instant(record["published"]).date() != now.date()
    ):
        return False
    return not e.INJECTION.search(record["title"] + " " + record["summary"])


def sentiment(meta, records, now, folder, licence):
    if not licence or not folder:
        raise ValueError("Local model and explicit licence review required")
    selected = [r for r in records if eligible_text(r, meta, now)]
    if not selected:
        raise ValueError("NO VERIFIED NEWS TODAY")
    root = Path(folder).resolve(strict=True)
    weights = root / "model.safetensors"
    files = [weights, root / "config.json", root / "tokenizer_config.json"]
    if not all(p.is_file() and not p.is_symlink() for p in files):
        raise ValueError("Local BERT safetensors and configuration required")
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import BertForSequenceClassification, BertTokenizer

    with weights.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    tokenizer = BertTokenizer.from_pretrained(str(root), local_files_only=True)
    model = (
        BertForSequenceClassification.from_pretrained(
            str(root), local_files_only=True, use_safetensors=True
        )
        .cpu()
        .eval()
    )
    labels = {int(k): v.lower() for k, v in model.config.id2label.items()}
    if len(labels) != 3 or set(labels.values()) != {"positive", "neutral", "negative"}:
        raise ValueError("Review model label mapping")
    results = []
    with torch.inference_mode():
        for r in selected:
            text = r["title"] + " " + r["summary"]
            inputs = tokenizer(
                text, return_tensors="pt", truncation=True, max_length=512
            )
            logits = model(**inputs).logits
            if not torch.isfinite(logits).all():
                raise ValueError("Invalid model output")
            results.append(
                dict(
                    **{
                        key: r[key]
                        for key in (
                            "source",
                            "url",
                            "published",
                            "retrieved",
                            "verdict",
                            "topic",
                            "title",
                            "ref",
                            "fingerprint",
                            "impact",
                            "counterargument",
                        )
                    },
                    key=meta["key"],
                    reportingPeriod=None,
                    tone=labels[int(logits.argmax())],
                )
            )
    return dict(
        version="bert-tone.1",
        weights=digest,
        findings=results,
        promotion=False,
        versions={pkg: version(pkg) for pkg in ("torch", "transformers")},
        classification="HISTORICAL",
    )
