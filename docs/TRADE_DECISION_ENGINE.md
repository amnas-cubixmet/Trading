# Trade decisions and evidence

## Read the three decisions separately

| View | Inputs | Output | Execution authority |
| --- | --- | --- | --- |
| Advanced Scans and Chart Patterns | Dated histories and any explicitly dated company context | Rule matches and pattern occurrences | None |
| Stocks, Stock AI and Opportunities | Completed daily prices, technical checks and dated validation | Eligible, Needs confirmation, Rejected or Insufficient data | None |
| Live paper queue | Authenticated current quotes, observed minute bars, verified book, strategy version, publication audit and account | BUY, SELL, HOLD, WAIT, REJECT, EXIT or NO VALID SIGNAL as applicable | Independent simulation checks only |

### Daily research

The seven checks are SMA8 above SMA21, positive five-session change, volume reaching the prior 20-session mean, close above the prior 20 highs, ATR14 below 4% of price, positive ridge and neighbour outputs, and positive net reference results with at least three closed holdout trades. All seven are required for historical eligibility. Quality, affordability, range and liquidity can veto. The evidence count is neither a probability nor permission to trade.

A conditional breakout begins one tick beyond the higher of the latest high and prior resistance. The cap uses 20 basis points of headroom. A 2% initial stop and one, two and three gross risk units determine the downside and three targets. Reference size considers allocation, planned loss, estimated friction and volume. These are research levels for the next session. Execution uses a separate intraday rule.

### Automatic simulation

The user starts a read-only subscription and explicitly arms paper mode. The worker can then operate with the browser closed. Each cash equity builds its own complete minute history. The initial partial minute is discarded. Market classification and account reconciliation precede entry. The [fixed rule](../backend/selection.py) ranks eligible instruments using five-minute return and moving-average separation in basis points, less 20-return volatility and spread, plus five times relative volume capped at three. Nonpositive momentum, disagreement between ridge and neighbours or lack of a positive estimate can veto. No stock has to qualify.

The [budget score](BUDGET_PLANNER.md) discounts the technical score using estimated round-trip friction and net reward per unit of planned loss. Conflicting evidence removes a candidate before selection. Only the highest ranked eligible fresh stock can enter. All cash books must pass the required checks. The [financial evidence audit](../backend/evidence.py) supplies known references and rejects critical conflicts. The current technical rule operates without a news requirement. Adding a news-dependent strategy would require relevant verified evidence as well as explicit code review.

[Execution](../backend/live.py) rechecks the data clocks after evidence retrieval. Independent risk validation limits size, capital and loss capacity. The simulator estimates an entry at displayed ask plus adverse slippage and sells against the bid. Partial fills can leave residual shares. A stop is a trigger. The next valid executable price can be worse. Refer to the [risk policy](RISK_POLICY.md).

### Audit and learning

Paper Trades shows original evidence, precheck, strategy, costs, position changes and reductions. Reviews aggregate completed trades by date. Research can evaluate a subsequent daily history for the same instrument. That daily study cannot validate the minute strategy or deploy its findings. Scan archives store the input manifest and rule. Daily forecasts preserve their first computed record by version. Experiment trials store both successful calculations and insufficient-data results. No external AI service or broker execution system receives account records.

### Performance by original market conditions

[Attribution](../backend/intel/attribution.py) joins each daily result to the benchmark on the original signal date. It uses 81 consecutive aligned closes. A missing index observation clears the window. The latest 20 log returns are summed and compared with one population standard deviation of those returns times the square root of 20. The upper and lower thresholds separate Rising, Range and Falling. Recent volatility is compared with that of the previous 60 returns. Incomplete labels are counted separately. Strategies → Compare strategies displays results for the chosen rule's final block.

Paper Trades groups the latest 50 completed reviews by version, minute regime and relative volume below or at least one, using the stored entry evidence. Missing fields retain their own group. Each group shows the underlying count, net winners and losers, fees, net expectancy, fee reversals and results if the same fills incurred twice the fees. The fee-only stress keeps prices and quantities unchanged. An open position contributes no closed result. Partial reductions contribute one trade on final exit. Trigger counts use the last reduction. No group selects or retrains a strategy. See [tests](../tests/test_attribution.py).
