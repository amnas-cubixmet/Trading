# Forecast validation

## Daily range record

The [daily model](MODEL_VALIDATION.md) estimates ranges from changes scaled by lagged true range. Revision daily-breakout.3 freezes the tick-rounded median alongside the existing three bands. Older revisions remain stored and are excluded from prospective metrics. The median is an estimate. Coverage in the historical final block is a quality screen, not an ex-ante probability.

After a new verified equity snapshot and matching benchmark are available, the worker checks eligible old records hourly. It identifies the first subsequent venue session from the stored index dates. The original must have been received and generated before 09:15 IST on that date and within five days of opening. The next equity observation must agree on the date, exchange, instrument, original price basis and provider. At least 21 overlapping observations must match, including OHLCV. Any conflicting overlap, absent volume, opening jump exceeding 15%, missing median or invalid receipt prevents scoring. A completed outcome requires receipt after 15:30 IST and a subsequent calendar day.

The primary key is instrument, origin date and forecast revision. The first eligible forecast is used once. SQL guards reject ordinary updates and deletes. Never reconstruct a missing historical median from a rounded scale. The most recent 25 results appear in Stocks → Outlook. Full-sample statistics use all matched records of the current revision. Report absolute median error and unchanged-close error in paise, inclusive outer-interval coverage and direction accuracy excluding unchanged predictions or outcomes. Filtered gaps and missing sessions introduce selection bias. The benchmark calendar is a cross-check rather than a guarantee of completeness. No forward performance has yet been verified with real subsequent observations.

## Cross-sectional tests

The [factor study](../backend/intel/panel.py) reserves 60%, 10%, 10% and 20% contiguous blocks. Before each evaluation, the expanding fit discards every label whose endpoint reaches the new block. Score origins one horizon apart and discard observations ending outside that block. Require at least three such dates per window and ten in the last. Stocks within a date are correlated. Report unique dates separately from instruments.

- Compare mean absolute return errors in basis points with zero return and the training mean. Require lower error than both benchmarks in all three windows for the descriptive comparison flag. A 25% increase over mean validation MAE prompts drift review. This heuristic is not a statistical significance test.
- Cross-sectional rank correlation averages per-date Spearman correlations where both rankings have dispersion. Top excess uses the realised equal-weight return among tied leaders minus the full cohort mean, before expenses. Neither is simulated portfolio P&L.
- Report logistic Brier loss against the training up-frequency, plus the weighted absolute calibration gap across five equal-width bins. Probabilities are internal diagnostics only. Flat outcomes count as non-positive for the classifier. Direction accuracy excludes flats.
- Compare exponentially weighted root mean square returns over the last 20 sessions, decay 0.94, and the trailing population standard deviation against subsequent root mean square returns. Uncertainty includes model sign disagreement. No uncertainty score is converted to a trade probability.
- The final displayed rank uses the last features with the frozen final fit. No unseen return is supplied to inference. A rank never authorises a trade. The current locally covered set is subject to survivorship and data-selection effects.

The [forward tests](../tests/test_forward.py) cover chronology, missing calendars, revisions, writes, restart and backups. [Panel tests](../tests/test_panel.py) perturb the entire terminal block and check that earlier validation metrics do not change.
