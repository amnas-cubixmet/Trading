# Publication and issuer verification

The [registry](../backend/sources.py) pins allowed origins. Its local switches control collection. [Provider notes](providers.md) include official links. Use News → Source status to distinguish an empty feed from a failed retrieval.

1. Collect permitted RSS entries from BSE, NSE, RBI, SEBI and PIB and optionally instrument-key news from Upstox. Check the source, destination, scheme, original publication precision, receipt and content. Do not follow arbitrary document links or pass text to executable tools. Preserve the original source link.
2. Validate issuer identity with identifiers. BSE scrip codes can be associated with a unique current directory entry on the ingestion date. An ISIN can connect that disclosure to the corresponding NSE security. Ambiguous codes cannot fall through to a substring match. Official names require conservative normalisation.
3. Maintain the source timestamp independently of retrieval. The BSE feed's zone-less clock uses IST. An unresolved timezone, date-only item, future publication or a timestamp after the observation prevents use as verified current news. Today requires original publication on the current Asia/Kolkata date. A revision cannot promote yesterday's article. The browser applies the day boundary again. Empty state is **NO VERIFIED NEWS TODAY.**
4. Detect repeated links, duplicate long summaries, inconsistent clocks and conflicting statements. An official publication establishes its origin. It does not validate every assertion. The verdict vocabulary separates primary, independently corroborated, reliable unconfirmed, conflicting, unverified and rejected material. The independent corroboration category is reserved. Copies cannot promote a story.
5. Present the publisher's title and link apart from impact interpretation. Categories cover potential positive, negative, mixed, neutral and uncertain effects. Rule-based labels cannot identify all deceptive language or predict a price response. No label can submit an order.

## Timing and review

The reaction study compares completed sessions before and after an event, excludes its publication session, and reports volume and volatility changes where history permits. It measures association. Replay cannot access later disclosures, and the live evidence gate only admits records already published and retrieved by decision time. The existing strategy is technical. A missing news item alone cannot veto that strategy. Relevant conflicts can. A future rule requiring news must pass the stricter evidence check.

Coverage is bounded by the enabled feed, polling frequency and entry cap. Traceable investor-relations crawling, transcript extraction, independent editorial verification, full subsidiary mapping and reliable material-update detection remain open. Never infer a filing timestamp, business segment, financial number or guidance from a headline.

## Optional language interpretation

[Offline financial BERT](FINBERT_INTEGRATION.md) reads only qualifying, attributed current exchange publications for the selected company. It preserves the reference, source clock and model digest. A label describes wording. It cannot authenticate a statement, infer an earnings period, promote a source, qualify a strategy or suppress a risk veto. The [runtime test](../tests/optional_lab.py) used disposable untrained weights and validated the loader and evidence contract only. Trained inference is blocked pending a permitted local checkpoint.
