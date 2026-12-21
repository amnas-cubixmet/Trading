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
        if not adequate_reward(plan):
            return "LOW NET REWARD"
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
    qty = fees = basis = realised = turnover = last_id = 0
    trades = []
    filled = [
        o["id"]
        for o in s["orders"]
        if o["status"] == "Filled" or "Partially Filled" in o["history"]
    ]
    if filled != [f["id"] for f in s["fills"]]:
        raise ValueError("Missing or unlinked execution")
    cash = s["config"]["capital"] * 100
    held = entry = previous = None
    for f in s["fills"]:
        if (
            any(type(f[k]) is not int for k in ("id", "price", "qty", "fee"))
            or not last_id < f["id"] <= len(s["orders"])
            or f["side"] not in ("Buy", "Sell")
            or min(f["qty"], f["price"]) <= 0
            or f["fee"] < 0
        ):
            raise ValueError("Invalid execution record")
        last_id = f["id"]
        order = s["orders"][last_id - 1]
        buy = f["side"] == "Buy"
        when = datetime.fromisoformat(f["time"])
        if (
            when.tzinfo is None
            or (previous is not None and when <= previous)
            or order["time"] != f["time"]
        ):
            raise ValueError("Invalid execution time")
        previous = when
        if (
            order["id"] != last_id
            or order["side"] != f["side"]
            or "Risk Approved" not in order["history"]
            or order.get("risk") != ("APPROVED" if buy else "REDUCE_ONLY")
            or order.get("requested", 0) < f["qty"]
            or order["status"]
            != ("Filled" if f["qty"] == order["requested"] else "Cancelled")
        ):
            raise ValueError("Missing risk decision")
        # Legacy single-instrument fills predate per-order identifiers.
        instrument = f.get("instrument", s["symbol"] if not f.get("version") else None)
        if (
            not instrument
            or instrument
            != order.get("instrument", s["symbol"] if not f.get("version") else None)
            or order.get("version") != f.get("version")
            or (buy and qty)
            or (not buy and (held != instrument or f["qty"] > qty))
        ):
            raise ValueError("Invalid position transition")
        if f.get("version") and "charges" not in f:
            raise ValueError("Missing fee breakdown")
        if "charges" in f and (
            any(type(v) is not int or v < 0 for v in f["charges"].values())
            or sum(f["charges"].values()) != f["fee"]
        ):
            raise ValueError("Invalid fee breakdown")
        amount = f["price"] * f["qty"]
        turnover += amount
        fees += f["fee"]
        if buy:
            held, entry, qty = instrument, f["price"], f["qty"]
            basis = amount + f["fee"]
            cash -= basis
        else:
            portion = basis * f["qty"] // qty
            basis -= portion
            qty -= f["qty"]
            cash += amount - f["fee"]
            realised += amount - f["fee"] - portion
            if not qty:
                trades.append(realised)
                realised = 0
                held = entry = None
        if cash < 0:
            raise ValueError("Invalid long ledger")
    if (
        (qty, cash, fees, turnover) != (s["qty"], s["cash"], s["fees"], s["turnover"])
        or (basis, realised, trades) != (s["cost"], s["pnl"], s["trades"])
        or (qty and (held, entry) != (s["symbol"], s["entry"]))
    ):
        raise ValueError("Live ledger mismatch")


POLICY = "cash-guard.3"
MIN_REWARD_BP = 12500


def adequate_reward(plan):
    """Fixed 1.25 net reward units per planned loss, before display rounding."""
    return (
        plan["plannedLoss"] > 0
        and plan["netReward"] * 10000 >= MIN_REWARD_BP * plan["plannedLoss"]
    )


def cash_limits(s):
    """Available paise after the allocation reserve and unspent daily loss cap."""
    cfg = s["config"]
    equity = s["equity"]
    opening = s.get("opening", equity)
    capacity = equity * cfg["allocation"] // 100
    reserve = equity - capacity
    daily = (opening * cfg["daily_bp"] - 1) // 10000 - max(0, opening - equity)
    return dict(
        reserve=reserve,
        deployable=max(0, min(capacity, s["cash"] - reserve)),
        riskBudget=max(0, min(equity * cfg["risk_bp"] // 10000, daily)),
    )


def buy_price(ask, slip_bp, tick):
    gross = ask + (ask * slip_bp + 9999) // 10000
    return (gross + tick - 1) // tick * tick


def sell_price(bid, slip_bp, tick):
    return max(tick, (bid * (10000 - slip_bp)) // 10000 // tick * tick)


def break_even(plan, qty, tick, venue, slip_bp):
    """Least tick-aligned bid covering the debit after adverse fill and sell charges."""
    # Fee steps need not leave proceeds monotonic. Each iteration skips only
    # prices that cannot cover even the fees already due at the lower bound.
    if qty <= 0 or tick <= 0 or not 0 <= slip_bp < 10000:
        raise ValueError("Invalid break-even inputs")
    debit = plan["required"]
    bid = plan["entry"]
    while True:
        fill = sell_price(bid, slip_bp, tick)
        charges = sum(intraday_charges(fill * qty, False, venue).values())
        if fill * qty >= debit + charges:
            return bid
        needed = (debit + charges + qty - 1) // qty
        fill_ticks = (needed + tick - 1) // tick
        bid = ((fill_ticks * 10000 + 9999 - slip_bp) // (10000 - slip_bp)) * tick


def affordable(cash, price, venue):
    """Whole shares that can settle the buy, before risk and book constraints."""
    if price <= 0 or cash < price or venue not in ("NSE", "BSE"):
        return 0
    lo, hi = 0, cash // price
    while lo < hi:
        q = (lo + hi + 1) // 2
        value = q * price
        if value + sum(intraday_charges(value, True, venue).values()) <= cash:
            lo = q
        else:
            hi = q - 1
    return lo


def cash_plan(s, price, qty, tick, venue):
    """Estimate the round trip at the adverse tick, with no assumption of a guaranteed stop."""
    cfg = s["config"]
    stop = price * (10000 - cfg["stop_bp"]) // 10000 // tick * tick
    target = (
        ((price * (10000 + cfg["target_bp"]) + 9999) // 10000 + tick - 1) // tick * tick
    )

    stopped = sell_price(stop, cfg["slip_bp"], tick)
    sold = sell_price(target, cfg["slip_bp"], tick)
    cost = sum(intraday_charges(price * qty, True, venue).values())
    exit_cost = sum(intraday_charges(stopped * qty, False, venue).values())
    target_cost = sum(intraday_charges(sold * qty, False, venue).values())
    loss = (price - stopped) * qty + cost + exit_cost
    reward = (sold - price) * qty - cost - target_cost
    return dict(
        policy=POLICY,
        entry=price,
        initialStop=stop,
        initialTarget=target,
        fees=cost,
        required=price * qty + cost,
        reservedExitFees=max(target_cost, exit_cost),
        targetFill=sold,
        targetExitFees=target_cost,
        stopFill=stopped,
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
    limits = cash_limits(s)
    lo, hi = 0, size(s, price)
    while lo < hi:
        q = (lo + hi + 1) // 2
        plan = cash_plan(s, price, q, tick, venue)
        if (
            plan["initialStop"] > 0
            and plan["required"] + plan["reservedExitFees"] <= limits["deployable"]
            and plan["plannedLoss"] <= limits["riskBudget"]
        ):
            lo = q
        else:
            hi = q - 1
    return lo
