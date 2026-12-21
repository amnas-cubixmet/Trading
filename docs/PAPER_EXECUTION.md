# Automatic cash-equity paper execution

All balances and fills are virtual. A paper order never reaches an exchange. The [data controls](DATA_PROVENANCE.md) and [risk policy](RISK_POLICY.md) apply even to a high-ranked opportunity.

## Account and admission

1. Create a historical account and leave replay paused. Keep the terminal private and first observe a permitted read-only stream with paper mode disarmed. Confirm the calendar, segment, provider clock, latency, depth and worker health for every selected cash equity.
2. Explicit arming starts a separate live-market paper account, initially ₹10,000 unless configured otherwise at creation. Existing capital must match on rearm. Regular NSE or BSE cash equities only. No index, contract, leverage, short, broker or payment path.
3. The worker discards the initial partial minute and requires 35 contiguous completed minutes for selection. [Ranking](../backend/selection.py) can abstain. An entry needs a single highest-ranked eligible proposal, complete synchronous books across the cash universe, verified timing, evidence review, approved fixed configuration, available cash and independent approval.
4. A proposal expires at the earliest of the configured quote deadline, three seconds from the last trade and the end of that exchange minute. The backend checks the clocks again after evidence I/O. The UI can hide a stale preview. No UI state can authorise a fill.

## Calculation and accounting

The [execution model](../backend/engine.py) uses integer paise. For a virtual buy, add five basis points to the best ask, then round up to a tick. For a sell, deduct five basis points from the bid and round down. The buy quantity is limited by whole-share capacity, the smaller of displayed ask and bid sizes and 1% of the last completed minute's shares. Sell against available bid size. Cancel an unfilled remainder. A partially completed protective exit remains pending until another executable quote. Historical replay additionally supports one-bar limit simulation. Live mode uses immediate book-based fills only.

The [cost model](../backend/risk.py) rounds each component up to a paise. These are illustrative research assumptions, with no implication that they match a particular broker, regulatory period or contract note.

| Component | Assumption |
| --- | --- |
| Brokerage | 0.03% per fill, capped at ₹20 |
| Exchange | NSE 0.00307% or BSE 0.00375% |
| SEBI | 0.0001% |
| GST | 18% of brokerage plus exchange and SEBI charges |
| STT | Sell turnover × 0.025% |
| Stamp | Buy turnover × 0.003% |

[Cash-guard.3](BUDGET_PLANNER.md) sizes using the adverse entry price, tick-rounded stop and adverse exit estimate including both sets of charges. It rejects net reward below 1.25 times planned loss at requested or reduced size, exhausted limits and unaffordable size. A gap can exceed this loss estimate. Stops and targets are triggers. The strategy attempts a reduction on a stop, target, trailing stop, reversal, adverse volatility, weak liquidity, risk breach, version failure, 90-minute holding limit or from 15:25 IST. An outage never fabricates a closing print.

A purchase adds fees to the position basis. Each reduction removes the integer proportion of remaining basis, with the final share carrying any remainder. Realised P&L is proceeds less sell charges and basis released. A trade closes only after all shares are sold. Reconciliation checks fill order, timestamps, instrument, approved side, quantity, fee components, turnover, cash, basis, interim P&L and closed results before rearm and after execution. A mismatch blocks simulation. No recovery path edits the ledger.

## Inspection and recovery

Open Paper Trades for the decision, original forecast, approvals, actual virtual fills, fees, exit reasons and review. An emergency stop freezes the simulation even with an open holding. Check the ledger and data before unlocking, reconnecting and rearming. A restart never implies a working connection. Keep snapshots and backups private. See [tests](TEST_RESULTS.md) for the distinction between fixture validation and open-market observations.
