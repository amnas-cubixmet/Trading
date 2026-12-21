"""Pure, read-only minute research. No transport, account mutation or order access."""

from datetime import datetime
from math import isfinite

import numpy as np

from .engine import Config
from .lab.models import REGISTRY, predict, samples
from .provider import IST
from .risk import adequate_reward, affordable, buy_price, cash_plan, cash_size, check
from .technical import indicators

VERSION = "trend-8-21.v2"
MIN_BARS = 35
MAX_AGE = 90 * 60
TRAIL_BP = 150
ACTIONS = frozenset(
    ["BUY", "SELL", "HOLD", "WAIT", "REJECT", "EXIT", "NO VALID SIGNAL"]
)


def approved(s):
    return (
        s["config"] == Config(capital=s["config"]["capital"]).model_dump()
        and s.get("version") == VERSION
    )


def analysis(bars):
    if len(bars) < MIN_BARS:
        return {}
    latest = bars[-1]
    x, y = samples(bars[-120:])
    estimates = {
        name: round(float(predict(fn, x[:-1], y, x[-1:])[0]) * 10000, 4)
        for name, (fn, _) in REGISTRY.items()
    }
    if not all(isfinite(v) for v in estimates.values()):
        return {}
    tech = indicators(bars)
    momentum = 10000 * (latest["close"] / bars[-6]["close"] - 1)
    spread = 10000 * (latest["fast"] / latest["slow"] - 1)
    volatility = 10000 * float(np.std(y[-20:]))
    votes = [estimates["Ridge"], estimates["Neighbours"]]
    disagreement = min(votes) < 0 < max(votes)
    # The models may veto a setup. A prediction alone can never create one.
    score = momentum + spread - volatility + 5 * min(tech["Rel. volume"] or 0, 3)
    return dict(
        bar=latest["minute"],
        close=latest["close"],
        volume=latest["volume"],
        fast=latest["fast"],
        slow=latest["slow"],
        momentumBP=round(momentum, 3),
        volatilityBP=round(volatility, 3),
        relativeVolume=tech["Rel. volume"],
        rsi=tech["RSI 14"],
        regime=tech["Regime"],
        models=estimates,
        disagreement=disagreement,
        baseScore=round(score, 3),
    )


def book(q):
    if not q or not q.get("depth") or not q.get("volume") or q["volume"] <= 0:
        return False
    d = q["depth"][0]
    return (
        0 < d["bid"] <= d["ask"]
        and min(d["bidQty"], d["askQty"]) > 0
        and d["bid"] <= q["ltp"] * 1.005
        and d["ask"] >= q["ltp"] * 0.995
    )


def rank(item, q, bars, evidence, status, s):
    result = dict(
        key=item["key"],
        name=item.get("symbol", item["key"]),
        version=VERSION,
        timestamp=q["ltt"] if q else None,
        received=q.get("received") if q else None,
        price=q["ltp"] if q else None,
        source="Upstox",
        freshness=status,
        evidence=evidence,
        bars=len(bars),
        score=None,
        eligible=False,
        action="WAIT",
        risk="BLOCKED",
    )

    def block(reason, action="REJECT"):
        return dict(result, reason=reason, action=action)

    if status != "LIVE" or not q:
        return block(status)
    if type(q.get("tick")) is not int or q["tick"] <= 0:
        return block("MISSING TICK")
    if not book(q):
        return block("MISSING BOOK")
    d = q["depth"][0]
    width = 10000 * (d["ask"] / d["bid"] - 1)
    result.update(
        spreadBP=round(width, 2), bid=d["bid"], ask=d["ask"], depth=d["askQty"]
    )
    tick = q["tick"]
    base = round(d["ask"] * 100)
    if s:
        price = buy_price(base, s["config"]["slip_bp"], tick)
        result.update(
            maxAffordable=affordable(s["cash"], price, q["exchange"]), entry=price
        )
    if width > 30:
        return block("WIDE SPREAD")
    if not evidence or len(bars) < MIN_BARS:
        return block("WARM-UP", "WAIT")
    minute = int(q["ltt"] // 60) * 60
    if evidence["bar"] != minute - 60:
        return block("MISSING MINUTE")
    result["score"] = round(evidence["baseScore"] - width, 2)
    if evidence["volatilityBP"] > 100:
        return block("ABNORMAL VOLATILITY")
    if evidence["volume"] < 100 or (evidence["relativeVolume"] or 0) < 0.25:
        return block("LOW LIQUIDITY")
    if (
        evidence["fast"] <= evidence["slow"]
        or evidence["momentumBP"] <= 0
        or result["score"] <= 0
    ):
        return block("TREND NOT CONFIRMED", "NO VALID SIGNAL")
    if (
        evidence["disagreement"]
        or max(evidence["models"][m] for m in ("Ridge", "Neighbours")) <= 0
    ):
        return block("MODEL DISAGREEMENT OR WEAK FORECAST", "NO VALID SIGNAL")
    if not s:
        return block("PAPER DISABLED", "WAIT")
    if s["qty"]:
        return block("POSITION LIMIT", "WAIT")
    if not approved(s):
        return block("STRATEGY NOT APPROVED")
    clock = datetime.fromtimestamp(q["ltt"], IST)
    if not 555 <= clock.hour * 60 + clock.minute < 920:
        return block("ENTRY WINDOW CLOSED")
    if s.get("entryMinute", 0) >= minute - 60 or s.get("exitMinute", 0) >= minute:
        return block("COOLDOWN", "WAIT")
    if q["ltt"] <= s.get("last", 0):
        return block("DUPLICATE")
    if not result["maxAffordable"]:
        return block("UNAFFORDABLE INCLUDING FEES")
    requested = cash_size(s, price, tick, q["exchange"])
    if not requested:
        return block("OVER CASH OR STOP RISK LIMIT")
    qty = min(requested, d["askQty"], d["bidQty"], evidence["volume"] // 100)
    plan = cash_plan(s, price, qty, tick, q["exchange"])
    result.update(
        **plan,
        qty=qty,
        zone=[base, price],
        expires=min(
            q["ltt"] + min(3, item.get("freshnessMs", 3000) / 1000), minute + 60
        ),
        maxHoldingMinutes=MAX_AGE // 60,
        trailingBP=TRAIL_BP,
        invalidation="Stop, trailing drawdown, trend reversal, liquidity loss, time or risk limit",
        risks="Adverse gap, slippage, liquidity and quote loss",
    )
    bar = dict(
        time=clock.isoformat(),
        minute=minute,
        open=round(q["ltp"] * 100),
        volume=evidence["volume"],
        classification="LIVE",
        tick=tick,
        exchange=q["exchange"],
    )
    verdict = check(s, bar, bars[-1], price, requested)
    if verdict != "APPROVED" or qty < 1:
        return block(verdict if verdict != "APPROVED" else "SIZE")
    if plan["netReward"] <= 0:
        return block("COSTS")
    if not adequate_reward(plan):
        return block("LOW NET REWARD")
    # Reward retention discounts the technical score for round-trip friction.
    result["budgetScore"] = round(
        result["score"]
        * plan["netReward"]
        / plan["grossTarget"]
        * min(1, plan["netReward"] / (2 * plan["plannedLoss"])),
        6,
    )
    return dict(
        result, risk="PRECHECK PASSED", reason="AWAITING FRESH QUOTE", eligible=True
    )


def exit_rule(s, q, bars):
    """A triggered protective reduction stays pending across a partial fill."""
    clock = datetime.fromtimestamp(q["ltt"], IST)
    mark = round(q["ltp"] * 100)
    s["highWater"] = max(s.get("highWater", s["entry"]), mark)
    s["trailing"] = s["highWater"] * (10000 - TRAIL_BP) // 10000
    tick = q.get("tick") or 1
    s["trailing"] = s["trailing"] // tick * tick
    if s.get("reduce"):
        return s["reduce"]
    if mark <= s["stop"]:
        return "STOP LOSS"
    if mark >= s["target"]:
        return "TARGET"
    if mark <= s["trailing"]:
        return "TRAILING STOP"
    if clock.hour * 60 + clock.minute >= 925:
        return "SESSION CLOSE"
    if q["ltt"] - s.get("opened", s.get("entryMinute", 0)) >= MAX_AGE:
        return "MAX HOLD"
    if not approved(s):
        return "STRATEGY INVALID"
    if (
        s["drawdown"] >= s["config"]["drawdown_pct"]
        or (s["opening"] - s["equity"]) * 10000
        >= s["opening"] * s["config"]["daily_bp"]
    ):
        return "RISK LIMIT"
    level = q["depth"][0]
    if level["ask"] > level["bid"] * 1.003 or level["bidQty"] < s["qty"]:
        return "LIQUIDITY"
    if bars:
        b = bars[-1]
        if (
            b["high"] - b["low"] > b["close"] * 0.03
            or abs(mark - b["close"]) > b["close"] * 0.03
        ):
            return "VOLATILITY"
        if b["volume"] < 100:
            return "LIQUIDITY"
        if b.get("slow") and b["fast"] < b["slow"]:
            return "TREND REVERSAL"
    return None
