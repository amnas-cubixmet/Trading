"""Chronological daily replay. All money in integer paise."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .risk import (
    adequate_reward,
    cash_plan,
    cash_size,
    check,
    fee,
    intraday_charges,
    size,
)

REPLAY_VERSION = "previous-volume.1"


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    capital: int = Field(10000, ge=100, le=10000000)
    strategy: Literal["Trend", "Breakout", "Reversion", "Momentum"] = "Trend"
    fast: int = Field(8, ge=2, le=50)
    slow: int = Field(21, ge=3, le=100)
    risk_bp: int = Field(25, ge=1, le=100)
    daily_bp: int = Field(100, ge=1, le=500)
    allocation: int = Field(25, ge=1, le=100)
    drawdown_pct: int = Field(10, ge=1, le=50)
    stop_bp: int = Field(200, ge=20, le=2000)
    target_bp: int = Field(400, ge=20, le=5000)
    fee_bp: int = Field(10, ge=0, le=100)
    slip_bp: int = Field(5, ge=0, le=100)
    limit_bp: int = Field(0, ge=0, le=500)

    @model_validator(mode="after")
    def validate_windows(self):
        if self.fast >= self.slow:
            raise ValueError("Fast window must be shorter")
        return self


def account(symbol, cfg, start=0):
    capital = cfg["capital"] * 100
    return dict(
        symbol=symbol,
        config=cfg,
        start=start,
        i=start,
        cash=capital,
        equity=capital,
        peak=capital,
        drawdown=0,
        maxDD=0,
        qty=0,
        cost=0,
        fees=0,
        turnover=0,
        orders=[],
        fills=[],
        curve=[],
        trades=[],
        pending=None,
        status="Paused",
        signal="Warm-up",
        exposed=0,
        pnl=0,
    )


def signal(rows, i, c, holding):
    b = rows[i]
    if b["slow"] is None:
        return "Warm-up"
    entry = b["fast"] > b["slow"]
    exit = b["fast"] < b["slow"]
    if c["strategy"] == "Breakout":
        entry = b["close"] > max(x["high"] for x in rows[i - c["slow"] + 1 : i])
        exit = b["close"] < b["fast"]
    if c["strategy"] == "Reversion":
        entry = b["rsi"] is not None and b["rsi"] < 30
        exit = b["rsi"] is not None and b["rsi"] > 55
    if c["strategy"] == "Momentum":
        entry = b["close"] > rows[i - c["fast"]]["close"] * 1.02
        exit = b["close"] < rows[i - c["fast"]]["close"]
    return ("Sell" if exit else "Hold") if holding else ("Buy" if entry else "Wait")


def submit(s, b, side, reason):
    order = dict(
        id=len(s["orders"]) + 1,
        time=b["time"],
        side=side,
        reason=reason,
        status="Submitted",
        history=["Created", "Validated", "Submitted"],
        limit=0,
    )
    if side == "Buy" and s["config"]["limit_bp"]:
        order["limit"] = b["close"] * (10000 - s["config"]["limit_bp"]) // 10000
    s["orders"].append(order)
    s["pending"] = order["id"]


def finish(s, status, reason):
    order = s["orders"][s["pending"] - 1]
    order.update(status=status, reason=reason)
    order["history"].append(status)
    s["pending"] = None


def execute(s, b, prev, base):
    order = s["orders"][s["pending"] - 1]
    c = s["config"]
    buy = order["side"] == "Buy"
    limit = order["limit"]
    if limit and b["low"] > limit:
        return finish(s, "Cancelled", "LIMIT_EXPIRED")
    slip = (base * c["slip_bp"] + 9999) // 10000
    price = min(base + slip, limit or base + slip) if buy else max(1, base - slip)
    tick = b.get("tick") or b.get("metadata", {}).get("tick") or 1
    price = (
        (price + tick - 1) // tick * tick if buy else max(tick, price // tick * tick)
    )
    if buy and limit:
        price = min(price, limit // tick * tick)
    if price <= 0:
        return finish(s, "Rejected", "INVALID PRICE")
    requested = size(s, price) if buy else s["qty"]
    if buy and b.get("classification") == "LIVE":
        requested = cash_size(s, price, tick, b["exchange"])
    if not buy and b.get("classification") == "LIVE":
        qty = min(requested, b["depth"])
    else:
        qty = min(
            requested,
            b.get("depth", requested),
            min(b["volume"], prev["volume"]) // 100,
        )
    reason = check(s, b, prev, price, requested) if buy else "REDUCE_ONLY"
    order.update(requested=requested, risk=reason)
    if reason not in ("APPROVED", "REDUCE_ONLY") or qty <= 0:
        return finish(
            s, "Rejected", reason if qty else ("SIZE" if not requested else "LIQUIDITY")
        )
    if buy and b.get("classification") == "LIVE":
        order["plan"] = cash_plan(s, price, qty, tick, b["exchange"])
        if order["plan"]["netReward"] <= 0:
            return finish(s, "Rejected", "COSTS")
        if not adequate_reward(order["plan"]):
            return finish(s, "Rejected", "LOW NET REWARD")
    order["history"].append("Risk Approved")
    amount = price * qty
    charges = (
        intraday_charges(amount, buy, b["exchange"])
        if b.get("classification") == "LIVE" or b.get("period")
        else dict(estimate=fee(amount, c))
    )
    charge = sum(charges.values())
    if buy and amount + charge > s["cash"]:
        return finish(s, "Rejected", "CASH")
    s["fees"] += charge
    s["turnover"] += amount
    if buy:
        s["cash"] -= amount + charge
        s["cost"] = amount + charge
        s["qty"] = qty
        s["entry"] = price
        s["stop"] = price * (10000 - c["stop_bp"]) // 10000
        s["stop"] = max(tick, s["stop"] // tick * tick)
        s["target"] = (price * (10000 + c["target_bp"]) + 9999) // 10000
        s["target"] = (s["target"] + tick - 1) // tick * tick
    else:
        s["cash"] += amount - charge
        basis = s["cost"] * qty // s["qty"]
        s["cost"] -= basis
        s["qty"] -= qty
        s["pnl"] += amount - charge - basis
        if not s["qty"]:
            s["trades"].append(s["pnl"])
            s["pnl"] = 0
    s["fills"].append(
        dict(
            id=order["id"],
            time=b["time"],
            side=order["side"],
            price=price,
            qty=qty,
            fee=charge,
            charges=charges,
            reason=order["reason"],
        )
    )
    if qty < requested:
        order["history"].append("Partially Filled")
        return finish(s, "Cancelled", "IOC_REMAINDER")
    finish(s, "Filled", order["reason"])


def advance(s, rows, decide=signal, rule=None):
    i = s["i"]
    if s["status"] in ("Fault", "Stopped", "Complete") or i >= len(rows):
        raise ValueError("Replay locked")
    b = rows[i]
    prev = rows[i - 1] if i else None
    held = s["qty"] > 0
    # Use the last completed bar as a liquidity proxy. At the opening print,
    # the current day's total volume is unknown. Never use it for sizing.
    execution = dict(b, volume=prev["volume"]) if prev else b
    if s["pending"]:
        execute(s, execution, prev, b["open"])
    elif held:
        if b["low"] <= s["stop"]:
            submit(s, b, "Sell", "STOP")
            execute(s, execution, prev, min(b["open"], s["stop"]))
        elif b["high"] >= s["target"]:
            submit(s, b, "Sell", "TARGET")
            execute(s, execution, prev, max(b["open"], s["target"]))
    s["exposed"] += int(held or s["qty"] > 0)
    s["equity"] = s["cash"] + s["qty"] * b["close"]
    s["peak"] = max(s["peak"], s["equity"])
    s["drawdown"] = 100 * (s["peak"] - s["equity"]) / s["peak"]
    s["maxDD"] = max(s["drawdown"], s["maxDD"])
    s["curve"].append(dict(time=b["time"], equity=s["equity"], drawdown=s["drawdown"]))
    s["signal"] = decide(rows, i, s["config"], s["qty"])
    s["i"] += 1
    if s["i"] == len(rows):
        s["status"] = "Complete"
    elif s["signal"] in ("Buy", "Sell"):
        submit(s, b, s["signal"], rule or s["config"]["strategy"])
    if (
        s["cash"] < 0
        or s["qty"] < 0
        or s["equity"]
        != s["config"]["capital"] * 100
        + sum(s["trades"])
        + s["pnl"]
        + s["qty"] * b["close"]
        - s["cost"]
    ):
        raise RuntimeError("Reconciliation failed")


def report(s, rows):
    gross = sum(x for x in s["trades"] if x > 0)
    loss = -sum(x for x in s["trades"] if x < 0)
    n = len(s["trades"])
    net = s["equity"] - 100 * s["config"]["capital"]
    return dict(
        net=net,
        gross=net + s["fees"],
        fees=s["fees"],
        netPct=net / s["config"]["capital"],
        maxDD=s["maxDD"],
        closed=n,
        winRate=100 * sum(x > 0 for x in s["trades"]) / n if n else None,
        profitFactor=gross / loss if loss else None,
        benchmark=100 * (rows[s["i"] - 1]["close"] / rows[s["start"]]["open"] - 1)
        if s["curve"]
        else None,
        exposure=100 * s["exposed"] / max(1, len(s["curve"])),
        rejected=sum(o["status"] == "Rejected" for o in s["orders"]),
        turnover=s["turnover"],
    )


def run(symbol, cfg, rows, start=0):
    s = account(symbol, cfg, start)
    while s["i"] < len(rows):
        advance(s, rows)
    return s
