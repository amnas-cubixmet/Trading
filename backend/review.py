"""Append-only round trip reviews. Never changes operational settings."""

import json
from datetime import datetime

from .provider import IST


def residuals(key, forecast, bars):
    if not forecast or not forecast.get("models") or not forecast.get("close"):
        return None
    for b in bars:
        if (
            b["minute"] == forecast["bar"] + 60
            and b.get("instrument") == key
            and b.get("classification") == "LIVE"
            and not b.get("partial")
            and b.get("provider") == "Upstox"
        ):
            actual = (b["close"] / forecast["close"] - 1) * 10000
            return dict(
                minute=b["minute"],
                actualBP=actual,
                received=b["received"],
                errorBP={k: abs(v - actual) for k, v in forecast["models"].items()},
            )
    return None


def close_trade(db, s, q, reason, bars=()):
    fills = s["fills"]
    start = max(i for i, f in enumerate(fills) if f["side"] == "Buy")
    trade = fills[start:]
    fees = sum(f["fee"] for f in trade)
    net = s["trades"][-1]
    day = str(datetime.fromtimestamp(q["ltt"], IST).date())
    body = dict(
        key=s["symbol"],
        opened=trade[0]["time"],
        closed=trade[-1]["time"],
        reason=reason,
        gross=net + fees,
        net=net,
        fees=fees,
        entry=trade[0]["price"],
        exit=trade[-1]["price"],
        fills=trade,
        version=s["version"],
        forecast=s.get("entryForecast", {}),
        diagnostic=residuals(s["symbol"], s.get("entryForecast"), bars),
        feeStressNet=net - fees,
        lossAfterFees=bool(net < 0 <= net + fees),
        proposal="Review losses against doubled friction and slower trend windows"
        if net < 0
        else "Retest trend stability on the next chronological window",
    )
    db.execute(
        "insert into reviews values(?,?,?)", (trade[-1]["id"], day, json.dumps(body))
    )
    completed = [
        json.loads(r[0])
        for r in db.execute("select body from reviews where day=?", (day,))
    ]
    report = dict(
        day=day,
        count=len(completed),
        losses=sum(t["net"] < 0 for t in completed),
        fees=sum(t["fees"] for t in completed),
        net=sum(t["net"] for t in completed),
        exits={
            why: sum(t["reason"] == why for t in completed)
            for why in sorted(set(t["reason"] for t in completed))
        },
    )
    db.execute("insert or replace into daily values(?,?)", (day, json.dumps(report)))


def follow_up(db):
    """Schedule each closed trade once, outside the market-data transaction."""
    from .lab.jobs import enqueue

    row = db.execute("""select id,json_extract(body,'$.key') from reviews where
        not exists(select 1 from cycles where name='trade-'||reviews.id) order by id limit 1""").fetchone()
    if not row:
        return
    snapshot = db.execute(
        """select name from markets where json_extract(bars,'$[0].instrument')=?
        and json_array_length(bars)>=121 order by json_extract(bars,'$[#-1].time') desc limit 1""",
        (row[1],),
    ).fetchone()
    if not snapshot:
        return
    job = enqueue(db, [snapshot[0]], "post-trade")
    db.execute(
        "insert into cycles values(?,unixepoch(),?)", ("trade-" + str(row[0]), str(job))
    )
