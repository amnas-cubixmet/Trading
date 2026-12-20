# System boundaries and module contracts

This workstation serves one operator on one trusted computer. All brokerage credentials are optional. Without any feed credentials the operator can analyse previously verified snapshots. An absent dataset or stale subscription cannot create a live paper entry.

## Processes and data ownership

The Next.js terminal reads snapshots from the loopback FastAPI server. A single Uvicorn process holds the SQLite leader lock. It owns the replay loop, research consumer and optional market subscription. The browser can close independently. The research consumer computes outside write transactions. It reads immutable snapshots and writes studies. Trading never reads studies.

| Producer | Contract | Consumer and failure rule |
| --- | --- | --- |
| Upstox REST, Kite REST | Completed daily cash candles, stable instrument key, exchange and receipt times, price in paise, whole volume | Provider validation, database digest and Parquet storage. Reject a missing symbol, contradictory duplicates or invalid dates. |
| Upstox full V3 | Exchange trade clock, receipt time, trade price, depth and cumulative volume | Classifier checks session, age and subscription. The first incomplete minute is discarded. Live observation gaps over three seconds reset warm-up. |
| Research jobs | One to eight distinct instrument histories and SHA-256 snapshot identifiers | Queue cap eight waiting jobs. Repeated active requests share an ID. Reject checksum or source mismatch. Requeue interrupted work at startup. |
| Skill registry | Dataset map keyed by provider instrument, first entry primary | Deterministic agents return JSON evidence and elapsed milliseconds. Allocation runs only for multiple series. A failed agent fails the study. |
| Model registry | Six causal features at close t, response from t to t+1 | The evaluation engine returns errors, scored observations and latest estimates. Daily estimates are research-only. Independently fitted minute estimates may veto a live paper proposal. |
| Strategy validator | Ten fixed configurations, development and validation metrics, one candidate holdout | Research-only results cannot satisfy replay approval. Only the Strategy lab backtest archive can supply a replay test ID. |
| Local model panel | Study ID, up to three locally installed model names, numerical summaries | Schema accepts only observation and limitation. The UI displays individual errors. Model responses never enter an order or configuration parser. |
| Live decision engine | Previously completed minute bars, current exchange trade, best bid/ask, position, risk settings | Deterministic 8/21 trend and protective exits only. Entry checks include a daily loss budget, concentration, cash, available liquidity, drawdown and price gaps. |
| Paper ledger | Whole shares and paise. Every fill references an order with recorded approval | Persist decision, position, cash and execution evidence in one transaction. Recompute quantities, cash and fees on live fills and rearm. Freeze on failure. |
| Performance monitor | Order evidence and decision snapshots on state change, fills and minute boundaries while armed | Research tab displays the latest 40 events. Full live balance and fills stay in the live account record. |

## Evaluation protocol

- The forecast features are the last return, five- and twenty-session momentum, twenty-return volatility, normalised range and relative log volume. Expanding training starts at 60% of labelled rows. Normalisation is fitted on prior rows and refitted every twenty observations. Ridge and nearest neighbours are compared with a drift baseline and two deterministic directional agents. Errors are in basis points. Hit rate excludes exactly zero estimates or labels. These statistics measure forecasts, not achievable P&L.
- Discovery uses the earliest half for development and the next 30% for ranking. Eligibility requires one completed development trade and two completed validation trades. Rank by validation net percentage minus peak drawdown percentage. The final fifth starts flat and is evaluated once for the winning configuration with ordinary and doubled fee/slippage assumptions. A study is reproducible, but repeated operator selection after seeing a holdout can introduce selection bias.
- The quality check flags long calendar gaps, large opening jumps and zero volume. Review flags are not corporate-action corrections. Fewer than three completed holdout trades or nonpositive stress performance yields NO VALID SIGNAL. The alternate outcome is RESEARCH REVIEW ONLY.
- Allocation intersects dates across series and requires 100 common closes. Use the earliest 80% of common returns for covariance with 20% shrinkage toward the diagonal. Project gradient steps onto nonnegative weights summing to one. Compare against equal weights on the remainder. Assumptions include daily rebalancing, fractional weights and no costs. No orders are created. Provider-specific keys do not establish that two listings are economically distinct.
- Volatility uses 252 periods per year. Historical tail estimates are sample statistics. Bootstrap resampling assumes independent trades of unchanged size. Gross price histories may not reflect dividends, survivorship or corporate actions.

## Operations

An opt-in persistent switch schedules one study per previously unstudied primary snapshot, including existing eligible history. Turning it off stops periodic studies and automatic local panels. A closed paper trade can still schedule an isolated quantitative review. Queued studies finish. No download or live activation is implied. The research heartbeat uses a 15-second threshold. A long study may appear unavailable until completion. An unexpected infrastructure error makes the heartbeat unhealthy and triggers a retry. If a claim is stranded, restart the local API to recover it. The separate trading heartbeat expires after three seconds.

The API uses additive table creation. Existing historical records are preserved. Earlier paper fills can lack the newly recorded quote evidence. SQLite WAL coordinates local writers. Leader exclusivity applies to one configured data directory. Do not share it over a network filesystem. The current implementation rewrites account JSON at each transition. It has no measured exchange-scale throughput guarantee. Migrate to an append-only order journal and test recovery under load before expanding the live universe.

The [API specification](openapi.json), [schema snapshot](schema.sql) and [registry manifest](registry.json) are generated by running python -m scripts.contracts from the repo root. It uses a temporary database. Schema SQL describes storage and is not a migration command.
