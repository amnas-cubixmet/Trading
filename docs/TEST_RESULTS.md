# Verification record

Checked 20 December 2026, Asia/Kolkata. These results apply to the reviewed branch. [Code check run](https://github.com/amnas-cubixmet/Trading/actions/runs/50605866891) covers the implementation at 0634799. The [earlier record](verification.md) documents the original adapters, publication checks and limitations. No account credentials, market datasets, portfolio files or browser captures are included.

## Automated checks

| Check | Observed result |
| --- | --- |
| Earlier baseline | 75 Python tests and 3 Node tests passed. TypeScript passed. |
| Python 3.12 | 940 passed with two local dependency deprecation warnings in the AnyIO pytest plugin and Starlette test client. The count includes 800 parameterised scan cases and 25 detector cases. |
| Node 24 | 3 tests passed for browser freshness handling and publication-day rollover. |
| Static checks | Ruff passed for backend, scripts and tests. TypeScript no-emit and the Next.js production build passed. |
| npm audit | Reported zero known vulnerabilities at the time of the check. This does not certify security. |
| Windows and Linux | Both GitHub Actions jobs passed for the code commit. Windows installed dependencies, built and tested, started the local services, checked the empty workstation and worker and stopped the services. No personal PC was accessed. |
| Chromium on loopback | Fresh installation and preloaded workflows passed on desktop and at 360 px. The optional model endpoint returned HTTP 503 with Ollama offline. The UI continued with deterministic evidence. |

## Genuine provider observations

- Queried Upstox exchange masters and retrieved completed daily candles from 2 January 2023 through 18 December 2026. NSE covered RELIANCE, TCS, INFY, HDFCBANK and ICICIBANK. BSE covered RELIANCE. Each series contained 983 sessions, 5,898 equity bars in aggregate. NIFTY 50 and SENSEX each returned 744 observations in the requested benchmark history. The second venue's listing is not a sixth distinct company.
- The registry evaluated 800 configurations per venue. For each venue, 568 had at least one instrument with all fields and 232 lacked required evidence. In this sample 56 configurations matched at least one NSE equity and five matched BSE. The other covered configurations returned no matches. The counts depend on the snapshot. Repeat sweeps with identical manifests stored no new runs. An archived match was reproduced for each venue.
- Applied pattern study to all six series. Each series returned between 63 and 92 occurrences across the detector family. That check does not imply that every pattern occurred or that any pattern is profitable.
- Ran nine historical strategy families with the aligned benchmark and six return estimators on a 983-session history. The final model evaluation contained 193 labelled observations. No performance, accuracy or profit claim follows from completing these runs.
- Ran the allocation skill on five NSE histories. Ten instrument pairs were compared on 785 training returns and 197 held-out returns. A test changes the last observation and checks that training coefficients and weights remain unchanged.
- Read the Upstox NSE contracts directory and daily V3 history. For the NIFTY 50 expiry of 29 December 2026 the directory had 185 paired strikes. The default selected strike and matching future produced seven observed sessions with volume and OI. Only that strike was inspected. No live chain, implied volatility or Greeks were verified.
- The clean browser test fetched the BSE RSS feed and inspected 17 same-day primary releases in its final run. The live list changes as publications arrive. It checked their classification and official links. The authenticated company summary, ownership and cash-flow parsers were tested with isolated schema fixtures only.

## Repeat locally

From an activated environment with dependencies installed, run

```sh
python -m ruff check backend tests scripts
python -m pytest -q
node --test tests/freshness.test.mjs
npm --prefix apps/web run check
npm --prefix apps/web run build
npm --prefix apps/web audit --audit-level=high
```

For browser tests use a disposable TRADING_HOME and the two local production services described in [installation](LOCAL_INSTALLATION.md). They write simulated account state and test emergency stop. Install Playwright 1.62.0 and its Chromium build, or set CHROMIUM to a compatible local executable. Use a separate fresh backend for each workflow.

- Run `python tests/browser.py` against empty storage. Set CHECK_RELEASES=1 to include a permitted BSE retrieval. The test covers stock search, historical download, eight financial overlays and coordinates, zoom, fullscreen, missing feed and browser outage, five-minute replay, rule editing, save, run, CSV, archived evidence, chart occurrences, Malayalam, strategy comparisons, replay, stop, recovery, portfolio and mobile navigation.
- For `python tests/browser_research.py` first load verified NSE and BSE equity histories with at least 521 sessions ending on a common date in the last three years. Refresh both venue benchmarks under Momentum. The run exercises exchange switching, one-year ranking, chart patterns, model and strategy results, a multi-instrument correlation study, NIFTY historical derivatives and mobile layout. Availability of matched contracts and complete histories is necessary. A provider outage is a failed integration check, never grounds to use generated data.
- For streaming follow the disarmed observation instructions in [installation](LOCAL_INSTALLATION.md). A real authenticated open-market paper entry and exit, connection endurance, user-specific access, Kite data, company feeds and installed Ollama inference remain unverified. Live trade paths were exercised using isolated automated fixtures only.
