# Verification record

Linux x64, Python 3.12, Node 24, Chromium. Checks performed on 19 December 2026 using disposable private local storage.

| Check | Observed result |
| --- | --- |
| Clean Python virtual environment | Direct pins installed. 20 tests passed. Starlette emitted a TestClient/httpx deprecation warning. |
| Ruff, Next.js production build and TypeScript | Passed. npm audit returned zero known vulnerabilities at check time. |
| Chromium integration | Passed with empty state, actual NSE instrument search and historical download, chart, step, start, emergency stop, unlock, backtest, new account and navigation at 360 px. |
| Upstox daily | NSE RELIANCE returned 249 candles for 2025. Parquet round-trip count checked. A separate 123-bar CSV matched the provider and an incremental refresh produced 488 bars through 18 December 2026. |
| Additional chart requests | NSE RELIANCE five-minute history returned 375 bars, NIFTY 50 and BSE RELIANCE daily history returned five each for 1–7 January 2025. Other intervals have not been individually verified. |
| Official releases | Parsed 10 RBI, 30 SEBI and 30 BSE records. NSE announcements returned HTTP 503. |
| Live transport | No authenticated market WebSocket was established. No broker orders or payments. Synthetic data limited to isolated tests for decoding, gaps, clock/session checks, portfolio and simulated fills. No actual live trading performance measured. |
| Outstanding | Windows execution, authenticated socket behaviour, long-running reliability, broker-specific charges, local model inference, hardware profiles and a real 90-day validation are unverified. |

Reproduce with the installation steps in README, then run

```sh
python -m pytest -q
python -m ruff check backend tests
npm --prefix apps/web run build
npm --prefix apps/web audit
```

For browser acceptance, launch both servers against a new, empty temporary TRADING_HOME on the API side. This test creates and changes a paper account. Use an isolated environment with permitted access to public history. Install playwright==1.62.0, run python -m playwright install chromium, then python tests/browser.py. CHROMIUM may point to an existing executable. A provider revision can change assertions about record count. Do not replace unavailable prices with fixtures.

Before trusting live paper operation, verify session status, timestamps and spreads against an authorised terminal on an open day. Check disconnection, stale depth, expiry, reauthentication, manual restart, stop with an open position, and reconciliation at close. Record observations privately. No live check can enable real-money execution.
