# Fundamental quality

The score in Fundamentals is an experimental screen for non-financial businesses. It uses reported figures. It has no calibrated default, profit or return interpretation.

## Input checks

Open Stocks → Company & news and refresh with your authorised local access. The adapter binds the exchange key to an ISIN and calls the Upstox [profile](https://upstox.com/developer/api-documentation/get-company-profile/), [ratios](https://upstox.com/developer/api-documentation/get-key-ratios/), [income](https://upstox.com/developer/api-documentation/get-income-statement/), [balance sheet](https://upstox.com/developer/api-documentation/get-balance-sheet/), [cash flow](https://upstox.com/developer/api-documentation/get-cash-flow/) and [ownership](https://upstox.com/developer/api-documentation/get-share-holdings/) endpoints. Those are provider summaries. The app links the retrieved endpoint and preserves the period and retrieval time. It cannot assign an original publication date to a period label.

[Extraction](../backend/company.py) requires consolidated monetary observations in crore, valid month labels and finite numeric values. It accepts strict percentage strings for the provider change field. The screen recomputes comparisons from reported levels. [Conflicts](../backend/evidence.py) for one scope, period, unit and measure suppress the contested data and block the quality score. Price, macro and shareholding evidence never manufacture a missing financial statement.

## Eight equal checks

[Quality](../backend/intel/scores.py) requires two consecutive comparable year ends with positive revenue, current and prior operating profit and net profit, a positive prior net profit, a sector profile, ROE and ROCE pairs, a company P/E and positive sector P/E. The most recent year must be within 18 months. Key ratios expire after 30 days. Banking, lending, credit, finance, NBFC and insurance labels withhold the score because the operating-margin comparison needs separate treatment.

Each true check earns 12.5 points.

1. Revenue grew year on year.
2. Net profit grew year on year.
3. Operating profit divided by revenue is positive.
4. Operating margin held or improved.
5. ROE is positive and exceeds its sector comparison.
6. ROCE is positive and exceeds its sector comparison.
7. All supplied years with reported earnings have positive net profit.
8. P/E is positive and below the sector multiple.

## Additional evidence

Operating cash compares two same-month year ends. Ownership compares two consecutive quarter ends in percentage points. Only the latest quarter within six months and latest annual cash within 18 months qualify. A missing earlier value leaves the comparison unavailable. Six standalone scans use these measures independently of the score. Missing shareholding or cash evidence never earns quality points. Debt line items remain available where supplied. No debt-to-equity, EPS, interest coverage, issuer market capitalisation or guidance is inferred from unrelated fields. No earnings series is backfilled into trading decisions. Authenticated account responses and source-to-filing reconciliation remain outstanding.
