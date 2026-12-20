"""Conservative publication evidence. No article text reaches a model or the order path."""

import hashlib
import json
import math
import re
from datetime import date, datetime
from urllib.parse import urlsplit

import numpy as np

from .sources import (
    CONFLICT,
    CORROBORATED,
    IST,
    PRIMARY,
    REJECTED,
    RELIABLE,
    UNVERIFIED,
    accepts,
    enabled,
)

ROLES = {
    "Market Data Integrity Agent": "Validate identity, exchange clock, receipt age, volume and top of book",
    "Financial News Authentication Agent": "Restrict issuer, original link, timestamp and provenance",
    "Corporate Announcement Analyst": "Match issuer identifiers and classify disclosure",
    "Fundamental Research Agent": "Compare structured filings by period, scope and unit",
    "News Impact Analyst": "Separate possible implications from published evidence",
    "Quantitative Market Analyst": "Compare completed pre-event and subsequent sessions",
    "Contradictory Evidence Analyst": "Quarantine timestamp changes, restatements and duplicates",
    "Final Evidence Auditor": "Gate proposals by policy before independent risk checks",
}
INJECTION = re.compile(
    r"ignore (?:all |any )?(?:previous|prior)|system prompt|assistant:|<script|javascript:|execute (?:this|the) (?:command|order)|guaranteed (?:profit|return)|buy now|sure shot",
    re.I,
)


def instant(text):
    stamp = datetime.fromisoformat(text)
    if not stamp.tzinfo or stamp.year < 1990:
        raise ValueError("Missing publication clock")
    return stamp.astimezone(IST)


def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def ingest(
    db,
    source,
    url,
    title,
    published,
    received,
    summary="",
    code="",
    ref="",
    updated="",
    *,
    issuer=None,
):
    verdict = RELIABLE if source == "Upstox" else PRIMARY
    reason = ""
    if received.tzinfo:
        received = received.astimezone(IST)
    text = title + " " + summary
    if source == "BSE" and code and title.endswith("(" + code + ")"):
        text = title[: -(len(code) + 2)] + " " + summary
    fingerprint = hashlib.sha256(normalize(text).encode()).hexdigest()
    title_code = re.search(r"\((\d{6})\)\s*$", title) if source == "BSE" else None
    if (
        (title_code and code != title_code[1])
        or (source == "BSE" and code and not re.fullmatch(r"\d{6}", code))
        or not accepts(source, url)
        or not title.strip()
        or INJECTION.search(text)
        or not enabled(db, source)
    ):
        verdict, reason = REJECTED, "Source, link or unsafe content"
    elif not received.tzinfo:
        verdict, reason = REJECTED, "Receipt clock unavailable"
    else:
        try:
            if (
                source in ("RBI", "PIB")
                and not datetime.fromisoformat(published).tzinfo
            ):
                stamp = datetime.fromisoformat(published)
                if stamp.date() > received.astimezone(IST).date() or stamp.year < 1990:
                    raise ValueError()
                verdict, reason = UNVERIFIED, "Source omitted timezone"
            elif len(published) == 10 and source == "SEBI":
                day = date.fromisoformat(published)
                if day > received.astimezone(IST).date() or day.year < 1990:
                    raise ValueError()
                verdict, reason = UNVERIFIED, "Date precision only"
            else:
                pub = instant(published)
                if pub > received:
                    raise ValueError()
                published = pub.isoformat()
                if updated:
                    update = instant(updated)
                    if not pub < update <= received:
                        raise ValueError()
                    updated = update.isoformat()
        except (ValueError, TypeError, OverflowError):
            verdict, reason = REJECTED, "Invalid or future publication clock"
    if verdict not in (REJECTED, UNVERIFIED):
        prior = db.execute(
            """select url,published,fingerprint,summary,code from bulletins where source=? and
        (url=? or (fingerprint=? and length(summary)>24)) and verdict!=? order by id limit 1""",
            (source, url, fingerprint, REJECTED),
        ).fetchone()
        if (
            prior
            and prior[0] == url
            and (
                prior[1] != published
                or (
                    prior[2] != fingerprint
                    and not updated
                    and not (
                        source == "BSE"
                        and code
                        and prior[4]
                        and code != prior[4]
                        and summary
                        and prior[3] == summary
                    )
                )
            )
        ):
            verdict, reason = (
                CONFLICT,
                "Original timestamp or text changed without a verified update",
            )
        elif prior and prior[0] != url:
            verdict, reason = UNVERIFIED, "Recycled content"
    if verdict == REJECTED:
        # Retain the digest and decision only, never render unsafe text or URLs.
        url = ""
        title = ""
        summary = ""
        ref = ""
        code = ""
    else:
        ref = ref or urlsplit(url).path.rsplit("/", 1)[-1]
    inserted = db.execute(
        """insert or ignore into bulletins(source,url,title,summary,published,retrieved,code,ref,updated,fingerprint,verdict,reason)
        values(?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            source,
            url,
            title,
            summary,
            published,
            received.isoformat(),
            code,
            ref,
            updated,
            fingerprint,
            verdict,
            reason,
        ),
    )
    # Bind identity only at first ingestion. Later directory revisions cannot
    # change an older proposal or retrospectively license a match.
    if (
        issuer
        and inserted.rowcount
        and source == "BSE"
        and verdict in (PRIMARY, CONFLICT)
    ):
        isin = issuer["isin"]
        if (
            issuer["code"] != code
            or not re.fullmatch("INE[A-Z0-9]{9}", isin)
            or instant(issuer["checked"]) < received
            or instant(issuer["checked"]).date() != instant(published).date()
        ):
            raise ValueError("Invalid issuer binding")
        db.execute(
            "insert into bulletin_issuers values(?,?,?,?)",
            (inserted.lastrowid, isin, issuer["directory"], issuer["checked"]),
        )
    return verdict


def identity(r, meta):
    from .company import matches

    if r["source"] == "Upstox":
        return r["code"] == meta["key"]
    if r["source"] == "BSE" and r.get("code"):
        if meta.get("exchange") == "BSE" and meta.get("exchangeToken"):
            if r["code"] != str(meta["exchangeToken"]):
                return False
            return not r.get("isin") or r["isin"] == meta.get("isin")
        return bool(
            r.get("isin")
            and r["isin"] == meta.get("isin")
            and meta.get("key") == meta.get("exchange", "") + "_EQ|" + r["isin"]
        )
    if r["source"] == "NSE" and r.get("code"):
        return meta.get("exchange") == "NSE" and r["code"].upper() == meta.get("symbol")
    return matches(r["title"], meta)


def impact(r):
    text = (r["title"] + " " + r.get("summary", "")).lower()
    types = {
        "Financial results": r"financial results|quarterly results|annual report",
        "Corporate action": r"dividend|bonus issue|stock split|rights issue",
        "Governance": r"resignation|appointment|management change",
        "Commercial": r"purchase order|contract|order win",
        "Regulatory": r"penalty|regulation|disclosure|settlement order",
    }
    topic = next((k for k, v in types.items() if re.search(v, text)), "Announcement")
    positive = bool(
        re.search(
            r"profit (?:rises|increased)|awarded (?:a )?contract|receipt of (?:a )?purchase order|credit rating upgrade",
            text,
        )
    )
    negative = bool(
        re.search(
            r"profit (?:falls|declined)|credit rating downgrade|imposition of penalty|order cancellation",
            text,
        )
    )
    if re.search(
        r"denies|clarification|rumour|no (?:new|change)|not (?:received|awarded)", text
    ):
        positive = negative = False
    direction = (
        "Mixed"
        if positive and negative
        else "Positive"
        if positive
        else "Negative"
        if negative
        else "Neutral"
        if "trading window closure" in text
        else "Uncertain"
    )
    reason = {
        "Mixed": "The release contains both favourable and adverse language.",
        "Positive": "Contract, earnings or rating language may improve expectations.",
        "Negative": "A reported setback may increase earnings or financing risk.",
        "Neutral": "An administrative trading-window notice alone provides no earnings information.",
        "Uncertain": "The release does not establish a directional effect.",
    }
    return dict(
        topic=topic,
        impact=direction,
        interpretation=reason[direction],
        counterargument="Magnitude, prior expectations and any offsetting disclosures remain uncertain. The trend rule has no news trigger.",
    )


def response(bars, published, asof):
    """Exclude event day. Use complete sessions before and strictly after publication."""
    if not bars:
        return None
    pub = instant(published)
    known = [
        b
        for b in bars
        if b["time"] < str(asof.astimezone(IST).date())
        and instant(b["received"]) <= asof
    ]
    prior = [b for b in known if b["time"] < str(pub.date())]
    after = [b for b in known if b["time"] > str(pub.date())]
    if len(prior) < 21 or not after:
        return None
    pre, post = prior[-1], after[0]
    if (date.fromisoformat(post["time"]) - date.fromisoformat(pre["time"])).days > 7:
        return None
    vol = sum(b["volume"] for b in prior[-20:]) / 20

    def volatility(series):
        prices = np.asarray([b["close"] for b in series], float)
        return round(float(np.std(np.diff(prices) / prices[:-1]) * 100), 3)

    return dict(
        before=pre["time"],
        after=post["time"],
        previousPct=round(100 * (pre["close"] / prior[-2]["close"] - 1), 3),
        movePct=round(100 * (post["close"] / pre["close"] - 1), 3),
        volumeChange=post["volume"] - pre["volume"],
        relativeVolume=round(post["volume"] / vol, 3) if vol else None,
        volBefore=volatility(prior[-6:]),
        volAfter=volatility(after[:6]) if len(after) >= 6 else None,
        provider=post["provider"],
        instrument=post["instrument"],
    )


def records(db, meta, asof, bars=None, only_today=False):
    if not asof.tzinfo:
        raise ValueError("Timezone required")
    now = asof.astimezone(IST)
    today = str(now.date())
    results = dict(today=[], archive=[], excluded=[], date=today)
    cur = db.execute(
        """select source,url,title,summary,published,retrieved,code,ref,updated,verdict,reason,fingerprint
        ,i.isin,i.directory,i.checked from bulletins b
        left join bulletin_issuers i on i.bulletin=b.id and i.checked<=?
        where verdict!=? and published>=? and published<=? order by published desc,b.id desc""",
        (now.isoformat(), REJECTED, today if only_today else "", now.isoformat()),
    )
    fields = [c[0] for c in cur.description]
    seen = set()
    # A publisher can revise the original timestamp into a previous day.
    # Exclude both variants as soon as the conflicting record becomes known.
    blocked = {
        url
        for (url,) in db.execute(
            "select distinct url from bulletins where verdict=? and retrieved<=?",
            (CONFLICT, now.isoformat()),
        )
    }
    candidates = []
    permissions = {}
    for row in cur:
        r = dict(zip(fields, row))
        s = r["source"]
        if s not in permissions:
            permissions[s] = enabled(db, s)
        if (
            not permissions[s]
            or not accepts(s, r["url"])
            or instant(r["retrieved"]) > now
        ):
            continue
        if r["verdict"] == CONFLICT:
            blocked.add(r["url"])
        if meta and not identity(r, meta):
            continue
        candidates.append(r)
    candidates.sort(key=lambda r: r["verdict"] != PRIMARY)
    for r in candidates:
        if r["url"] in blocked:
            r.update(verdict=CONFLICT, reason="Inconsistent original publication")
        if r["verdict"] not in (PRIMARY, CORROBORATED):
            results["excluded"].append(r)
            continue
        if r["url"] in seen or (r["summary"] and r["fingerprint"] in seen):
            continue
        seen.update([r["url"], r["fingerprint"]])
        day = str(instant(r["published"]).date())
        if day > today:
            continue
        bucket = "today" if day == today else "archive"
        if only_today and bucket != "today":
            continue
        if len(results[bucket]) >= 50:
            continue
        r.update(impact(r), reaction=response(bars, r["published"], now))
        results[bucket].append(r)
    results["excluded"] = results["excluded"][:25]
    return results


def statements(db, key, asof):
    latest = {}
    facts = {}
    issues = set()
    visible = enabled(db, "Upstox")
    for part, raw in db.execute(
        "select part,body from company where instrument=? and part!='news' order by retrieved",
        (key,),
    ):
        obj = json.loads(raw)
        if instant(obj["retrieved"]) > asof:
            continue
        if part in (
            "income-statement",
            "annual",
            "balance-sheet",
            "cash-flow",
            "share-holdings",
        ):
            for cell in obj["data"]:
                metric = (part, cell["period"], cell["unit"], cell["metric"])
                v = cell["value"]
                if (
                    isinstance(v, bool)
                    or not isinstance(v, (int, float))
                    or not math.isfinite(v)
                    or (metric in facts and facts[metric] != v)
                ):
                    issues.add(" · ".join(metric))
                facts[metric] = v
        latest[part] = obj
    if issues:
        for part in (
            "income-statement",
            "annual",
            "balance-sheet",
            "cash-flow",
            "share-holdings",
        ):
            if part in latest:
                latest[part]["data"] = [
                    cell
                    for cell in latest[part]["data"]
                    if " · ".join((part, cell["period"], cell["unit"], cell["metric"]))
                    not in issues
                ]
    return latest if visible else {}, sorted(issues)


def audit(db, item, stamp, requires_news=False):
    """Fail closed for critical conflicts. Absence alone does not veto technical rules."""
    if not item.get("isin"):
        return dict(
            allowed=not requires_news, reason="No issuer mapping", references=[]
        )
    news = records(db, item, stamp, only_today=True)
    _, issues = statements(db, item["key"], stamp)
    references = [
        {
            k: r[k]
            for k in (
                "source",
                "url",
                "published",
                "retrieved",
                "verdict",
                "ref",
                "code",
                "isin",
                "directory",
                "checked",
                "fingerprint",
            )
        }
        for r in news["today"]
    ]
    # Disabling an adapter must never clear an already known conflict.
    now = stamp.astimezone(IST)
    disputed = db.execute(
        """select source,code,title,i.isin from bulletins b
        left join bulletin_issuers i on i.bulletin=b.id and i.checked<=?
        where b.published>=? and b.published<=? and b.retrieved<=? and b.verdict!=?
        and exists (select 1 from bulletins x where x.url=b.url and x.verdict=? and x.retrieved<=?)""",
        (
            now.isoformat(),
            str(now.date()),
            now.isoformat(),
            now.isoformat(),
            REJECTED,
            CONFLICT,
            now.isoformat(),
        ),
    )
    conflict = bool(
        issues
        or any(r["verdict"] == CONFLICT for r in news["excluded"])
        or any(
            identity(dict(source=s, code=c, title=t, isin=i), item)
            for s, c, t, i in disputed
        )
    )
    reason = (
        "CONFLICTING REPORTS"
        if conflict
        else "MISSING REQUIRED NEWS"
        if requires_news and not references
        else "TECHNICAL RULE"
    )
    return dict(
        allowed=not conflict and (not requires_news or bool(references)),
        reason=reason,
        references=references,
        conflicts=issues,
    )
