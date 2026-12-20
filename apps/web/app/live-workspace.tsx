import { useEffect, useState, useRef } from "react";
import { Expand } from "lucide-react";
import { Plot } from "./chart";
import { PublicationsView } from "./evidence";
import { request, money, at, pct, Stats, Table } from "./ui";
import type { Quote, Feed, Publications, Bar } from "./stocks.types";

type Minutes = {
  session: string;
  bars: Bar[];
  sampledAt: number;
  indicators: Record<string, string | number>;
};
const rupees = (price?: number) =>
  price ? money(Math.round(price * 100)) : "—";

function LiveChart({ q, feed }: { q: Quote; feed: Feed }) {
  const [snapshot, set] = useState<Minutes>();
  useEffect(() => {
    if (!q.window) return;
    let active = true,
      timer: ReturnType<typeof setTimeout>,
      expiry: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const frame: Minutes = await request(
          "stocks/minutes?key=" + encodeURIComponent(q.key),
          undefined,
          AbortSignal.timeout(2000),
        );
        if (!active) return;
        const remaining = frame.sampledAt * 1000 + 2500 - Date.now();
        clearTimeout(expiry);
        set(
          remaining > 0 && remaining <= 2500 && frame.session === q.window
            ? frame
            : undefined,
        );
        expiry = setTimeout(() => set(undefined), Math.max(0, remaining));
      } catch {
        if (active) set(undefined);
      }
      if (active) timer = setTimeout(poll, 1000);
    }
    poll();
    return () => {
      active = false;
      clearTimeout(timer);
      clearTimeout(expiry);
    };
  }, [q.key, q.window]);
  if (!snapshot || snapshot.session !== q.window || !snapshot.bars.length)
    return (
      <div className="no-data">
        DATA UNAVAILABLE · Waiting for a verified one-minute candle
      </div>
    );
  const fills = (feed.paper?.fills || [])
    .filter((f) => f.instrument === q.key)
    .map((f) => ({
      ...f,
      time: Math.floor(Date.parse(String(f.time)) / 60000) * 60,
    }));
  return (
    <>
      <Plot s={{ ...snapshot, fills, tick: q.tick }} />
      <div className="legend">
        <span>
          Observed minutes · last candle forming ·{" "}
          {at(Number(snapshot.bars.at(-1)?.time))} IST
        </span>
        <span>Simulated fills only</span>
      </div>
      <details>
        <summary>Indicators · completed minutes only</summary>
        {Object.keys(snapshot.indicators).length ? (
          <Stats items={snapshot.indicators} />
        ) : (
          <p>INSUFFICIENT EVIDENCE</p>
        )}
      </details>
    </>
  );
}

function LiveNews({ instrument }: { instrument: string }) {
  const [data, set] = useState<Publications>();
  useEffect(() => {
    let active = true;
    const load = () =>
      request(
        "stocks/publications?key=" + encodeURIComponent(instrument),
        undefined,
        AbortSignal.timeout(5000),
      )
        .then((d) => {
          if (active) set(d);
        })
        .catch(() => {
          if (active) set(undefined);
        });
    load();
    const timer = setInterval(load, 30000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [instrument]);
  return (
    <section>
      {data ? (
        <PublicationsView data={data} />
      ) : (
        <p>Company news · DATA UNAVAILABLE</p>
      )}
    </section>
  );
}
export function LiveWorkspace({
  feed,
  selected,
  select,
  connect,
}: {
  feed?: Feed;
  selected: string;
  select: (k: string) => void;
  connect: () => void;
}) {
  const panel = useRef<HTMLElement>(null);
  const quotes = feed?.quotes || [];
  const current = selected ? quotes.find((q) => q.key === selected) : quotes[0];
  const row = feed?.ranking.find((r) => r.key === current?.key);
  const fresh = current?.classification === "LIVE";
  return (
    <div className="workspace">
      <div className="directory">
        <div className="caption">
          Subscriptions <span>{quotes.length}</span>
        </div>
        <div className="stock-list">
          {quotes.map((q) => (
            <button
              key={q.key}
              aria-pressed={q.key === current?.key}
              onClick={() => select(q.key)}
            >
              <span>
                <b>{q.symbol}</b>
                <small>
                  {q.exchange} · {q.kind}
                </small>
              </span>
              <span>
                {q.classification === "LIVE" ? rupees(q.ltp) : "—"}
                <small>{q.classification}</small>
              </span>
            </button>
          ))}
        </div>
        <button className="all" onClick={connect}>
          Manage subscriptions
        </button>
      </div>
      <div className="workbench">
        <section className="instrument" ref={panel}>
          <div className="identity">
            <div>
              <h2>{current?.symbol || selected || "Live market"}</h2>
              <small>
                Upstox · {current?.name} {current?.key} ·{" "}
                {current?.classification || "DISCONNECTED"}
              </small>
            </div>
            {fresh && (
              <div className="quote">
                <b>{rupees(current.ltp)}</b>
                <span className={current.pct < 0 ? "red" : "green"}>
                  {money(
                    Math.round(current.ltp * 100) -
                      Math.round(current.previous * 100),
                  )}{" "}
                  · {pct(current.pct)}
                </span>
              </div>
            )}
          </div>
          {!fresh ? (
            <>
              <p>
                DATA UNAVAILABLE · No current verified quote for this
                instrument.
              </p>
              <button onClick={connect}>Check market connection</button>
            </>
          ) : (
            <>
              <div className="tape">
                {Object.entries({
                  Open: rupees(current.daily?.open),
                  High: rupees(current.daily?.high),
                  Low: rupees(current.daily?.low),
                  "Prev close": rupees(current.previous),
                  Volume: current.volume?.toLocaleString("en-IN") || "—",
                  Bid: rupees(current.depth?.[0]?.bid),
                  Ask: rupees(current.depth?.[0]?.ask),
                }).map(([k, v]) => (
                  <small key={k}>
                    {k} <strong>{v}</strong>
                  </small>
                ))}
              </div>
              <div className="frames">
                <small>
                  Exchange {at(current.ltt)} IST · received{" "}
                  {at(current.received)} IST
                </small>
                <button
                  aria-label="Full screen chart"
                  onClick={() =>
                    document.fullscreenElement
                      ? document.exitFullscreen()
                      : panel.current?.requestFullscreen().catch(() => {})
                  }
                >
                  <Expand size={16} />
                </button>
              </div>
              {current.kind === "EQ" ? (
                <LiveChart key={current.key} q={current} feed={feed} />
              ) : (
                <p>Index · monitoring only</p>
              )}
              {current.depth?.length > 0 && (
                <details>
                  <summary>Market depth</summary>
                  <Table
                    head="Bid size|Bid|Ask|Ask size"
                    rows={current.depth.map((d) => [
                      d.bidQty,
                      rupees(d.bid),
                      rupees(d.ask),
                      d.askQty,
                    ])}
                  />
                </details>
              )}
            </>
          )}
        </section>
        {fresh && row && (
          <section>
            <h2>
              {row.action}{" "}
              <small>
                {feed.version} · {row.reason}
              </small>
            </h2>
            <p>
              Risk check · {row.risk} · {row.bars} completed minutes ·{" "}
              {feed.armed ? "Paper armed" : "Paper disabled"}
            </p>
            {row.score != null && (
              <Stats
                items={{
                  "Evidence score": row.score,
                  "Momentum (bp)": row.evidence.momentumBP,
                  "Relative volume": row.evidence.relativeVolume ?? "—",
                  Regime: row.evidence.regime,
                  "Spread (bp)": row.spreadBP,
                }}
              />
            )}
            {row.eligible && (
              <p>
                Pending risk approval · {row.qty} shares at {money(row.entry)} ·
                stop {money(row.initialStop)} · target{" "}
                {money(row.initialTarget)} · estimated entry fees{" "}
                {money(row.fees)}. {row.risks}.
                {row.zone && (
                  <>
                    {" "}
                    Ask to simulated fill {money(row.zone[0])} –{" "}
                    {money(row.zone[1])} · estimated stop loss including costs{" "}
                    {money(row.plannedLoss)} · net reward / risk{" "}
                    {row.rewardRisk} · expires by {at(row.expires)} IST ·{" "}
                    {row.maxHoldingMinutes} min maximum hold · {row.trailingBP}{" "}
                    bp trail.
                  </>
                )}
              </p>
            )}
          </section>
        )}
        {current?.kind === "EQ" && (
          <LiveNews key={current.key} instrument={current.key} />
        )}
      </div>
    </div>
  );
}
