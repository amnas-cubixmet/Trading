# Local interface

Base URL http://127.0.0.1:8000/api/v1. Interactive schemas at http://127.0.0.1:8000/docs. The [OpenAPI file](openapi.json) enumerates REST paths, request bodies and field constraints. Dynamic result maps are specified below. Use the terminal on port 3000. POST requests require the allowed local Origin, X-Trading header with value paper and a body within the 2 MB limit. These are browser safeguards, not identity authentication.

| Request | Fields and semantics |
| --- | --- |
| GET /state | Returns unavailable until verified daily data exists. Otherwise includes session, version, bars through the cursor, report, market list, audit history and archive. |
| POST /history and /kite/history | Upstox takes key, first, last. Kite takes exchange, symbol, first, last, apiKey, token. Dates use YYYY-MM-DD. Returns symbol and count for a stored snapshot. |
| POST /monitor | Upstox chart-only bars. Interval is 1m, 5m, 15m, 30m, 1h, 1D, 1W or 1M. Includes gaps and source metadata. |
| POST /research/runs | datasets is an ordered array of one to eight exact snapshot names from state.markets. Returns HTTP 202 and id. Minimum 121 sessions each. |
| GET /research/runs | Latest 50 job summaries, online flag, automatic mode, skills, model metadata and the latest live decision records. |
| GET /research/runs/{key} | state is queued, running, complete or failed. inputs holds immutable source manifests. problem is nullable. Completed result includes quality, statistics, indicators, models, discovery, assessment, timing and optional portfolio. |
| POST /research/automation | enabled toggles future automatic study creation. |
| POST /research/runs/{key}/panel | models is a list of one to three local names. Returns study, timestamp and reports. A report contains model and either observation, limitation and seconds, or problem. Panel output is transient. |
| POST /backtests and GET /reports/{key} | Strategy lab configuration and dataset produce an archived test_id, curve, ledger, comparison, simulation and statistics. |
| POST /control | Session and version protect replay mutations. A reset must supply a matching prior test_id, symbol, config and start. A stale version returns 409. Pause and note can tolerate a later version in the same session. |
| POST /connect and GET /feed | A list of instrument keys and a private access token initiate authorisation asynchronously. Poll for actual status, quotes, depth, completed bars and paper account. A successful connect response does not assert a live subscription. |
| POST /budget | Strict integer capital in whole rupees from 100 to 10000000. Returns a feed with [budget](BUDGET_PLANNER.md) including status, scope, rows, comparisons and expiry. Amounts except capital are paise. No account mutation. |
| POST /budget/research | Same capital plus dataset name. Returns HISTORICAL, date bounds, provider, digest and daily trials. Never accepts prices or orders. |
| POST /enable, /disable, /disconnect | Enable takes integer virtual capital in rupees. Disable leaves the feed connected. Disconnect releases the subscription. Neither action closes positions. |
| POST /emergency-stop | No arguments. Disconnect and disarm, cancel replay orders, persist the stop when an account exists. Unlocking never automatically starts execution. |

The system WebSocket at ws://127.0.0.1:8000/ws/system broadcasts version, worker health, fault status and paper-only mode approximately every 550 ms. Clients fetch REST snapshots after changes. It cannot submit orders. Instrument quote timestamps use epoch seconds. Monitor chart timestamps are epoch seconds or daily ISO labels. Stored receipts are ISO 8601 with UTC offset. Monetary ledger fields use paise unless labelled otherwise. Percentages use percentage points.

Validation errors generally return HTTP 422, a forbidden browser request 403, missing resources 404, conflicting operations 409 and unavailable model services 503. A research computation failure is reported in the job state after submission. Never derive connection health from a cached response.

## Stock terminal additions

| Request | Contract |
| --- | --- |
| GET /stocks | Newest verified snapshot per instrument. Historical group and seven check results. Damaged snapshots have no score or price. |
| GET /stocks/detail?dataset= | Exact local dataset name. Returns daily series, context, price plan, forecast version and validation, evidence buckets and financial statement history. This is full-history research, outside strategy replay. |
| GET /stocks/minutes?key= | Current subscribed equity only, exchange epoch seconds and integer paise. Returns the window identifier in session, sampledAt, bars and indicators on completed minutes. Unavailable without valid live status. |
| GET /stocks/publications?key= | Published evidence for a subscribed equity resolved from the active directory. Works without loading a historical chart. Includes date, today, archive and excluded. |
| POST /monitor | The 1m and 5m cash responses additionally carry a separate chronological paper trace on complete regular sessions. A gap or absent tick withholds that trace. |
| GET /stocks/timeline?before= | Descending page of up to 100 decision IDs strictly below the cursor plus latest 50 trade reviews and 30 closing-day summaries. |
| GET /stocks/sources | Approved endpoints, source switches, precision, interpretation boundaries, counts, preferences, roles, publication buckets and health. Each public source’s last attempt includes the receipt time, result, RSS item count, accepted primary records and directory matches before display deduplication. |
| POST /stocks/sources | source and enabled update one named news or company adapter. Fixed URLs and domain trust remain code-reviewed. |
| POST /stocks/clock | key and milliseconds, an integer from 100 to 3000. Only while disarmed. Restarts the instrument warm-up. |
| POST /stocks/company | dataset and a request-scoped Analytics token. Only issuer-bound read requests. Returns per-endpoint status, including permission failures. |

The /feed result adds ranking, entryReady, version, events and paper freshness. A precheck is advisory. An executed simulation has a persisted order ID, risk decision and fill. The news body is never a command input. Changes to preferences are append-only in SQLite. See [terminal methodology](terminal.md) for timing, units and evidence policy.


## Feed observation contract

The `GET /feed` response carries the server epoch in seconds as `sampledAt`. The `transport` object separates socket connectivity from requested and received instruments. It gives the current socket start, last frame receipt, subscription packet and retry counts, repeated trade timestamps, continuity resets, last sanitised failure, open calendar dates and provider segment status. The counts reset on explicit disconnect. A successful socket alone cannot establish a current price.

Each quote has a maximum age in milliseconds. Trade time is `ltt`, provider tick time is `providerTime`, and local receipt is `received`, all in epoch seconds. Only a streaming quote classified LIVE may populate the live panel. Minute responses must also match the active quote’s opaque window ID. Status records without a quote can omit price and time fields.

An issuer-bound BSE release can include the exchange code, ISIN, directory URL and check time. A publication is eligible for cross-venue evidence only after that check time. A stored order reference also contains the content fingerprint. These fields describe provenance, never execution authority.

## Stock intelligence

These endpoints use the /api/v1/intelligence prefix and existing loopback origin and mutation guards. See [OpenAPI](openapi.json) for accepted request bodies. Error responses carry a detail message. No route in this group arms a live account.

| Method and suffix | Responsibility |
| --- | --- |
| GET /intelligence under /api/v1 | Venue snapshot, covered and skipped names, common final date, score components, breadth and rotation. Lookbacks 5, 21, 63, 126 and 252. |
| POST /benchmark | Fetch a read-only Upstox benchmark by exchange. |
| GET /patterns and /validation | Geometry events and forward diagnostics by immutable dataset name. |
| GET /scans | Per-venue registry, required fields and latest coverage and counts. |
| POST /scans/save and /scans/run | Validate a bounded expression and store or evaluate it. |
| GET /scans/archive/{run_id} | Check the original input digest and reproduce counts and matches. |
| POST and GET /experiments | Evaluate strategies or models and retrieve recent trials per historical digest. |
| POST /explain | Route a limited set of metrics through local model roles and extraction checks. |
| POST /contracts | Read-only historical chain slice. Supply underlying and optionally expiry and a strike in integer paise. The instrument keys must come from the active provider directory. |
