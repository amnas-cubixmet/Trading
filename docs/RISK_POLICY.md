# Risk policy and security review

## Boundaries

This is a single-user paper application. Real-money execution, leverage, cash transfers and derivatives execution have no implementation. Keep the app on loopback. Never expose its ports or use a shared browser session. [Security policy](../SECURITY.md) documents host checks, local privileges and the handling of private data.

| Control | Default or behaviour |
| --- | --- |
| Live account | ₹10,000 initial virtual capital, configurable at creation. One long cash-equity position. |
| Size | Lesser of allocation and planned stop-risk capacity, then available liquidity and cash. Target risk 25 basis points and allocation ceiling 25%. |
| Loss controls | 1% daily planned loss capacity, 10% drawdown threshold, 2% stop, 4% target, 1.5% trailing drawdown and 90-minute time limit. These estimates cannot cap realised loss during gaps. |
| Admission | Fixed version trend-8-21.v2 and default risk configuration, valid positive tick, 35 complete minutes, valid bid/ask and displayed size, spread at most 30 basis points, consistent quotes, fresh session, active worker, audited evidence and no duplicate. |
| Session | Asia/Kolkata. Regular 09:15–15:30 session intersected with the provider's calendar and open segment. Entry cuts off at 15:20. Closing reductions attempted from 15:25. Special sessions excluded. |
| Failures | Unavailable quotes, stale clocks, missing book, order duplication, disconnection, auth errors, bad timestamps, missing evidence, critical conflicts or loss of worker health block new entries. An approved reduction still requires fresh executable data. |
| Costs | Daily trials use 5 bp estimated slippage and 10 bp fee per side. The live simulator models brokerage, exchange, regulatory, GST, STT and stamp components and rounds to paise. See [code](../backend/risk.py). Verify assumptions before interpreting returns. |

## Operational checks

1. Run a single worker. On restart replay pauses and a live session needs a new connection. Check positions before rearming. An existing unversioned live account cannot open new entries. Preserve the ledger for review. Any unresolved position must be handled through the reduce-only path with fresh quotes.
2. Check subscription count, clock freshness and worker status. A user can tighten quote deadlines. No AI process can relax a risk limit. Timeouts and invalid frames can prevent completion of the warm-up period.
3. Use Emergency stop to freeze simulation. A frozen or disconnected position remains open until valid data and appropriate recovery. Unlock checks integrity. Reconnect and rearm separately. No guaranteed exit at the displayed trigger.
4. Review the complete ledger. Daily replay caps trade size using the last completed bar's volume to avoid look-ahead. This is an estimate of executable liquidity. Limits and intrabar sequencing remain simplified.

## Threat review

Broker credentials stay in memory. Enter them only in the local interface. Use the read-only scope and disable Ollama cloud features. Scans use a bounded numeric interpreter, never Python evaluation. CSV string fields receive spreadsheet formula protection. Publisher text is untrusted. The Stock AI endpoint sends bounded derived information to installed models on loopback and validates structured replies. The local database, backups, endpoints and CSV files rely on OS privacy and disk security. Contracts cannot enter the cash directory. Stream stability, entitlement, slippage assumptions and financial suitability have no independent certification.

## Review branch safeguards

The [cash-guard.3 check](PAPER_EXECUTION.md) includes estimated entry and exit costs, slippage and adverse tick rounding in the position budget. It caps completed buy entries at five per IST day. A partial purchase consumes one entry. An invalid or future fill timestamp blocks further admission. The minute deadline and quote age both constrain entry. Disconnection invalidates proposals. A held position still needs a verified executable book for any reduction.

Before rearming, the simulator reconstructs each purchase, partial sale, open cost basis and completed result using the ordered execution history. It rejects a mismatched order instrument even if the cash total agrees. The [restart test](../tests/test_stocks.py) covers this failure. The current rule uses a fixed version and configuration allowlist. That check establishes software identity only. It cannot establish strategy profitability. There is no automatic model promotion, real-money route or independent live performance sample.

[Budget comparisons](BUDGET_PLANNER.md) cannot change the account, arm trading or increase exposure. The minimum after-cost reward is 1.25 times planned loss. Reduced fills face this test again. The threshold is experimental.
