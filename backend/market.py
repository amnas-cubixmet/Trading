import csv
import io
import math
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal


def parse(raw):
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
    if reader.fieldnames is None:
        raise ValueError("Missing header")
    reader.fieldnames = [k.strip().lower() for k in reader.fieldnames]
    if sorted(reader.fieldnames) != sorted(["date", "open", "high", "low", "close", "volume"]):
        raise ValueError("Use date,open,high,low,close,volume")
    out = []
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    for row in reader:
        d = date.fromisoformat(row["date"])
        if d >= today or d.year < 1970 or d.weekday() > 4 or None in row:
            raise ValueError("Expected completed weekdays only")
        prices = [Decimal(row[k]) for k in ("open", "high", "low", "close")]
        if any(
            not p.is_finite()
            or not Decimal("0.10") <= p <= 1000000
            or p.as_tuple().exponent < -2
            for p in prices
        ):
            raise ValueError("Invalid price or precision")
        o, h, l, c = [int(p * 100) for p in prices]
        v = int(row["volume"])
        if not (l <= min(o, c) <= max(o, c) <= h and 0 <= v <= 10**12):
            raise ValueError("Invalid OHLCV")
        bar = dict(time=d.isoformat(), open=o, high=h, low=l, close=c, volume=v)
        if out and out[-1] == bar:
            continue
        if out and out[-1]["time"] >= bar["time"]:
            raise ValueError("Conflicting or unordered dates")
        out.append(bar)
        if len(out) > 5000:
            raise ValueError("Maximum 5000 daily bars")
    if len(out) < 40:
        raise ValueError("Minimum 40 daily bars")
    return out


def sample(seed):
    r = random.Random(seed)
    d = date(2024, 1, 1)
    price = 13000 * seed
    bars = []
    while len(bars) < 320:
        if d.weekday() < 5:
            o = price + r.randint(-70, 70)
            price = o + int(90 * math.sin(len(bars) / 9 + seed)) + r.randint(-165, 175)
            bars.append(
                dict(
                    time=str(d),
                    open=o,
                    high=max(o, price) + r.randint(12, 120),
                    low=min(o, price) - r.randint(12, 120),
                    close=price,
                    volume=r.randint(15000, 140000),
                )
            )
        d += timedelta(days=1)
    return bars


def features(bars, fast, slow):
    closes = []
    total = [0]
    result = []
    for b in bars:
        p = b["close"]
        closes.append(p)
        total.append(total[-1] + p)

        def sma(n):
            return (total[-1] - total[-1 - n]) / n if len(closes) >= n else None

        diffs = (
            [y - x for x, y in zip(closes[-15:], closes[-14:])]
            if len(closes) >= 15
            else []
        )
        movement = sum(map(abs, diffs))
        rsi = (
            round(100 * sum(max(0, d) for d in diffs) / movement, 2)
            if movement
            else None
        )
        result.append(dict(**b, fast=sma(fast), slow=sma(slow), rsi=rsi))
    return result
