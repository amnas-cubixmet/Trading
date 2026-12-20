"""Read-only contract history. Never add FO identifiers to the execution directory."""

import math
import re
from datetime import date, datetime, timedelta
from functools import lru_cache
from urllib.parse import quote

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from .. import provider as p
from .. import sources

router = APIRouter(prefix="/api/v1/intelligence", tags=["Contract research"])


class Inquiry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    underlying: str = Field(
        min_length=5, max_length=80, pattern=r"^(NSE|BSE)_(EQ|INDEX)\|[A-Za-z0-9 .&-]+$"
    )
    expiry: date | None = None
    strike: int | None = Field(None, ge=1, le=1_000_000_000, strict=True)


def paise(x):
    if (
        type(x) not in (float, int)
        or not math.isfinite(x)
        or not 0 < x <= 10_000_000
        or abs(x * 100 - round(x * 100)) > 1e-6
    ):
        raise ValueError("Invalid contract price")
    return round(x * 100)


@lru_cache(2)
def directory(venue, day):
    data = {}
    segment = venue + "_FO"
    for row in p.directory_records(venue):
        if row.get("segment") != segment or row.get("exchange") != venue:
            continue
        asset = row.get("underlying_key", "")
        kind = row.get("instrument_type")
        if (
            kind not in ("FUT", "PE", "CE")
            or not asset
            or not asset.startswith((venue + "_EQ|", venue + "_INDEX|"))
        ):
            continue
        key = row["instrument_key"]
        if not re.fullmatch(segment + r"\|[0-9]+", key):
            continue
        expiry = datetime.fromtimestamp(row["expiry"] / 1000, p.IST).date()
        if not day <= expiry <= day + timedelta(days=180):
            continue
        strike = 0 if kind == "FUT" else paise(row["strike_price"])
        slot = data.setdefault(asset, {}).setdefault(expiry, {}).setdefault(strike, {})
        if kind in slot and slot[kind] != key:
            slot[kind] = None
        else:
            slot[kind] = key
    return data


def candles(key, day):
    first, last = day - timedelta(days=10), day - timedelta(days=1)
    response = p.get(
        p.API
        + "v3/historical-candle/"
        + quote(key, safe="")
        + f"/days/1/{last}/{first}"
    ).json()
    received = p.now()
    if response.get("status") != "success":
        raise ValueError("DATA UNAVAILABLE")
    results = {}
    for raw in response["data"]["candles"]:
        iso, o, h, low, c, vol, *rest = raw
        t = datetime.fromisoformat(iso)
        if (
            t.utcoffset() != p.IST.utcoffset(None)
            or t.time() != datetime.min.time()
            or not first <= t.date() <= last
            or t >= received
            or type(vol) is not int
            or vol < 0
        ):
            raise ValueError("Unverified contract timestamp or volume")
        if not vol and "_FO|" in key:
            continue
        o, h, low, c = map(paise, (o, h, low, c))
        if not low <= min(o, c) <= max(o, c) <= h:
            raise ValueError("Inconsistent contract range")
        oi = rest[0] if rest else None
        if oi is not None and (type(oi) is not int or oi < 0):
            raise ValueError("Invalid open interest")
        bar = dict(
            key=key,
            exchange=key.split("_")[0],
            provider="Upstox",
            exchangeTime=iso,
            received=received.isoformat(),
            classification="HISTORICAL",
            close=c,
            volume=vol,
            oi=oi,
        )
        if iso in results and results[iso] != bar:
            raise ValueError("Conflicting contract history")
        results[iso] = bar
    return results


def observe(x):
    sources.require("Upstox")
    venue = x.underlying.split("_")[0]
    day = p.now().date()
    available = directory(venue, day).get(x.underlying)
    if not available:
        raise ValueError("No matching active contracts")
    expiry = x.expiry or next(
        (d for d in sorted(available) if available[d].get(0, {}).get("FUT")),
        min(available),
    )
    terms = available.get(expiry)
    if not terms:
        raise ValueError("Expiry no longer listed")
    underlying = candles(x.underlying, day)
    if not underlying:
        raise ValueError("Underlying history unavailable")
    spot = underlying[max(underlying)]
    strikes = sorted(k for k, v in terms.items() if k and v.get("CE") and v.get("PE"))
    strike = x.strike
    if strike is not None and strike not in strikes:
        raise ValueError("Unknown strike for this expiry")
    if strikes and strike is None:
        strike = min(strikes, key=lambda k: abs(k - spot["close"]))
    selected = {"FUT": terms.get(0, {}).get("FUT")}
    if strike:
        selected.update(terms[strike])
    keys = [k for k in selected.values() if k]
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("Ambiguous contracts")
    series = {kind: candles(key, day) for kind, key in selected.items() if key}
    if p.now().date() != day:
        raise ValueError("Refresh after session date change")
    sessions = []
    for stamp in sorted(underlying, reverse=True):
        legs = {kind: data.get(stamp) for kind, data in series.items()}
        call = (legs.get("CE") or {}).get("oi")
        put = (legs.get("PE") or {}).get("oi")
        sessions.append(
            dict(
                underlying=underlying[stamp],
                legs=legs,
                ratio=round(put / call, 4) if call and put is not None else None,
            )
        )
    return dict(
        classification="HISTORICAL",
        provider="Upstox",
        directoryDate=day,
        underlying=x.underlying,
        expiry=expiry,
        expiries=sorted(available),
        strikes=strikes,
        strike=strike,
        sessions=sessions,
        contracts=selected,
    )


@router.post("/contracts")
def monitor(x: Inquiry):
    try:
        return observe(x)
    except (TypeError, KeyError, IndexError, OverflowError):
        raise ValueError("Invalid provider response") from None
