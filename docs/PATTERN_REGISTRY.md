# Chart studies and pattern registry

| Study | Inputs | Output | Evidence and limits |
| --- | --- | --- | --- |
| geometry.1 | Completed daily cash OHLCV, 31 sessions, positive integer tick | 25 named shapes with formation dates, direction, bounds, trigger, invalidation and volume | [Exact detector keys and geometry](PATTERN_RECOGNITION.md), [implementation](../backend/intel/patterns.py), [tests](../tests/test_patterns.py). Synthetic shapes are confined to tests. |
| Daily swings | 26 to 80 complete daily bars with tick metadata | Last two confirmed high and low pivots, current supply and demand zones, break and retest observations | [Structure code](../backend/intel/structure.py), [checks](../tests/test_forward.py). Descriptive price structure only. |

The [registry export](registry.json) is generated from the detector names with `python -m scripts.contracts`. A scan can use a pattern flag when all inputs are available. Adding a detector requires a stable key, a parameterised construction test, exclusion of future observations and review of version changes. Pattern hits cannot arm paper mode.

## Reading the chart

Each pivot is a unique extremum among two neighbours on each side. The pivot date and the confirmation date two sessions later are distinct. The zone runs from the wick extremum to the nearer body edge. A close through its outer limit invalidates the zone. The chart connects the last two confirmed pivots on the corresponding side using actual series times. An off-tick endpoint suppresses the line. The zone represents a price range, with no assumption of resting orders.

For each direction, search the last six completed sessions from newest to oldest for a close outside the preceding 20-session range. A subsequent range touching that boundary and closing on the breakout side is a retest. A close back through the boundary takes precedence and marks failure. No future session is required to label a breakout. This study does not add to the 25 pattern count.

Forward returns are joined separately at five and twenty sessions. Unobserved outcomes remain absent. Repeated hits, correlated labels and overlapping holding periods limit interpretation. Independent annotations, calibration and net profitability remain unverified.
