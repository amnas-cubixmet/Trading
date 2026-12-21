# Trading OS

A private, local workstation for Indian cash equity research. Upstox provides historical data and the optional streaming adapter. Kite Connect is an optional authenticated daily adapter disabled by default. Capital and executions are virtual. There is no broker trading client, payment API or way to unlock real orders. **Authenticated streaming is experimental and has not been verified in a live session.**

Start with **Stocks** to find a company and open its chart. **Stock AI** explains dated evidence in English and Malayalam. **Advanced Scans** supports 95 standalone rules, 705 combinations and saved expressions. Inspect the stored result to see its original evidence. **Opportunities** separates historical screening from live selection. **Chart Patterns**, **Momentum**, **Fundamentals**, **Sectors** and **Industries** expose source coverage and data gaps.

**Strategies** compares daily rules and model errors. **News** separates today's releases from the archive. **Watchlist** stores local choices. **Paper Trades** shows simulated decisions, fees and reviews. **Research** contains the historical contracts monitor and quantitative studies. Expand **Settings** for Data center, Local AI, Journal and System.

Read the [feature completion matrix](docs/FEATURE_COMPLETION_MATRIX.md), [local installation](docs/LOCAL_INSTALLATION.md), [test results](docs/TEST_RESULTS.md) and [risk controls](docs/RISK_POLICY.md). Market history and browser tests do not verify a live stream or a profitable strategy.

See the [methodology and audit](docs/terminal.md), [verification record](docs/verification.md), [provider notes](docs/providers.md) and [security policy](SECURITY.md).

## Budget planner

Open **Opportunities → Budget planner**. Choose virtual rupees and inspect the reserve, whole shares, estimated costs, break-even bid and loss scenarios. The [planner](docs/BUDGET_PLANNER.md) can retain all cash. A fresh live subscription is necessary for live comparisons. With completed equity history you can separately run **Historical budget study**. Only the first arming in Data center sets virtual starting capital. Paper Trades tracks capital after each close. Multi-stock baskets are research only.

## Pro research and audit

The [master specification](docs/MASTER_FEATURE_SPEC.md) maps the 17 research and safety categories to 227 review items. Check [current limitations](docs/KNOWN_LIMITATIONS.md) before enabling any simulation. The [architecture](docs/QUANTITATIVE_ARCHITECTURE.md), [skills](docs/SKILL_REGISTRY.md), [model registry](docs/MODEL_REGISTRY.md), [patterns](docs/PATTERN_REGISTRY.md), [strategies](docs/STRATEGY_REGISTRY.md) and [accounting rules](docs/PAPER_EXECUTION.md) identify each engine and its authority.

Compare stocks under Strategies after loading aligned histories and the matching index. [Qlib and boosted trees](docs/QLIB_INTEGRATION.md), [FinRL](docs/FINRL_RESEARCH.md) and [offline sentiment](docs/FINBERT_INTEGRATION.md) run separately. Review the [licences](docs/DEPENDENCY_LICENCES.md) and [forecast checks](docs/FORECAST_VALIDATION.md) first. Core installation requires none of those optional packages.

## Windows quick start

Use Windows x64 with Python 3.12 and the py launcher, Node.js 24 with npm, and Git. In PowerShell run

```powershell
git clone --branch feature/budget-planner https://github.com/amnas-cubixmet/Trading.git
Set-Location Trading
.\scripts\setup.ps1
.\scripts\start.ps1
```

The first command downloads the review branch. For subsequent launches run only the start script from the project root. The UI opens at http://127.0.0.1:3000 and the API runs on http://127.0.0.1:8000 with OpenAPI at /docs. Keep the computer and services awake. Closing the browser leaves the worker active. Pause or use Emergency stop before closing services. Use scripts/doctor.ps1, scripts/backup.ps1 and scripts/stop.ps1 as needed. The stop script terminates the two tracked process trees after checking launch times. Keep the default data directory for the Windows scripts.

On Linux or macOS use the following commands from the repo root. Start the web process in a second terminal.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix apps/web ci
npm --prefix apps/web run build
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
# second terminal
npm --prefix apps/web start
```

## Reading Stocks

- **Session history** shows dated closes and the research calculated for that session. Use the chart's Live button to inspect just that instrument on the subscription.
- **Live only** lists the subscribed instruments even when there is no local history. It waits for a verified streaming quote. A missing or expired quote hides current prices and the chart. A new chart starts after the initial partial minute. The screen can show index quotes, but only cash equities participate in the paper strategy.
- **Today’s news** lists primary releases by original publication date in India. Check **Source status** for failed requests and time precision. A matched BSE release offers **Research this stock** to open that issuer’s verified BSE history. Its link and timestamps are also available under **Company & news**. Archive and excluded items are separate.

## First research session

1. Expect DATA UNAVAILABLE on a new installation. In Stocks search NSE or BSE for a cash equity and select a result for up to three years of completed sessions. The star saves an instrument. Open Company & news for timestamped publications. To choose a custom range, open Data center and add the instrument first in the watchlist. Index instruments are for inspection only. The browser stores watchlist identifiers locally.
2. Select at least 40 completed trading sessions, e.g. all of 2025. Choose Fetch verified history. If the provider refuses access, stop and check availability and terms. There is no fallback price source. Inspect chart fetches additional intervals on demand. CSV uploads require the same dates and OHLCV as a fresh provider response. Prices use rupees with up to two decimal places. Use an ascending UTF-8 file with the header date,open,high,low,close,volume and ISO dates. Refresh compares 40 overlapping bars before appending into a new snapshot. A mismatch requires a separate download and manual corporate-action review.
3. The first daily history creates a paused ₹10,000 replay. Open Replay in secondary navigation. Step consumes one daily bar. Start plays 1, 2 or 5 bars per second. Portfolio shows fills, fees and decisions. Strategy lab runs the complete history with specified settings. Return to the lab and approve the tested configuration to archive the replay and create another account. Full-history reports and chart inspection reveal future prices outside the replay. Use a separate range for blind testing.
4. Use Reports for a JSON snapshot, fill CSV in paise, or printable results. Daily prices, fees, balances and P&L in the API use integer paise. Live feed quotes and technical price indicators display rupees. No data is redistributed by this repository.
5. Data center retrieves RBI, SEBI, BSE or NSE feeds on demand. Dates are shown at source precision. A missing publish time is never invented. Headlines and links are untrusted. Optional Local AI uses installed Ollama models on loopback port 11434. Use local weights only and disable cloud features in Ollama. No model downloads are required. Structured commentary cannot trigger a trade. Insufficient evidence produces NO VALID SIGNAL.

## Research desk

Open **Research** after loading verified histories. Select one dataset of at least 121 sessions for the main analysis. Add up to seven other instruments to compare allocation weights. Run study and inspect model errors, eligibility, holdout and cost stress. Enable automatic studies to analyse new or previously unstudied primary histories while the API remains open. Local model reviews require independently installed models. Research runs cannot change paper settings.

The optional Kite adapter requires an existing entitlement and an explicit TRADING_ENABLE_KITE=1 environment setting before API startup. No subscription is required for the standard workflow. For authenticated Kite history open Data center, choose NSE or BSE and dates, expand Kite Connect and enter the exact cash symbol, API key and access token. This route is experimental and has only been tested against an isolated contract fixture. Upstox remains the only implemented streaming transport.

Read the [architecture and module contracts](docs/architecture.md), [API guide](docs/api.md), [security policy](SECURITY.md) and [model and skill registries](docs/registry.json).

## Experimental live paper mode

Use only your authorised personal Upstox account. Generate a free [read-only Analytics Token](https://upstox.com/developer/api-documentation/analytics-token/) in the Upstox developer console. Check your account and exchange permissions. Enter it only on the local machine. Connecting also starts periodic personal news and company API requests. You can disable these under the source registry. Never paste it into chat, logs, Git, URLs or a screenshot. In Data center select a liquid cash equity first, add up to 19 other supported instruments, enter the token and click Connect. A successful HTTP request alone does not mean the feed is live. Wait for a full subscription, valid exchange and receipt clocks, open segment and verified holiday calendar. Reconnect manually with a renewed token after an authentication failure.

The standard session filter is weekdays 09:15–15:30 IST intersected with the provider calendar and NORMAL_OPEN. Special sessions are excluded. The chart aggregates observed trades into completed IST minutes and discards the first partial minute. Missing depth, a stale stream or broken continuity prevents execution. A gap longer than three seconds resets the warm-up. This can exclude illiquid instruments. New entries stop at 15:20, and an exit is attempted from 15:25 on valid quotes. There is no assumed fill during an outage.

Pause replay and enable live paper once the feed has fresh bids and offers. Entries require 35 consecutive complete minutes on the candidate. All subscribed cash equities compete for one position in one persistent virtual account. It defaults to ₹10,000, configurable at inception. It uses an 8/21 SMA trend rule, 25 bp planned risk, 1% daily loss threshold, 25% allocation cap, 10% maximum drawdown threshold, 2% stop and 4% target. Results appear in Paper Trades and the separate simulated ledger in Data center. Disconnect disarms and releases the subscription. Emergency stop also cancels pending replay orders, freezes positions and persists the block. Unlock runs integrity checks. Reconnect and re-enable separately. Never assume offline protection or a guaranteed exit price.

### Observe a connected session

With the local services running, connect in Data center during a regular exchange session. Leave live paper disabled. Check Stream diagnostics and run this command from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_feed --seconds 60
```

In an activated Python environment use `python -m scripts.verify_feed --seconds 60`. This only reads the local health and feed endpoints. It does not take credentials, send requests to the broker or arm the account. It checks coverage, quote age, advancing trade clocks, cash depth and session continuity. It prints aggregate observations without symbols or prices. Exit code 1 means the observation could not be verified. An idle stock can fail this check. A pass covers just that sample. Independently compare observations against your authorised terminal.

## Implementation and limits

- Next.js, TypeScript and [Lightweight Charts by TradingView](https://www.tradingview.com/) are paired with a FastAPI process, one SQLite leader lock and a supervised replay thread. Run a single worker. Use localhost on a trusted single-user machine. Host and origin checks protect browser mutations. Other local processes are trusted. No remote deployment, public forwarding or multi-user access.
- SQLite WAL stores hashed datasets, snapshots, notes and audit records in data/verified.db. DuckDB writes private Parquet files in data/warehouse. The previous development database is ignored. Back up both the SQLite snapshot and private warehouse. Restore only while stopped. Keep disk encryption and OS access controls enabled. The application does not encrypt its database. Live credentials stay in process memory and must be re-entered after restart.
- Historical backtests use one instrument, next-bar market or one-session discounted limit entries, partial fills with cancelled residuals, conservative stop priority on ambiguous held bars, estimated per-side fees and slippage. Protective exits start after the entry bar. Daily replay estimates capacity from the preceding completed session's volume. Final holdings are marked to the final close. Long-only, no leverage. Basis-point limits are model assumptions. Gaps, fees and discontinuities can exceed planned losses.
- Indicators include simple rolling RSI, first-observation seeded exponential smoothing, ATR, ADX, MACD, bands, trend, typical-price 20-bar volume-weighted average and regime estimates. Results can differ from broker charts. The benchmark is gross buy-and-hold. Three chronological flat-start evaluations and fixed-seed trade resampling estimate sensitivity. They do not establish future returns.
- Live fills use displayed ask/bid, displayed size, prior minute volume and slippage. The [illustrative intraday cost schedule](https://zerodha.com/charges/) includes brokerage, exchange, SEBI, GST, STT and stamp charges rounded up to paise. It is an estimate independent of the data vendor. Exact broker statements, special security groups, delivery charges and overnight conversion are outside scope.
- The paper strategy is experimental. Review the [known gaps](docs/terminal.md) before use. No live feed, account-specific entitlement or forecasting advantage is implied by the historical results.
