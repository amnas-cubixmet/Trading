"""Private, read-only comparisons over data already screened by the minute engine."""

from datetime import datetime

from . import risk
from .engine import Config, account
from .selection import VERSION, approved

EMPTY = "NO SUITABLE OPPORTUNITY FOR CURRENT BUDGET."
GAP_BP = 200
PRESETS = (100, 500, 600, 1000, 5000, 10000)


def preview_account(paper, capital, stamp):
    """A comparison can never reset or recapitalise the existing account."""
    if paper and capital == paper["config"]["capital"]:
        s = dict(paper)
        scope = "Account"
    else:
        s = account("", Config(capital=capital).model_dump())
        s.update(status="Paper", version=VERSION)
        scope = "Comparison only" if paper else "Before arming"
    day = str(datetime.fromtimestamp(stamp, risk.IST).date())
    if s.get("day") != day:
        s.update(day=day, opening=s["equity"])
    return s, scope


def detail(s, row, qty):
    """All amounts and bid/ask prices in paise. No probability assumption."""
    price, tick, venue = row["entry"], row["tick"], row["exchange"]
    plan = risk.cash_plan(s, price, qty, tick, venue)
    slip = s["config"]["slip_bp"]
    gap = max(tick, plan["initialStop"] * (10000 - GAP_BP) // 10000 // tick * tick)
    stressed = risk.sell_price(gap, 2 * slip, tick)
    loss = (
        plan["required"]
        - qty * stressed
        + sum(risk.intraday_charges(qty * stressed, False, venue).values())
    )
    buy = risk.intraday_charges(price * qty, True, venue)
    sell = risk.intraday_charges(plan["targetFill"] * qty, False, venue)
    return dict(
        **plan,
        key=row["key"],
        name=row["name"],
        exchange=venue,
        qty=qty,
        ask=row["ask"],
        bid=row["bid"],
        breakEven=risk.break_even(plan, qty, tick, venue, slip),
        gross=(plan["targetFill"] - price) * qty,
        gapFill=stressed,
        gapLoss=loss,
        slippage=(price - row["ask"] + plan["initialTarget"] - plan["targetFill"])
        * qty,
        buyCharges=buy,
        targetCharges=sell,
    )


def basket(s, legs, limits):
    def total(key):
        return sum(p[key] for p in legs)

    debit = total("required")
    loss = total("plannedLoss")
    net = total("netReward")
    if (
        debit + total("reservedExitFees") > limits["deployable"]
        or loss > limits["riskBudget"]
        or any(not risk.adequate_reward(p) for p in legs)
    ):
        return None
    return dict(
        legs=legs,
        count=len(legs),
        shares=total("qty"),
        required=debit,
        remaining=s["cash"] - debit,
        utilisation=100 * debit / s["equity"],
        largestWeight=100 * max(p["required"] for p in legs) / debit,
        gross=total("gross"),
        costs=total("fees") + total("targetExitFees"),
        netReward=net,
        plannedLoss=loss,
        gapLoss=total("gapLoss"),
        rewardRisk=round(net / loss, 3),
    )


def allocations(s, rows, limits):
    """Preserve rank subject to fitting distinct issuers, then share remaining stop risk."""
    issuers = set()
    pool = []
    for row in rows:
        if not row["eligible"] or row["isin"] in issuers:
            continue
        issuers.add(row["isin"])
        # A whole share may fail solely because of component rounding. Look
        # for a viable minimum lot, retaining the independently checked size.
        for n in range(1, min(row["qty"], 32) + 1):
            leg = risk.cash_plan(s, row["entry"], n, row["tick"], row["exchange"])
            if risk.adequate_reward(leg):
                break
        else:
            n = row["qty"]
            leg = risk.cash_plan(s, row["entry"], n, row["tick"], row["exchange"])
        pool.append((row, n, leg["plannedLoss"]))
    results = []
    for count in range(1, len(pool) + 1):
        remaining = limits["riskBudget"]
        chosen = []
        for i, (row, minimum, loss) in enumerate(pool):
            needed = count - len(chosen) - 1
            others = sorted(e[2] for e in pool[i + 1 :])
            if len(others) >= needed and loss + sum(others[:needed]) <= remaining:
                chosen.append((row, minimum, loss))
                remaining -= loss
                if len(chosen) == count:
                    break
        if len(chosen) < count:
            break
        legs = []
        # Water-fill by stop risk. Reserve every other leg's minimum first.
        chosen.sort(key=lambda item: item[0]["plannedLoss"] - item[2])
        for i, (row, minimum, loss) in enumerate(chosen):
            cap = loss + remaining // (count - i)
            lo, hi = minimum, row["qty"]
            while lo < hi:
                mid = (lo + hi + 1) // 2
                plan = risk.cash_plan(
                    s, row["entry"], mid, row["tick"], row["exchange"]
                )
                if plan["plannedLoss"] <= cap:
                    lo = mid
                else:
                    hi = mid - 1
            leg = detail(s, row, lo)
            if not risk.adequate_reward(leg):
                leg = detail(s, row, minimum)
            remaining -= leg["plannedLoss"] - loss
            legs.append(leg)
        candidate = basket(s, legs, limits)
        if candidate:
            results.append(candidate)
    return results


def closed_results(s):
    """Exclude still-open trades and executions under earlier guard schedules."""
    policies = [
        s["orders"][f["id"] - 1].get("plan", {}).get("policy")
        for f in s["fills"]
        if f["side"] == "Buy"
    ]
    return [pnl for pnl, policy in zip(s["trades"], policies) if policy == risk.POLICY]


def compare(s, scope, rows, items, quotes, ready, stamp, blocked):
    limits = risk.cash_limits(s)
    if s["qty"]:
        limits.update(deployable=0, riskBudget=0, reserve=None)
    realized = closed_results(s) if approved(s) else []
    plan = dict(
        version=VERSION,
        policy=risk.POLICY,
        scope=scope,
        capital=s["config"]["capital"],
        cash=s["cash"],
        **limits,
        minReward=risk.MIN_REWARD_BP / 10000,
        gapBP=GAP_BP,
        closed=len(realized),
        expectancy=round(sum(realized) / len(realized)) if realized else None,
        expires=None,
        rows=[],
        comparisons=[],
        reason=EMPTY,
        provider="Upstox",
        status="DATA UNAVAILABLE",
    )
    if not ready or not rows or not all(r["freshness"] == "LIVE" for r in rows):
        return plan
    clocks = {int(r["timestamp"] // 60) for r in rows}
    if len(clocks) != 1:
        return dict(plan, status="ALIGNING MINUTES")
    by_key = {i["key"]: i for i in items}
    expiry = min(
        min(
            r["timestamp"] + min(3, by_key[r["key"]].get("freshnessMs", 3000) / 1000),
            int(r["timestamp"] // 60) * 60 + 60,
        )
        for r in rows
    )
    if stamp >= expiry:
        return dict(plan, status="STALE")
    plan.update(status="LIVE", expires=expiry)
    for r in rows:
        key = r["key"]
        meta = by_key[key]
        q = quotes[key]
        d = q["depth"][0]
        identity = meta.get("isin")
        if (
            q.get("provider") != "Upstox"
            or q.get("stream") is not True
            or not 0 < q["ltt"] <= q["received"] <= stamp
            or q["exchange"] != meta["exchange"]
            or q["key"] != key
            or not identity
            or meta["exchange"] not in ("NSE", "BSE")
            or key != meta["exchange"] + "_EQ|" + identity
            or q.get("isin") != identity
            or q.get("kind") != "EQ"
            or meta.get("kind") != "EQ"
            or q.get("tick") != meta.get("tick")
            or not q.get("tick")
        ):
            return dict(plan, status="UNVERIFIED INSTRUMENT", rows=[], expires=None)
        eligible = r["eligible"] and not blocked and not s["qty"]
        plan["rows"].append(
            dict(
                key=key,
                name=r["name"],
                isin=identity,
                exchange=meta["exchange"],
                tick=q["tick"],
                timestamp=q["ltt"],
                received=q["received"],
                price=round(q["ltp"] * 100),
                ask=round(d["ask"] * 100),
                bid=round(d["bid"] * 100),
                depth=min(d["askQty"], d["bidQty"]),
                maxAffordable=r.get("maxAffordable", 0),
                entry=r.get("entry"),
                eligible=eligible,
                reason=blocked or ("POSITION LIMIT" if s["qty"] else r["reason"]),
                qty=r.get("qty", 0) if eligible else 0,
                plannedLoss=r.get("plannedLoss"),
                score=r.get("budgetScore") if eligible else None,
                technical=r["score"],
            )
        )
    if not blocked and not s["qty"]:
        plan["comparisons"] = allocations(s, plan["rows"], limits)
    if plan["comparisons"]:
        plan["reason"] = None
    return plan


def historical(dataset, capital):
    """Daily capital sensitivity only. Never a fallback for live discovery."""
    from . import provider, stocks
    from .intel.experiments import simulate, triggers
    from .lab.agents import quality

    digest, bars = stocks.read(dataset)
    last = bars[-1]
    if (
        len(bars) < 180
        or any(quality(bars).values())
        or last["time"] >= str(provider.now().date())
        or last["exchange"] not in ("NSE", "BSE")
        or not (last.get("metadata") or {}).get("tick")
        or not last["instrument"].startswith(last["exchange"] + "_EQ|")
    ):
        raise ValueError(
            "Need 180 complete verified daily equity sessions with tick metadata"
        )
    signals = [triggers(bars, i, {}) for i in range(len(bars))]
    start = len(bars) * 4 // 5
    trials = []
    for amount in sorted(set((*PRESETS, capital))):
        result = simulate(bars, signals, "Trend", 5, start, len(bars), capital=amount)
        trials.append(
            dict(
                capital=amount,
                **{
                    k: result[k]
                    for k in (
                        "closed",
                        "fees",
                        "rejected",
                        "net",
                        "netPct",
                        "maxDD",
                        "expectancy",
                        "open",
                    )
                },
            )
        )
    return dict(
        classification="HISTORICAL",
        digest=digest,
        key=last["instrument"],
        provider=last["provider"],
        first=bars[start]["time"],
        last=last["time"],
        received=last["received"],
        version="daily-hold.1",
        trials=trials,
    )
