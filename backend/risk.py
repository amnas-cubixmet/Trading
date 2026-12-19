from datetime import date


def fee(amount, cfg):
    return (amount * cfg["fee_bp"] + 9999) // 10000


def size(s, price):
    cfg = s["config"]
    return min(
        s["equity"] * cfg["risk_bp"] // (price * cfg["stop_bp"]),
        s["equity"] * cfg["allocation"] // (price * 100),
    )


def check(s, bar, prev, price, qty):
    c = s["config"]
    if s["status"] in ("Stopped", "Fault", "Complete"):
        return "HALTED"
    if not prev or price <= 0:
        return "MISSING"
    days = (
        date.fromisoformat(bar["time"][:10]) - date.fromisoformat(prev["time"][:10])
    ).days
    if bar.get("classification") == "LIVE":
        if bar["minute"] - prev["minute"] != 60:
            return "STALE"
    elif not 1 <= days <= 5:
        return "STALE"
    if s["drawdown"] >= c["drawdown_pct"]:
        return "DRAWDOWN"
    if abs(bar["open"] - prev["close"]) * 100 > prev["close"] * 6:
        return "GAP"
    if (prev["high"] - prev["low"]) * 100 > prev["close"] * 10:
        return "VOLATILITY"
    if prev["volume"] < 100 or bar["volume"] < 100:
        return "LIQUIDITY"
    if qty <= 0 or qty > size(s, price):
        return "SIZE"
    amount = qty * price
    costs = fee(amount, c) + qty * max(0, price - bar["open"])
    if amount + fee(amount, c) > s["cash"]:
        return "CASH"
    if (
        costs * 10000 + amount * c["stop_bp"] + fee(amount, c) * 10000
        >= s["equity"] * c["daily_bp"]
    ):
        return "DAILY_LIMIT"
    return "APPROVED"


def intraday_charges(amount, buy, exchange):
    """Illustrative cash intraday schedule. Round individual components up to paise."""

    def part(x, n, d=10000000):
        return (x * n + d - 1) // d

    brokerage = min(2000, part(amount, 3000))
    transaction = part(amount, 307 if exchange == "NSE" else 375)
    sebi = part(amount, 10)
    return dict(
        brokerage=brokerage,
        transaction=transaction,
        sebi=sebi,
        gst=part(brokerage + transaction + sebi, 18, 100),
        stt=0 if buy else part(amount, 2500),
        stamp=part(amount, 300) if buy else 0,
    )
