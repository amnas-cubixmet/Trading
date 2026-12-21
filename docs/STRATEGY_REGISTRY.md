# Strategy registry

| Revision | Input and use | Eligibility |
| --- | --- | --- |
| daily-breakout.3 | [Daily research](../backend/outlook.py) with seven evidence checks, conditional levels and dated range forecasts | History only. An eligible candidate still needs a new minute decision. |
| daily-hold.1 | [Daily experiment](../backend/intel/experiments.py) comparing fixed signals over 1–90 sessions | Research only. A trial cannot change the minute rule. |
| regime.1 | [Attribution](../backend/intel/attribution.py) from aligned benchmark history | Describes outcomes in an experiment. Never chooses the trading rule. |
| previous-volume.1 | [Event replay](../backend/engine.py) of Trend, Breakout, Reversion or Momentum | Replay account only. Require a matching historical test for configuration and digest before reset. |
| trend-8-21.v2 | [Minute selection](../backend/selection.py) with [cash-guard.3](../backend/risk.py) | Only built-in long cash rule for locally armed live-market simulation. External performance and execution remain unverified. |

## Daily comparisons

Use at least 180 clean observations. The first 60% provides initial context. Replay two separate accounts over the next 20% and the last 20%. Each order depends on the completed signal bar and can first fill on a later bar. Apply the same holding-period and execution policy to each family. The relative-strength study requires the matching exchange benchmark at every required date. Missing groups remain absent.

| Rule | Trigger at close |
| --- | --- |
| Trend | SMA8 above SMA21 |
| Crossover | SMA8 newly above SMA21 |
| Reversion | RSI14 below 30 |
| Momentum | Five-session return greater than 2% |
| Breakout | Close exceeds the previous 20 highs |
| Volume | Rising close with at least twice the preceding 20-session mean volume |
| VWAP | Low reaches the 20-bar volume-weighted typical price and close finishes above it |
| Contraction | Last five returns less dispersed than the last 20, close above the previous five closes |
| Relative strength | 21-session return exceeds that of the matching index |

Each backtest is evidence for its own rule, costs, period and universe. A profitable daily sample cannot approve an intraday strategy. Read [decision logic](TRADE_DECISION_ENGINE.md), [validation](FORECAST_VALIDATION.md) and [paper execution](PAPER_EXECUTION.md). There is no self-deployment path. A strategy revision requires human review of the specification, test history, out-of-sample results, rejected trials and forward observations.

## Regime-based selection experiment

Strategies → Compare strategies → Strategy selection by market regime opens [regime-policy.1](../backend/intel/regime_policy.py). It runs with the chosen maximum holding period. This is historical research only. The fixed intraday rule never reads its output.

1. Withhold the final fifth of the series and its index observations from selection. Use the first three quarters of the remaining prefix for context. Split the rest into two chronological validation windows. Dates are stored on the trial.
2. For each benchmark regime seen in validation, test every family independently. Enter only on a signal close with that label. Begin each window with a flat virtual account. Use the same next-open fill constraints, time exits, stop and target rules as the daily comparison. An open position at the end disqualifies that rule for that regime.
3. Each window requires at least three completed positions, maximum drawdown below 10% and positive net results after subtracting the fees a second time. The fee stress holds fills fixed. These are exploratory thresholds chosen for this study. They are neither statistically estimated nor a live risk change.
4. Assign a rule only if exactly one passes both windows. Multiple passing families, a missing label and no passing rule each cause abstention. Store the complete comparison, including unsuccessful rules. Do not break ties by picking the best past return.
5. Freeze that mapping before replaying the final fifth. Use benchmark data through each signal close, with no signal on the last date since there is no subsequent open. The existing position rules continue even when the regime changes. The UI distinguishes signal matches from actual simulated fills. Compare marked net return and drawdown with the underlying gross return only when a test was run.

The benchmark digest covers the dated aligned series, including missing values. The source equity digest and benchmark receipt link to the stored inputs. [Automated checks](../tests/test_attribution.py) alter the entire final block, remove index coverage, force ties in isolated tests and exercise next-open replay. Overlapping hypotheses, few trades and prior inspection of these histories make the outcome exploratory. A zero selection count is a valid result. Never change thresholds in response to that block and describe the result as independently validated.
