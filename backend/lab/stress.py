"""Research-only sensitivity analysis on closed historical round trips."""

import numpy as np


def scenarios(s, rows, runs):
    if len(s["trades"]) < 3:
        return []
    dates = {b["time"]: i for i, b in enumerate(rows)}
    records = []
    for f in s["fills"]:
        value = f["price"] * f["qty"]
        if f["side"] == "Buy":
            trade = dict(
                size=f["qty"], turnover=value, fees=f["fee"], basis=value, delay=0
            )
        else:
            trade["turnover"] += value
            trade["fees"] += f["fee"]
            trade["size"] -= f["qty"]
            index = dates[f["time"]] + 1
            if index < len(rows):
                trade["delay"] += f["qty"] * min(0, rows[index]["open"] - f["price"])
            else:
                trade["delay"] = float("nan")
            if not trade["size"]:
                records.append(trade)
    if len(records) != len(s["trades"]):
        raise ValueError("Incomplete stress ledger")
    net = np.asarray(s["trades"], float)
    turnover, fees, basis, delay = (
        np.array([r[key] for r in records])
        for key in ("turnover", "fees", "basis", "delay")
    )
    jumps = np.array(
        [max(0, 1 - b["open"] / a["close"]) for a, b in zip(rows, rows[1:])]
    )
    shock = np.percentile(jumps, 95)
    cases = {
        "Three-trade blocks": net,
        "Fees doubled": net - fees,
        "10 bp wider spread per side": net - turnover * 0.001,
        "5 bp additional slippage": net - turnover * 0.0005,
        "Adverse opening gap (sample p95)": net - basis * shock,
        "Half participation, unchanged fees": (net - fees) * 0.5,
        "Loss severity +50%": np.minimum(net, net * 1.5),
    }
    if np.isfinite(delay).all():
        cases["Outage · next open adverse exit only"] = net + delay
    results = []
    for name, values in cases.items():
        rng = np.random.default_rng(42)
        totals = []
        drawdowns = []
        capital = s["config"]["capital"] * 100
        # Circular blocks preserve adjacent losses. Use identical indices across cases.
        for i in range(0, runs, 100):
            idx = rng.integers(
                len(net), size=(min(100, runs - i), (len(net) + 2) // 3, 1)
            )
            pos = ((idx + np.arange(3)) % len(net)).reshape(len(idx), -1)[:, : len(net)]
            paths = values[pos].cumsum(axis=1)
            totals.extend(paths[:, -1])
            peak = np.maximum(0, np.maximum.accumulate(paths, axis=1))
            drawdowns.extend(np.max(100 * (peak - paths) / (capital + peak), axis=1))
        lo, mid, hi = np.percentile(totals, [5, 50, 95])
        results.append(
            dict(
                case=name,
                p05=round(float(lo)),
                median=round(float(mid)),
                p95=round(float(hi)),
                dd95=round(float(np.percentile(drawdowns, 95)), 2),
            )
        )
    return results
