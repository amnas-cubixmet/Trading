"""Read-only, single-user Upstox history and RBI releases."""

import gzip
import hashlib
import html
import json
import os
import re
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.parse import quote, urlsplit

import duckdb
import httpx
from defusedxml.ElementTree import fromstring

from . import store as st
from .market import parse

IST = timezone(timedelta(hours=5, minutes=30))
API = "https://api.upstox.com/"
gate = threading.Lock()
deadline = 0


def now():
    return datetime.now(IST)


def get(url, token=None):
    global deadline
    with gate:
        if deadline - time.monotonic() > 2:
            raise ValueError("Provider rate limited. Retry later.")
        time.sleep(max(0, deadline - time.monotonic()))
        deadline = time.monotonic() + 1.1
    try:
        response = httpx.get(
            url,
            headers={"Authorization": "Bearer " + token} if token else {},
            verify=ssl.create_default_context(),
            proxy=os.getenv("HTTPS_PROXY"),
            trust_env=False,
            timeout=20,
        )
        if response.status_code == 429:
            deadline = time.monotonic() + max(
                60, int(response.headers.get("retry-after", 60))
            )
        response.raise_for_status()
        return response
    except httpx.HTTPStatusError as exc:
        raise ValueError("Provider HTTP " + str(exc.response.status_code)) from None
    except Exception:
        raise ValueError("Provider connection unavailable") from None


@lru_cache(4)
def master(exchange, day):
    if exchange not in ("NSE", "BSE"):
        raise ValueError("Unsupported exchange")
    payload = get(
        f"https://assets.upstox.com/market-quote/instruments/exchange/{exchange}.json.gz"
    ).content
    records = json.loads(
        gzip.decompress(payload) if payload.startswith(b"\x1f\x8b") else payload
    )
    return {
        a["instrument_key"]: dict(
            key=a["instrument_key"],
            symbol=a["trading_symbol"],
            name=a["name"],
            exchange=exchange,
            kind=("INDEX" if a["segment"].endswith("_INDEX") else "EQ"),
        )
        for a in records
        if a["segment"] in (exchange + "_EQ", exchange + "_INDEX")
        and (
            a["instrument_type"] in ("EQ", "INDEX")
            or (
                exchange == "BSE"
                and a["instrument_type"] in ("A", "B", "X")
                and a.get("isin", "").startswith("INE")
            )
        )
        and a["instrument_key"].startswith(a["segment"] + "|")
    }


def resolve(key):
    item = master(key.split("_")[0], now().date()).get(key)
    if not item:
        raise ValueError("Instrument unavailable")
    return item


def history(key, first, last):
    item = resolve(key)
    if item["kind"] != "EQ":
        raise ValueError("Indices are monitoring only")
    if not first < last < now().date() or (last - first).days > 1800:
        raise ValueError("Choose up to 1800 completed days")
    url = (
        API + "v3/historical-candle/" + quote(key, safe="") + f"/days/1/{last}/{first}"
    )
    candles = get(url).json()["data"]["candles"]
    stamp = now().isoformat()
    series = {}
    for row in candles:
        d = datetime.fromisoformat(row[0])
        if (
            d.utcoffset() != IST.utcoffset(None)
            or not first <= d.date() <= last
            or d.time() != datetime.min.time()
        ):
            raise ValueError("Invalid exchange timestamp")
        if d in series and row != series[d]:
            raise ValueError("Conflicting provider bars")
        series[d] = row
    raw = "date,open,high,low,close,volume\n" + "\n".join(
        str(d.date()) + "," + ",".join(map(str, series[d][1:6])) for d in sorted(series)
    )
    bars = parse(raw)
    for b, d in zip(bars, sorted(series), strict=True):
        b.update(
            provider="Upstox",
            exchange=item["exchange"],
            instrument=key,
            exchangeTime=d.isoformat(),
            received=stamp,
            classification="HISTORICAL",
            freshness="Completed session",
        )
    return item, bars


def warehouse(item, bars):
    name = (
        item["exchange"]
        + " · "
        + item["symbol"]
        + " · "
        + bars[0]["time"]
        + " – "
        + bars[-1]["time"]
    )
    folder = st.ROOT / "warehouse"
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / (hashlib.sha256(json.dumps(bars).encode()).hexdigest() + ".parquet")
    with duckdb.connect(config={"threads": 2}) as con:
        con.sql("select unnest(? ,recursive:=true)", params=[bars]).write_parquet(
            str(path)
        )
        if con.read_parquet(str(path)).count("*").fetchall()[0][0] != len(bars):
            raise ValueError("Warehouse check failed")
    with st.transaction() as db:
        if db.execute("select 1 from markets where name=?", (name,)).fetchone():
            name += " · " + path.stem[:8]
        st.dataset(db, name, bars, "Upstox • HISTORICAL")
        if not db.execute("select 1 from state").fetchone():
            st.fresh(db, name, st.Config().model_dump(), min(100, len(bars) // 2 + 2))
        else:
            st.save(db, st.read(db), "History downloaded")
    return dict(symbol=name, count=len(bars))


def releases():
    root = fromstring(get("https://www.rbi.org.in/pressreleases_rss.xml").content)
    stamp = now().isoformat()
    with st.transaction() as db:
        for item in root.findall("./channel/item")[:30]:
            url = item.findtext("link", "")
            if urlsplit(url).hostname not in (
                "www.rbi.org.in",
                "rbi.org.in",
            ) or not url.startswith("https://"):
                continue
            title = html.unescape(re.sub("<[^>]*>", "", item.findtext("title", "")))
            pub = parsedate_to_datetime(item.findtext("pubDate"))
            if pub.tzinfo is None:
                pub = pub.replace(tzinfo=IST)
            if pub <= now():
                db.execute(
                    "insert or replace into news values(?,?,?,?)",
                    (url, title, pub.isoformat(), stamp),
                )
        return db.execute(
            "select * from news order by published desc limit 15"
        ).fetchall()
