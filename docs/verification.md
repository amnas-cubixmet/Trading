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

## Research extension verification

On 19 December 2026 a fresh disposable database received 983 daily bars each for NSE RELIANCE, INFY and TCS through 18 December 2026 from Upstox. The three-instrument job completed all six skills. Allocation used 197 later common returns. The primary study reported NO VALID SIGNAL due to insufficient closed holdout trades. This is evidence of pipeline operation only. No quotes or private report files are committed.

The expanded Linux suite passed 34 tests including model reproducibility, label alignment, holdout isolation, portfolio weights, snapshot corruption, queue recovery, model output rejection, live stream aggregation through a simulated execution and exported contract consistency. Two dependency deprecation warnings appeared locally. Ruff, TypeScript, production build, npm audit and Chromium browser acceptance passed. Browser coverage now includes submitting a study, viewing the results and checking mobile navigation. The Kite and Ollama adapters were exercised through isolated transport tests. No authenticated Kite, live Upstox or installed model inference was verified.

## Stock terminal and evidence upgrade

Checked on 19 December 2026 against disposable data directories. All vendor data, browser captures, credentials and private records are excluded from Git.

| Verification | Result |
| --- | --- |
| Baseline and upgraded tests | 34 baseline tests. 59 after the upgrade. Two local dependency deprecation warnings from anyio and Starlette. Ruff passed on backend, tests and scripts. |
| Browser and build | Next production build, TypeScript and Chromium passed. Tested an empty install, official search and 249 daily bars for 2025, eight research lines, chart-coordinate round trips during zoom, crosshair, fullscreen, five-minute paper replay, tab navigation at 360 px, stop and recovery, strategy approval, research and separate portfolios. Also checked a matched BSE PDF and registry in a 390 px browser. npm audit reported zero known vulnerabilities. |
| Windows | Standard GitHub Actions Windows runner installed Python and Node dependencies, built the production app, ran tests, started both loopback services without a browser, checked health and empty state, and stopped them. No user's Windows desktop, firewall or browser profile was accessed. |
| Live historical requests | Three NSE histories returned 983 bars each from 2 January 2023 to 18 December 2026. All eight Upstox REST intervals returned data. For RELIANCE the regular-session counts from 12–18 December were 1,875 one-minute, 375 five-minute, 125 fifteen-minute, 65 thirty-minute and 35 hourly candles. The longer 23 December 2025 to 18 December 2026 request returned 245 daily, 50 complete weekly and 11 complete monthly periods. |
| Financial evidence | BSE returned 30 entries representing 21 unique links. One issuer document appeared under ten codes. MOTHERSON had 488 BSE daily candles and the selected scrip matched an official filing. The 10 RBI items lacked a timezone and 30 SEBI items supplied date precision only. Both were excluded from verified Today. NSE returned 503. The official PIB RSS destination returned an empty channel. No authenticated Upstox news or fundamental statement was verified. |
| Research | Each long daily series produced 194 chronological interval evaluation observations. The daily screen rejected all three at the tested endpoints. The default trend replay produced enough closed observations for 10,000-path sensitivity tests on two of three histories. The third had zero completed trades and returned no distribution. These findings validate data flow only. |
| Isolated tests only | Real-time multi-symbol ranking, duplicate prevention, bid-limited gap exits, rollback, clock drift, credential expiry, local-model schema and output rejection, retrieval cutoffs, recycled articles, prompt injection and contradictory statements. No authenticated live WebSocket, actual local inference, broker order or subscription was used. |

The live decoder's field numbers and NORMAL_OPEN value were checked against the official V3 protobuf. Transport conformance is not evidence of actual account access, latency or trading performance. Complete an open-session observation with a locally entered token before relying on the live module.

## 20 December 2026 follow-up

The review branch started with 59 passing Python tests. Disposable local runs after these changes passed 75 Python tests and three Node tests. Ruff, TypeScript, the Next.js production build and npm audit passed. The two Python dependency deprecation warnings remain. No private data or screenshots are in this repository.

| Check | Observed result |
| --- | --- |
| Historical terminal | Chromium retrieved real NSE RELIANCE daily history for 2025 and five-minute bars. Verified chart coordinates, live-only empty state, loss of browser connectivity, return to dated history, replay, emergency stop, recovery, research workflow and 360 px navigation. |
| Public releases | One same-day BSE publication was accepted using the adapter’s IST clock assumption. Its code matched an ISIN in the BSE directory and the corresponding NSE equity. Chromium opened that BSE issuer’s historical chart and verified the original source link in Company & news. The mobile page had no document overflow at 360 px. |
| Missing evidence | The 10 RBI and 30 SEBI records retrieved lacked the required timezone or time precision. They were excluded from Today. NSE RSS returned HTTP 503. PIB returned no usable records. These observations apply to the requests made during this check. |
| Stream | The read-only observation script reported **NOT VERIFIED · DISCONNECTED** against an actual local backend without an account session. No live account entitlement, socket stability, authenticated company reports, actual Ollama inference or forward trading performance was established. |
| Isolated checks | Multi-instrument frame validation, stale and duplicate clocks, warm-up reset, transport cleanup, publication date rollover, issuer ambiguity, reporting conflicts, source failure and display expiry were exercised with fixtures confined to tests. |

Run `node --test tests/freshness.test.mjs` with Node 24. For live public-source browser checks use `CHECK_RELEASES=1` when running tests/browser.py against empty disposable services. Add `CHECK_ISSUER=1` on a separate fresh run to test the publication-to-stock path instead of the replay suite. The latter requires a current BSE announcement with directory coverage and sufficient issuer history. Source outages or an empty feed can prevent that check. No mock prices or news are substituted.
