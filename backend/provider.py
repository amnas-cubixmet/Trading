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
from urllib.parse import quote

import duckdb
import httpx
from defusedxml.ElementTree import fromstring

from . import sources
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


def directory_records(exchange):
    if exchange not in ("NSE", "BSE"):
        raise ValueError("Unsupported exchange")
    payload = get(
        f"https://assets.upstox.com/market-quote/instruments/exchange/{exchange}.json.gz"
    ).content
    return json.loads(
        gzip.decompress(payload) if payload.startswith(b"\x1f\x8b") else payload
    )


@lru_cache(4)
def master(exchange, day):
    records = directory_records(exchange)
    return {
        a["instrument_key"]: dict(
            key=a["instrument_key"],
            symbol=a["trading_symbol"],
            name=a["name"],
            tick=int(a["tick_size"])
            if a.get("tick_size") and float(a["tick_size"]).is_integer()
            else None,
            isin=a.get("isin"),
            exchangeToken=str(a.get("exchange_token") or ""),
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
        and (a["segment"].endswith("_INDEX") or (a.get("isin") or "").startswith("INE"))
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
            metadata=item,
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
        st.dataset(db, name, bars, bars[0]["provider"] + " • HISTORICAL")
        if not db.execute("select 1 from state").fetchone():
            st.fresh(db, name, st.Config().model_dump(), min(100, len(bars) // 2 + 2))
        else:
            st.save(db, st.read(db), "History downloaded")
    return dict(symbol=name, count=len(bars))


SOURCES = sources.RSS


def bse_bindings(items, stamp):
    """Same-day identity evidence from the public instrument directory."""
    codes = {item.findtext("scripcode", "").strip() for item in items}
    if not codes:
        return {}
    try:
        directory = master("BSE", stamp.date())
    except (ValueError, KeyError, TypeError, OSError):
        return {}
    checked = now()
    if checked.date() != stamp.date() or checked < stamp:
        return {}
    matches = {}
    for key, meta in directory.items():
        code = meta.get("exchangeToken", "")
        isin = meta.get("isin") or ""
        if (
            code not in codes
            or meta.get("kind") != "EQ"
            or not re.fullmatch(r"\d{6}", code)
            or not re.fullmatch("INE[A-Z0-9]{9}", isin)
            or key != "BSE_EQ|" + isin
        ):
            continue
        matches.setdefault(code, set()).add(isin)
    return {
        code: dict(
            code=code,
            isin=next(iter(ids)),
            checked=checked.isoformat(),
            directory="https://assets.upstox.com/market-quote/instruments/exchange/BSE.json.gz",
        )
        for code, ids in matches.items()
        if len(ids) == 1
    }


def publication(source, raw):
    try:
        if source == "SEBI":
            parsed = datetime.strptime(raw, "%d %b, %Y %z")
            return (
                parsed.astimezone(IST).date().isoformat()
                if parsed.utcoffset() == IST.utcoffset(None)
                else ""
            )
        if source == "BSE":
            return (
                datetime.strptime(raw, "%d-%b-%Y %H:%M:%S")
                .replace(tzinfo=IST)
                .isoformat()
            )
        return parsedate_to_datetime(raw).isoformat()
    except (TypeError, ValueError, OverflowError):
        return ""


def releases(source="RBI"):
    from .evidence import ingest

    sources.require(source)
    endpoint, _ = SOURCES[source]
    stats = dict(received=0, confirmed=0, matched=0)
    status = "DATA UNAVAILABLE"
    try:
        root = fromstring(get(endpoint).content)
        stamp = now()
        items = root.findall("./channel/item")[:30]
        bindings = bse_bindings(items, stamp) if source == "BSE" else {}
        records = []
        stats["received"] = len(items)
        with st.transaction() as db:
            if not sources.enabled(db, source):
                raise ValueError("Source disabled")
            for item in items:

                def clean(tag):
                    return " ".join(
                        html.unescape(
                            re.sub("<[^>]*>", " ", item.findtext(tag, ""))
                        ).split()
                    )[:1500]

                pub = publication(source, clean("pubDate"))
                url = clean("link")
                title = clean("title")
                code = clean("scripcode")
                issuer = (
                    bindings.get(code) if pub[:10] == stamp.date().isoformat() else None
                )
                result = ingest(
                    db,
                    source,
                    url,
                    title,
                    pub,
                    stamp,
                    clean("description"),
                    code,
                    clean("guid"),
                    issuer=issuer,
                )
                if result == sources.PRIMARY:
                    stats["confirmed"] += 1
                    stats["matched"] += int(bool(issuer))
                if result in (sources.PRIMARY, sources.UNVERIFIED):
                    records.append((url, title, pub, stamp.isoformat()))
            db.executemany("insert or ignore into news values(?,?,?,?)", records)
        if not records:
            raise ValueError("DATA UNAVAILABLE")
        status = "Retrieved" if stats["confirmed"] else "No verified timestamp"
        return records
    except Exception as exc:
        if isinstance(exc, ValueError) and (
            re.fullmatch(r"Provider HTTP [0-9]{3}", str(exc))
            or str(exc)
            in (
                "Provider connection unavailable",
                "Source disabled",
                "Provider rate limited. Retry later.",
            )
        ):
            status = str(exc)
        raise ValueError(status) from None
    finally:
        with st.transaction() as db:
            db.execute(
                "insert into source_runs(source,at,status,received,confirmed,matched) values(?,?,?,?,?,?)",
                (
                    source,
                    now().isoformat(),
                    status,
                    stats["received"],
                    stats["confirmed"],
                    stats["matched"],
                ),
            )


INTERVALS = {
    "1m": ("minutes/1", 60),
    "5m": ("minutes/5", 300),
    "15m": ("minutes/15", 900),
    "30m": ("minutes/30", 1800),
    "1h": ("hours/1", 3600),
    "1D": ("days/1", 86400),
    "1W": ("weeks/1", 604800),
    "1M": ("months/1", None),
}


def monitor(key, first, last, interval):
    """Additional read-only chart intervals. No execution on partial periods."""
    item = resolve(key)
    spec, step = INTERVALS[interval]
    if (
        last >= now().date()
        or first > last
        or (last - first).days > (27 if step and step < 86400 else 1800)
    ):
        raise ValueError(
            "Select completed dates, maximum 28 days intraday or 1800 days otherwise"
        )
    payload = get(
        API + "v3/historical-candle/" + quote(key, safe="") + f"/{spec}/{last}/{first}"
    ).json()["data"]["candles"]
    stamp = now().isoformat()
    bars = {}
    for iso, o, h, low, c, v, *_ in payload:
        t = datetime.fromisoformat(iso)
        # Some interval endpoints include the partial period containing first.
        if interval == "1W" and t.date() < first <= t.date() + timedelta(days=6):
            continue
        if (
            interval == "1M"
            and t.date() < first
            and (t.year, t.month) == (first.year, first.month)
        ):
            continue
        if (
            t.utcoffset() != IST.utcoffset(None)
            or not first <= t.date() <= last
            or t.second
            or t.microsecond
        ):
            raise ValueError("Timestamp mismatch")
        if step and step < 86400 and not 555 <= t.hour * 60 + t.minute < 930:
            continue
        if interval == "1W" and t.date() + timedelta(days=6) > last:
            continue
        if interval == "1M" and (t.year, t.month) >= (last.year, last.month):
            continue
        if not (
            0 < low <= min(o, c) <= max(o, c) <= h <= 1000000
            and isinstance(v, int)
            and v >= 0
        ):
            raise ValueError("Invalid provider candle")
        ts = int(t.timestamp())
        bar = dict(
            time=ts,
            open=round(o * 100),
            high=round(h * 100),
            low=round(low * 100),
            close=round(c * 100),
            volume=v,
            exchangeTime=iso,
            instrument=key,
            metadata=item,
            provider="Upstox",
            exchange=item["exchange"],
            received=stamp,
            classification="HISTORICAL",
            freshness="Completed period",
        )
        if ts in bars and bars[ts] != bar:
            raise ValueError("Conflicting candle")
        bars[ts] = bar
    if not bars:
        raise ValueError("DATA UNAVAILABLE")
    result = [bars[t] for t in sorted(bars)]
    gaps = [
        b["exchangeTime"]
        for a, b in zip(result, result[1:])
        if step
        and step < 86400
        and a["exchangeTime"][:10] == b["exchangeTime"][:10]
        and b["time"] - a["time"] != step
    ]
    folder = st.ROOT / "warehouse"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (
        hashlib.sha256((key + interval + str(first) + str(last)).encode()).hexdigest()
        + ".parquet"
    )
    with duckdb.connect(config={"threads": 2}) as con:
        con.sql("select unnest(?,recursive:=true)", params=[result]).write_parquet(
            str(path)
        )
    from .intraday import replay
    from .market import features

    trace = []
    if interval in ("1m", "5m") and item["kind"] == "EQ" and item.get("tick"):
        for i, b in enumerate(result):
            ts = b["exchangeTime"]
            minute = int(ts[11:13]) * 60 + int(ts[14:16])
            if (
                (i == 0 or result[i - 1]["exchangeTime"][:10] != ts[:10])
                and minute != 555
            ) or (
                (i + 1 == len(result) or result[i + 1]["exchangeTime"][:10] != ts[:10])
                and minute + step // 60 != 930
            ):
                gaps.append(ts)
        if not gaps:
            trace = replay(result, step)

    return dict(
        trace=trace,
        session=key + interval + stamp,
        bars=features(result, 8, 21),
        fills=[],
        gaps=gaps,
        instrument=key,
        interval=interval,
    )


def extend(name):
    """Refresh overlap so revisions cannot silently splice into an older price basis."""
    with st.transaction() as db:
        record = db.execute(
            "select bars,digest from markets where name=?", (name,)
        ).fetchone()
    if not record or hashlib.sha256(record[0].encode()).hexdigest() != record[1]:
        raise ValueError("Unknown or damaged dataset")
    rows = json.loads(record[0])
    if rows[0]["provider"] != "Upstox":
        raise ValueError("Refresh Kite history with a new authenticated request")
    start = max(0, len(rows) - 40)
    item, new = history(
        rows[-1]["instrument"],
        datetime.fromisoformat(rows[start]["exchangeTime"]).date(),
        now().date() - timedelta(days=1),
    )
    fields = ["time", "open", "high", "low", "close", "volume"]
    if len(new) < 40 or any(
        old[k] != fresh[k] for old, fresh in zip(rows[start:], new) for k in fields
    ):
        raise ValueError(
            "History revised. Review corporate actions and download a fresh range."
        )
    if len(new) == 40:
        raise ValueError("No new sessions available")
    return warehouse(item, (rows + new[40:])[-5000:])


def verified_file(key, raw):
    supplied = parse(raw)
    item, actual = history(
        key,
        datetime.fromisoformat(supplied[0]["time"]).date(),
        datetime.fromisoformat(supplied[-1]["time"]).date(),
    )
    if len(supplied) != len(actual) or any(
        any(a[k] != v for k, v in b.items()) for a, b in zip(actual, supplied)
    ):
        raise ValueError("File does not match Upstox. No data stored.")
    return warehouse(item, actual)
