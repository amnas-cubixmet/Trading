# Pattern recognition

[geometry.1](../backend/intel/patterns.py) evaluates only the last 31 complete daily observations at each origin. It requires positive volume throughout the window and a positive integer tick in paise. A full-history study also checks for discontinuities. Each hit carries a version, direction, category, formation window, source time, receipt, high, low, break or trigger level, invalidation, volume and ratio to the preceding 20-session mean.

## Interpretation

- **Reversal candles** use a preceding directional move. Hammer and shooting star require a dominant wick at least twice the body, with a short opposite wick. Engulfing checks opposite-colour bodies and real-body containment. Morning and evening stars use a three-session reversal. A candle's trigger level can still require confirmation.
- **Turning points** use the 20 prior closes and tolerance equal to 1.2% of their mean. Pivots need two neighbouring sessions on each side, at least four sessions apart. Similar extremes and a broken neckline qualify double or triple tops and bottoms. The central head needs additional separation and similar intervening troughs. The inverse uses reflected prices.
- **Curves** compare five blocks of four prior closes, separated enough to identify curvature and a rim break. Cup and handle uses a 20-session cup deeper than 5% of the rim, a five-session upper-half pullback and a final breakout.
- **Boundaries** use three five-session high/low blocks. Rising, falling and flat edges determine triangles, wedges and rectangles. Break direction and the last width relative to the first restrict hits. Flags and pennants require a preceding impulse larger than five tolerances and a smaller consolidation.
- **Chart coordinates** use the library's dated series and price lines. Upward levels round up and their invalidation rounds down, reversed for downside structures. Historical directory ticks can differ from the tick returned at retrieval. The chart ends at detection. The rightmost bar is a completed session, even when the source labels that session at midnight.

The study separately joins the actual returns at five and twenty sessions after each hit. A missing future close stays empty. Counts of prior occurrences only look backwards. Multiple detectors can fire together. Averages can include overlapping observations. They exclude execution costs, adverse fills and short-sale constraints. They cannot establish tradable predictive power. [Tests](../tests/test_patterns.py) include positive shapes for every detector and prefix stability when more observations arrive. Independent human labels and prospective performance validation are pending.

## Detector keys

| Key | Name |
| --- | --- |
| double_top | Double top |
| double_bottom | Double bottom |
| triple_top | Triple top |
| triple_bottom | Triple bottom |
| head_shoulders | Head and shoulders |
| inverse_head_shoulders | Inverse head and shoulders |
| ascending_triangle | Ascending triangle |
| descending_triangle | Descending triangle |
| symmetrical_triangle | Symmetrical triangle |
| bull_flag | Bull flag |
| bear_flag | Bear flag |
| bull_pennant | Bullish pennant |
| bear_pennant | Bearish pennant |
| rising_wedge | Rising wedge |
| falling_wedge | Falling wedge |
| cup_handle | Cup and handle |
| rectangle | Rectangle |
| rounding_bottom | Rounding bottom |
| rounding_top | Rounding top |
| bull_engulf | Bullish engulfing |
| bear_engulf | Bearish engulfing |
| hammer | Hammer |
| shooting_star | Shooting star |
| morning_star | Morning star |
| evening_star | Evening star |
