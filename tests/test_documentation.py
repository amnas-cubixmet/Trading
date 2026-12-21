"""Keep the acceptance inventory synchronized with the implementation audit."""

import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def test_feature_audit_covers_master_requirements():
    spec = (DOCS / "MASTER_FEATURE_SPEC.md").read_text(encoding="utf-8")
    audit = (DOCS / "FEATURE_COMPLETION_MATRIX.md").read_text(encoding="utf-8")
    requirements = re.findall(r"^- (\d\d\.\d\d) (.+)$", spec, re.M)
    rows = re.findall(
        r"^\| (\d\d\.\d\d) \| ([^|]+) \| (\w+) \| ([^|]+) \|$", audit, re.M
    )
    assert len(dict(requirements)) == len(requirements) == 227
    assert sum(k.startswith("17.") for k, _ in requirements) == 25
    assert {int(k[:2]) for k, _ in requirements} == set(range(1, 18))
    assert requirements == [(k, title) for k, title, _, _ in rows]
    counts = Counter(status for _, _, status, _ in rows)
    assert set(counts) <= {
        "Blocked",
        "Tested",
        "Implemented",
        "Partial",
        "Experimental",
        "Planned",
    }
    assert " · ".join(f"{counts[k]} {k.lower()}" for k in sorted(counts)) in audit
    assert all(scope.strip() for _, _, _, scope in rows)


def test_research_documentation_links():
    names = """
        MASTER_FEATURE_SPEC FEATURE_COMPLETION_MATRIX DATA_PROVENANCE QUANTITATIVE_ARCHITECTURE
        QLIB_INTEGRATION FINRL_RESEARCH FINBERT_INTEGRATION MODEL_REGISTRY SKILL_REGISTRY
        SCAN_REGISTRY PATTERN_REGISTRY STRATEGY_REGISTRY FORECAST_VALIDATION NEWS_VERIFICATION
        RISK_POLICY PAPER_EXECUTION TEST_RESULTS DEPENDENCY_LICENCES KNOWN_LIMITATIONS LOCAL_INSTALLATION
        STOCKEDGE_FEATURE_BENCHMARK PATTERN_RECOGNITION MOMENTUM_METHODOLOGY FUNDAMENTAL_SCORING
        BUDGET_PLANNER SECTOR_ROTATION MODEL_VALIDATION TRADE_DECISION_ENGINE
    """.split()
    for path in [ROOT / "README.md", *(DOCS / (k + ".md") for k in names)]:
        body = path.read_text(encoding="utf-8")
        assert body.startswith("# "), path
        for link in re.findall(r"\]\(([^)]+)\)", body):
            if link.startswith(("https://", "http://", "#")):
                continue
            assert (path.parent / link.split("#")[0]).is_file(), (path, link)
