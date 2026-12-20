"""Read-only, identity-bound company evidence. Never enters replay or the order path."""

import json
import math
import re
from datetime import datetime
from urllib.parse import quote

from . import evidence, sources, store
from . import provider as p


def matches(title, meta):
    def normal(text):
        return re.sub(
            r"\blimited\b", "ltd", " ".join(re.findall(r"[a-z0-9]+", text.lower()))
        )

    name = normal(meta.get("name") or "")
    isin = meta.get("isin") or ""
    codes = set(re.findall(r"\bIN[A-Z0-9]{10}\b", title.upper()))
    if codes:
        return codes == {isin}
    # Avoid mentions, ambiguous suffixes and parent/subsidiary name collisions.
    issuer = re.split(r"\s+[-–—]\s+|:|\s*\(\d{6}\)\s*$", title, maxsplit=1)[0]
    return len(name.split()) >= 2 and name.endswith(" ltd") and normal(issuer) == name


def valid_number(x):
    return type(x) in (int, float) and math.isfinite(x)


HOLDERS = {"promoters", "fii", "other_dii", "mutual_funds", "retail_and_other"}


def parse_report(data, part, stamp):
    if part == "share-holdings":
        lines, unit = data, "percent"
    else:
        if data.get("type") != "consolidated" or data.get("units_in") != "crore":
            raise ValueError("Unexpected statement scope or unit")
        field = {
            "income-statement": "income_statement",
            "balance-sheet": "full_statement",
            "cash-flow": "cash_flow",
        }[part]
        if part == "cash-flow" and data.get("time_period") != "yearly":
            raise ValueError("Unexpected cash flow period")
        lines, unit = data.get(field, []), "crore"
    result = []
    seen = {}
    for line in lines:
        label = line.get("category") or line.get("particular", "")
        if part == "income-statement" and label not in (
            "revenue",
            "net_profit",
            "operating_profit",
        ):
            continue
        if part == "balance-sheet" and not re.search(
            r"\b(debt|borrowings)\b", label, re.I
        ):
            continue
        if part == "cash-flow" and label != "operating":
            continue
        if part == "share-holdings" and label not in HOLDERS:
            continue
        for row in line["history"][:4]:
            value = row.get("value")
            if value is None:
                continue
            period = row["period"]
            moment = datetime.strptime(period, "%b %Y")
            if (
                moment.strftime("%b %Y") != period
                or (moment.year, moment.month) > (stamp.year, stamp.month)
                or moment.year < 1990
            ):
                raise ValueError("Invalid or future reporting period")
            change = row.get("change")
            if isinstance(change, str) and re.fullmatch(
                r"[+-]?[0-9]+(?:\.[0-9]+)?%", change
            ):
                change = float(change[:-1])
            if (
                not valid_number(value)
                or (unit == "percent" and not 0 <= value <= 100)
                or (change is not None and not valid_number(change))
            ):
                raise ValueError("Invalid financial metric")
            key = (label, period)
            # Preserve divergent rows for the point-in-time conflict detector.
            # It withholds both values and blocks entries, including on restart.
            if key in seen and seen[key] == value:
                continue
            seen[key] = value
            result.append(
                dict(
                    metric=label,
                    period=period,
                    value=value,
                    change=change,
                    unit=unit,
                )
            )
    return result


def extract(key, part, data, stamp):
    if part == "news":
        out = []
        for item in data.get(key, []):
            url = item["article_link"]
            pub = datetime.fromtimestamp(item["published_time"] / 1000, p.IST)
            if sources.accepts("Upstox", url) and pub <= stamp and item["heading"]:
                out.append(
                    dict(
                        url=url,
                        title=item["heading"],
                        published=pub.isoformat(),
                        retrieved=stamp.isoformat(),
                        impact="Uncertain",
                    )
                )
        return out
    if part == "profile":
        return {k: data.get(k) for k in ["company_profile", "sector"]}
    if part == "key-ratios":
        return [
            dict(
                metric=v["name"],
                company=v["company_value"],
                sector=v.get("sector_value"),
            )
            for v in data
        ]
    if part == "corporate-actions":
        return [
            {k: v.get(k) for k in ("name", "expiry_date", "amount", "ratio")}
            for v in data[:15]
        ]
    return parse_report(data, part, stamp)


def retrieve(item, token, cancel=None):
    sources.require("Upstox")
    isin, key = item.get("isin") or "", item["key"]
    if not re.fullmatch("IN[A-Z0-9]{10}", isin) or not key.endswith("|" + isin):
        raise ValueError("Verified ISIN required")
    endpoints = {
        "profile": "",
        "income-statement": "?type=consolidated&time_period=quarterly",
        "annual": "?type=consolidated&time_period=yearly",
        "key-ratios": "",
        "balance-sheet": "?type=consolidated&fs=true",
        "cash-flow": "?type=consolidated",
        "share-holdings": "",
        "corporate-actions": "",
        "news": "",
    }
    status = {}
    for part, suffix in endpoints.items():
        if cancel and cancel.is_set():
            break
        url = (
            p.API
            + "v2/"
            + (
                "news?category=instrument_keys&instrument_keys=" + quote(key, safe="")
                if part == "news"
                else "fundamentals/"
                + isin
                + "/"
                + ("income-statement" if part == "annual" else part)
                + suffix
            )
        )
        try:
            payload = p.get(url, token).json()
            if payload.get("status") != "success":
                raise ValueError("DATA UNAVAILABLE")
            stamp = p.now()
            if part in ("income-statement", "annual") and payload["data"].get(
                "time_period"
            ) != ("yearly" if part == "annual" else "quarterly"):
                raise ValueError("Reporting period mismatch")
            result = extract(
                key,
                "income-statement" if part == "annual" else part,
                payload["data"],
                stamp,
            )
            record = json.dumps(
                dict(source=url, retrieved=stamp.isoformat(), data=result),
                allow_nan=False,
            )
            with store.transaction() as db:
                if not sources.enabled(db, "Upstox"):
                    break
                if part == "news":
                    for n in result:
                        evidence.ingest(
                            db,
                            "Upstox",
                            n["url"],
                            n["title"],
                            n["published"],
                            stamp,
                            code=key,
                        )
                db.execute(
                    "insert into company values(?,?,?,?)",
                    (key, part, stamp.isoformat(), record),
                )
            status[part] = "Retrieved" if result else "No matching records"
        except Exception as exc:
            status[part] = "DATA UNAVAILABLE"
            if str(exc) in (
                "Provider HTTP 401",
                "Provider HTTP 403",
                "Provider HTTP 429",
            ):
                status[part] = str(exc)
                break
    return status


def report(db, item, bars):
    now = p.now()
    financials, conflicts = evidence.statements(db, item["key"], now)
    return dict(
        company=financials,
        conflicts=conflicts,
        news=evidence.records(db, item, now, bars),
    )
