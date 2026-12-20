# Feature completion matrix

Status as of 20 December 2026. **Tested** means the stated scope passed the named type of check. **Implemented** means a working code path exists with limited external validation. **Experimental** identifies research or safety behaviour that still needs independent evidence. **Blocked** identifies a missing entitlement, data source or runtime. **Planned** identifies remaining design or engineering work. A passing fixture test confirms program behaviour only.

| Capability | Status | Evidence or remaining boundary |
| --- | --- | --- |
| Local startup, API, SQLite and Parquet | Tested | Linux browser and Windows startup checks. Existing database tables preserved. |
| Fourteen primary destinations and secondary settings | Tested | Stock-first Next.js terminal. Chromium navigation and 360 px overflow tests. |
| English and Malayalam | Implemented | Bilingual Stock AI and stock evidence. Full navigation and all report text are not translated. |
| Upstox cash directories, history and benchmark closes | Tested | Six cash histories and two index histories. Private local data. |
| Other provider options | Experimental | Kite daily adapter disabled by default and contract-tested. Other vendors reviewed only. |
| Live streaming and price clocks | Experimental | WebSocket decoder, freshness, reconnect, duplicates, clock limits and disconnect safety tested in isolation. |
| Personal entitlement and true live-session behaviour | Blocked | Requires an authorised Upstox session during regular trading hours. |
| Historical charts, indicators, price and fill coordinates | Tested | Actual historical chart, zoom, crosshair, overlays, timeframe and replay checks. |
| Live charts | Experimental | Observed minute aggregation and handling of incomplete windows tested with fixtures. |
| Calendar, corporate actions and historical membership | Implemented | Trading segment and calendar gates, overlap checks and gap review. Historical split adjustment, delisted universe and full tick histories remain unavailable. |
| Scan definitions and safe custom filters | Tested | 95 standalone and 705 combination configurations, missing-evidence checks, registry and private export. |
| 500 distinct standalone scan hypotheses | Planned | The combined screens reuse measurements. Additional independent rules require data and individual validation. |
| Automatic historical scans and evidence archive | Tested | Changed manifests, unchanged rerun, frozen inputs, digest failure and archived browser inspection. |
| 25 geometry detectors | Tested | Individual construction and leakage tests, historical events and subsequent gross returns. |
| Pattern quality against independent labels | Planned | Detection validity and out-of-sample trading value require separate labelled studies. |
| Daily momentum and universe breadth | Tested | Five horizons, sector and index input gates, local rankings, highs, lows, volume and descriptive forward checks. |
| Intraday momentum and portfolio marks | Experimental | Core minute score and quote expiry tested with fixtures. One open virtual position. |
| Company summary, annual quality, cash and ownership | Experimental | Structured period validation and conflicts tested in isolation. No authenticated filings comparison. |
| Sector heatmap and rotation | Experimental | Matched-member calculations tested in isolation. Requires actual company profile coverage. |
| Industry rotation | Blocked | Distinct industry membership unavailable from supported profile. UI reports the data gap. |
| Broader index rankings, institutional flows, IPOs, investment themes | Planned | Current index functionality is price monitoring and benchmark comparison. |
| BSE verification, IST filtering and archive | Tested | Genuine feed receipt and conservative identity tests. Publication does not guarantee truth. |
| Other official releases | Implemented | Enabled RSS adapters can encounter missing precision, empty responses or source errors. |
| Earnings, investor relations and conference calls | Planned | Period-bound summary and linked announcement support exists. General transcript, guidance, segment and issuer-document extraction remain open. |
| Fundamental model expansion | Planned | Sector-specific financial institutions, EPS, verified market capitalisation, leverage and interest coverage need additional sources. |
| Local multi-model role routing and output audit | Experimental | 11 roles, up to three installed models per review, isolated transport, refusal and extraction checks. |
| Actual model inference and resource comparison | Blocked | No installed local Ollama service available in the verification environment. |
| Conditional close ranges and model validation | Tested | Display gate, six estimators, quantile coverage, walk-forward and chronological final blocks. Predictive power unestablished. |
| Daily discovery and explanation | Tested | Daily evidence, status, conditions and counterarguments. No daily rule can authorise execution. |
| Daily research strategies and time exits | Tested | Up to nine families with 1–90 session holds, benchmark gating, fees and recorded trials. |
| Historical replay and strategy lab | Tested | Daily and intraday separation, causal sizing, stress tests, previous-engine approval rejection and new accounts. |
| Cash-only automatic paper simulation | Experimental | Fixed intraday strategy, independent risk, partial fills, exits, evidence and restart tests. No verified real-stream execution. |
| Independent loss controls and stop | Tested | Isolated entry vetoes and ledger recovery plus Chromium emergency stop and unlock. |
| Portfolio and watchlist | Implemented | Watchlist ranks, virtual ledger, single-position exposure, underlying quality, historical correlations and allocation research. Multi-position live accounting and banking imports are absent. |
| Derivative history | Tested | Isolated contract directory and read-only daily futures and option-pair observations with OI and strike PCR. |
| Real-time derivatives, aggregate chains, Greeks and IV | Blocked | Requires separately verified timestamped information. No derivative execution. |
| Research jobs and observability | Implemented | Automatic jobs, daily review records, input manifests, API health, diagnostics and logs. No automated promotion or external telemetry service. |
| Real-money restriction | Tested | No broker order or payment transport. Live account is virtual, cash-only and requires local arming. |

## Reading order

Start with [installation](LOCAL_INSTALLATION.md), [tests](TEST_RESULTS.md), [provenance](DATA_PROVENANCE.md) and [risk](RISK_POLICY.md). The [benchmark](STOCKEDGE_FEATURE_BENCHMARK.md) maps functional goals. Use [scans](SCAN_REGISTRY.md), [patterns](PATTERN_RECOGNITION.md), [momentum](MOMENTUM_METHODOLOGY.md), [financials](FUNDAMENTAL_SCORING.md), [rotation](SECTOR_ROTATION.md), [news](NEWS_VERIFICATION.md), [models](MODEL_VALIDATION.md) and [decisions](TRADE_DECISION_ENGINE.md) for specifics.
