"""Interpretable research scores. Missing relative data is explicitly disclosed."""

import math
import re
from datetime import datetime
from statistics import mean, pstdev

from ..technical import indicators
from .patterns import NAMES, detect

HORIZONS = (5, 21, 63, 126, 252)
WEIGHTS = {
    "return": 25,
    "consistency": 15,
    "alignment": 15,
    "volume": 10,
    "riskAdjusted": 15,
    "benchmark": 10,
    "sector": 10,
}


def pct(end, start):
    return 100 * (end / start - 1)


def bounded(x):
    return min(1, max(0, x))


def momentum(rows, n, benchmark=None, sector=None):
    if len(rows) < max(n + 1, 21):
        return None
    prices = [b["close"] for b in rows[-n - 1 :]]
    changes = [pct(b, a) for a, b in zip(prices, prices[1:])]
    total = pct(prices[-1], prices[0])
    sigma = pstdev(changes)
    v = mean(b["volume"] for b in rows[-21:-1])
    last = rows[-1]
    if not v or not sigma or not last["volume"] or not last.get("slow"):
        return None
    unit = math.sqrt(n)
    factors = {
        "return": bounded(0.5 + total / (6 * unit)),
        "consistency": sum(x > 0 for x in changes) / n,
        "alignment": ((last["close"] > last["fast"]) + (last["fast"] > last["slow"]))
        / 2,
        "volume": bounded(
            0.5 + math.copysign(1, changes[-1]) * (last["volume"] / v - 1) / 2
        )
        if changes[-1]
        else 0.5,
        "riskAdjusted": bounded(0.5 + total / (6 * sigma * unit)),
    }
    for name, value in (("benchmark", benchmark), ("sector", sector)):
        if value is not None:
            factors[name] = bounded(0.5 + (total - value) / (6 * unit))
    points = {k: round(v * WEIGHTS[k], 3) for k, v in factors.items()}
    coverage = sum(WEIGHTS[k] for k in points)
    return dict(
        score=round(100 * sum(points.values()) / coverage, 2),
        components=points,
        weight=coverage,
        change=round(total, 3),
        volatility=round(sigma, 3),
        start=rows[-n - 1]["time"],
        through=last["time"],
        excess=round(total - benchmark, 3) if benchmark is not None else None,
        sectorExcess=round(total - sector, 3) if sector is not None else None,
    )


def check_forward(rows, n):
    # Non-overlapping origins in the last fifth. No current peer membership.
    outcomes = []
    for i in range(max(n, 20, len(rows) * 4 // 5), len(rows) - 5, 5):
        score = momentum(rows[: i + 1], n)
        if score:
            outcomes.append(
                (score["score"], pct(rows[i + 5]["close"], rows[i]["close"]))
            )
    top = [v for s, v in outcomes if s >= 70]
    return dict(
        n=len(outcomes),
        strong=len(top),
        mean5=round(mean(top), 3) if len(top) >= 5 else None,
        baseline=round(mean(v for _, v in outcomes), 3) if outcomes else None,
    )


def number(raw, percent):
    s = str(raw).strip()
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?" + ("%" if percent else ""), s):
        return None
    x = float(s.rstrip("%"))
    return x if math.isfinite(x) else None


def supplement(company, now, values):
    # Never align to the price chart date or silently compare skipped quarters.
    observations = []
    for part, unit, frequency in (
        ("share-holdings", "percent", 3),
        ("cash-flow", "crore", 12),
    ):
        cells = company.get(part, {}).get("data", [])
        if not cells:
            continue
        months = {}
        for cell in cells:
            if cell["unit"] != unit:
                continue
            dt = datetime.strptime(cell["period"], "%b %Y")
            month = dt.year * 12 + dt.month
            months.setdefault(month, {})[cell["metric"]] = cell["value"]
        if not months:
            continue
        last = max(months)
        if not 0 <= now.year * 12 + now.month - last <= (6 if frequency == 3 else 18):
            continue
        for metric, value in months[last].items():
            prior = months.get(last - frequency, {}).get(metric)
            change = round(value - prior, 4) if prior is not None else None
            if metric == "operating":
                values["operating_cash"] = value
                if prior is not None:
                    values["prior_cash"] = prior
            elif change is not None:
                values[metric + "_change"] = change
            observations.append(
                dict(
                    metric=metric,
                    period=datetime((last - 1) // 12, (last - 1) % 12 + 1, 1).strftime(
                        "%b %Y"
                    ),
                    value=value,
                    prior=prior,
                    change=change,
                    unit=unit,
                )
            )
    return observations


def quality(company, conflicts, now):
    annual = company.get("annual", {})
    ratios = company.get("key-ratios", {})
    profile = company.get("profile", {}).get("data", {})
    sector = profile.get("sector")
    result = dict(
        score=None,
        sector=sector,
        industry=profile.get("industry"),
        sources={
            k: dict(url=r.get("source"), retrieved=r["retrieved"])
            for k, r in company.items()
            if k in ("annual", "key-ratios", "profile", "cash-flow", "share-holdings")
        },
        reason="INSUFFICIENT EVIDENCE",
        values={},
        periods=[],
        observations=[],
        checks={},
    )
    if conflicts:
        return dict(result, reason="CONFLICTING REPORTS")
    values = result["values"]
    result["observations"] = supplement(company, now, values)
    if (
        ratios
        and not 0
        <= (now - datetime.fromisoformat(ratios["retrieved"])).total_seconds()
        <= 30 * 86400
    ):
        ratios = {}
    for r in ratios.get("data", []):
        name = r["metric"]
        if name not in ("P/E", "P/B", "ROE", "ROCE"):
            continue
        for key, side in (("", "company"), ("sector_", "sector")):
            value = number(r.get(side), name in ("ROE", "ROCE"))
            if value is not None:
                field = key + name.lower().replace("/", "")
                if field in values and values[field] != value:
                    return dict(result, values={}, reason="CONFLICTING RATIOS")
                values[field] = value
    periods = {}
    for cell in annual.get("data", []):
        if cell["unit"] != "crore" or cell["metric"] not in (
            "revenue",
            "net_profit",
            "operating_profit",
        ):
            continue
        try:
            t = datetime.strptime(cell["period"], "%b %Y")
        except ValueError:
            return result
        if (t.year, t.month) > (now.year, now.month):
            return result
        periods.setdefault(t, {})[cell["metric"]] = cell["value"]
    dates = sorted(periods, reverse=True)
    result["periods"] = [dict(period=d.strftime("%b %Y"), **periods[d]) for d in dates]
    if (
        len(dates) < 2
        or dates[0].month != dates[1].month
        or dates[0].year - dates[1].year != 1
    ):
        return result
    if (now.year - dates[0].year) * 12 + now.month - dates[0].month > 18:
        return dict(result, reason="Annual results need refresh")
    a, b = [periods[d] for d in dates[:2]]
    if any(x.get("revenue", 0) <= 0 or "net_profit" not in x for x in (a, b)):
        return result
    values.update(
        revenue_growth=round(pct(a["revenue"], b["revenue"]), 2),
        net_margin=round(100 * a["net_profit"] / a["revenue"], 2),
        positive_years=sum(x.get("net_profit", 0) > 0 for x in periods.values()),
        earnings_years=sum("net_profit" in x for x in periods.values()),
    )
    if b["net_profit"] > 0:
        values["profit_growth"] = round(pct(a["net_profit"], b["net_profit"]), 2)
    if all("operating_profit" in x for x in (a, b)):
        margins = [100 * x["operating_profit"] / x["revenue"] for x in (a, b)]
        values.update(
            margin=round(margins[0], 2), margin_change=round(margins[0] - margins[1], 2)
        )
    if not sector or re.search(
        "bank|financ|insurance|lending|credit|nbfc", sector, re.I
    ):
        return dict(
            result, reason="Missing sector or unsupported financial-sector accounting"
        )
    if not ratios:
        return dict(result, reason="Key ratios need refresh")
    if (
        not all(
            k in values
            for k in (
                "margin_change",
                "profit_growth",
                "roe",
                "roce",
                "sector_roe",
                "sector_roce",
                "pe",
                "sector_pe",
            )
        )
        or values["sector_pe"] <= 0
    ):
        return result
    checks = {
        "Revenue growth": values["revenue_growth"] > 0,
        "Profit growth": values["profit_growth"] > 0,
        "Positive operating margin": values["margin"] > 0,
        "Margin held": values["margin_change"] >= 0,
        "Positive ROE above sector": values["roe"] > max(0, values["sector_roe"]),
        "Positive ROCE above sector": values["roce"] > max(0, values["sector_roce"]),
        "Profitable years": values["positive_years"] == values["earnings_years"],
        "Positive P/E below sector": 0 < values["pe"] < values["sector_pe"],
    }
    return dict(result, score=sum(checks.values()) * 12.5, checks=checks, reason=None)


def metrics(rows, tick):
    last, prev = rows[-1], rows[-2]
    tech = indicators(rows)
    prior = indicators(rows[:-1])
    price = last["close"]

    def average(n, end):
        if len(rows) - end >= n:
            return mean(x["close"] for x in rows[-n - end : len(rows) - end]) / 100

    span = last["high"] - last["low"]
    data = dict(
        close=price / 100,
        open=last["open"] / 100,
        high=last["high"] / 100,
        low=last["low"] / 100,
        volume=last["volume"],
        prev=prev["close"] / 100,
        prev_open=prev["open"] / 100,
        prev_high=prev["high"] / 100,
        prev_low=prev["low"] / 100,
        rsi=last["rsi"],
        prior_rsi=prev["rsi"],
        macd=tech["MACD"],
        signal=tech["Signal 9"],
        prior_macd=prior["MACD"],
        prior_signal=prior["Signal 9"],
        vwap=tech["VWAP 20 bars"],
        upper_band=tech["Upper BB"],
        lower_band=tech["Lower BB"],
        prior_upper=prior["Upper BB"],
        prior_lower=prior["Lower BB"],
        gap=pct(last["open"], prev["close"]),
        change=pct(price, prev["close"]),
        adx=tech["ADX 14"],
        atr_pct=10000 * tech["ATR 14"] / price,
        relative_volume=tech["Rel. volume"],
        turnover_cr=price * last["volume"] / 1e9,
        range_pct=100 * span / prev["close"],
        close_location=100 * (price - last["low"]) / span if span else None,
    )
    for n in [8, 21, 50, 200]:
        data["sma" + str(n)] = average(n, 0)
        data["prev" + str(n)] = average(n, 1)
    for n in [20, 63, 252]:
        if len(rows) > n:
            section = rows[-n - 1 : -1]
            data["high" + str(n)] = max(b["high"] for b in section) / 100
            data["low" + str(n)] = min(b["low"] for b in section) / 100
    for n in (20, 60):
        if len(rows) > n:
            data["volatility" + str(n)] = pstdev(
                pct(y["close"], x["close"]) for x, y in zip(rows[-n - 1 :], rows[-n:])
            )
    for n in HORIZONS:
        if len(rows) > n:
            data["return" + str(n)] = pct(price, rows[-n - 1]["close"])
    hits = detect(rows, tick)
    if tick and all(x["volume"] > 0 for x in rows[-31:]):
        codes = {e["id"] for e in hits}
        data.update({"p_" + name: int(name in codes) for name in NAMES})
    return data, hits
