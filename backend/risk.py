from datetime import date, datetime, timedelta, timezone

MAX_DAILY_ENTRIES = 5
IST = timezone(timedelta(hours=5, minutes=30))


def entry_capacity(fills, day):
    count = 0
    for fill in fills:
        when = datetime.fromisoformat(fill["time"])
        if when.tzinfo is None or when.astimezone(IST).date() > day:
            return False
        if fill["side"] == "Buy" and when.astimezone(IST).date() == day:
            count += 1
    return count < MAX_DAILY_ENTRIES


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
        if not entry_capacity(s["fills"], date.fromisoformat(bar["time"][:10])):
            return "ENTRY_LIMIT"
        if bar["minute"] - prev["minute"] != 60:
            return "STALE"
    elif bar.get("period"):
        if days != 0 or bar["epoch"] - prev["epoch"] != bar["period"]:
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
    if bar.get("classification") == "LIVE":
        tick = bar.get("tick")
        venue = bar.get("exchange")
        if not tick or qty > cash_size(s, price, tick, venue):
            return "COST_ADJUSTED_RISK"
        plan = cash_plan(s, price, qty, tick, venue)
        if plan["netReward"] <= 0:
            return "COSTS"
        opening = s.get("opening", s["equity"])
        if (max(0, opening - s["equity"]) + plan["plannedLoss"]) * 10000 >= opening * c[
            "daily_bp"
        ]:
            return "DAILY_LIMIT"
    amount = qty * price
    if amount + fee(amount, c) > s["cash"]:
        return "CASH"
    if not budget(s, price, qty, bar["open"]):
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


def budget(s, price, quantity, open_price):
    """Worst planned stop loss plus friction against remaining daily capacity."""
    cfg = s["config"]
    amount = price * quantity
    planned = amount * cfg["stop_bp"] + 10000 * (
        2 * fee(amount, cfg) + quantity * max(0, price - open_price)
    )
    opening = s.get("opening", s["equity"])
    remaining = opening * cfg["daily_bp"] - 10000 * max(0, opening - s["equity"])
    return planned < remaining


def reconcile_live(s):
    """Rebuild long position and cash independently from committed executions."""
    qty = fees = 0
    cash = s["config"]["capital"] * 100
    seen = set()
    for f in s["fills"]:
        if (
            f["id"] in seen
            or f["id"] < 1
            or f["id"] > len(s["orders"])
            or f["side"] not in ("Buy", "Sell")
            or min(f["qty"], f["price"]) <= 0
            or f["fee"] < 0
        ):
            raise ValueError("Invalid execution record")
        order = s["orders"][f["id"] - 1]
        if (
            order["id"] != f["id"]
            or order["side"] != f["side"]
            or "Risk Approved" not in order["history"]
        ):
            raise ValueError("Missing risk decision")
        seen.add(f["id"])
        delta = f["qty"] if f["side"] == "Buy" else -f["qty"]
        qty += delta
        cash -= delta * f["price"] + f["fee"]
        fees += f["fee"]
        if qty < 0 or cash < 0:
            raise ValueError("Invalid long ledger")
    if (qty, cash, fees) != (s["qty"], s["cash"], s["fees"]):
        raise ValueError("Live ledger mismatch")


POLICY = "cash-guard.2"


def cash_plan(s, price, qty, tick, venue):
    """Estimate the round trip at the adverse tick, with no assumption of a guaranteed stop."""
    cfg = s["config"]
    stop = price * (10000 - cfg["stop_bp"]) // 10000 // tick * tick
    target = (
        ((price * (10000 + cfg["target_bp"]) + 9999) // 10000 + tick - 1) // tick * tick
    )

    def sell(p):
        slip = (p * cfg["slip_bp"] + 9999) // 10000
        return max(tick, (p - slip) // tick * tick)

    def charges(p, buy):
        return sum(intraday_charges(p * qty, buy, venue).values())

    cost = charges(price, True)
    stopped = sell(stop)
    exit_cost = charges(stopped, False)
    loss = (price - stopped) * qty + cost + exit_cost
    reward = (sell(target) - price) * qty - cost - charges(sell(target), False)
    return dict(
        policy=POLICY,
        entry=price,
        initialStop=stop,
        initialTarget=target,
        fees=cost,
        stopExitFees=exit_cost,
        plannedLoss=loss,
        netReward=reward,
        grossTarget=(target - price) * qty,
        rewardRisk=round(reward / loss, 3) if loss else None,
    )


def cash_size(s, price, tick, venue):
    """Largest whole-share long within capital and simulated stop budget."""
    if venue not in ("NSE", "BSE") or price <= tick or price % tick or s["qty"]:
        return 0
    lo, hi = 0, size(s, price)
    while lo < hi:
        q = (lo + hi + 1) // 2
        plan = cash_plan(s, price, q, tick, venue)
        if (
            plan["initialStop"] > 0
            and q * price + plan["fees"] <= s["cash"]
            and plan["plannedLoss"] * 10000 <= s["equity"] * s["config"]["risk_bp"]
        ):
            lo = q
        else:
            hi = q - 1
    return lo
