import { useState } from "react";
import { Table, request } from "./ui";
import { useResource, periods, type Market } from "./intel-data";
import type { Feed } from "./stocks.types";
import { ScanDesk } from "./scans";
import { FormationView } from "./formation-view";
import { StockReview } from "./stock-review";
import { Experiments } from "./experiments";
import { Rotation, Fundamentals, Momentum, Intraday } from "./rotation";

function current() {
  try {
    return decodeURIComponent(location.hash.slice(1));
  } catch {
    return "";
  }
}
export function Intelligence({
  tab,
  go,
  feed,
  revision,
}: {
  tab: number;
  go: (n: number) => void;
  feed?: Feed;
  revision: number;
}) {
  const [ex, exchange] = useState(() =>
      current().startsWith("BSE_") ? "BSE" : "NSE",
    ),
    [key, select] = useState(current),
    [h, horizon] = useState(21),
    [reload, refresh] = useState(0),
    [notice, show] = useState(""),
    [pending, wait] = useState(false);
  const ranks = [17, 19, 20].includes(tab);
  const { data, error } = useResource<Market>(
    "intelligence?exchange=" + ex + "&horizon=" + (ranks ? h : 21),
    revision + reload,
  );
  const item = data?.rows.find((r) => r.key === key) || data?.rows[0];
  function choose(k: string) {
    history.replaceState(null, "", "#" + encodeURIComponent(k));
    select(k);
  }
  function open(k: string) {
    choose(k);
    go(10);
  }
  async function benchmark() {
    wait(true);
    show("");
    try {
      const r = await request("intelligence/benchmark?exchange=" + ex, {});
      show(
        r.instrument + " · " + r.sessions + " historical sessions retrieved",
      );
      refresh((v) => v + 1);
    } catch (e) {
      show((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="intel">
      <div className="row intel-bar">
        <div className="row">
          <select
            aria-label="Research exchange"
            disabled={pending}
            value={ex}
            onChange={(e) => {
              show("");
              exchange(e.target.value);
            }}
          >
            <option>NSE</option>
            <option>BSE</option>
          </select>
          {item && ![15, 19, 20].includes(tab) && (
            <select
              aria-label="Research stock"
              value={item.key}
              onChange={(e) => choose(e.target.value)}
            >
              {data.rows.map((r) => (
                <option key={r.key} value={r.key}>
                  {r.symbol}
                </option>
              ))}
            </select>
          )}
          {ranks && (
            <select
              aria-label="Lookback"
              value={h}
              onChange={(e) => horizon(+e.target.value)}
            >
              {Object.entries(periods).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          )}
          {item && ![15, 19, 20].includes(tab) && (
            <button onClick={() => open(item.key)}>Stock chart</button>
          )}
          {(ranks || tab === 21) && (
            <button disabled={pending} onClick={benchmark}>
              {pending
                ? "Fetching…"
                : ex === "NSE"
                  ? "Refresh NIFTY 50"
                  : "Refresh SENSEX"}
            </button>
          )}
          <button onClick={() => go(4)}>Add history</button>
        </div>
        {data && (
          <small>
            HISTORICAL · {data.day || "No session"} · {data.rows.length} /{" "}
            {data.total} local equities
          </small>
        )}
      </div>
      {notice && <p role="status">{notice}</p>}
      {data && (
        <details className="provenance">
          <summary>Sources and coverage</summary>
          <Table
            head="Instrument|Provider|Session timestamp|Received"
            rows={data.rows.map((r) => [
              r.key,
              r.source,
              r.exchangeTime,
              r.received,
            ])}
          />
          {data.skipped.length > 0 && (
            <Table
              head="Excluded|Through|Reason"
              rows={data.skipped.map((r) => [r.key, r.day, r.reason])}
            />
          )}
          <p>
            Daily research covers completed histories only. Financial inputs use
            the latest separately retrieved evidence. These screens cannot
            authorise orders.
          </p>
        </details>
      )}
      {error && <p role="alert">{error}</p>}
      {data && !item && (
        <section>
          <h2>DATA UNAVAILABLE</h2>
          <p>
            Add a verified {ex} equity history with at least 40 completed
            sessions. Check source coverage for excluded histories.
          </p>
          <button onClick={() => go(10)}>Find stocks</button>
        </section>
      )}
      {tab === 15 && <ScanDesk key={ex} exchange={ex} open={open} />}
      {!data && !error && tab !== 15 && <p>Checking daily histories…</p>}
      {item && (
        <div key={item.digest}>
          {tab === 14 && <StockReview item={item} market={data} feed={feed} />}
          {tab === 16 && <FormationView item={item} />}
          {tab === 18 && (
            <Fundamentals item={item} rows={data.rows} choose={choose} />
          )}
          {tab === 19 && (
            <Rotation field="Sector" groups={data.sectors} open={open} />
          )}
          {tab === 20 && (
            <Rotation field="Industry" groups={data.industries} open={open} />
          )}
          {tab === 21 && <Experiments item={item} />}
        </div>
      )}
      {tab === 17 && (
        <Intraday feed={feed} exchange={ex} profiles={data?.rows || []} />
      )}
      {tab === 17 && item && (
        <Momentum item={item} market={data} feed={feed} choose={choose} />
      )}
    </div>
  );
}
