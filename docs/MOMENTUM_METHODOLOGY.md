# Momentum methodology

Momentum measures historical strength from 0 to 100. It cannot estimate a probability of profit. [The calculation](../backend/intel/scores.py) uses 5, 21, 63, 126 or 252 sessions. Intraday uses 21 complete minute changes after at least 35 consecutive bars in a fresh subscription.

Let R be the simple percentage return across n changes, V the population standard deviation of those percentage changes, and U the square root of n. Clip every component to [0,1]. The design weights are fixed research choices.

| Component | Weight | Calculation before clipping |
| --- | ---: | --- |
| Return | 25 | 0.5 + R / (6 × U) |
| Consistency | 15 | Fraction of changes strictly positive |
| Alignment | 15 | Half a point each for close above SMA8 and SMA8 above SMA21 |
| Volume | 10 | 0.5 + sign(last change) × (volume / preceding 20-bar mean − 1) / 2 |
| Risk adjusted | 15 | 0.5 + R / (6 × V × U) |
| Index | 10 | 0.5 + (R − exchange benchmark return) / (6 × U) |
| Sector | 10 | 0.5 + (R − mean of other covered sector members) / (6 × U) |

Multiply by weight and round each contribution to three decimals. Sum and multiply by 100 divided by available weight. A zero return uses neutral volume alignment. Zero volatility, inadequate observations or missing required volume withhold the score. Optional aligned comparisons add 10 points of denominator each to a core of 80. Read the weight and starting session before comparing scores. A different denominator changes interpretation. No intraday peer or index is imputed.

Daily ranks cover one venue, with filters for a local watchlist and the single open virtual holding. Group scores are means and the heatmap ranks returns. Minute scores are suppressed on quote expiry, a missing minute, a feed gap or insufficient warm-up. They are informational and separate from the live strategy.

## Forward check

Start in the final fifth of a history, recompute the core score on each available prefix, advance five sessions per observation and measure the next five-session return. Compare all origins with those scoring at least 70. Suppress the conditional mean below five qualifying samples. The fixed design avoids using current membership in a historical test. This comparison is gross, retrospective and sensitive to sampling. Reusing the window for tuning invalidates its role as independent evidence. There is no published claim of outperformance.
