# Strategy registry

| Revision | Input and use | Eligibility |
| --- | --- | --- |
| daily-breakout.3 | [Daily research](../backend/outlook.py) with seven evidence checks, conditional levels and dated range forecasts | History only. An eligible candidate still needs a new minute decision. |
| daily-hold.1 | [Daily experiment](../backend/intel/experiments.py) comparing fixed signals over 1–90 sessions | Research only. A trial cannot change the minute rule. |
| regime.1 | [Attribution](../backend/intel/attribution.py) from aligned benchmark history | Describes outcomes in an experiment. Never chooses the trading rule. |
| previous-volume.1 | [Event replay](../backend/engine.py) of Trend, Breakout, Reversion or Momentum | Replay account only. Require a matching historical test for configuration and digest before reset. |
| trend-8-21.v2 | [Minute selection](../backend/selection.py) with [cash-guard.2](../backend/risk.py) | Only built-in long cash rule for locally armed live-market simulation. External performance and execution remain unverified. |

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
