# Known limits and next verification

This branch is under review. Use [the completion matrix](FEATURE_COMPLETION_MATRIX.md) for individual acceptance decisions. No result establishes profitable trading or parity with a commercial product.

## Requires an external prerequisite

- **Streaming and live-market simulation.** Authorised Upstox entitlement, a currently open eligible exchange session and a healthy local worker are required. No authenticated stream, reconnect endurance, live paper round trip or execution latency was observed. Start with [disarmed verification](LOCAL_INSTALLATION.md). Never paste a token into a public issue or chat.
- **Financial information.** Official publication origin and issuer matching cannot establish the truth of every statement. Authenticated company feeds, full ownership and cash-flow coverage, distinct industry membership, point-in-time financial revisions, guidance, transcripts and independent editorial corroboration have gaps. Missing evidence stays unavailable.
- **Models.** No installed Ollama runtime or licensed trained sentiment checkpoint was available for inference. The offline BERT loader passed a fixture test. No trained tone, inference performance, calibrated success probability or model suitability is claimed. The optional lab was tested on Linux CPU only.
- **Market microstructure.** No full historical order book, broker queue, volume-at-price tape, consolidated institutional flow, option Greeks or live multi-strike chain. A single historical option pair cannot represent aggregate derivatives positioning.

## Method and scope

- The workstation scans selected subscriptions and locally loaded histories. The database is not an exchange-wide universe. Subscription breadth excludes stale prices. A sector average needs attributed current membership. The available observations lack a complete delisting history, historical membership, historical tick schedules and verified split and dividend adjustments. A gap check cannot reconstruct missing history.
- The 800 screens consist of 95 standalone rules and 705 conjunctions. The 25 geometric detectors have logic tests. Independent human labels, prospective forecasts, out-of-sample edge and generalisation across regimes are unresolved. The five-name historical panel is small and selection-biased. A failed baseline comparison remains visible. The 20-session study required more independent origins than were available.
- The strategy comparison covers daily holds. No daily score, optional research model, news sentiment or language output is deployable. One fixed intraday version can enter automatically after arming. It has no independent live performance record. One long position makes simultaneous portfolio concentration controls unnecessary for this version. Historical correlations do not bound future risk.
- Simulation uses simplified fill and cost assumptions. Live-market limit orders, guaranteed exits and real execution are unavailable. An interrupted session can leave an open virtual position. Historical replay and live-market simulation do not share balances. Outcomes require a later matching calendar and genuine subsequent data.

## Deployment

Use one backend worker, a private browser and loopback ports. CPU-intensive experiments can delay processing. A sleeping or powered-down computer cannot scan or trade. Tokens are kept in memory. Files, CSV, Parquet, backup copies and the optional research process rely on local OS protection. Checksums and application guards cannot protect against a compromised host. A checked SQLite backup excludes Parquet. Windows CI tests startup on a hosted runner. The user's computer has not been configured or verified.

## Budget planning

The [budget study](BUDGET_PLANNER.md) compares one daily rule. Basket selection is heuristic and does not model correlated liquidity shocks. Only one live-market simulated position may be open. No authenticated stream, broker charge reconciliation or forward performance sample was available for this change.
