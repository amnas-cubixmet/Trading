"""A bounded expression interpreter over named scalar observations. No eval or calls."""

import ast
import math
import operator
import re
from functools import lru_cache

from .patterns import NAMES

FIELDS = set(
    """close open high low volume prev prev_high prev_low prev_open high20 low20 high63 low63 high252 low252
sma8 sma21 sma50 sma200 prev8 prev21 prev50 prev200 rsi prior_rsi macd signal prior_macd prior_signal
upper_band lower_band prior_upper prior_lower vwap gap change return5 return21 return63 return126 return252
atr_pct relative_volume turnover_cr adx volatility20 volatility60 range_pct close_location
excess sector_excess momentum quality revenue_growth profit_growth margin margin_change roe roce pe sector_pe pb
sector_roe sector_roce sector_pb net_margin earnings_years positive_years
promoters_change fii_change mutual_funds_change retail_and_other_change other_dii_change operating_cash prior_cash
""".split()
) | {"p_" + name for name in NAMES}
OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Gt: operator.gt,
    ast.Lt: operator.lt,
    ast.GtE: operator.ge,
    ast.LtE: operator.le,
}


@lru_cache(2048)
def parse(formula):
    if not 0 < len(formula) <= 480 or not re.fullmatch(
        r"[a-zA-Z0-9_ .()=<>!+-]+", formula
    ):
        raise ValueError("Use field comparisons, numbers, parentheses, AND, OR and NOT")
    try:
        tree = ast.parse(formula.strip().lower(), mode="eval").body
    except (SyntaxError, RecursionError, ValueError):
        raise ValueError("Invalid scan syntax") from None
    if sum(1 for _ in ast.walk(tree)) > 120:
        raise ValueError("Rule too complex")
    required = set()

    def scalar(n):
        if isinstance(n, ast.Name) and n.id in FIELDS:
            required.add(n.id)
            return lambda v: v[n.id]
        sign = 1
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            n = n.operand
            sign = -1
        if (
            isinstance(n, ast.Constant)
            and type(n.value) in (float, int)
            and abs(n.value) <= 1e13
        ):
            return lambda v: sign * n.value
        raise ValueError("Unknown field or invalid numeric operand")

    def build(n):
        if isinstance(n, ast.BoolOp):
            parts = [build(x) for x in n.values]
            combine = all if isinstance(n.op, ast.And) else any
            return lambda v: combine(fn(v) for fn in parts)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            child = build(n.operand)
            return lambda v: not child(v)
        if (
            isinstance(n, ast.Compare)
            and len(n.ops) == 1
            and type(n.ops[0]) in OPS
            and isinstance(n.left, ast.Name)
        ):
            a, b = scalar(n.left), scalar(n.comparators[0])
            op = OPS[type(n.ops[0])]
            return lambda v: op(a(v), b(v))
        raise ValueError("Compare a named field to one number or another field")

    return build(tree), tuple(sorted(required))


def matches(formula, values):
    fn, fields = parse(formula)
    if any(
        type(values.get(k)) not in (int, float) or not math.isfinite(values[k])
        for k in fields
    ):
        return None
    return bool(fn(values))


def rule(key, description, category, formula):
    _, required = parse(formula)
    return dict(
        id=key,
        description=description,
        category=category,
        formula=formula,
        inputs=list(required),
        timeframe="1D",
        validation="Registry contract · tests/test_scans.py",
    )


# Each paired setup has a distinct market interpretation in the two directions.
SETUPS = [
    (
        "channel20",
        "Breakouts",
        "20-session range break",
        "close > high20",
        "close < low20",
    ),
    (
        "channel63",
        "Breakouts",
        "Quarter range break",
        "close > high63",
        "close < low63",
    ),
    (
        "year_extreme",
        "Price action",
        "Yearly price extreme",
        "high > high252",
        "low < low252",
    ),
    (
        "failed_break",
        "Support and resistance",
        "Rejected 20-session break",
        "low < low20 AND close > low20",
        "high > high20 AND close < high20",
    ),
    (
        "retest",
        "Support and resistance",
        "50-session average retest",
        "low <= sma50 AND close > sma50 AND prev > prev50",
        "high >= sma50 AND close < sma50 AND prev < prev50",
    ),
    (
        "gap_hold",
        "Gaps",
        "Full session gap retained",
        "low > prev_high",
        "high < prev_low",
    ),
    (
        "gap_fill",
        "Gaps",
        "Gap reversed by close",
        "open < prev_low AND close > prev",
        "open > prev_high AND close < prev",
    ),
    (
        "outside",
        "Price action",
        "Outside day reversal",
        "high > prev_high AND low < prev_low AND close > prev_high",
        "high > prev_high AND low < prev_low AND close < prev_low",
    ),
    (
        "inside",
        "Market structure",
        "Inside session bias",
        "high < prev_high AND low > prev_low AND close > open",
        "high < prev_high AND low > prev_low AND close < open",
    ),
    (
        "swing",
        "Market structure",
        "Directional high and low",
        "high > prev_high AND low > prev_low AND close > prev",
        "low < prev_low AND high < prev_high AND close < prev",
    ),
    (
        "short_cross",
        "Moving averages",
        "8/21 cross",
        "sma8 > sma21 AND prev8 <= prev21",
        "sma8 < sma21 AND prev8 >= prev21",
    ),
    (
        "medium_cross",
        "Moving averages",
        "21/50 cross",
        "sma21 > sma50 AND prev21 <= prev50",
        "sma21 < sma50 AND prev21 >= prev50",
    ),
    (
        "reclaim",
        "Moving averages",
        "Price crosses 21-session average",
        "close > sma21 AND prev <= prev21",
        "close < sma21 AND prev >= prev21",
    ),
    (
        "alignment",
        "Trend",
        "Three averages aligned",
        "sma8 > sma21 AND sma21 > sma50",
        "sma8 < sma21 AND sma21 < sma50",
    ),
    (
        "rsi_turn",
        "Momentum",
        "RSI leaves extreme",
        "rsi > 30 AND prior_rsi <= 30",
        "rsi < 70 AND prior_rsi >= 70",
    ),
    (
        "rsi_mid",
        "Momentum",
        "RSI midpoint cross",
        "rsi > 50 AND prior_rsi <= 50",
        "rsi < 50 AND prior_rsi >= 50",
    ),
    (
        "macd_turn",
        "Momentum",
        "MACD signal crossover",
        "macd > signal AND prior_macd <= prior_signal",
        "macd < signal AND prior_macd >= prior_signal",
    ),
    (
        "macd_zero",
        "Trend",
        "MACD zero crossover",
        "macd > 0 AND prior_macd <= 0",
        "macd < 0 AND prior_macd >= 0",
    ),
    (
        "band_break",
        "Volatility",
        "Bollinger band expansion break",
        "close > upper_band AND prev <= prior_upper",
        "close < lower_band AND prev >= prior_lower",
    ),
    (
        "band_return",
        "Volatility",
        "Return inside Bollinger bands",
        "close > lower_band AND prev <= prior_lower",
        "close < upper_band AND prev >= prior_upper",
    ),
    (
        "vwap_test",
        "Price action",
        "20-bar VWAP rejection",
        "low < vwap AND close > vwap AND close > open",
        "high > vwap AND close < vwap AND close < open",
    ),
    (
        "acceleration",
        "Momentum",
        "Week and month divergence",
        "return5 > 0 AND return21 < 0",
        "return5 < 0 AND return21 > 0",
    ),
    (
        "continuation",
        "Momentum",
        "Aligned weekly through quarterly returns",
        "return5 > 0 AND return21 > 0 AND return63 > 0",
        "return5 < 0 AND return21 < 0 AND return63 < 0",
    ),
    (
        "range_close",
        "Price action",
        "Wide session near extreme",
        "range_pct >= 2 AND close_location >= 90",
        "range_pct >= 2 AND close_location <= 10",
    ),
]
# A confirmation always adds a second measurement beyond the setup.
FILTERS = [
    ("participation", "Above-normal participation", "relative_volume >= 1.5"),
    ("turnover", "At least ₹10 crore turnover proxy", "turnover_cr >= 10"),
    ("trend", "Strong directional movement", "adx >= 25"),
    ("quiet", "ATR below 2%", "atr_pct < 2"),
    ("squeeze", "20-day volatility below 60-day", "volatility20 < volatility60"),
    (
        "long_trend",
        "Above rising 200-session average",
        "close > sma200 AND sma200 > prev200",
    ),
    ("benchmark", "Outperforming benchmark", "excess > 0"),
    ("peers", "Outperforming sector peers", "sector_excess > 0"),
    ("earnings", "Growing annual profit", "profit_growth > 0"),
    ("value", "Positive P/E below sector", "pe > 0 AND pe < sector_pe"),
]
SINGLE = [
    (
        "promoters",
        "Shareholding",
        "Promoters raised stake in latest quarter",
        "promoters_change > 0",
    ),
    (
        "institutions",
        "Shareholding",
        "Foreign institutions and mutual funds both added",
        "fii_change > 0 AND mutual_funds_change > 0",
    ),
    (
        "domestic",
        "Shareholding",
        "Domestic institutions added while foreign stake fell",
        "other_dii_change > 0 AND fii_change < 0",
    ),
    (
        "ownership",
        "Shareholding",
        "Retail and other stake rose as promoters reduced",
        "retail_and_other_change > 0 AND promoters_change < 0",
    ),
    (
        "cash_turn",
        "Cash flow",
        "Operating cash turned positive",
        "operating_cash > 0 AND prior_cash < 0",
    ),
    (
        "cash_drop",
        "Cash flow",
        "Positive operating cash deteriorated year on year",
        "operating_cash > 0 AND operating_cash < prior_cash",
    ),
    (
        "golden",
        "Moving averages",
        "50 crosses above 200",
        "sma50 > sma200 AND prev50 <= prev200",
    ),
    (
        "death",
        "Moving averages",
        "50 crosses below 200",
        "sma50 < sma200 AND prev50 >= prev200",
    ),
    ("dry", "Relative volume", "Volume dry-up", "relative_volume < 0.5"),
    (
        "burst",
        "Relative volume",
        "Heavy turnover on price gain",
        "relative_volume > 2 AND change > 0",
    ),
    (
        "distribution",
        "Relative volume",
        "Heavy turnover on price decline",
        "relative_volume > 2 AND change < 0",
    ),
    (
        "liquid",
        "Liquidity",
        "Liquid and narrow range",
        "turnover_cr > 10 AND range_pct < 2",
    ),
    (
        "expansion",
        "Volatility",
        "Realised volatility expansion",
        "volatility20 > volatility60 AND atr_pct > 3",
    ),
    (
        "growth",
        "Financial growth",
        "Sales and profit expansion",
        "revenue_growth > 0 AND profit_growth > revenue_growth",
    ),
    (
        "margin",
        "Profitability",
        "Positive and improving operating margin",
        "margin > 0 AND margin_change > 0",
    ),
    (
        "earnings",
        "Earnings performance",
        "Three or more profitable years",
        "positive_years >= 3 AND earnings_years == positive_years",
    ),
    (
        "efficiency",
        "Financial strength",
        "Capital efficiency above peers",
        "roe > sector_roe AND roce > sector_roce",
    ),
    (
        "valuation",
        "Valuation",
        "Dual relative discount",
        "pe > 0 AND pb > 0 AND pe < sector_pe AND pb < sector_pb",
    ),
    (
        "leaders",
        "Sector strength",
        "Leading sector and benchmark",
        "sector_excess > 0 AND excess > 0",
    ),
    (
        "resilience",
        "Relative performance",
        "Positive excess return on negative month",
        "return21 < 0 AND excess > 0",
    ),
    (
        "quality",
        "Financial strength",
        "Quality with positive earnings",
        "quality >= 70 AND net_margin > 0",
    ),
    (
        "momentum",
        "Momentum",
        "Momentum with improving participation",
        "momentum >= 70 AND relative_volume > 1",
    ),
]


def registry():
    base = []
    for key, category, description, up, down in SETUPS:
        for label, formula in (("up", up), ("down", down)):
            base.append(
                rule(key + "." + label, description + " · " + label, category, formula)
            )
    for key, name in NAMES.items():
        base.append(rule("pattern." + key, name, "Chart patterns", f"p_{key} == 1"))
    singles = [rule(k, d, c, f) for k, c, d, f in SINGLE]
    # Downside and reversal screens can select strong long-run stocks under pressure.
    # Never combine technical patterns with a filter implied by the detector.
    combined = []
    for setup in base:
        for key, description, condition in FILTERS:
            if setup["category"] == "Chart patterns" and key == "participation":
                # Display volume with every pattern already. Keep list compact.
                continue
            combined.append(
                rule(
                    setup["id"] + "." + key,
                    setup["description"] + " · " + description,
                    setup["category"],
                    "(" + setup["formula"] + ") AND (" + condition + ")",
                )
            )
    result = {r["id"]: r for r in base + singles + combined}
    return result


BUILTINS = registry()
