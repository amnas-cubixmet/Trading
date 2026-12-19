"""Opt-in, read-only Kite daily history. Tokens never cross the persistence boundary."""

import csv
import io
import os
import threading
import time
from datetime import date, datetime
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from . import provider
from .market import parse


class Daily(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exchange: Literal["NSE", "BSE"]
    symbol: str = Field(pattern=r"^[A-Z0-9&._-]{1,30}$")
    first: date
    last: date
    apiKey: SecretStr
    token: SecretStr


lock = threading.Lock()
next_request = 0


def candles(x, client):
    master = client.get("/instruments/" + x.exchange).raise_for_status()
    entries = [
        row
        for row in csv.DictReader(io.StringIO(master.text))
        if row["exchange"] == row["segment"] == x.exchange
        and row["tradingsymbol"] == x.symbol
        and row["instrument_type"] == "EQ"
        and not row["expiry"]
    ]
    if len(entries) != 1 or not entries[0]["instrument_token"].isdigit():
        raise ValueError("Cash instrument unavailable")
    key = entries[0]["instrument_token"]
    result = (
        client.get(
            "/instruments/historical/" + key + "/day",
            params={
                "from": str(x.first) + " 00:00:00",
                "to": str(x.last) + " 23:59:59",
            },
        )
        .raise_for_status()
        .json()
    )
    if result["status"] != "success":
        raise ValueError("Kite history unavailable")
    series = {}
    for ts, o, h, low, c, v, *_ in result["data"]["candles"]:
        moment = datetime.fromisoformat(ts)
        if (
            moment.utcoffset() != provider.IST.utcoffset(None)
            or not x.first <= moment.date() <= x.last
            or moment.time() != datetime.min.time()
        ):
            raise ValueError("Invalid daily timestamp")
        entry = [o, h, low, c, v]
        if moment in series and series[moment] != entry:
            raise ValueError("Conflicting candles")
        series[moment] = entry
    raw = "date,open,high,low,close,volume\n" + "\n".join(
        str(t.date()) + "," + ",".join(map(str, series[t])) for t in sorted(series)
    )
    bars = parse(raw)
    stamp = provider.now().isoformat()
    for b, t in zip(bars, sorted(series), strict=True):
        b.update(
            provider="Kite",
            exchange=x.exchange,
            instrument="Kite|" + x.exchange + "|" + key,
            exchangeTime=t.isoformat(),
            received=stamp,
            classification="HISTORICAL",
            freshness="Completed session",
        )
    return dict(exchange=x.exchange, symbol=x.symbol), bars


def history(x: Daily):
    if os.getenv("TRADING_ENABLE_KITE") != "1":
        raise ValueError("Kite disabled on this workstation")
    global next_request
    if not x.first < x.last < provider.now().date() or (x.last - x.first).days > 1800:
        raise ValueError("Choose completed dates within 1800 days")
    with lock:
        if time.monotonic() < next_request:
            raise ValueError("Kite request cooldown active")
        next_request = time.monotonic() + 10
        try:
            with httpx.Client(
                base_url="https://api.kite.trade",
                trust_env=False,
                timeout=20,
                headers={
                    "X-Kite-Version": "3",
                    "Authorization": f"token {x.apiKey.get_secret_value()}:{x.token.get_secret_value()}",
                },
            ) as client:
                item, bars = candles(x, client)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                next_request = time.monotonic() + 60
            raise ValueError("Kite HTTP " + str(e.response.status_code)) from None
        except Exception:
            raise ValueError(
                "Kite data unavailable. Check cash symbol, entitlement and dates."
            ) from None
    return provider.warehouse(item, bars)
