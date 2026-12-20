from datetime import datetime

import pytest

from backend import company, provider
from backend.intel import scans, scores

NOW = datetime(2026, 12, 20, tzinfo=provider.IST)


def statement(label, a, b, yearly=False):
    return dict(
        category=label,
        history=[
            dict(period="Mar 2026" if yearly else "Sep 2026", value=a, change="+2.50%"),
            dict(period="Mar 2025" if yearly else "Jun 2026", value=b),
        ],
    )


def test_provider_changes_are_strict():
    payload = dict(
        units_in="crore",
        type="consolidated",
        income_statement=[statement("revenue", 101, 100, True)],
    )
    result = company.extract("T", "income-statement", payload, NOW)
    assert result[0]["change"] == 2.5
    payload["income_statement"][0]["history"][0]["change"] = "1.0% more"
    with pytest.raises(ValueError):
        company.extract("T", "income-statement", payload, NOW)


def test_quarter_pairs_and_cash():
    payload = dict(
        units_in="crore",
        type="consolidated",
        time_period="yearly",
        cash_flow=[statement("operating", 4, -2, True)],
    )

    def parse(part, data):
        return dict(
            data=company.extract("T", part, data, NOW), retrieved=NOW.isoformat()
        )

    shares = [
        statement("promoters", 25, 24),
        statement("mutual_funds", 8, 7),
        statement("fii", 10, 9),
    ]
    parts = {
        "share-holdings": parse("share-holdings", shares),
        "cash-flow": parse("cash-flow", payload),
    }
    q = scores.quality(parts, [], NOW)
    assert len(q["observations"]) == 4 and q["score"] is None
    for name in ["promoters", "institutions", "cash_turn"]:
        assert scans.matches(scans.BUILTINS[name]["formula"], q["values"])
    assert scores.quality(parts, ["conflict"], NOW)["values"] == {}
    parts["share-holdings"]["data"][1]["period"] = "Mar 2026"
    assert "promoters_change" not in scores.quality(parts, [], NOW)["values"]
    shares[0]["history"][0]["value"] = 101
    with pytest.raises(ValueError):
        parse("share-holdings", shares)
    payload["time_period"] = "quarterly"
    with pytest.raises(ValueError):
        parse("cash-flow", payload)
