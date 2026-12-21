# Feature completion matrix

[Master requirements](MASTER_FEATURE_SPEC.md) · [Audit by requirement](#audit-by-requirement) · [Limitations](KNOWN_LIMITATIONS.md)

Status as of 21 December 2026. **Tested** means the stated scope passed the named type of check. **Implemented** means a working code path exists with limited external validation. **Experimental** identifies research or safety behaviour that still needs independent evidence. **Blocked** identifies a missing entitlement, data source or runtime. **Planned** identifies remaining design or engineering work. A passing fixture test confirms program behaviour only.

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
| Cross-sectional factors and optional CPU challengers | Tested | Purged Qlib and NumPy paths, XGBoost and LightGBM comparisons on five NSE names. No superiority established. |
| Prospective daily outcomes and automatic calendar upkeep | Experimental | Immutable origin, overlap checks, denied revisions and restart tests. No verified forward observation yet. |
| Historical reinforcement learning | Experimental | Isolated CPU FinRL cost experiment. Too few executions for inference. |
| BERT sentiment | Blocked | Tested offline loader, no trained checkpoint. |

## Reading order

Start with [installation](LOCAL_INSTALLATION.md), [tests](TEST_RESULTS.md), [provenance](DATA_PROVENANCE.md) and [risk](RISK_POLICY.md). The [benchmark](STOCKEDGE_FEATURE_BENCHMARK.md) maps functional goals. Use [scans](SCAN_REGISTRY.md), [patterns](PATTERN_RECOGNITION.md), [momentum](MOMENTUM_METHODOLOGY.md), [financials](FUNDAMENTAL_SCORING.md), [rotation](SECTOR_ROTATION.md), [news](NEWS_VERIFICATION.md), [models](MODEL_VALIDATION.md) and [decisions](TRADE_DECISION_ENGINE.md) for specifics.

## Audit by requirement

All 227 entries in the owner’s 17 categories are mapped below. **Partial** indicates a narrower capability, with the outstanding part listed. Evidence links at each heading identify the relevant implementation and checks. A missing feature gets no test credit. Research calculations can pass an implementation test even when their investment merit remains unknown.

13 blocked · 40 experimental · 9 implemented · 55 partial · 2 planned · 108 tested. Each entry has a defined evidence boundary. Counts do not measure production readiness.

### 01. Live Market Intelligence

[freshness.ts](../apps/web/app/freshness.ts) · [freshness.test.mjs](../tests/freshness.test.mjs) · [live.py](../backend/live.py) · [test_transport.py](../tests/test_transport.py) · [test_workstation.py](../tests/test_workstation.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 01.01 | Real-Time NSE & BSE Market Data | Blocked | Awaiting authenticated open-session observations |
| 01.02 | Live Stock Price Monitoring | Experimental | Upstox V3 transport and expiry fixtures |
| 01.03 | Real-Time Volume Analysis | Experimental | Cumulative volume deltas with rollback veto |
| 01.04 | Live Market Depth Analysis | Experimental | Depth validity and top-level use only |
| 01.05 | Live Bid & Ask Analysis | Experimental | Spread and side-specific IOC prices |
| 01.06 | Market Breadth Intelligence | Tested | Local daily universe, exclusions visible |
| 01.07 | Live Sector Performance | Experimental | Fresh subscription means for at least two profiled members, no authenticated observation |
| 01.08 | Market Regime Detection | Implemented | Minute and daily indicator classification |
| 01.09 | Data Freshness Verification | Tested | Receipt, exchange and client clocks |
| 01.10 | Market Data Accuracy Validation | Partial | Tick, range and chronology checks, no second live vendor |

### 02. Autonomous AI Stock Discovery

[scans.py](../backend/intel/scans.py) · [scores.py](../backend/intel/scores.py) · [test_scans.py](../tests/test_scans.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 02.01 | Automatic Stock Market Scanning | Tested | Manifest-triggered local sweeps |
| 02.02 | AI-Based Stock Selection | Partial | Numerical votes can veto, language models never select orders |
| 02.03 | High-Probability Opportunity Identification | Blocked | Independent edge and calibration unestablished |
| 02.04 | Momentum Stock Discovery | Tested | Five daily horizons and ranked output |
| 02.05 | Breakout Stock Detection | Tested | Prior range rules and daily retests |
| 02.06 | Unusual Volume Detection | Tested | Relative-volume screens |
| 02.07 | Relative Strength Analysis | Tested | Matched benchmark dates |
| 02.08 | Sector Rotation Intelligence | Experimental | Sector cohorts require entitled company profiles |
| 02.09 | Stock Ranking System | Tested | Evidence totals and cross-sectional ranks |
| 02.10 | Multi-Factor Stock Scoring | Tested | Weighted momentum and rule breakdowns |
| 02.11 | Dynamic Opportunity Watchlist | Partial | Saved lists and refreshed ranks, no automatic membership |
| 02.12 | Automatic Weak Stock Rejection | Tested | Trend, volatility, quorum and missing-data vetoes |

### 03. Advanced AI Prediction & Research

[panel.py](../backend/intel/panel.py) · [test_panel.py](../tests/test_panel.py) · [test_experiments.py](../tests/test_experiments.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 03.01 | Machine Learning Stock Analysis | Tested | Historical tree, linear and neighbour comparisons |
| 03.02 | Probabilistic Price Direction Forecasting | Experimental | Logistic Brier and calibration error, no public probabilities |
| 03.03 | Trend Prediction Models | Experimental | Fixed return and trend baselines |
| 03.04 | Volatility Forecasting | Experimental | Weighted and rolling errors against future RMS |
| 03.05 | Multi-Model Prediction Ensemble | Tested | Fixed equal regression ensemble |
| 03.06 | AI Confidence Scoring | Blocked | No validated confidence product |
| 03.07 | Pattern Recognition Intelligence | Tested | Deterministic geometry, no claim of statistical edge |
| 03.08 | Market Behaviour Analysis | Partial | Descriptive returns, volatility and regime |
| 03.09 | Adaptive Strategy Research | Partial | Fixed challenger grid, no adaptation of active rules |
| 03.10 | Model Performance Monitoring | Partial | Historical windows and prospective record, no real follow-up yet |
| 03.11 | Model Drift Detection | Experimental | Error change above 25% triggers review, no formal drift test |
| 03.12 | Explainable AI Analysis | Partial | Numerical evidence and local role checks, Ollama unavailable |
| 03.13 | Prediction Uncertainty Assessment | Experimental | Interval and direction conflicts, no trade probabilities |

### 04. Professional Technical Analysis

[technical.py](../backend/technical.py) · [structure.py](../backend/intel/structure.py) · [test_patterns.py](../tests/test_patterns.py) · [test_forward.py](../tests/test_forward.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 04.01 | Multi-Timeframe Analysis | Tested | Interactive interval switch and separate intraday replay |
| 04.02 | Automatic Support & Resistance Detection | Tested | Prior highs and recent lows aligned to tick |
| 04.03 | Dynamic Trendline Detection | Experimental | Lines between two confirmed pivots only |
| 04.04 | Candlestick Pattern Recognition | Tested | Isolated shape and prefix tests |
| 04.05 | Chart Pattern Recognition | Tested | Twenty-five combined detectors, external labels missing |
| 04.06 | Price Action Analysis | Tested | Price change, daily extremes and comparison scans |
| 04.07 | Supply & Demand Zones | Experimental | Confirmed wick ranges only, no order inference |
| 04.08 | Breakout and Retest Detection | Tested | Six closing origins against prior twenty sessions |
| 04.09 | False Breakout Detection | Tested | Subsequent close across the level |
| 04.10 | VWAP Analysis | Tested | Volume-weighted typical-price proxy |
| 04.11 | RSI, MACD, EMA and ATR Analysis | Tested | Deterministic indicator suite |
| 04.12 | Volume Profile Analysis | Blocked | No reliable complete volume-at-price tape |
| 04.13 | Liquidity Zone Analysis | Blocked | Resting order history unavailable |
| 04.14 | Market Structure Analysis | Partial | Swing and range geometry only |
| 04.15 | Trend Reversal Detection | Partial | Moving average turns and exit rule |
| 04.16 | Relative Volume Analysis | Tested | Prior volume reference and zero-volume gate |

### 05. Verified Financial News Intelligence

[evidence.py](../backend/evidence.py) · [test_evidence.py](../tests/test_evidence.py) · [optional_lab.py](../tests/optional_lab.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 05.01 | Real-Time Financial News Monitoring | Partial | Scheduled RSS and explicit refresh, no streaming SLA |
| 05.02 | Official NSE & BSE Announcement Monitoring | Partial | BSE observed, NSE availability varies |
| 05.03 | Corporate Announcement Analysis | Partial | Topic, source and identity rules |
| 05.04 | Verified News Source Validation | Tested | HTTPS allowlist, chronology, issuer matching |
| 05.05 | Financial News Sentiment Analysis | Blocked | Offline BERT contract passed, trained checkpoint unavailable |
| 05.06 | Stock-Specific News Mapping | Tested | Exchange codes and dated ISIN binding |
| 05.07 | News Impact Assessment | Experimental | Rules with counterargument and dated market response |
| 05.08 | Earnings Announcement Monitoring | Partial | Financial results topic only |
| 05.09 | Corporate Event Intelligence | Partial | Official notices and structured actions |
| 05.10 | Economic Event Monitoring | Partial | Regulator feeds, no comprehensive calendar |
| 05.11 | Duplicate News Detection | Tested | URL and normalized fingerprint |
| 05.12 | Outdated News Rejection | Tested | IST date cutoff and separate archive |
| 05.13 | Original News Source References | Tested | Original links in browser |
| 05.14 | News Publication Timestamp Verification | Tested | Zoned publication and retrieval gates |
| 05.15 | Unverified News Rejection | Tested | Quarantine and conflict veto |

### 06. Fundamental Intelligence

[company.py](../backend/company.py) · [test_company_scans.py](../tests/test_company_scans.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 06.01 | Company Financial Health Analysis | Experimental | Structured provider report and missing fields |
| 06.02 | Revenue and Profit Growth Analysis | Experimental | Annual pairs with aligned periods |
| 06.03 | Earnings Quality Analysis | Partial | Cash conversion checks only |
| 06.04 | Debt Analysis | Partial | Debt fields where provided, no complete debt schedule |
| 06.05 | Cash Flow Analysis | Experimental | Structured cash-flow evidence |
| 06.06 | Valuation Analysis | Partial | Available provider ratios, missing inputs withheld |
| 06.07 | Fundamental Stock Scoring | Experimental | Minimum coverage and sector exclusions |
| 06.08 | Financial Statement Analysis | Partial | Structured provider summaries, no general PDF extraction |
| 06.09 | Peer Company Comparison | Partial | Same venue and sector, limited coverage |
| 06.10 | Institutional Holding Analysis | Partial | Structured shareholding fields, no flow history |
| 06.11 | Corporate Governance Risk Screening | Planned | Governance topic exists, no defensible governance score |

### 07. Autonomous Trading Opportunity Engine

[regime_policy.py](../backend/intel/regime_policy.py) · [test_attribution.py](../tests/test_attribution.py) · [selection.py](../backend/selection.py) · [outlook.py](../backend/outlook.py) · [test_stocks.py](../tests/test_stocks.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 07.01 | Automatic Intraday Opportunity Discovery | Experimental | Ranked live candidates tested on isolated feeds |
| 07.02 | Automatic Swing Trading Opportunity Discovery | Partial | Historical continuation and multi-day holds only |
| 07.03 | Automatic Positional Trading Opportunity Discovery | Partial | Holding trials through 90 sessions only |
| 07.04 | Multi-Strategy Opportunity Validation | Partial | Daily comparisons cannot qualify a live rule |
| 07.05 | Market Condition-Based Strategy Selection | Experimental | Historical rule choice frozen before final replay. No live switching or performance evidence |
| 07.06 | Entry Opportunity Ranking | Tested | Evidence, spread and deterministic tie break |
| 07.07 | Automatic Opportunity Revalidation | Experimental | Rechecked after evidence retrieval on fresh events |
| 07.08 | Bullish and Bearish Opportunity Detection | Partial | Both pattern directions, execution long only |
| 07.09 | No-Trade Condition Detection | Tested | WAIT, REJECT and insufficient evidence |
| 07.10 | Conflicting Signal Detection | Tested | Minute forecast disagreement veto |
| 07.11 | Low-Confidence Signal Rejection | Partial | Fixed gates, no calibrated confidence threshold |

### 08. Intelligent Entry & Exit System

[risk.py](../backend/risk.py) · [test_forward.py](../tests/test_forward.py) · [test_stocks.py](../tests/test_stocks.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 08.01 | Validated Entry Price | Experimental | Current ask, tick, depth, independently resized |
| 08.02 | Optimal Entry Zone | Partial | Conditional reference bands, optimality unproven |
| 08.03 | Dynamic Stop-Loss Calculation | Tested | Entry-derived tick stop and high-water trail |
| 08.04 | Target Price Calculation | Tested | Tick-rounded plan and simulated target |
| 08.05 | Multiple Profit Target Levels | Tested | Daily reference levels at one, two and three risk units |
| 08.06 | Risk-to-Reward Calculation | Tested | Round-trip fee estimate and net reward ratio |
| 08.07 | Trailing Stop-Loss | Tested | Persistent reduction request across partial fills |
| 08.08 | Entry Confirmation System | Experimental | Fresh quote, prior minute and veto chain |
| 08.09 | Exit Confirmation System | Tested | Protective conditions and fresh execution side |
| 08.10 | Invalid Setup Detection | Tested | Missing evidence, expired proposals and spread veto |
| 08.11 | Entry Timing Analysis | Partial | Clock windows only, no optimal timing claim |
| 08.12 | Trade Invalidation Conditions | Tested | Rule, trailing, risk and duration exits |
| 08.13 | Signal Expiration Management | Tested | Quote deadline and next-minute cutoff |

### 09. Professional Risk Management

[risk.py](../backend/risk.py) · [live.py](../backend/live.py) · [test_lab.py](../tests/test_lab.py) · [test_workstation.py](../tests/test_workstation.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 09.01 | Automatic Position Sizing | Tested | Integer budget, charges, adverse tick and independent veto |
| 09.02 | Capital Protection Engine | Tested | Cash, allocation, stop risk, ledger reconciliation |
| 09.03 | Maximum Daily Loss Protection | Tested | Planned daily allowance and risk reduction |
| 09.04 | Maximum Trade Risk Control | Tested | Estimated stop budget including friction, gaps can exceed it |
| 09.05 | Portfolio Exposure Management | Partial | Single cash position, no concurrent sector allocation |
| 09.06 | Volatility-Based Risk Adjustment | Partial | Abnormal volatility veto, no dynamic budget increases |
| 09.07 | Drawdown Protection | Tested | Peak equity gate |
| 09.08 | Correlation Risk Analysis | Partial | Historical correlations, simultaneous holdings disallowed |
| 09.09 | Liquidity Risk Assessment | Tested | Volume, book and participation caps |
| 09.10 | Overtrading Prevention | Tested | Cooldown, duplicate and five daily entry limit |
| 09.11 | Emergency Trading Kill Switch | Tested | Persistent stop, unlock and separate rearm |
| 09.12 | Market Event Risk Protection | Partial | Conflicts and data anomalies, no full event blackout calendar |

### 10. Quantitative Strategy Research

[attribution.py](../backend/intel/attribution.py) · [test_attribution.py](../tests/test_attribution.py) · [discovery.py](../backend/lab/discovery.py) · [stress.py](../backend/lab/stress.py) · [test_lab.py](../tests/test_lab.py) · [test_experiments.py](../tests/test_experiments.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 10.01 | Historical Strategy Backtesting | Tested | Next-open replay on completed histories |
| 10.02 | Multi-Timeframe Backtesting | Partial | Daily and separate intraday, no synchronized multi-rate fit |
| 10.03 | Walk-Forward Testing | Tested | Expanding chronological windows |
| 10.04 | Out-of-Sample Validation | Tested | Frozen final blocks within a run |
| 10.05 | Monte Carlo Simulation | Tested | Seeded block stress up to 10,000 paths |
| 10.06 | Transaction Cost Simulation | Tested | Explicit daily estimates and stress cases |
| 10.07 | Brokerage and Tax Calculation | Experimental | Component schedule, no verified contract note |
| 10.08 | Slippage Simulation | Tested | Adverse rounding and higher-cost scenarios |
| 10.09 | Strategy Parameter Optimisation | Partial | Fixed window grid only |
| 10.10 | Overfitting Detection | Partial | Purging, holdout and benchmark checks, no multiple-testing control |
| 10.11 | Look-Ahead Bias Prevention | Tested | Prefix invariance, embargo and next-open entry tests |
| 10.12 | Survivorship Bias Prevention | Blocked | No complete delisted and historic membership archive |
| 10.13 | Strategy Robustness Testing | Tested | Fee and adverse scenario comparisons |
| 10.14 | Market Regime-Based Performance Testing | Tested | Daily holdout results by original benchmark regime and volatility, sparse groups retained |

### 11. Autonomous Paper Trading

[engine.py](../backend/engine.py) · [review.py](../backend/review.py) · [test_stocks.py](../tests/test_stocks.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 11.01 | Real-Time Virtual Trading | Blocked | No authenticated real-session demonstration |
| 11.02 | Automatic Paper Trade Execution | Experimental | Full paper lifecycle in isolated integration tests |
| 11.03 | Realistic Order Execution Simulation | Experimental | Displayed-book partial fills, no queue model |
| 11.04 | Virtual Capital Management | Tested | Configurable starting capital and accounting checks |
| 11.05 | Automatic Entry and Exit Simulation | Tested | Isolated round trip, gap and partial reduction |
| 11.06 | Live Profit and Loss Tracking | Experimental | Fresh marks only, actual stream pending |
| 11.07 | Trade Performance Analysis | Tested | Realised net, fees and simulated performance |
| 11.08 | Automatic Trading Journal | Tested | Orders, decisions, references and close reviews |
| 11.09 | Historical Market Replay | Tested | Separate historical account, step and intraday controls |
| 11.10 | Trade Failure Analysis | Partial | Fee stress and exit reason, no causal attribution |
| 11.11 | Strategy Comparison | Tested | Nine daily families where data permits |
| 11.12 | Paper Trading Performance Validation | Partial | Historical metrics and offline tests, no live sample |

### 12. AI Self-Improvement & Learning

[attribution.py](../backend/intel/attribution.py) · [test_attribution.py](../tests/test_attribution.py) · [jobs.py](../backend/lab/jobs.py) · [outcomes.py](../backend/intel/outcomes.py) · [test_forward.py](../tests/test_forward.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 12.01 | Historical Trade Learning | Partial | Closed-trade follow-up jobs, no policy updates |
| 12.02 | Successful Trade Pattern Analysis | Experimental | Winners grouped by frozen entry regime, volume and version, no prospective sample |
| 12.03 | Failed Trade Pattern Analysis | Experimental | Grouped losses, fee reversals and double-fee stress tested on isolated trades |
| 12.04 | Prediction Error Analysis | Tested | Prospective match logic and exact-minute residual gate |
| 12.05 | Strategy Performance Evaluation | Tested | Out-of-sample metrics in simulator |
| 12.06 | Automated Research Experiments | Tested | Background job queue and post-trade scheduling |
| 12.07 | Model Retraining | Partial | Fixed reruns and explicit challenger fits, no auto training service |
| 12.08 | Model Version Comparison | Partial | Trial versions and comparisons within a run |
| 12.09 | Signal Quality Improvement | Blocked | Improvement requires independent observations |
| 12.10 | Independent Model Validation | Partial | Temporal holdout, no independent forward dataset yet |
| 12.11 | Controlled Model Deployment | Partial | Promotion prohibited, no deployment interface |
| 12.12 | Automatic Underperforming Model Rejection | Partial | Baseline failure visible, all challengers remain isolated |

### 13. Professional Trading Dashboard

[freshness.ts](../apps/web/app/freshness.ts) · [freshness.test.mjs](../tests/freshness.test.mjs) · [stocks.tsx](../apps/web/app/stocks.tsx) · [browser.py](../tests/browser.py) · [browser_research.py](../tests/browser_research.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 13.01 | Real-Time Interactive Stock Charts | Experimental | Minute chart wiring with client expiry, stream pending |
| 13.02 | AI-Ranked Stock Opportunities | Partial | Deterministic ranking with numerical vetoes only |
| 13.03 | Live Market Heatmap | Experimental | Subscription breadth and heatmap require fresh same-venue prices, no live-session confirmation |
| 13.04 | Sector Rotation Dashboard | Experimental | Local equal-member returns, sector data required |
| 13.05 | Stock Intelligence Panel | Tested | Browser stock detail, source clocks and analysis |
| 13.06 | Entry, Target and Stop-Loss Display | Tested | Tick-aligned gates with resize checks |
| 13.07 | AI Confidence and Risk Score | Blocked | No credible joint probability or risk score |
| 13.08 | Live Financial News Terminal | Partial | Dated verified releases refreshed periodically |
| 13.09 | Strategy Performance Dashboard | Tested | Historical comparison table and recorded trials |
| 13.10 | Paper Trading Dashboard | Tested | Virtual account, timeline and emergency controls |
| 13.11 | Portfolio Analytics | Partial | Single position and historical allocation study |
| 13.12 | Market Data Connection Status | Tested | Feed state, clocks, stale handling and settings |
| 13.13 | Detailed Trade Decision Explanation | Tested | Original evidence, reasons and simulated timeline |

### 14. Data Integrity & Reliability

[provider.py](../backend/provider.py) · [live.py](../backend/live.py) · [test_transport.py](../tests/test_transport.py) · [freshness.test.mjs](../tests/freshness.test.mjs)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 14.01 | Authorised Market Data Integration | Partial | Authorised historical endpoints observed, account pending |
| 14.02 | Live Data Timestamp Verification | Tested | Stream clock and local receipt fixtures |
| 14.03 | Stale Market Data Detection | Tested | Backend and browser deadlines |
| 14.04 | Missing Data Detection | Tested | Sparse bars, bad history and warm-up gates |
| 14.05 | Incorrect Price Detection | Tested | OHLC, tick, daily range and book validation |
| 14.06 | Market Data Cross-Validation | Partial | Same-provider overlap and benchmark checks only |
| 14.07 | Trading Session Validation | Tested | IST hours, exchange segment and calendar intersection |
| 14.08 | Market Holiday Detection | Experimental | Provider calendar gate, live holiday behaviour pending |
| 14.09 | Automatic Connection Recovery | Experimental | Transport recovery tests, manual rearm |
| 14.10 | Transparent Data Source Attribution | Tested | Provider, key, date and archive evidence |
| 14.11 | Zero Fabricated Market Data | Implemented | Provider-only intake with explicit gaps |
| 14.12 | Zero Fabricated News | Implemented | Linked records and unavailable state |
| 14.13 | Zero Fabricated Trading Signals | Implemented | Deterministic evidence and rejection path |

### 15. Local-First Professional Infrastructure

[store.py](../backend/store.py) · [prolab.py](../scripts/prolab.py) · [optional_lab.py](../tests/optional_lab.py) · [test_panel.py](../tests/test_panel.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 15.01 | Local AI Model Execution | Blocked | No Ollama runtime or trained sentiment checkpoint |
| 15.02 | Local Financial Database | Tested | SQLite, atomic writes, backups and recovery |
| 15.03 | Free and Open-Source Quantitative Libraries | Tested | Core CPU models and optional adapters |
| 15.04 | Authorised Upstox API Integration | Partial | Daily and public history observed, personal feed pending |
| 15.05 | Microsoft Qlib Integration | Tested | DatasetH with verified NSE observations |
| 15.06 | XGBoost and LightGBM Integration | Tested | CPU challenger comparisons on NSE histories |
| 15.07 | FinRL Research Integration | Experimental | Local A2C run with stress cases and no deployment |
| 15.08 | FinBERT Financial Sentiment Analysis | Blocked | Offline test model only, licensed weights required |
| 15.09 | Ollama Local AI Integration | Experimental | Loopback discovery and output controls tested in isolation |
| 15.10 | VectorBT Strategy Research | Planned | Evaluated, duplicate engine and licence review deferred |
| 15.11 | DuckDB Financial Data Storage | Tested | Real histories written to local Parquet via DuckDB |
| 15.12 | Automated Background Research | Tested | Queues, archived sweeps and automatic reviews |
| 15.13 | Secure Credential Management | Partial | Masked in-memory tokens, no OS credential vault |
| 15.14 | Complete System Audit Logs | Partial | Decision records and task history, no tamper-proof log |
| 15.15 | Zero Mandatory Paid API Dependency | Tested | Standard historical workflow without paid services |

### 16. Strict Trading Intelligence Rules

[main.py](../backend/main.py) · [selection.py](../backend/selection.py) · [test_workstation.py](../tests/test_workstation.py) · [test_evidence.py](../tests/test_evidence.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 16.01 | Never generate opportunities using fabricated or stale data. | Tested | Current execution requires live fresh inputs |
| 16.02 | Never guarantee trading profits or prediction accuracy. | Implemented | Explicit abstention and interpretation policy |
| 16.03 | Reject opportunities that fail independent validation. | Partial | Deterministic gates, forward strategy validation outstanding |
| 16.04 | Clearly distinguish live, delayed, historical and simulated data. | Tested | Provenance and stale-state checks |
| 16.05 | Provide evidence and reasoning for every trading signal. | Partial | Record path for proposals, no real session evidence |
| 16.06 | Prioritise capital protection over trading frequency. | Tested | Exposure, costs, count and stop limits |
| 16.07 | Validate strategies using unseen historical data and live paper trading. | Blocked | Live paper sample unavailable |
| 16.08 | Do not deploy unvalidated AI models. | Implemented | No promotion path for learned models |
| 16.09 | Do not execute real-money trades without explicit authorisation. | Implemented | No real-order or payment integration |
| 16.10 | Generate no trading signal when reliable evidence is insufficient | Tested | Missing-data, conflict, expiry and disagreement cases |

### 17. AI Capital Allocation & Budget-Based Trading Intelligence

[Method](BUDGET_PLANNER.md) · [Planner](../backend/budget.py) · [Risk](../backend/risk.py) · [Tests](../tests/test_budget.py) · [Browser](../tests/browser_budget.py)

| ID | Requirement | Status | Scope and limit |
| --- | --- | --- | --- |
| 17.01 | User-Defined Trading Budget | Tested | Six presets and custom whole rupees from ₹100 to ₹1 crore |
| 17.02 | Automatic Budget-Based Stock Discovery | Experimental | Current subscribed cash universe only. Authenticated market run outstanding |
| 17.03 | Affordable Stock Screening | Tested | Buy fees and adverse tick included before sizing |
| 17.04 | Intelligent Capital Allocation | Experimental | Deterministic sizing and abstention. No learned allocator |
| 17.05 | Automatic Share Quantity Calculation | Tested | Integer quantity limited by remaining risk, cash, volume and two-sided depth |
| 17.06 | Multi-Stock Portfolio Optimisation | Partial | Greedy comparisons by ISIN. No global search or simultaneous execution |
| 17.07 | Budget-Based Opportunity Ranking | Experimental | Net reward retention and risk discount. Forward merit unknown |
| 17.08 | Single-Stock vs Multi-Stock Allocation Comparison | Tested | One through four distinct instruments tested in isolation |
| 17.09 | Risk-Adjusted Capital Distribution | Tested | Combined planned loss respects one shared risk limit |
| 17.10 | Automatic Cash Reserve Management | Tested | Reserve derived from existing allocation ceiling |
| 17.11 | Maximum Affordable Position Calculation | Tested | Maximum whole purchase before risk, shown separately |
| 17.12 | Budget-Based Entry and Exit Planning | Tested | Tick-adjusted entry, target and stop with partial-fill checks |
| 17.13 | Estimated Gross Profit Calculation | Tested | Target proceeds less purchase amount after slippage |
| 17.14 | Estimated Net Profit Calculation | Tested | Both sets of estimated charges deducted |
| 17.15 | Potential Loss Calculation | Tested | Stop and gap scenarios. Realised loss may exceed either |
| 17.16 | Brokerage and Transaction Cost Analysis | Tested | Illustrative component charges on two venues |
| 17.17 | Break-Even Price Calculation | Tested | Smallest bid covering both sides under assumed fills |
| 17.18 | Capital Utilisation Monitoring | Implemented | Debit ratio and fresh paper exposure. Field verification pending |
| 17.19 | Portfolio Diversification Analysis | Partial | ISIN deduplication and largest weight. Sector and correlation constraints absent from baskets |
| 17.20 | Small-Capital Trading Strategy Research | Tested | Six presets on verified daily histories, separate from intraday selection |
| 17.21 | Automatic Unaffordable Stock Rejection | Tested | Rejects fees beyond available balance and protected cash |
| 17.22 | Automatic Low-Reward Opportunity Rejection | Tested | Exact net reward test including reduced fill size |
| 17.23 | Risk-to-Reward Optimisation | Experimental | Fixed hurdle and discount. No independently optimal threshold established |
| 17.24 | Capital Growth Tracking | Implemented | Cumulative closed net results and growth relative to starting virtual cash |
| 17.25 | Automatic Budget Reallocation After Paper Trade Exit | Tested | Isolated entry, completed exit, cooldown and updated sizing from settled balance |
