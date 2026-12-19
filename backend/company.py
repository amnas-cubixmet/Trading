"""Read-only, identity-bound company evidence. Never enters replay or the order path."""

import json
import re
from datetime import datetime
from urllib.parse import quote, urlsplit

from . import provider as p
from . import store


def matches(title, meta):
    def normal(text):
        return re.sub(
            r"\blimited\b", "ltd", " ".join(re.findall(r"[a-z0-9]+", text.lower()))
        )

    name = normal(meta.get("name") or "")
    isin = meta.get("isin") or ""
    words = " " + normal(title) + " "
    return bool(
        (re.fullmatch(r"IN[A-Z0-9]{10}", isin) and " " + isin.lower() + " " in words)
        or (
            len(name.split()) >= 2
            and name.endswith(" ltd")
            and " " + name + " " in words
        )
    )


def releases(db, meta):
    rows = db.execute(
        "select url,title,published,retrieved from news order by published desc limit 1000"
    )
    return [
        dict(url=u, title=t, published=d, retrieved=r, impact="Uncertain")
        for u, t, d, r in rows
        if matches(t, meta)
    ][:20]


def extract(key, part, data, stamp):
    if part == "news":
        out = []
        for item in data.get(key, []):
            url = item["article_link"]
            pub = datetime.fromtimestamp(item["published_time"] / 1000, p.IST)
            if (
                urlsplit(url).scheme == "https"
                and urlsplit(url).hostname in ("upstox.com", "www.upstox.com")
                and pub <= stamp
                and item["heading"]
            ):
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
    if data.get("type") != "consolidated":
        raise ValueError("Unexpected statement scope")
    result = []
    for line in data.get(
        "income_statement" if part == "income-statement" else "full_statement", []
    ):
        label = line.get("category") or line.get("particular", "")
        if label in ("revenue", "net_profit") or re.search(
            r"\b(debt|borrowings)\b", label, re.I
        ):
            result.extend(
                dict(
                    metric=label,
                    period=r["period"],
                    value=r["value"],
                    change=r.get("change"),
                    unit=data["units_in"],
                )
                for r in line["history"][:4]
                if r.get("value") is not None
            )
    return result


def retrieve(item, token, cancel=None):
    isin, key = item.get("isin") or "", item["key"]
    if not re.fullmatch("IN[A-Z0-9]{10}", isin) or not key.endswith("|" + isin):
        raise ValueError("Verified ISIN required")
    sources = {
        "profile": "",
        "income-statement": "?type=consolidated&time_period=quarterly",
        "key-ratios": "",
        "balance-sheet": "?type=consolidated&fs=true",
        "corporate-actions": "",
        "news": "",
    }
    status = {}
    for part, suffix in sources.items():
        if cancel and cancel.is_set():
            break
        url = (
            p.API
            + "v2/"
            + (
                "news?category=instrument_keys&instrument_keys=" + quote(key, safe="")
                if part == "news"
                else "fundamentals/" + isin + "/" + part + suffix
            )
        )
        try:
            payload = p.get(url, token).json()
            if payload.get("status") != "success":
                raise ValueError("DATA UNAVAILABLE")
            stamp = p.now()
            result = extract(key, part, payload["data"], stamp)
            record = json.dumps(
                dict(source=url, retrieved=stamp.isoformat(), data=result),
                allow_nan=False,
            )
            with store.transaction() as db:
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


def report(db, item):
    company = {
        k: json.loads(r)
        for k, r in db.execute(
            """select part,body from company where instrument=? order by retrieved""",
            (item["key"],),
        )
    }
    news = releases(db, item) + company.pop("news", {}).get("data", [])
    return dict(
        company=company, news=sorted(news, key=lambda n: n["published"], reverse=True)
    )
