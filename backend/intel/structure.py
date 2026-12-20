"""Confirmed daily swings and price zones. No inferred orders or volume at price."""


def study(rows, tick):
    if type(tick) is not int or tick <= 0 or len(rows) < 26:
        return None
    bars = rows[-80:]
    last = bars[-1]
    result = dict(day=last["time"], swings=[], breaks=[])
    for field, label, extreme in (("low", "Demand", min), ("high", "Supply", max)):
        pivots = []
        for i in range(2, len(bars) - 2):
            prices = [r[field] for r in bars[i - 2 : i + 3]]
            if prices[2] == extreme(prices) and prices.count(prices[2]) == 1:
                pivots.append(i)
        if not pivots:
            continue
        i = pivots[-1]
        pivot = bars[i]
        lo, hi = sorted([pivot[field], extreme(pivot["open"], pivot["close"])])
        if lo % tick or hi % tick:
            continue
        broken = any(
            r["close"] < lo if field == "low" else r["close"] > hi
            for r in bars[i + 1 :]
        )
        points = [dict(time=bars[j]["time"], price=bars[j][field]) for j in pivots[-2:]]
        if any(p["price"] % tick for p in points):
            points = []
        result["swings"].append(
            dict(
                name=label,
                low=lo,
                high=hi,
                active=not broken and lo < hi,
                confirmed=bars[i + 2]["time"],
                pivot=pivot["time"],
                points=points if len(points) == 2 else [],
            )
        )

    # Test the most recent prior breakout against only its own preceding range.
    for direction in (1, -1):
        field = "high" if direction == 1 else "low"
        for i in range(len(bars) - 1, len(bars) - 7, -1):
            level = direction * max(direction * r[field] for r in bars[i - 20 : i])
            if direction * (bars[i]["close"] - level) <= 0:
                continue
            if level % tick:
                break
            after = bars[i + 1 :]
            failed = next(
                (r for r in after if direction * (r["close"] - level) < 0), None
            )
            retest = next(
                (
                    r
                    for r in after
                    if r["low"] <= level <= r["high"]
                    and direction * (r["close"] - level) > 0
                ),
                None,
            )
            event = failed or retest or bars[i]
            result["breaks"].append(
                dict(
                    direction="Above" if direction == 1 else "Below",
                    level=level,
                    origin=bars[i]["time"],
                    observed=event["time"],
                    status="Failed" if failed else "Retested" if retest else "Breakout",
                )
            )
            break
    return result
