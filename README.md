# Trading OS

A private, local workstation for Indian cash equity research. Upstox provides historical data and the optional streaming adapter. Kite Connect is an additional authenticated daily history source. Capital and executions are virtual. There is no broker trading client, payment API or way to unlock real orders. **Authenticated streaming is experimental and has not been verified in a live session.**

## Windows quick start

Use Windows x64 with Python 3.12 and the py launcher, Node.js 24 with npm, and Git. In PowerShell run

```powershell
git clone --branch feature/trading-os-foundation https://github.com/amnas-cubixmet/Trading.git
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

## First research session

1. Expect DATA UNAVAILABLE on a new installation. Search NSE or BSE for a listed cash equity in Data center. Add it first in the watchlist. Index instruments are for inspection only. The browser stores watchlist identifiers locally.
2. Select at least 40 completed trading sessions, e.g. all of 2025. Choose Fetch verified history. If the provider refuses access, stop and check availability and terms. There is no fallback price source. Inspect chart fetches additional intervals on demand. CSV uploads require the same dates and OHLCV as a fresh provider response. Prices use rupees with up to two decimal places. Use an ascending UTF-8 file with the header date,open,high,low,close,volume and ISO dates. Refresh compares 40 overlapping bars before appending into a new snapshot. A mismatch requires a separate download and manual corporate-action review.
3. The first daily history creates a paused ₹10,000 replay. Step consumes one daily bar. Start plays 1, 2 or 5 bars per second. Portfolio shows fills, fees and decisions. Strategy lab runs the complete history with specified settings. Return to the lab and approve the tested configuration to archive the replay and create another account. Full-history reports and chart inspection reveal future prices outside the replay. Use a separate range for blind testing.
4. Use Reports for a JSON snapshot, fill CSV in paise, or printable results. Daily prices, fees, balances and P&L in the API use integer paise. Live feed quotes and technical price indicators display rupees. No data is redistributed by this repository.
5. Data center retrieves RBI, SEBI, BSE or NSE feeds on demand. Dates are shown at source precision. A missing publish time is never invented. Headlines and links are untrusted. Optional Local AI uses installed Ollama models on loopback port 11434. Use local weights only and disable cloud features in Ollama. No model downloads are required. Structured commentary cannot trigger a trade. Insufficient evidence produces NO VALID SIGNAL.

## Research desk

Open **Research** after loading verified histories. Select one dataset of at least 121 sessions for the main analysis. Add up to seven other instruments to compare allocation weights. Run study and inspect model errors, eligibility, holdout and cost stress. Enable automatic studies to analyse new or previously unstudied primary histories while the API remains open. Local model reviews require independently installed models. Research runs cannot change paper settings.

For authenticated Kite history open Data center, choose NSE or BSE and dates, expand Kite Connect and enter the exact cash symbol, API key and access token. This route is experimental and has only been tested against an isolated contract fixture. Upstox remains the only implemented streaming transport.

Read the [architecture and module contracts](docs/architecture.md), [API guide](docs/api.md), [security policy](SECURITY.md) and [model and skill registries](docs/registry.json).

## Experimental live paper mode

Use only your authorised personal Upstox account and [official authentication flow](https://upstox.com/developer/api-documentation/authentication/). Obtain a current token locally. Never paste it into chat, logs, Git, URLs or a screenshot. In Data center select a liquid cash equity first, add up to 19 other supported instruments, enter the token and click Connect. A successful HTTP request alone does not mean the feed is live. Wait for a full subscription, valid exchange and receipt clocks, open segment and verified holiday calendar. Reconnect manually with a renewed token after an authentication failure.

The standard session filter is weekdays 09:15–15:30 IST intersected with the provider calendar and NORMAL_OPEN. Special sessions are excluded. The chart aggregates observed trades into completed IST minutes and discards the first partial minute. Missing depth, a stale stream or broken continuity prevents execution. A gap longer than three seconds resets the warm-up. This can exclude illiquid instruments. New entries stop at 15:20, and an exit is attempted from 15:25 on valid quotes. There is no assumed fill during an outage.

Enable live paper explicitly after 35 consecutive complete minutes and pause historical replay first. There is one persistent live account bound to its first instrument and capital. It uses an 8/21 SMA trend rule, 25 bp planned risk, 1% daily loss threshold, 25% allocation cap, 10% maximum drawdown threshold, 2% stop and 4% target. Results appear in the separate simulated ledger in Data center. Disconnect disarms and releases the subscription. Emergency stop also cancels pending replay orders, freezes positions and persists the block. Unlock runs integrity checks. Reconnect and re-enable separately. Never assume offline protection or a guaranteed exit price.

## Implementation and limits

- Next.js, TypeScript and [Lightweight Charts by TradingView](https://www.tradingview.com/) are paired with a FastAPI process, one SQLite leader lock and a supervised replay thread. Run a single worker. Use localhost on a trusted single-user machine. Host and origin checks protect browser mutations. Other local processes are trusted. No remote deployment, public forwarding or multi-user access.
- SQLite WAL stores hashed datasets, snapshots, notes and audit records in data/verified.db. DuckDB writes private Parquet files in data/warehouse. The previous development database is ignored. Back up both the SQLite snapshot and private warehouse. Restore only while stopped. Keep disk encryption and OS access controls enabled. The application does not encrypt its database. Live credentials stay in process memory and must be re-entered after restart.
- Historical backtests use one instrument, next-bar market or one-session discounted limit entries, partial fills with cancelled residuals, conservative stop priority on ambiguous held bars, estimated per-side fees and slippage. Protective exits start after the entry bar. Daily volume is an ex-post participation approximation. Final holdings are marked to the final close. Long-only, no leverage. Basis-point limits are model assumptions. Gaps, fees and discontinuities can exceed planned losses.
- Indicators include simple rolling RSI, first-observation seeded exponential smoothing, ATR, ADX, MACD, bands, trend, typical-price 20-bar volume-weighted average and regime estimates. Results can differ from broker charts. The benchmark is gross buy-and-hold. Three chronological flat-start evaluations and fixed-seed trade resampling estimate sensitivity. They do not establish future returns.
- Live fills use displayed ask/bid, displayed size, prior minute volume and slippage. The [illustrative intraday cost schedule](https://zerodha.com/charges/) includes brokerage, exchange, SEBI, GST, STT and stamp charges rounded up to paise. It is an estimate independent of the data vendor. Exact broker statements, special security groups, delivery charges and overnight conversion are outside scope.
- Missing pieces include verified live session and recovery tests, automated corporate action reconciliation, full exchange calendar exceptions, multi-symbol execution, historical intraday strategy execution, independent cross-provider checks, scheduled reports, fundamental filings extraction, a larger specialised agent catalogue and independent language model accuracy benchmarks. This is a review build.

See [provider notes](docs/providers.md) and [verification](docs/verification.md).
