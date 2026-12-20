# Isolated Qlib research

## Running a comparison

Start by following [installation](LOCAL_INSTALLATION.md). Strategies → Compare stocks runs the core calculation using NumPy and scikit-learn. To use the separately installed [Qlib data framework](https://qlib.readthedocs.io/en/latest/component/data.html), run these commands in the optional research environment. Replace KEY with an exact key from the first command. Keep the quotes around a key containing a vertical bar.

```sh
python -m scripts.prolab list
python -m scripts.prolab qlib --key "KEY" --horizon 5 --boost
```

Omit `--boost` for the baseline and ridge comparison. The command returns a local JSON result. Keep that result private. Reopen Strategies for the selected dataset to inspect Research record. The CLI calls the same study recorder as the web service. It never starts a stream or submits an order.

## Preparation

- Retrieve complete Upstox cash histories on the same exchange. Refresh the matching NIFTY 50 or SENSEX history. Use at least three names with identical dates and 280 or more benchmark sessions. The twenty-session horizon needs a longer window to meet the independent date count. Market snapshots are limited to 32 names per venue for this CPU study.
- Use the most recent snapshot per instrument and the last 1,250 available benchmark sessions at most. Require agreement on venue, exchange date, source, quality checks and the selected digest. A zero-volume day, a gap over five calendar days, a large opening jump or a different trading calendar excludes a series. No forward filling. An insufficient cohort records a refusal.
- Build the one-, five- and twenty-session returns, trailing 20-return population volatility, high-low range divided by close and log volume relative to its preceding 20-session mean with log1p. At each origin, use completed bars only. All horizons use raw verified prices on a consistent basis. Review corporate actions before interpretation.
- [panel.py](../backend/intel/panel.py) forms a Pandas index of datetime and exchange-qualified instrument with separate feature and label column groups. For each expanding fit, only known training labels enter DataHandlerLP.from_df. DatasetH materialises dated training and inference segments. Evaluation targets stay outside Qlib. Verify ordering before converting to numerical arrays. No Qlib market bundle, remote provider, executable configuration or pretrained estimator is used.
- Compare the highest-ranked group with the equal-weight cohort. Use Research → Allocation for a separate portfolio study. The two studies have different evaluation windows. See [forecast validation](FORECAST_VALIDATION.md).

## Validation scope

Tested on Linux CPU using pyqlib 0.9.7 and Pandas 2.2.3. [Optional tests](../tests/optional_lab.py) compare the same windows through Qlib and the NumPy path. NSE observations were available. Only one BSE listing was loaded, so no BSE multi-stock validation is claimed. The local cohort cannot establish exchange-wide generalisation.
