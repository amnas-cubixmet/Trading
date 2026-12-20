"""Prospective scoring of frozen daily outlooks. No fitting and no orders."""

import json
from contextlib import closing
from datetime import datetime, timedelta
from statistics import mean

from .. import outlook, provider, store


def clock(stamp):
    t = datetime.fromisoformat(stamp)
    if t.tzinfo is None:
        raise ValueError("Missing time zone")
    return t.astimezone(provider.IST)


def match(a, original, later, calendar, now):
    """Require agreement with the venue benchmark on the first subsequent session."""
    day = original[-1]["time"]
    if (
        a["day"] != day
        or a["key"] != original[-1]["instrument"]
        or a["source"] != original[-1]["provider"]
        or not a["forecast"]["ranges"]
        or a["issues"]
        or a["last"]["close"] != original[-1]["close"]
        or day not in calendar
    ):
        return None
    target = min((d for d in calendar if d > day), default=None)
    if not target or not day < target < str(now.date()):
        return None
    opened = clock(target + "T09:15:00+05:30")
    created = clock(a["created"])
    if not clock(
        original[-1]["received"]
    ) <= created < opened or opened - created > timedelta(days=5):
        return None
    positions = {r["time"]: i for i, r in enumerate(later)}
    i = positions.get(day, -1)
    if i < 20 or i + 1 >= len(later) or later[i + 1]["time"] != target:
        return None
    b = later[i + 1]
    if (
        b["instrument"] != a["key"]
        or b["exchange"] != a["exchange"]
        or b["provider"] != a["source"]
        or b["volume"] <= 0
        or b["close"] <= 0
        or clock(b["exchangeTime"]).date() != opened.date()
        or not opened + timedelta(hours=6, minutes=15) <= clock(b["received"]) <= now
        or abs(b["open"] / a["last"]["close"] - 1) > 0.15
    ):
        return None
    overlap = min(len(original), i + 1)
    if any(
        x[f] != y[f]
        for x, y in zip(
            original[-overlap:], later[i + 1 - overlap : i + 1], strict=True
        )
        for f in ("time", "open", "high", "low", "close", "volume")
    ):
        return None
    q = a["forecast"]
    tick = a["tick"]
    base = a["last"]["close"]
    center = q.get("median")
    if center is None:
        # Older forecasts stored the rounded scale only. Never infer lost precision.
        return None
    lo, hi = q["ranges"]["Bearish"][0], q["ranges"]["Bullish"][-1]
    if not 0 < lo <= center <= hi or any(v % tick for v in (lo, center, hi)):
        return None
    actual = b["close"]
    return dict(
        key=a["key"],
        provider=a["source"],
        created=a["created"],
        origin=day,
        day=target,
        reference=base,
        median=center,
        low=lo,
        high=hi,
        actual=actual,
        received=b["received"],
        exchangeTime=b["exchangeTime"],
        evaluated=now.isoformat(),
        error=abs(actual - center),
        baseline=abs(actual - base),
        covered=lo <= actual <= hi,
        correct=(center - base) * (actual - base) > 0
        if center != base and actual != base
        else None,
    )


def settle(dataset):
    from .. import stocks
    from .service import index_data

    digest, bars = stocks.read(dataset)
    last = bars[-1]
    with closing(store.connect()) as db:
        prices, index = index_data(db, last["exchange"], last["time"])
        if not prices:
            return 0
        records = db.execute(
            """select f.digest,f.version,f.body,m.name from forecasts f
            join markets m on m.digest=f.digest
            where json_extract(f.body,'$.key')=? and json_extract(f.body,'$.day') < ?
            and f.version=? and not exists(select 1 from outcomes o
             where o.instrument=? and o.origin=json_extract(f.body,'$.day') and o.version=f.version)
            order by f.rowid""",
            (last["instrument"], last["time"], outlook.VERSION, last["instrument"]),
        ).fetchall()
    saved = 0
    for source, version, body, name in records:
        a = json.loads(body)
        if not a["forecast"].get("median"):
            continue
        old_digest, old = stocks.read(name)
        if old_digest != source:
            raise ValueError("Original input changed")
        result = match(a, old, bars, prices, provider.now())
        if result:
            result.update(
                sourceDigest=source,
                targetDigest=digest,
                benchmark=index["key"],
                calendarReceived=index["received"],
                version=version,
            )
            with store.transaction() as db:
                saved += db.execute(
                    "insert or ignore into outcomes values(?,?,?,?)",
                    (
                        last["instrument"],
                        result["origin"],
                        version,
                        json.dumps(result, allow_nan=False),
                    ),
                ).rowcount
    return saved


def summary(instrument):
    with closing(store.connect()) as db:
        rows = [
            json.loads(b)
            for (b,) in db.execute(
                "select body from outcomes where instrument=? and version=? order by origin desc",
                (instrument, outlook.VERSION),
            )
        ]
    calls = [r["correct"] for r in rows if r["correct"] is not None]
    return dict(
        n=len(rows),
        calls=len(calls),
        accuracy=100 * mean(calls) if calls else None,
        mae=round(mean(r["error"] for r in rows)) if rows else None,
        baseline=round(mean(r["baseline"] for r in rows)) if rows else None,
        coverage=100 * mean(r["covered"] for r in rows) if rows else None,
        latest=rows[:25],
    )
