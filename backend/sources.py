"""Fixed transport allow-list. Local settings can disable sources or tighten clocks."""

import re
from contextlib import closing
from datetime import timedelta, timezone
from urllib.parse import urlsplit

from . import store

IST = timezone(timedelta(hours=5, minutes=30))
PRIMARY = "PRIMARY SOURCE CONFIRMED"
CORROBORATED = "INDEPENDENTLY CORROBORATED"
RELIABLE = "RELIABLE SOURCE — NOT INDEPENDENTLY CONFIRMED"
CONFLICT = "CONFLICTING REPORTS"
UNVERIFIED = "UNVERIFIED"
REJECTED = "REJECTED"
RSS = {
    "PIB": (
        "https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=2&Regid=1&reg=48",
        ("pib.gov.in", "www.pib.gov.in"),
    ),
    "RBI": (
        "https://www.rbi.org.in/pressreleases_rss.xml",
        ("www.rbi.org.in", "rbi.org.in"),
    ),
    "SEBI": ("https://www.sebi.gov.in/sebirss.xml", ("www.sebi.gov.in",)),
    "BSE": (
        "https://www.bseindia.com/data/xml/announcements.xml",
        ("www.bseindia.com", "bseindia.com"),
    ),
    "NSE": (
        "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml",
        ("www.nseindia.com", "nsearchives.nseindia.com", "archives.nseindia.com"),
    ),
}
REGISTRY = {
    k: dict(
        url=u,
        hosts=h,
        kind="Official RSS",
        permission="Public release metadata and original links",
        precision="Day" if k == "SEBI" else "Timestamp",
        reliability=PRIMARY,
    )
    for k, (u, h) in RSS.items()
}
REGISTRY["Upstox"] = dict(
    url="https://api.upstox.com/v2/news",
    hosts=["upstox.com", "www.upstox.com"],
    kind="News and company data",
    permission="Personal token · read only",
    precision="Timestamp or reporting period",
    reliability=RELIABLE,
)


def accepts(source, url):
    try:
        p = urlsplit(url)
        return (
            p.scheme == "https"
            and p.netloc.lower() in REGISTRY[source]["hosts"]
            and not re.search(r"[\x00-\x20\\]", url)
            and len(url) < 2048
            and p.path.startswith("/")
            and len(p.path) > 1
            and (source != "Upstox" or p.path.startswith("/news/"))
        )
    except (KeyError, ValueError):
        return False


def enabled(db, source):
    row = db.execute(
        "select value from preferences where name=? order by id desc limit 1",
        ("source:" + source,),
    ).fetchone()
    return source in REGISTRY and (not row or bool(row[0]))


def require(source):
    with closing(store.connect()) as db:
        if not enabled(db, source):
            raise ValueError("Source disabled")


def set_preference(name, value):
    with store.transaction() as db:
        db.execute(
            "insert into preferences(at,name,value) values(unixepoch(),?,?)",
            (name, value),
        )


def clock_limit(key):
    with closing(store.connect()) as db:
        row = db.execute(
            "select value from preferences where name=? order by id desc limit 1",
            ("clock:" + key,),
        ).fetchone()
    return max(100, min(3000, row[0])) if row else 3000
