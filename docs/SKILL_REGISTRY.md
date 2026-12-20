# Skill registry

[Registered deterministic skills](../backend/lab/agents.py) run on verified local snapshot sets. The API exports their names and versions through the [registry](registry.json).

| ID | Revision | Output and limit |
| --- | --- | --- |
| quality | 1 | Missing-date candidates, large jumps and zero volume. Cannot infer missing corporate actions. |
| statistics | 1 | Empirical dispersion and tail observations. |
| indicators | 1 | Deterministic technical measures. Insufficient windows stay empty. |
| models | 1 | Forward model comparison and calibration diagnostics. |
| discovery | 1 | Training and validation grid with a separate final segment. |
| portfolio | 2 | Common-date relationships, allocation and held-out drawdown. No order authority. |

The [evidence roles](../backend/evidence.py) describe deterministic checks. The eleven [language review roles](../backend/intel/service.py) cover technicals, financials, publications, patterns, sectors, quantitative work, strategy, validation, rebuttal, explanation and summaries. They are task definitions, not eleven trained models. A review uses at most three installed local models. Unsupported output remains unverified. Language agreement cannot change a calculation or a guard decision. The optional classifier has its own input restrictions in [FinBERT](FINBERT_INTEGRATION.md).
