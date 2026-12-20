"""Geometric examples live only in unit tests. They never enter a market store."""

import pytest

from backend.intel.patterns import NAMES, detect, study


def shape(code):
    series = [100] * 31
    candles = []
    bands = []
    if code in ("double_top", "double_bottom"):
        series[-21:] = [
            100,
            102,
            104,
            106,
            110,
            106,
            104,
            102,
            100,
            98,
            99,
            102,
            104,
            108,
            110,
            107,
            105,
            103,
            101,
            99,
            95,
        ]
    elif code in (
        "triple_top",
        "triple_bottom",
        "head_shoulders",
        "inverse_head_shoulders",
    ):
        series[-21:] = [
            99,
            102,
            105,
            110,
            104,
            101,
            99,
            101,
            105,
            120 if "head" in code else 110,
            105,
            101,
            99,
            101,
            104,
            110,
            107,
            104,
            103,
            101,
            95,
        ]
    elif code in ("rounding_bottom", "rounding_top"):
        series[-21:] = [100] * 4 + [97] * 4 + [94] * 4 + [97] * 4 + [100] * 4 + [102]
    elif code == "cup_handle":
        series[-26:] = (
            [100] * 4
            + [96] * 3
            + [92] * 6
            + [96] * 3
            + [100] * 4
            + [99, 98, 98, 99, 99, 102]
        )
    elif code in (
        "hammer",
        "shooting_star",
        "bull_engulf",
        "bear_engulf",
        "morning_star",
        "evening_star",
    ):
        series[-8:] = [106, 105, 104, 103, 102, 101, 100, 101]
        if code in ("hammer", "shooting_star"):
            candles = [(100, 101, 96, 101)]
        elif "engulf" in code:
            candles = [(102, 103, 99, 100), (99, 104, 98, 103)]
        else:
            candles = [(104, 105, 99, 100), (99, 100, 98, 99), (99, 104, 98, 103)]
    else:
        bands = {
            "ascending_triangle": [(105, 94), (105, 97), (105, 100)],
            "descending_triangle": [(106, 95), (103, 95), (100, 95)],
            "symmetrical_triangle": [(106, 94), (104, 96), (102, 98)],
            "rectangle": [(105, 95)] * 3,
            "rising_wedge": [(104, 94), (105, 97), (106, 100)],
            "falling_wedge": [(106, 96), (103, 95), (100, 94)],
            "bull_flag": [(105, 100), (104, 99), (103, 98)],
            "bull_pennant": [(105, 95), (104, 96), (103, 97)],
        }[code.replace("bear_", "bull_")]
        if "flag" in code or "pennant" in code:
            series[-22:-16] = [80, 84, 88, 92, 96, 100]
        series[-1] = 93 if code in ("descending_triangle", "rising_wedge") else 109
    if code in (
        "double_bottom",
        "triple_bottom",
        "inverse_head_shoulders",
        "rounding_top",
        "shooting_star",
        "evening_star",
        "bear_engulf",
        "bear_flag",
        "bear_pennant",
    ):
        series = [200 - x for x in series]
        candles = [
            (200 - o, 200 - floor_price, 200 - h, 200 - c)
            for o, h, floor_price, c in candles
        ]
        bands = [(200 - floor_price, 200 - h) for h, floor_price in bands]
    bars = [(c, c + 1, c - 1, c) for c in series]
    if candles:
        bars[-len(candles) :] = candles
    if bands:
        bars[-16:-1] = [
            ((h + floor_price) / 2, h, floor_price, (h + floor_price) / 2)
            for h, floor_price in bands
            for _ in range(5)
        ]
    return [
        dict(
            time=i,
            exchangeTime=i,
            received=i + 1,
            high=round(h * 100),
            low=round(floor_price * 100),
            close=round(c * 100),
            open=round(o * 100),
            volume=1000,
        )
        for i, (o, h, floor_price, c) in enumerate(bars)
    ]


@pytest.mark.parametrize("code", NAMES)
def test_independent_pattern_contract(code):
    rows = shape(code)
    found = {h["id"]: h for h in detect(rows, 5)}
    assert code in found
    h = found[code]
    assert h["end"] == 30 and h["start"] == 31 - h["sessions"]
    assert h["relativeVolume"] == 1 and h["breakout"] % 5 == h["invalidation"] % 5 == 0
    assert (h["breakout"] > h["invalidation"]) == (h["direction"] == "Bullish")
    flat = [dict(r, open=100, high=100, low=100, close=100) for r in rows]
    assert not detect(flat, 5)
    assert not detect(rows[:-1], 5)
    assert not detect(rows, None)
    assert not detect([*rows[:-1], dict(rows[-1], volume=0)], 5)


def test_later_candles_only_add_retrospective_results():
    rows = shape("bull_flag")
    old = study(rows, 5)["events"][0]
    assert old["after5"] is old["after20"] is None
    rows.extend(dict(rows[-1], time=i, close=11000) for i in range(31, 36))
    new = next(
        e for e in study(rows, 5)["events"] if e["id"] == old["id"] and e["end"] == 30
    )
    assert new["after5"] is not None and dict(new, after5=None) == old
