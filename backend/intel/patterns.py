"""Close-confirmed research events. Detector inputs end at the detection session."""

from collections import defaultdict
from statistics import mean

NAMES = {
    "double_top": "Double top",
    "double_bottom": "Double bottom",
    "triple_top": "Triple top",
    "triple_bottom": "Triple bottom",
    "head_shoulders": "Head and shoulders",
    "inverse_head_shoulders": "Inverse head and shoulders",
    "ascending_triangle": "Ascending triangle",
    "descending_triangle": "Descending triangle",
    "symmetrical_triangle": "Symmetrical triangle",
    "bull_flag": "Bull flag",
    "bear_flag": "Bear flag",
    "bull_pennant": "Bullish pennant",
    "bear_pennant": "Bearish pennant",
    "rising_wedge": "Rising wedge",
    "falling_wedge": "Falling wedge",
    "cup_handle": "Cup and handle",
    "rectangle": "Rectangle",
    "rounding_bottom": "Rounding bottom",
    "rounding_top": "Rounding top",
    "bull_engulf": "Bullish engulfing",
    "bear_engulf": "Bearish engulfing",
    "hammer": "Hammer",
    "shooting_star": "Shooting star",
    "morning_star": "Morning star",
    "evening_star": "Evening star",
}
CANDLES = set(list(NAMES)[-6:])
VERSION = "geometry.1"


def detect(rows, tick):
    """All prices are paise. Pattern levels use the available directory tick."""
    if len(rows) < 31 or type(tick) is not int or tick <= 0:
        return []
    data = rows[-31:]
    if any(b["volume"] <= 0 for b in data):
        return []
    last = data[-1]
    close = last["close"]
    hits = []

    def emit(code, direction, length, level, limit):
        section = data[-length:]

        def snap(p, up):
            return int(-(-p // tick) if up else p // tick) * tick

        trigger = snap(level, direction > 0)
        invalid = snap(limit, direction < 0)
        if invalid <= 0 or direction * (trigger - invalid) <= 0:
            return
        hits.append(
            dict(
                id=code,
                name=NAMES[code],
                version=VERSION,
                category="Candle" if code in CANDLES else "Structure",
                direction="Bullish" if direction > 0 else "Bearish",
                start=section[0]["time"],
                end=last["time"],
                exchangeTime=last["exchangeTime"],
                received=last["received"],
                sessions=length,
                breakout=trigger,
                invalidation=invalid,
                low=snap(min(x["low"] for x in section), False),
                high=snap(max(x["high"] for x in section), True),
                volume=last["volume"],
                relativeVolume=round(
                    last["volume"] / mean(x["volume"] for x in data[-21:-1]), 3
                ),
            )
        )

    a, b, c = data[-3:]

    def body(x):
        return x["close"] - x["open"]

    def width(x):
        return x["high"] - x["low"]

    # A preceding directional move is mandatory for reversal candles.
    for d in (1, -1):
        if d * (b["close"] - data[-6]["close"]) < 0:
            main = (
                min(close, c["open"]) - c["low"]
                if d > 0
                else c["high"] - max(close, c["open"])
            )
            size = abs(body(c))
            if size and main >= 2 * size and width(c) - main - size <= size / 2:
                emit(
                    "hammer" if d > 0 else "shooting_star",
                    d,
                    1,
                    c["high" if d > 0 else "low"],
                    c["low" if d > 0 else "high"],
                )
        if (
            d * (a["close"] - data[-7]["close"]) < 0
            and d * body(b) < 0 < d * body(c)
            and d * (c["open"] - b["close"]) <= 0
            and d * (close - b["open"]) >= 0
            and abs(body(c)) > abs(body(b))
        ):
            emit(
                "bull_engulf" if d > 0 else "bear_engulf",
                d,
                2,
                b["open"],
                min(b["low"], c["low"]) if d > 0 else max(b["high"], c["high"]),
            )
        if (
            d * (data[-4]["close"] - data[-8]["close"]) < 0
            and d * body(a) < 0 < d * body(c)
            and abs(body(a)) >= 0.6 * width(a)
            and abs(body(b)) <= abs(body(a)) * 0.3
            and d * (b["open"] - a["close"]) <= 0
            and d * (close - (a["open"] + a["close"]) / 2) > 0
        ):
            emit(
                "morning_star" if d > 0 else "evening_star",
                d,
                3,
                (a["open"] + a["close"]) / 2,
                min(x["low"] for x in (a, b, c))
                if d > 0
                else max(x["high"] for x in (a, b, c)),
            )

    # Extremum sequence on the prior 20 closes. Symmetric transformation
    # allows exactly the same distance and separation tests in both directions.
    prior = data[-21:-1]
    prices = [x["close"] for x in prior]
    tol = mean(prices) * 0.012
    for d in (-1, 1):
        z = [-d * x for x in prices]
        pivots = [
            i
            for i in range(2, 18)
            if z[i] > max(z[i - 2 : i]) and z[i] >= max(z[i + 1 : i + 3])
        ]
        if (
            len(pivots) in (2, 3)
            and min(j - i for i, j in zip(pivots, pivots[1:])) >= 4
        ):
            peaks = [z[i] for i in pivots]
            troughs = [min(z[i + 1 : j]) for i, j in zip(pivots, pivots[1:])]
            neckline = min(troughs)
            if (
                min(peaks) - max(troughs) > 2 * tol
                and abs(peaks[0] - peaks[-1]) <= tol
                and z[-1] >= neckline > -d * close
                and min(z[pivots[-1] :]) >= neckline
            ):
                side = "bottom" if d > 0 else "top"
                if max(peaks) - min(peaks) <= tol:
                    emit(
                        ("double_" if len(peaks) == 2 else "triple_") + side,
                        d,
                        21,
                        -d * neckline,
                        -d * max(peaks),
                    )
                elif (
                    len(peaks) == 3
                    and peaks[1] > max(peaks[0], peaks[-1]) + 2 * tol
                    and abs(troughs[0] - troughs[1]) <= tol
                ):
                    emit(
                        "inverse_head_shoulders" if d > 0 else "head_shoulders",
                        d,
                        21,
                        -d * neckline,
                        -d * peaks[-1],
                    )
        # Rounded base or dome: five successive block means plus a rim break.
        means = [mean(z[i : i + 4]) for i in range(0, 20, 4)]
        if (
            means[0] < means[1] < means[2] > means[3] > means[4]
            and abs(means[0] - means[-1]) <= tol
            and means[2] - max(means[0], means[-1]) > 3 * tol
            and -d * close < min(z)
        ):
            emit(
                "rounding_bottom" if d > 0 else "rounding_top",
                d,
                21,
                -d * min(z),
                -d * max(z),
            )

    cup = [x["close"] for x in data[-26:-6]]
    handle = [x["close"] for x in data[-6:-1]]
    rim = max(cup)
    depth = rim - min(cup)
    if (
        depth > 0.05 * rim
        and min(cup[0], cup[-1]) >= rim - tol
        and mean(cup[7:13]) < rim - 0.7 * depth
        and min(handle) > rim - 0.5 * depth
        and min(handle) < rim - tol
        and max(handle) <= rim
        and close > rim
    ):
        emit("cup_handle", 1, 26, rim, min(handle))

    # Three non-overlapping, five-session ranges form an envelope.
    base = data[-16:-1]
    highs = [max(x["high"] for x in base[i : i + 5]) for i in (0, 5, 10)]
    lows = [min(x["low"] for x in base[i : i + 5]) for i in (0, 5, 10)]

    def slope(values):
        if max(values) - min(values) <= tol * 0.6:
            return 0
        if min(values[1] - values[0], values[2] - values[1]) > tol * 0.5:
            return 1
        if max(values[1] - values[0], values[2] - values[1]) < -tol * 0.5:
            return -1

    upper, lower = slope(highs), slope(lows)
    h, floor_price = highs[-1], lows[-1]
    direction = 1 if close > h else -1 if close < floor_price else 0
    if not direction or h - floor_price < tol:
        return hits
    level, limit = (h, floor_price) if direction > 0 else (floor_price, h)
    ratio = (h - floor_price) / (highs[0] - lows[0]) if highs[0] > lows[0] else 0
    shape = {
        (0, 1): "ascending_triangle",
        (-1, 0): "descending_triangle",
        (-1, 1): "symmetrical_triangle",
        (1, 1): "rising_wedge",
        (-1, -1): "falling_wedge",
    }.get((upper, lower))
    if shape and 0 < ratio < 0.8 and (upper != lower or direction == -upper):
        emit(shape, direction, 16, level, limit)
    if upper == lower == 0 and 0.8 < ratio < 1.2 and h - floor_price > 2 * tol:
        emit("rectangle", direction, 16, level, limit)
    pole = direction * (data[-17]["close"] - data[-22]["close"])
    if pole > 5 * tol and max(highs) - min(lows) < 0.75 * pole:
        prefix = "bull_" if direction == 1 else "bear_"
        if upper == lower == -direction and 0.8 <= ratio <= 1.2:
            emit(prefix + "flag", direction, 22, level, limit)
        if (upper, lower) == (-1, 1) and 0 < ratio < 0.75:
            emit(prefix + "pennant", direction, 22, level, limit)
    return hits


def study(rows, tick):
    """Only this retrospective stage joins a subsequent realised return."""
    events = []
    returns = defaultdict(list)
    for i in range(30, len(rows)):
        for event in detect(rows[i - 30 : i + 1], tick):
            past = returns[event["id"]]
            event.update(previous=len(past), after5=None, after20=None)
            for horizon in (5, 20):
                if i + horizon < len(rows):
                    event["after" + str(horizon)] = round(
                        100 * (rows[i + horizon]["close"] / rows[i]["close"] - 1), 3
                    )
            past.append(event)
            events.append(event)
    stats = []
    for code, items in returns.items():
        completed = [e["after5"] for e in items if e["after5"] is not None]
        stats.append(
            dict(
                name=NAMES[code],
                occurrences=len(items),
                completed=len(completed),
                average5=round(mean(completed), 3) if completed else None,
            )
        )
    return dict(
        events=events[::-1], statistics=stats, through=rows[-1]["time"], version=VERSION
    )
