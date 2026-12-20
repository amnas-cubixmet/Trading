# Model and strategy validation

## Price outlook

The stock view uses [daily-breakout.3](../backend/outlook.py). At least 221 complete observations and a valid tick are required for conditional next-close ranges. Scale each next change by the preceding 14-bar average true range available at that origin. Fit the 10th, 35th, 50th, 65th and 90th percentiles on the first 80% of labelled changes. Freeze them for the final chronological window. Track coverage of the outer interval and the median's mean absolute error against an unchanged-close baseline. The display requires 68–92% coverage, error at most 105% of baseline, a valid scale and positive distinct tick-rounded levels with valid ordering. Bearish, neutral and bullish bands correspond to adjacent ranges between the outer and interior quantiles. No calibrated scenario probabilities are assigned.

This final window is a **display filter**. It cannot subsequently be treated as fresh evidence of advantage. Jumps or a different volatility regime can invalidate the scale. A prediction record is immutable per input digest and method version. Historical results from the previous version remain stored.

## Strategies → Evaluate models

[Daily return experiments](../backend/intel/experiments.py) require at least 521 sessions. Predict next-close simple returns using last-day return, five- and twenty-day return, recent standard deviation, daily range relative to close and log volume relative to prior observations. No current sector membership, fundamentals, news or model-generated numbers enter these features.

The first 60% of labelled rows initialise training. Two consecutive validation windows end around 70% and 80%, each fitting only its available prefix. Refit at the 80% boundary and freeze parameters for the remaining fifth. Origin features continue to update causally. Compare unchanged, historical mean, standardised ridge, random forest, gradient boosting and the equally weighted mean of the three learned point estimates. Report validation and final mean absolute error in basis points. Separately fit boosting quantiles at 0.1 and 0.9. Suppress interval coverage if the estimates cross. Tree seeds are fixed. Models run locally with scikit-learn.

## Strategies → Compare strategies

Each family receives identical completed daily data. Sessions 60–80% and the final fifth start flat independently. One to 90 sessions may be selected. Entries use trend, crossover, oversold reversal, momentum, breakout, volume expansion, VWAP retest, contraction or benchmark-relative strength. Relative strength requires the benchmark on all relevant dates. Triggers are computed on the prefix ending at the signal bar. Time exits are submitted at the close for the next open. Prior volume caps partial fills. A held bar hitting both protective thresholds checks the stop first. Intrabar exit protection on the entry bar is outside this model.

Returns include final open marks and costs. Win rate and expectancy use closed round trips. Profit factor divides positive net outcomes by absolute losses and is absent without losses. Daily Sharpe uses the sample standard deviation of simulated equity returns, zero cash yield and a 252-session annualisation convention. Targets and stops count executions, including partial reductions. A zero-trade trial provides no evidence. Rejections, losses, insufficient input and valid runs are retained locally. The UI reads the most recent 20 records per digest.

The existing Research desk also supports walk-forward studies, calibration, alternative models, allocation research and stress cases. The Strategy lab supports up to 10,000 block resamples. Three-trade blocks, fee, spread, slippage, gap, loss severity, liquidity and delayed-exit stresses depend on the available trades. They are sensitivity tests. They do not reproduce a complete order book or establish future performance.

## Local explanations

Stock AI lists 11 research roles and can consult up to three installed local Ollama models. Secondary roles challenge the initial reading or assess validation. Only bounded derived metrics, internal condition labels, pattern identifiers and a count of verified reports enter this path. External article text, financial accounts and credentials are excluded. A strict response schema, qualitative output restrictions and three extraction checks reject unusable responses. Latency and role are recorded in the response. An extraction pass cannot establish that every qualitative statement is true. No agent can activate a strategy. A running local model was unavailable for network verification.

## Research discipline

Do not choose a winner by return alone. Report all attempted rules, unprofitable results, counts and error against simple baselines. Every rerun on the same final period increases selection bias. The software cannot ensure an analyst has never seen the period. Use a fresh forward sample after fixing the hypothesis. Current-directory survival bias, corporate actions and missing delistings remain limitations. No measured advantage is claimed.

## Portfolio allocation study

Select two to eight distinct instruments in Research. The allocation skill intersects observed dates and requires at least 100 shared closes. It fits long-only weights on the first four fifths of returns using 80% of the sample covariance matrix plus 20% of its diagonal. It minimises estimated variance by projected gradient steps with weights constrained to the unit simplex. Holdout observations cannot change those weights. Equal weighting supplies a separate reference.

The final block compares total compounded return, annualised sample volatility, peak-to-trough drawdown and zero-cash-yield Sharpe for daily rebalancing before trading costs. For each pair, report Pearson return correlation separately on training and holdout rows. Constant-return series withhold that coefficient. Session gaps can make aligned changes span more than one day. This is an experiment on the selected assets and does not assign holdings, execute rebalancing or measure the live paper account.

For the newer same-venue factor study, calibration diagnostic, purged date windows and subsequent close matching see [forecast validation](FORECAST_VALIDATION.md). The model comparison remains separate from approval.
