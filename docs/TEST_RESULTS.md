# Verification record

## Category 17 · 21 December 2026 IST

- The original 963 Python checks grew to 988 passing tests, including 25 [budget tests](../tests/test_budget.py). One Starlette TestClient deprecation warning remains. Six Node tests passed, including independent budget expiry. Ruff lint and format, TypeScript, the Next.js production build and npm audit passed. See the [application workflow](https://github.com/amnas-cubixmet/Trading/actions/runs/50853326596) for runner status.
- A private download of 983 completed Upstox daily sessions per listing from 2 January 2023 through 18 December 2026 covered RELIANCE on NSE and BSE plus INFY, TCS, ICICIBANK and HDFCBANK on NSE. All six presets ran on every series. The evaluation slice was 4 March through 18 December 2026. This sample cannot establish unseen performance for the minute strategy.
- [Chromium](../tests/browser_budget.py) checked an offline paper account with genuine local history. All six presets, a custom ₹731 amount, invalid ₹99 input, the disabled execution control, disarmed settings handoff and widths of 360, 390, 430 and 1380 pixels passed. Run this script with Playwright on a disposable disarmed installation with at least one qualifying daily history.
- Controlled tests used isolated fixtures for fee thresholds, single and multi-stock comparisons, evidence conflicts, expiry, a thin book, acquisition, exit and reallocation. No live entitlement, authenticated open-session execution, fill quality or strategy advantage was verified. The original 202 requirements remain in order and 25 new items extend the inventory to 227.

## Earlier baseline

Checked 20 December 2026, Asia/Kolkata. These results apply to the reviewed branch. [Code check run](https://github.com/amnas-cubixmet/Trading/actions/runs/50635768842) covers application code at 4bb6c6d. The subsequent [documentation audit](https://github.com/amnas-cubixmet/Trading/actions/runs/50636092588) adds two tests. The regime selection study adds three more. Check the pull request for the newest Windows and Linux results. The [earlier record](verification.md) documents the original adapters, publication checks and limitations. No account credentials, market datasets, portfolio files or browser captures are included.

## Automated checks

| Check | Observed result |
| --- | --- |
| Earlier baseline | 75 Python tests and 3 Node tests passed. TypeScript passed. |
| Python 3.12 | 963 passed locally, including the 800 parameterised scan cases, 25 detector cases and two documentation checks. The optional runtime tests are separate. |
| Node 24 | 5 tests passed, covering quote freshness, publication-day rollover, proposal expiry and subscription breadth. |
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
- The clean browser test fetched the BSE RSS feed and displayed 27 same-day primary releases in the latest run. An earlier run saw 17. The live list changes as publications arrive. It checked their classification and official links. The authenticated company summary, ownership and cash-flow parsers were tested with isolated schema fixtures only.

## Pro research verification

| Exercise | Observed result |
| --- | --- |
| Repeated historical ingestion | A separate local store reproduced the six equity and two benchmark series counts above. The unattended overlap check accepted both 744-session benchmark downloads through 18 December. Isolated tests reject revisions, enforce initial selection and throttle retries. No new trading session was available to observe automated settlement. |
| Daily comparisons | All nine rules ran with a five-session holding parameter on each of five NSE histories. One history had no closed holdout groups. The view preserves empty evidence. Tests check that changing later observations cannot change earlier regime attribution. |
| Regime selection | All five NSE names had six validation labels each with a five-session holding parameter. No regime had a unique rule passing both windows. All five trials recorded insufficient evidence. A holdout trade was never forced. The separate selection tests verify final-block exclusion, the tie veto and next-open behaviour. |
| CPU panel | Five NSE histories aligned to 744 index sessions. With a five-session horizon, validation used 14 and 14 non-overlapping origins, then 28 in the last block. Ridge, XGBoost, LightGBM and the equal ensemble each failed to beat both baselines across all three windows. The 20-session run abstained with fewer than ten held-out origins. No challenger promoted. |
| FinRL | A seed-31 A2C experiment with 1,024 training steps had only two nonzero fills in each of three held-out cost tests. Marked returns were negative at 10, 20 and 40 bp per side. This is insufficient evidence for selection. |
| Optional runtimes | Three tests passed in a separate Python 3.12 Linux CPU environment with hub access disabled. Qlib panel equivalence, FinRL environment boundaries and a temporary untrained offline classifier exercised the adapter contracts. No trained checkpoint was used. |
| Paper guardian | Isolated tests cover expired proposals, adverse ticks, charges, daily entry count, duplicate frames, gaps, partial exits, fee allocation and safe restart. A changed instrument with unchanged cash prevented rearming. No live trade sample exists. |
| Audit integrity | The master inventory and matrix contain the same 202 IDs and requirements across 16 categories at that revision. Checks enforce status totals and relative file links. They cannot establish field performance. |

The observations concern one local cohort. Multiple passes over that history make it unsuitable for future independent selection. No licensed data files, model weights or private account records are published. For evaluation procedures see [forecast validation](FORECAST_VALIDATION.md) and [known limits](KNOWN_LIMITATIONS.md).

## Repeat locally

From an activated environment with dependencies installed, run

```sh
python -m ruff check backend tests scripts
python -m ruff format --check backend tests scripts --exclude quote_pb2.py
python -m pytest -q
node --test tests/freshness.test.mjs
npm --prefix apps/web run check
npm --prefix apps/web run build
npm --prefix apps/web audit --audit-level=high
```

For optional CPU studies follow [installation](LOCAL_INSTALLATION.md) and run `HF_HUB_OFFLINE=1 python -m pytest -q tests/optional_lab.py` in that environment. Use [Qlib](QLIB_INTEGRATION.md) and [FinRL](FINRL_RESEARCH.md) for the permitted historical runs.

For browser tests use a disposable TRADING_HOME and the two local production services described in [installation](LOCAL_INSTALLATION.md). They write simulated account state and test emergency stop. Install Playwright 1.62.0 and its Chromium build, or set CHROMIUM to a compatible local executable. Use a separate fresh backend for each workflow.

- Run `python tests/browser.py` against empty storage. Set CHECK_RELEASES=1 to include a permitted BSE retrieval. The test covers stock search, historical download, eight financial overlays and coordinates, zoom, fullscreen, missing feed and browser outage, five-minute replay, rule editing, save, run, CSV, archived evidence, chart occurrences, Malayalam, strategy comparisons, replay, stop, recovery, portfolio and mobile navigation.
- For `python tests/browser_research.py` first load at least three NSE equities and one BSE equity through the same completed date. Use at least 521 sessions and cover the full three-year benchmark window on NSE. The observed run used five NSE names and one BSE listing. Refresh both venue benchmarks under Momentum. The run exercises exchange switching, one-year ranking, chart patterns, model and strategy results, a multi-instrument correlation study, NIFTY historical derivatives and mobile layout. Availability of matched contracts and complete histories is necessary. A provider outage is a failed integration check, never grounds to use generated data.
- For streaming follow the disarmed observation instructions in [installation](LOCAL_INSTALLATION.md). A real authenticated open-market paper entry and exit, connection endurance, user-specific access, Kite data, company feeds and installed Ollama inference remain unverified. Live trade paths were exercised using isolated automated fixtures only.
