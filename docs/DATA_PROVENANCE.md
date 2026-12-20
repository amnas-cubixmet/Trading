# Data provenance and local storage

## Sources

Read [provider permissions and review notes](providers.md) before use. The software is intended for personal local research. Broker or exchange access must be authorised for the account and use case. A successful historical response proves access only for that request. The application has no payment interface, public feed or automatic fallback subscription.

| Data | Origin | Controls |
| --- | --- | --- |
| Cash identity | [Upstox exchange master](https://upstox.com/developer/api-documentation/instruments/) | Venue, segment, key, supported security type, ISIN and directory tick. One current master per venue and date. |
| Session data | [Upstox V3 historical candles](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/) | OHLCV, date range, IST offset, duplicate conflicts, receipt, provider and digest. Prices in paise. |
| Benchmarks | Same historical API for NIFTY 50 and SENSEX | Observe the actual session labels. Exclude relative returns when either comparison date is unavailable. |
| Live | [Upstox V3 feed](https://upstox.com/developer/api-documentation/v3/get-market-data-feed/) | Read-only user authentication, full quote updates, sequence and clock checks, depth, trading segment and calendar. Entitlement unverified. |
| Contract history | Current master and dated candles | Separate derivatives directory, valid expiries within 180 days, explicit active keys. No account or replay routes for these contracts. |
| Company and news | [Financial sources](FUNDAMENTAL_SCORING.md) and [publication sources](NEWS_VERIFICATION.md) | Store receipt, period, issuer identifier, provider reference and available publication times separately. Never infer publication from retrieval. |

## Interpretation

- HISTORICAL describes completed observations. Daily midnight timestamps label a session. They do not indicate that the exchange traded at midnight. Completed-history requests end no later than yesterday in India.
- LIVE requires a qualified stream and fresh exchange and local clocks. DELAYED, STALE, MARKET CLOSED, DISCONNECTED or UNAVAILABLE cannot create an automatic entry. Transport connectivity is tracked separately from individual quote status.
- Scans and group statistics cover the local research universe. Each archive freezes the market inputs, latest available company context and benchmark. Current membership and later-retrieved statements cannot be used as point-in-time backtest features.
- Research → Futures & options requests up to ten prior calendar days. It selects a nearby expiry and one listed paired strike, optionally chosen by the user. The ratio is put open interest divided by call open interest at that strike on the same day. A missing leg, absent OI or zero denominator suppresses the ratio. Untraded derivative candles are skipped. A weekly expiry may have no matching future. The interface does not infer implied volatility, Greeks or aggregate full-chain activity. These responses are transient.

## Storage and upgrade

The local SQLite database holds snapshots, account state, publication metadata and experiment records. DuckDB writes Parquet for provider history. See the [schema](schema.sql) and [OpenAPI document](openapi.json). The existing schema version supports additive creation at startup of benchmarks, custom_scans, scan_inputs, scan_runs, research_trials and an exchange/rule lookup index. No existing data is dropped. Back up the database and warehouse before upgrade. Results and the private CSV contain restricted observations. Never attach them to a public issue or pull request.

Daily forecast revision daily-breakout.2 separates results after the opening-volume correction from prior cached calculations. Previous archived results remain readable. The replay reset gate requires a matching backtest of the requested configuration and historical digest under previous-volume.1. Rerun the backtest before resetting an old replay. A replay spanning the upgrade can contain fills from two accounting versions. Start a newly tested account for a like-for-like comparison.

A hash detects changed snapshot bytes. It is not an independent signature from an exchange. A compromised local machine can replace both records and hashes. Reference-date corporate actions require review when price gaps or overlapping histories disagree. Full split and dividend adjustment and historical exchange tick schedules are unavailable.

## Prospective settlement and optional studies

Revision daily-breakout.3 stores the original tick-rounded median. Older forecasts are retained and never imputed. Outcome rows refer to both immutable equity digests, benchmark identity and calendar receipt, original creation, actual session, receipt and evaluation time. Select each benchmark once through Momentum. When a recent venue equity advances beyond the stored calendar, the worker requests the corresponding index history at most once per six hours. It requires the new date, at least 21 overlapping sessions and exact agreement across shared dates and closes. Missing days, changes, corrupt digests or provider failure leave the existing series in place. Review revisions before a manual refresh. The [settlement contract](FORECAST_VALIDATION.md) specifies exclusion rules.

Panel studies use only the venue’s aligned, completed Upstox histories and index session dates. Corporate summaries and news are excluded from historical features. The current universe lacks a historical listing and delisting archive. Results are local sample comparisons. A verified history download does not establish a working WebSocket, personal entitlement or permission to redistribute data.
