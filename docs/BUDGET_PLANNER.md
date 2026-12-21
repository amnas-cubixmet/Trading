# Capital allocation and budget planning

Open **Opportunities → Budget planner**. Choose ₹100, ₹500, ₹600, ₹1,000, ₹5,000, ₹10,000 or enter whole rupees up to ₹1 crore, with a ₹100 minimum. At ₹600 before any positions or losses, the standard policy reserves ₹450 and permits at most ₹150 including estimated fees. The planned loss allowance is ₹1.50. Even a share below ₹150 may exceed that allowance. All amounts are virtual.

## Live inputs and authority

[Selection](../backend/selection.py) uses the subscribed Upstox cash universe. It requires aligned fresh exchange minutes and two-sided books, 35 completed minutes for the candidate, positive technical evidence, model checks and a financial evidence audit. See [decisions](TRADE_DECISION_ENGINE.md). The feed must remain healthy and current. At expiry or loss of connection the terminal clears the comparison. When no setup passes it displays **NO SUITABLE OPPORTUNITY FOR CURRENT BUDGET.**

A preview is read-only. The Data center uses the selected amount at first explicit arming. An existing ledger retains its original capital. An alternative preview starts flat with its own limits and history and cannot override that ledger. The strategy can select only one position at a time. An open position blocks further entries. After a full sale the worker uses actual settled paper proceeds, net of fees, subject to cooldown and remaining daily risk. Disconnection and restart require recovery. The browser may close while the worker runs.

## Sizing and ranking

- [cash-guard.3](../backend/risk.py) uses integer paise. Cash maximum finds the largest whole purchase including buy charges, using the best ask plus five basis points rounded up to the exchange tick.
- The guarded debit plus the larger of stop and target sale charges must fit within 25% of equity while retaining at least 75% in cash. Stop risk including charges is capped at 0.25% of equity and must remain below the unused 1% daily limit. Other [risk limits](RISK_POLICY.md) still apply.
- Buy quantity is further limited to both best-side sizes and 1% of the preceding minute’s volume. Estimated target net reward must cover at least 1.25 times planned stop loss, including on a partial fill. This is a conservative design choice with no established predictive advantage.
- Rank eligible entries by technical score × net target reward / gross trigger gain × min(1, net target reward / twice the planned loss). Gross trigger gain uses the unslipped target trigger minus the adverse entry times shares. Technical score then instrument key resolve ties. No probability is inferred.
- The [basket comparison](../backend/budget.py) keeps the highest eligible listing per ISIN. It tests the first 32 whole sizes up to the guarded size for minimum viable lots and falls back to the verified full size. For each stock count, it prioritises rank while retaining sufficient stop capacity for the cheapest remaining lots by risk. It divides residual risk among positions subject to each size limit and rejects baskets exceeding either combined ceiling. A fee-rounding failure can return a leg to its minimum.
- The comparison presents one candidate per count found. The heuristic can miss combinations. Largest weight uses the largest debit divided by combined debit. Distinct securities do not ensure diversification. No cross-stock correlation, sector cap, guaranteed liquidity or simultaneous execution is assumed.

## Reading scenarios and results

The target and stop scenarios assume a bid at the corresponding trigger, then apply adverse slippage and round down. Actual exits use the available bid after a trigger. Gross gain includes the assumed fill slippage. Net gain also deducts both sets of [estimated charges](PAPER_EXECUTION.md). The break-even bid is the first tick whose estimated sale proceeds cover the full entry debit and sale fees. The stress scenario moves the bid 2% below the stop and doubles exit slippage. Losses can exceed this illustration. Conditional target outcomes do not establish a likelihood or expected return.

**Track capital** starts from original virtual cash and adds each fully closed net result. The planner’s mean uses only closed trades under the current guard on an approved account. It excludes partial exits until final settlement. An empty sample has insufficient evidence.

**Historical budget study** needs at least 180 verified daily equity sessions. It checks the snapshot digest, provenance, quality and tick metadata. The daily 8/21 trend rule starts flat in the last fifth of history. A signal can first execute at the next open. Five-session holding logic, replay stops, adverse 5 bp slippage and 10 bp fees per side apply. Returns include open marks and mean net uses completed trades. Presets and any additional selected budget use identical dates. Observations are reused across budgets. This comparison cannot validate the live minute rule, approve a model or modify either ledger.

See [API](api.md), [test results](TEST_RESULTS.md) and [known limitations](KNOWN_LIMITATIONS.md).
