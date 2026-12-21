# Quantitative architecture and audit

Scope reviewed on 20 December 2026. Start with the [227 acceptance items](MASTER_FEATURE_SPEC.md), [evidence matrix](FEATURE_COMPLETION_MATRIX.md) and [test record](TEST_RESULTS.md).

## Paths and permissions

| Boundary | Input → output | Operational restriction |
| --- | --- | --- |
| provider, market, live | Upstox directory, REST candles and V3 frames → identified bars and quote windows | No quote generation from historical data. Daily history requires a completed date. Initial stream snapshots cannot create live signals. |
| store, stocks | SQLite snapshot → SHA-256 verification, enriched bars and dated forecast | New snapshots coexist with old ones. Local hashes detect accidental changes, not a malicious database administrator. |
| intel | Complete series → conditional levels, swing geometry, momentum, scans, research comparisons | Same-venue screens are bounded by history coverage. Dated context and company summaries cannot be treated as historical factors. |
| evidence, company | Allowed feeds and attributed disclosures → evidence, conflicts and uncertainty | A verified publication proves provenance only. Company conflicts veto entry. |
| lab, prolab | Historical factors → validation records and rejected trials | No deployment authority. Optional packages run from a separate Python process. |
| selection, risk | Completed minute and fresh quote → ranked candidate → independent veto | Only the fixed, versioned cash-equity rule can qualify. Historical candidates have no order authority. |
| engine, review | Approved virtual order → partial or complete fill → reconciled account and close review | Simulated only. Unobserved exits stay unresolved. |
| Next.js | Local API results → stock views, research and simulated timelines | Source clocks, availability and English or Malayalam context. Client freshness checks supplement server enforcement. |

## Audit findings

The original daily range output lacked a reliable observation of its eventual outcome. New forecasts freeze an exact tick-rounded median and retain an independent outcome table. A delayed snapshot cannot be backdated. The existing live sizing calculation omitted round-trip friction from the maximum stop budget. Both the preview and the execution check now use adverse rounding and estimated charges. Automated backups use a checked, staged SQLite copy. Prior manual backups are preserved.

Large stock views still share some legacy state and permissive TypeScript settings. Comparative experiments now live in a separate typed component. The chart library owns price/time conversion. The active feed remains one process with an in-memory connection lock and SQLite transactions. Do not horizontally replicate workers on the same directory. The optional CLI uses the local user's privileges and is not an OS sandbox. Avoid CPU-heavy training while armed.

## Reproducibility

Use [OpenAPI](openapi.json), [schema](schema.sql) and [registry](registry.json). Rebuild with `python -m scripts.contracts`. Startup creates missing tables, indexes and guards in place, preserving old accounts. SQLite is authoritative for snapshots and ledgers. Parquet contains private analysis copies. No raw series, named portfolios or learned weights belong in source control.

POST `/api/v1/intelligence/panel` accepts a local dataset name and horizon 1, 5 or 20. A web request runs the core numerical study only. GET at the same path with a dataset query returns the newest 20 records for that digest, including separate CLI studies. A recorded insufficient-evidence result indicates a completed refusal. A bad dataset identifier fails the request. No request field can select an executable, a file path, a model, a broker or a promotion action. The original individual-strategy endpoint excludes panel records.

The CLI records library versions, snapshot hashes, benchmark name, observed dates, factors and splits where applicable. The same dataset can be studied repeatedly. Repeated inspection makes a holdout part of development. Use a later independent date range before deciding on any challenger.

The [budget planner](BUDGET_PLANNER.md) reads the same ranked evidence as the worker. Only the worker can submit simulated entries. No portfolio or ledger migration is required.
