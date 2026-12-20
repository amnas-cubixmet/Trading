# Scan registry

## How to use it

In Advanced Scans select NSE or BSE, search by formula or name, review the required fields and run the rule. Edit the formula to change thresholds. Combine adds a second expression. Save scan stores a named definition locally. With matches filters by the latest recorded result for each rule. Inspect recorded run re-evaluates the frozen inputs and checks the input digest, exchange, session, count and coverage. The stock link opens today's locally available chart. A private CSV includes formula, source, period, run and receipt metadata. Keep it local and comply with provider permissions.

## Inventory and tests

There are **95 standalone configurations and 705 conjunctions** in the initial 800. The 95 consist of 24 two-direction setups, 25 pattern indicators and 22 additional screens. Each directional setup has ten possible confirmations. Each pattern has nine. A pattern already reports volume, so the separate participation combination is omitted. The combinations express a second concrete research requirement. They share underlying measurements and are statistically dependent. They do not constitute 800 independent investment hypotheses.

The inventory comes from [scans.py](../backend/intel/scans.py). GET /api/v1/intelligence/scans?exchange=NSE returns IDs, category, text, formula, fields, timeframe, test reference and latest run with observed counts. The [parameterised tests](../tests/test_scans.py) exercise each built-in rule with a satisfying assignment, failing inputs, missing fields and changes to individual comparisons. Registry tests establish logic only. See [tested data coverage](TEST_RESULTS.md).

## Expression and data contract

A comparison uses a known field on the left and a number or another field on the right. Operators are <, <=, ==, !=, >= and >. Parentheses, NOT, AND and OR are allowed, in that order of precedence. For example, `close > sma21 AND (relative_volume >= 1.5 OR change > 2) AND NOT (rsi > 75)` is a user-defined filter. All fields must be present and finite before evaluating any clause. Missing evidence cannot pass through NOT or OR. No execution of submitted code, calls, attributes, indexing, arbitrary arithmetic, user SQL or network access. Limits are 480 characters and 120 syntax nodes.

- Prices, bands, MACD, VWAP and averages are rupees. Volume is shares. Turnover in crore is a proxy using closing price times volume. The 20-bar VWAP uses volume-weighted typical prices.
- Change, gaps, ATR percentage, growth and returns use percentage units. Excess and changes in ownership or margins use percentage points. Volatility is the population standard deviation of daily percentage returns. Momentum and excess fields use 21 sessions.
- Prior range extrema exclude the current session. Prior average and indicator fields end one session earlier. Patterns are 0 or 1 when evaluated. Cash amounts are consolidated crore. The financial reference date can be later than the chart date. These joins are for present-day research only.
- Each venue uses the latest snapshot per cash key and its most recent common endpoint among covered names. Histories ending on other dates are omitted. Review gaps, jumps and missing volume in Sources and coverage. A zero match count with zero covered instruments means insufficient evidence.

POST /api/v1/intelligence/scans/save accepts name and formula. POST /scans/run under the same intelligence prefix accepts exchange, formula and optional registered rule ID. The server verifies the definition. GET /scans/archive/{run_id} reads the original evidence. A background thread checks every 30 seconds for a due five-minute cycle and evaluates registered rules when the input manifest changes. It only reads verified datasets. No scan can update a strategy or send an order.

## Directional definitions

Each ID has .up and .down variants. Each confirmation adds a suffix and an AND comparison.

| ID | Setup | Up | Down |
| --- | --- | --- | --- |
| channel20 | 20-session range break | `close > high20` | `close < low20` |
| channel63 | Quarter range break | `close > high63` | `close < low63` |
| year_extreme | Yearly price extreme | `high > high252` | `low < low252` |
| failed_break | Rejected 20-session break | `low < low20 AND close > low20` | `high > high20 AND close < high20` |
| retest | 50-session average retest | `low <= sma50 AND close > sma50 AND prev > prev50` | `high >= sma50 AND close < sma50 AND prev < prev50` |
| gap_hold | Full session gap retained | `low > prev_high` | `high < prev_low` |
| gap_fill | Gap reversed by close | `open < prev_low AND close > prev` | `open > prev_high AND close < prev` |
| outside | Outside day reversal | `high > prev_high AND low < prev_low AND close > prev_high` | `high > prev_high AND low < prev_low AND close < prev_low` |
| inside | Inside session bias | `high < prev_high AND low > prev_low AND close > open` | `high < prev_high AND low > prev_low AND close < open` |
| swing | Directional high and low | `high > prev_high AND low > prev_low AND close > prev` | `low < prev_low AND high < prev_high AND close < prev` |
| short_cross | 8/21 cross | `sma8 > sma21 AND prev8 <= prev21` | `sma8 < sma21 AND prev8 >= prev21` |
| medium_cross | 21/50 cross | `sma21 > sma50 AND prev21 <= prev50` | `sma21 < sma50 AND prev21 >= prev50` |
| reclaim | Price crosses 21-session average | `close > sma21 AND prev <= prev21` | `close < sma21 AND prev >= prev21` |
| alignment | Three averages aligned | `sma8 > sma21 AND sma21 > sma50` | `sma8 < sma21 AND sma21 < sma50` |
| rsi_turn | RSI leaves extreme | `rsi > 30 AND prior_rsi <= 30` | `rsi < 70 AND prior_rsi >= 70` |
| rsi_mid | RSI midpoint cross | `rsi > 50 AND prior_rsi <= 50` | `rsi < 50 AND prior_rsi >= 50` |
| macd_turn | MACD signal crossover | `macd > signal AND prior_macd <= prior_signal` | `macd < signal AND prior_macd >= prior_signal` |
| macd_zero | MACD zero crossover | `macd > 0 AND prior_macd <= 0` | `macd < 0 AND prior_macd >= 0` |
| band_break | Bollinger band expansion break | `close > upper_band AND prev <= prior_upper` | `close < lower_band AND prev >= prior_lower` |
| band_return | Return inside Bollinger bands | `close > lower_band AND prev <= prior_lower` | `close < upper_band AND prev >= prior_upper` |
| vwap_test | 20-bar VWAP rejection | `low < vwap AND close > vwap AND close > open` | `high > vwap AND close < vwap AND close < open` |
| acceleration | Week and month divergence | `return5 > 0 AND return21 < 0` | `return5 < 0 AND return21 > 0` |
| continuation | Aligned weekly through quarterly returns | `return5 > 0 AND return21 > 0 AND return63 > 0` | `return5 < 0 AND return21 < 0 AND return63 < 0` |
| range_close | Wide session near extreme | `range_pct >= 2 AND close_location >= 90` | `range_pct >= 2 AND close_location <= 10` |

## Confirmations

| ID | Meaning | Condition |
| --- | --- | --- |
| participation | Above-normal participation | `relative_volume >= 1.5` |
| turnover | At least ₹10 crore turnover proxy | `turnover_cr >= 10` |
| trend | Strong directional movement | `adx >= 25` |
| quiet | ATR below 2% | `atr_pct < 2` |
| squeeze | 20-day volatility below 60-day | `volatility20 < volatility60` |
| long_trend | Above rising 200-session average | `close > sma200 AND sma200 > prev200` |
| benchmark | Outperforming benchmark | `excess > 0` |
| peers | Outperforming sector peers | `sector_excess > 0` |
| earnings | Growing annual profit | `profit_growth > 0` |
| value | Positive P/E below sector | `pe > 0 AND pe < sector_pe` |

## Other standalone screens

| ID | Meaning | Condition |
| --- | --- | --- |
| promoters | Promoters raised stake in latest quarter | `promoters_change > 0` |
| institutions | Foreign institutions and mutual funds both added | `fii_change > 0 AND mutual_funds_change > 0` |
| domestic | Domestic institutions added while foreign stake fell | `other_dii_change > 0 AND fii_change < 0` |
| ownership | Retail and other stake rose as promoters reduced | `retail_and_other_change > 0 AND promoters_change < 0` |
| cash_turn | Operating cash turned positive | `operating_cash > 0 AND prior_cash < 0` |
| cash_drop | Positive operating cash deteriorated year on year | `operating_cash > 0 AND operating_cash < prior_cash` |
| golden | 50 crosses above 200 | `sma50 > sma200 AND prev50 <= prev200` |
| death | 50 crosses below 200 | `sma50 < sma200 AND prev50 >= prev200` |
| dry | Volume dry-up | `relative_volume < 0.5` |
| burst | Heavy turnover on price gain | `relative_volume > 2 AND change > 0` |
| distribution | Heavy turnover on price decline | `relative_volume > 2 AND change < 0` |
| liquid | Liquid and narrow range | `turnover_cr > 10 AND range_pct < 2` |
| expansion | Realised volatility expansion | `volatility20 > volatility60 AND atr_pct > 3` |
| growth | Sales and profit expansion | `revenue_growth > 0 AND profit_growth > revenue_growth` |
| margin | Positive and improving operating margin | `margin > 0 AND margin_change > 0` |
| earnings | Three or more profitable years | `positive_years >= 3 AND earnings_years == positive_years` |
| efficiency | Capital efficiency above peers | `roe > sector_roe AND roce > sector_roce` |
| valuation | Dual relative discount | `pe > 0 AND pb > 0 AND pe < sector_pe AND pb < sector_pb` |
| leaders | Leading sector and benchmark | `sector_excess > 0 AND excess > 0` |
| resilience | Positive excess return on negative month | `return21 < 0 AND excess > 0` |
| quality | Quality with positive earnings | `quality >= 70 AND net_margin > 0` |
| momentum | Momentum with improving participation | `momentum >= 70 AND relative_volume > 1` |

Pattern IDs use pattern. followed by the detector key. See [Pattern recognition](PATTERN_RECOGNITION.md).

The comparative panel has separate controls under Strategies. It compares stocks over purged historical windows and never increments the scan inventory. A measured attempt with insufficient coverage stays in the research history. See [panel design](QLIB_INTEGRATION.md).
