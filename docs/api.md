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
| POST /enable, /disable, /disconnect | Enable takes integer virtual capital in rupees. Disable leaves the feed connected. Disconnect releases the subscription. Neither action closes positions. |
| POST /emergency-stop | No arguments. Disconnect and disarm, cancel replay orders, persist the stop when an account exists. Unlocking never automatically starts execution. |

The system WebSocket at ws://127.0.0.1:8000/ws/system broadcasts version, worker health, fault status and paper-only mode approximately every 550 ms. Clients fetch REST snapshots after changes. It cannot submit orders. Instrument quote timestamps use epoch seconds. Monitor chart timestamps are epoch seconds or daily ISO labels. Stored receipts are ISO 8601 with UTC offset. Monetary ledger fields use paise unless labelled otherwise. Percentages use percentage points.

Validation errors generally return HTTP 422, a forbidden browser request 403, missing resources 404, conflicting operations 409 and unavailable model services 503. A research computation failure is reported in the job state after submission. Never derive connection health from a cached response.
