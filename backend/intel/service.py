"""Single-session cross-sectional research. Never authorises an order."""

import hashlib
import json
import time
from collections import defaultdict
from contextlib import closing
from datetime import timedelta
from statistics import mean
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from .. import evidence, provider, stocks, store
from ..lab.agents import quality as history_quality
from . import patterns, scans, scores, studies

router = APIRouter(prefix="/api/v1/intelligence", tags=["Quantitative intelligence"])
INDEX = {"NSE": "NSE_INDEX|Nifty 50", "BSE": "BSE_INDEX|SENSEX"}
VERSION = "daily.1"


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


@router.post("/benchmark")
def refresh_index(exchange: Literal["NSE", "BSE"] = "NSE"):
    return download_index(exchange)


def download_index(exchange, required_day=None):
    last = provider.now().date() - timedelta(days=1)
    key = INDEX[exchange]
    response = provider.monitor(key, last - timedelta(days=1095), last, "1D")
    bars = response["bars"]
    if not bars or any(
        b["instrument"] != key
        or b["exchange"] != exchange
        or b["classification"] != "HISTORICAL"
        or b["exchangeTime"][11:19] != "00:00:00"
        for b in bars
    ):
        raise ValueError("Unverified benchmark")
    prices = {b["exchangeTime"][:10]: b["close"] for b in bars}
    if (
        len(prices) != len(bars)
        or max(prices) > str(last)
        or any(type(v) is not int or v <= 0 for v in prices.values())
    ):
        raise ValueError("Invalid benchmark sessions")
    data = json.dumps(prices, sort_keys=True)
    with store.transaction() as db:
        if required_day:
            prior = latest_index(db, exchange)
            start = min(prices)
            overlap = {d for d in prior if d >= start}
            first = min(prior, default="")
            last_day = max(prior, default="")
            if (
                required_day not in prices
                or len(overlap) < 21
                or any(prices.get(d) != prior[d] for d in overlap)
                or any(d not in prior for d in prices if first <= d <= last_day)
            ):
                raise ValueError(
                    "Calendar changed or incomplete. Review the benchmark."
                )
        db.execute(
            "insert or ignore into benchmarks values(?,?,?,?)",
            (key, bars[-1]["received"], digest(data), data),
        )
    return dict(
        instrument=key,
        sessions=len(bars),
        received=bars[-1]["received"],
        classification="HISTORICAL",
        provider="Upstox",
    )


def latest_index(db, exchange):
    row = db.execute(
        "select digest,body from benchmarks where instrument=? order by received desc limit 1",
        (INDEX[exchange],),
    ).fetchone()
    if not row:
        return {}
    checksum, raw = row
    if digest(raw) != checksum:
        raise ValueError("Damaged benchmark snapshot")
    return json.loads(raw)


def maintain_index(exchange, day):
    """Extend a previously selected benchmark only after an equity session advances."""
    with closing(store.connect()) as db:
        prices = latest_index(db, exchange)
    if not prices:
        return "No benchmark selected"
    if day <= max(prices):
        return "Already covered" if day in prices else "Missing session"
    stocks.cycle(
        "calendar-" + exchange, 21600, lambda: download_index(exchange, day)["sessions"]
    )
    return "Check calendar-" + exchange


def index_data(db, exchange, day):
    key = INDEX[exchange]
    for received, checksum, raw in db.execute(
        "select received,digest,body from benchmarks where instrument=? order by received desc",
        (key,),
    ):
        if digest(raw) != checksum:
            return {}, None
        prices = json.loads(raw)
        if day in prices:
            dates = sorted(d for d in prices if d <= day)
            return prices, dict(
                key=key,
                day=day,
                close=prices[day],
                provider="Upstox",
                received=received,
                classification="HISTORICAL",
                returns={
                    n: round(scores.pct(prices[day], prices[dates[-n - 1]]), 3)
                    for n in (1, *scores.HORIZONS)
                    if len(dates) > n
                },
            )
    return {}, None


def groups(rows, field):
    groups = defaultdict(list)
    for r in rows:
        label = r["financial"].get(field)
        if label and r["momentum"]:
            groups[label].append(r)
    result = []
    for label, members in groups.items():
        # Group membership is contemporary. Never join mismatched starting days.
        if len(members) < 2 or len({r["momentum"]["start"] for r in members}) != 1:
            continue
        members.sort(key=lambda r: -r["momentum"]["change"])

        def avg(name):
            values = [r["momentum"][name] for r in members]
            return (
                round(mean(values), 3) if all(x is not None for x in values) else None
            )

        prior = [r["previousReturn"] for r in members]
        growth = [
            r["values"]["revenue_growth"]
            for r in members
            if "revenue_growth" in r["values"]
        ]
        result.append(
            dict(
                name=label,
                count=len(members),
                change=avg("change"),
                excess=avg("excess"),
                volatility=avg("volatility"),
                score=avg("score"),
                positive=sum(r["momentum"]["change"] > 0 for r in members),
                previous=round(mean(prior), 3) if None not in prior else None,
                leader=members[0]["symbol"],
                laggard=members[-1]["symbol"],
                growth=round(mean(growth), 2) if len(growth) == len(members) else None,
                members=[r["key"] for r in members],
            )
        )
    result.sort(key=lambda r: (-r["change"], r["name"]))
    priorOrder = sorted(result, key=lambda r: -(r["previous"] or 0))
    for i, r in enumerate(result, 1):
        r.update(
            rank=i,
            shift=priorOrder.index(r) + 1 - i
            if all(m["previous"] is not None for m in result)
            else None,
        )
    return result


def benchmark_change(prices, rows, n):
    if len(rows) <= n:
        return None
    a, b = rows[-n - 1]["time"], rows[-1]["time"]
    if a in prices and b in prices:
        return scores.pct(prices[b], prices[a])


def build(exchange, n=21):
    now = provider.now()
    pool = {}
    for name, checksum, key, day in stocks.snapshots():
        if key and key.startswith(exchange + "_EQ|") and key not in pool:
            pool[key] = (name, checksum, day)
    day = max((s[2] for s in pool.values()), default=None)
    accepted = {}
    rows = []
    skipped = []
    with closing(store.connect()) as db:
        prices, index = index_data(db, exchange, day) if day else ({}, None)
        for key, (name, checksum, end) in pool.items():
            if end != day:
                skipped.append(dict(key=key, reason="Different final session", day=end))
                continue
            try:
                actual, bars = stocks.read(name)
                b = bars[-1]
                if (
                    actual != checksum
                    or len(bars) < 40
                    or b["exchange"] != exchange
                    or b["instrument"] != key
                    or b["time"] != day
                    or day >= str(now.date())
                ):
                    raise ValueError()
                metadata = b.get("metadata", {})
                tick = metadata.get("tick")
                q = history_quality(bars[-253:])
                if q["gaps"] or q["largeGaps"] or q["zeroVolume"]:
                    skipped.append(
                        dict(key=key, reason="Review gaps, actions or volume", day=day)
                    )
                    continue
                values, events = scores.metrics(bars, tick)
                company, conflicts = evidence.statements(db, key, now)
                financial = scores.quality(company, conflicts, now)
                values.update(financial["values"], quality=financial["score"])
                previous = (
                    scores.pct(bars[-2]["close"], bars[-n - 2]["close"])
                    if len(bars) > n + 1
                    else None
                )
                accepted[key] = bars
                rows.append(
                    dict(
                        key=key,
                        dataset=name,
                        digest=checksum,
                        symbol=metadata.get("symbol") or key,
                        source=b["provider"],
                        day=day,
                        exchange=exchange,
                        exchangeTime=b["exchangeTime"],
                        received=b["received"],
                        classification="HISTORICAL",
                        financial=financial,
                        values=values,
                        patterns=events,
                        previousReturn=previous,
                        returns={
                            h: round(values["return" + str(h)], 3)
                            for h in scores.HORIZONS
                            if "return" + str(h) in values
                        },
                    )
                )
            except (
                ValueError,
                RuntimeError,
                TypeError,
                IndexError,
                KeyError,
                ArithmeticError,
            ):
                skipped.append(dict(key=key, reason="DATA UNAVAILABLE", day=day))

    def peers(r, h):
        sector = r["financial"]["sector"]
        bars = accepted[r["key"]]
        if not sector or len(bars) <= h:
            return None
        vals = [
            p["returns"][h]
            for p in rows
            if p is not r
            and p["financial"]["sector"] == sector
            and h in p["returns"]
            and accepted[p["key"]][-1 - h]["time"] == bars[-1 - h]["time"]
        ]
        return mean(vals) if vals else None

    for r in rows:
        bars = accepted[r["key"]]

        def score(h):
            return scores.momentum(
                bars, h, benchmark_change(prices, bars, h), peers(r, h)
            )

        m = score(n)
        month = m if n == 21 else score(21)
        r["momentum"] = m
        r["values"].update(
            momentum=month["score"] if month else None,
            excess=month["excess"] if month else None,
            sector_excess=month["sectorExcess"] if month else None,
        )
    rows.sort(
        key=lambda r: (-(r["momentum"]["score"] if r["momentum"] else -1), r["symbol"])
    )
    counts = {
        k: sum(test(r["values"]["change"]) for r in rows)
        for k, test in [
            ("up", lambda x: x > 0),
            ("down", lambda x: x < 0),
            ("flat", lambda x: x == 0),
        ]
    }
    return dict(
        exchange=exchange,
        day=day,
        at=now.isoformat(),
        classification="HISTORICAL",
        horizon=n,
        rows=rows,
        sectors=groups(rows, "sector"),
        industries=groups(rows, "industry"),
        breadth=counts,
        benchmark=index,
        skipped=skipped,
        total=len(pool),
        roles=ROLES,
        weights=scores.WEIGHTS,
        version=VERSION,
    )


@router.get("")
def market(exchange: Literal["NSE", "BSE"] = "NSE", horizon: int = 21):
    if horizon not in scores.HORIZONS:
        raise ValueError("Invalid research horizon")
    return build(exchange, horizon)


@router.get("/patterns")
def formations(dataset: str):
    checksum, bars = stocks.read(dataset)
    tick = bars[-1].get("metadata", {}).get("tick")
    if not tick or any(history_quality(bars).values()):
        raise ValueError(
            "Check tick, volume and history continuity before studying patterns"
        )
    return dict(
        **patterns.study(bars, tick),
        digest=checksum,
        instrument=bars[-1]["instrument"],
        tick=tick,
        provider=bars[-1]["provider"],
        classification="HISTORICAL",
        detectors=patterns.NAMES,
        bars=[
            {k: r[k] for k in ("time", "open", "high", "low", "close", "volume")}
            for r in bars
        ],
    )


def custom(db):
    return {
        key: scans.rule(key, name, "Saved", formula)
        for key, name, formula in db.execute(
            "select key,name,formula from custom_scans"
        )
    }


@router.get("/scans")
def registry(exchange: Literal["NSE", "BSE"] = "NSE"):
    with closing(store.connect()) as db:
        rules = scans.BUILTINS | custom(db)
        history = {}
        for key, at, day, count, coverage, run_id in db.execute(
            "select rule,at,day,matches,covered,id from scan_runs where exchange=? and id in (select max(id) from scan_runs where exchange=? group by rule)",
            (exchange, exchange),
        ):
            history[key] = dict(
                at=at, day=day, count=count, covered=coverage, run=run_id
            )
    return dict(
        scans=[dict(r, last=history.get(k)) for k, r in rules.items()],
        fields=sorted(scans.FIELDS),
        builtins=len(scans.BUILTINS),
        standalone=sum(k.count(".") < 2 for k in scans.BUILTINS),
    )


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    formula: str = Field(min_length=1, max_length=480)
    name: str = Field(
        min_length=1, max_length=80, pattern=r"^[^=+@\-\x00-\x1f][^\x00-\x1f]*$"
    )


@router.post("/scans/save")
def save(x: Rule):
    scans.parse(x.formula)
    key = "saved." + digest(x.formula.lower())[:24]
    with store.transaction() as db:
        db.execute(
            "insert or ignore into custom_scans values(?,?,?,?)",
            (key, x.name, x.formula, time.time()),
        )
    return dict(id=key)


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exchange: Literal["NSE", "BSE"] = "NSE"
    formula: str = Field(min_length=1, max_length=480)
    rule: str | None = Field(None, max_length=100)


def evaluate(rule, market):
    selected = []
    excluded = []
    for r in market["rows"]:
        passed = scans.matches(rule["formula"], r["values"])
        if passed is None:
            excluded.append(r["key"])
        elif passed:
            selected.append(
                dict(
                    key=r["key"],
                    symbol=r["symbol"],
                    digest=r["digest"],
                    financialSources=r["financial"]["sources"],
                    reportingPeriods=[c["period"] for c in r["financial"]["periods"]],
                    supplementalPeriods=sorted(
                        {c["period"] for c in r["financial"].get("observations", [])}
                    ),
                    source=r["source"],
                    day=r["day"],
                    received=r["received"],
                    exchangeTime=r["exchangeTime"],
                    values={f: r["values"][f] for f in rule["inputs"]},
                )
            )
    return dict(
        matches=selected,
        unavailable=excluded,
        covered=len(market["rows"]) - len(excluded),
    )


def freeze(db, market):
    raw = json.dumps(
        {k: v for k, v in market.items() if k != "at"}, allow_nan=False, sort_keys=True
    )
    checksum = digest(raw)
    db.execute("insert or ignore into scan_inputs values(?,?)", (checksum, raw))
    return checksum


def record(db, rule, market, result, stamp, manifest):
    return db.execute(
        "insert into scan_runs(rule,exchange,at,day,formula,matches,covered,manifest) values(?,?,?,?,?,?,?,?)",
        (
            rule["id"],
            market["exchange"],
            stamp,
            market["day"],
            rule["formula"],
            len(result["matches"]),
            result["covered"],
            manifest,
        ),
    ).lastrowid


@router.get("/scans/archive/{run_id}")
def archived(run_id: int):
    """Reproduce a specific run using only its frozen observed inputs."""
    with closing(store.connect()) as db:
        item = db.execute(
            """
        select rule,at,formula,day,exchange,matches,covered,manifest,body
        from scan_runs join scan_inputs on manifest=digest where id=?
        """,
            (run_id,),
        ).fetchone()
    if not item or digest(item[-1]) != item[-2]:
        raise ValueError("Missing or damaged research record")
    key, stamp, formula, day, exchange, count, coverage, manifest, raw = item
    data = json.loads(raw)
    rule = scans.rule(key, key, "Archive", formula)
    result = evaluate(rule, data)
    if (data["day"], data["exchange"], len(result["matches"]), result["covered"]) != (
        day,
        exchange,
        count,
        coverage,
    ):
        raise ValueError("Scan is no longer reproducible")
    return dict(
        **result,
        at=stamp,
        rule=rule,
        day=day,
        exchange=exchange,
        classification="HISTORICAL",
        manifest=manifest,
        run=run_id,
        skipped=data["skipped"],
        benchmark=data["benchmark"],
    )


@router.post("/scans/run")
def run(x: Run):
    rule = scans.rule(
        "custom." + digest(x.formula)[:16], "Unsaved", "Custom", x.formula
    )
    if x.rule:
        with closing(store.connect()) as db:
            rule = (scans.BUILTINS | custom(db)).get(x.rule)
        if not rule or rule["formula"] != x.formula:
            raise ValueError("Rule changed")
    data = build(x.exchange)
    if not data["rows"]:
        raise ValueError("DATA UNAVAILABLE")
    result = evaluate(rule, data)
    stamp = time.time()
    with store.transaction() as db:
        manifest = freeze(db, data)
        run_id = record(db, rule, data, result, stamp, manifest)
    return dict(
        **result,
        at=stamp,
        run=run_id,
        manifest=manifest,
        benchmark=data["benchmark"],
        rule=rule,
        day=data["day"],
        exchange=x.exchange,
        classification="HISTORICAL",
        skipped=data["skipped"],
    )


def sweep(exchange):
    data = build(exchange)
    if not data["rows"]:
        return "DATA UNAVAILABLE"
    with closing(store.connect()) as db:
        rules = scans.BUILTINS | custom(db)
        last = dict(
            db.execute(
                """select rule,manifest from scan_runs where id in
             (select max(id) from scan_runs where exchange=? group by rule)""",
                (exchange,),
            )
        )
    with store.transaction() as db:
        manifest = freeze(db, data)
    results = []
    for k, r in rules.items():
        if last.get(k) != manifest:
            item = evaluate(r, data)
            results.append((r, item, time.time()))
    with store.transaction() as db:
        for r, item, stamp in results:
            record(db, r, data, item, stamp, manifest)
    return len(results)


def scanner(done):
    """Keep source I/O and signal evaluation off the order processing thread."""
    while not done.wait(30):
        for exchange in INDEX:
            if done.is_set():
                return
            try:
                stocks.cycle("scan-" + VERSION + exchange, 300, lambda: sweep(exchange))
            except Exception:
                if done.wait(30):
                    return


@router.get("/validation")
def forward(dataset: str):
    checksum, rows = stocks.read(dataset)
    if any(history_quality(rows).values()):
        raise ValueError("Source continuity needs review")
    return dict(
        digest=checksum,
        day=rows[-1]["time"],
        classification="HISTORICAL",
        tests={n: scores.check_forward(rows, n) for n in scores.HORIZONS},
    )


class Trial(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: str = Field(min_length=1, max_length=200)
    holding: int = Field(5, ge=1, le=90, strict=True)
    kind: Literal["strategies", "models"] = "strategies"


@router.post("/experiments")
def experiment(x: Trial):
    from . import regime_policy
    from .experiments import model_check, strategies

    checksum, bars = stocks.read(x.dataset)
    last = bars[-1]
    stamp = time.time()
    try:
        if any(history_quality(bars).values()):
            raise ValueError("Check price gaps and volumes")
        if x.kind == "models":
            result = model_check(bars)
        else:
            with closing(store.connect()) as db:
                index, benchmark = index_data(db, last["exchange"], last["time"])
            result = dict(
                strategies=strategies(bars, x.holding, index),
                benchmarkSource=benchmark,
                regimePolicy=regime_policy.study(bars, x.holding, index),
            )
        state = "Evaluated"
    except (ValueError, ImportError, ArithmeticError) as error:
        result = dict(
            problem=str(error) if isinstance(error, ValueError) else "DATA UNAVAILABLE"
        )
        state = "Insufficient evidence"
    body = dict(
        **result,
        provider=last["provider"],
        instrument=last["instrument"],
        session=last["time"],
        classification="HISTORICAL",
        created=stamp,
        digest=checksum,
        outcome=state,
    )
    with store.transaction() as db:
        trial = db.execute(
            "insert into research_trials(at,kind,digest,holding,outcome,body) values(?,?,?,?,?,?)",
            (
                stamp,
                x.kind,
                checksum,
                x.holding if x.kind == "strategies" else None,
                state,
                json.dumps(body, allow_nan=False),
            ),
        ).lastrowid
    return dict(id=trial, **body)


@router.get("/experiments")
def recent(dataset: str):
    checksum, _ = stocks.read(dataset)
    with closing(store.connect()) as db:
        return [
            dict(id=k, kind=kind, holding=hold, **json.loads(raw))
            for k, kind, hold, raw in db.execute(
                "select id,kind,holding,body from research_trials where digest=? and kind!='panel' order by id desc limit 20",
                (checksum,),
            )
        ]


ROLES = (
    "Technical analysis",
    "Fundamentals",
    "News evidence",
    "Chart patterns",
    "Sector research",
    "Quantitative review",
    "Strategy research",
    "Statistical validation",
    "Counterargument",
    "Trade explanation",
    "Research summary",
)


class Explain(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: str = Field(min_length=1, max_length=200)
    models: list[str] = Field(min_length=1, max_length=3)
    role: str = Field(max_length=60)


@router.post("/explain")
def explain(x: Explain):
    from ..lab.jobs import advisors
    from ..research import Ollama

    if x.role not in ROLES:
        raise ValueError("Unknown review role")
    item = stocks.detail(x.dataset)
    rows = build(item["exchange"])["rows"]
    row = next((r for r in rows if r["digest"] == item["session"]), None)
    if not row:
        raise ValueError("Insufficient evidence")
    # Only bounded derived facts and internal enums. Never send headlines,
    # document text, private positions or free-form prompts to a model.
    facts = dict(
        technical=item["technical"],
        conditions=item["checks"],
        validation=item["validation"],
        momentum=row["momentum"],
        quality=row["financial"]["checks"],
        status=item["group"],
        formations=[r["id"] for r in row["patterns"]],
        verifiedToday=len(item["news"]["today"]),
    )
    if not advisors.acquire(False):
        raise ValueError("Local review already in progress")
    reports = []
    try:
        client = Ollama()
        try:
            for model, role in zip(
                dict.fromkeys(x.models),
                dict.fromkeys(
                    (
                        x.role,
                        "Counterargument",
                        "Statistical validation",
                        "Research summary",
                    )
                ),
            ):
                start = time.monotonic()
                try:
                    output = client.review(model, dict(role=role, **facts))
                    audit = client.audit(model, item["technical"])
                    if audit["matched"] != 3:
                        raise ValueError("Facts mismatch")
                    result = dict(**output.model_dump(), audit=audit)
                except Exception:
                    result = dict(problem="INSUFFICIENT EVIDENCE")
                reports.append(
                    dict(
                        role=role,
                        model=model,
                        seconds=round(time.monotonic() - start, 2),
                        **result,
                    )
                )
        finally:
            client.client.close()
    finally:
        advisors.release()
    return dict(
        at=provider.now().isoformat(),
        instrument=row["key"],
        source=row["source"],
        through=row["day"],
        classification="HISTORICAL",
        digest=row["digest"],
        evidence=facts,
        reports=reports,
        conclusion="Research only",
    )


@router.post("/panel")
def panel_trial(request: studies.Study):
    return studies.execute(request)


@router.get("/panel")
def panel_trials(dataset: str):
    return studies.history(dataset)
