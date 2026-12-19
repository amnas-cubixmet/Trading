import numpy as np


def ema(x, n, alpha=None):
    a = alpha or 2 / (n + 1)
    out = [x[0]]
    for v in x[1:]:
        out.append(a * v + (1 - a) * out[-1])
    return np.array(out)


def indicators(bars):
    if len(bars) < 35:
        return {}
    c, h, low, v = [
        np.array([b[k] for b in bars], dtype=float)
        for k in ("close", "high", "low", "volume")
    ]
    c, h, low = c / 100, h / 100, low / 100
    tr = np.maximum(
        h - low,
        np.maximum(abs(h - np.r_[c[0], c[:-1]]), abs(low - np.r_[c[0], c[:-1]])),
    )
    atr = ema(tr, 14, 1 / 14)
    up, down = np.diff(h), -np.diff(low)
    plus = ema(np.where((up > down) & (up > 0), up, 0), 14, 1 / 14)
    minus = ema(np.where((down > up) & (down > 0), down, 0), 14, 1 / 14)
    adx = ema(100 * abs(plus - minus) / np.maximum(plus + minus, 1e-10), 14, 1 / 14)[-1]
    mid = (h + low) / 2
    hi, lo = mid + 3 * atr, mid - 3 * atr
    trend = False
    for i in range(1, len(c)):
        if c[i - 1] <= hi[i - 1]:
            hi[i] = min(hi[i - 1], hi[i])
        if c[i - 1] >= lo[i - 1]:
            lo[i] = max(lo[i - 1], lo[i])
        trend = c[i] >= lo[i] if trend else c[i] > hi[i]
    ma = c[-20:].mean()
    sigma = c[-20:].std()
    macd = ema(c, 12) - ema(c, 26)
    vol = v[-21:-1].mean()
    result = {
        "RSI 14": bars[-1]["rsi"],
        "EMA 20": ema(c, 20)[-1],
        "SMA 20": ma,
        "MACD": macd[-1],
        "Signal 9": ema(macd, 9)[-1],
        "ATR 14": atr[-1],
        "ADX 14": adx,
        "Upper BB": ma + 2 * sigma,
        "Lower BB": ma - 2 * sigma,
        "Supertrend": lo[-1] if trend else hi[-1],
        "Rel. volume": v[-1] / vol if vol else None,
        "VWAP 20 bars": np.average(((h + low + c) / 3)[-20:], weights=v[-20:])
        if v[-20:].sum()
        else None,
        "Support 20": low[-20:].min(),
        "Resistance 20": h[-20:].max(),
        "Momentum 10": c[-1] - c[-11],
    }
    return {
        k: round(float(x), 3) if x is not None else None for k, x in result.items()
    } | {
        "Regime": "Range"
        if adx < 25
        else ("Uptrend" if plus[-1] > minus[-1] else "Downtrend")
    }
