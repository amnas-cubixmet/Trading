import { Sources } from "./evidence";
import { useEffect, useState, useRef } from "react";
import { Plot } from "./chart";
import { request, money, pct, at, Table, Stats, Ledger } from "./ui";
export function Center({ s, act, go, pick, seek, feed }: any) {
  const [exchange, setExchange] = useState("NSE"),
    [query, setQuery] = useState(""),
    [matches, found] = useState<any[]>([]),
    [keys, select] = useState<string[]>([]),
    [pending, working] = useState(false),
    [news, articles] = useState(0),
    [capital, setCapital] = useState(10000);
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("watchlist") || "[]");
      if (Array.isArray(saved)) select(saved);
    } catch {}
  }, []);
  useEffect(() => {
    try {
      localStorage.setItem("watchlist", JSON.stringify(keys));
    } catch {}
  }, [keys]);
  const token = useRef<HTMLInputElement>(null);
  const date = (offset: number) =>
    new Date(Date.now() - offset * 86400000).toISOString().slice(0, 10);
  const [interval, frame] = useState("1D"),
    [chart, view] = useState<any>();
  const [first, from] = useState(date(365)),
    [last, to] = useState(date(1));
  const [publisher, changePublisher] = useState("RBI");
  const movers = (feed?.quotes || [])
    .filter((x: any) => x.classification === "LIVE" && x.kind === "EQ")
    .sort((a: any, b: any) => b.pct - a.pct);
  const q = feed?.quotes?.[0],
    p = feed?.paper;
  function task(fn: () => Promise<any>) {
    act(async () => {
      working(true);
      try {
        await fn();
      } finally {
        working(false);
      }
    });
  }
  return (
    <>
      <section>
        <div className="row">
          <h2>Upstox · Private market data</h2>
          <a
            href="https://upstox.com/developer/api-documentation/api-usage-policy/"
            target="_blank"
            rel="noreferrer"
          >
            Personal use policy ↗
          </a>
        </div>
        <p>
          Search the exchange directory, then select a cash equity for history.
          Add up to 20 instruments for monitoring. All subscribed cash equities
          compete for one virtual position. The first selection sets the history
          and chart controls.
        </p>
        <div className="row">
          <select
            aria-label="Exchange"
            onChange={(e) => {
              setExchange(e.target.value);
              found([]);
            }}
          >
            <option>NSE</option>
            <option>BSE</option>
          </select>
          <input
            placeholder="Company, symbol or index"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button
            disabled={pending || !query.trim()}
            onClick={() =>
              task(async () => {
                let a = await request(
                  "search?exchange=" +
                    exchange +
                    "&q=" +
                    encodeURIComponent(query),
                );
                found(a);
                if (!a.length) throw Error("No supported instruments found");
              })
            }
          >
            Search instruments
          </button>
        </div>
        {matches.length > 0 && (
          <Table
            head="Symbol|Name|Type|Watchlist"
            rows={matches.map((m) => [
              m.symbol,
              m.name,
              m.kind,
              <button
                key={m.key}
                disabled={keys.includes(m.key) || keys.length >= 20}
                onClick={() => select([...keys, m.key])}
              >
                Add
              </button>,
            ])}
          />
        )}
        <div className="row">
          {keys.map((k) => (
            <button key={k} onClick={() => select(keys.filter((x) => x !== k))}>
              {k} ×
            </button>
          ))}
        </div>
        <h3>Historical range · daily replay or chart inspection</h3>
        <div className="row">
          <label>
            From
            <input
              type="date"
              value={first}
              onChange={(e) => from(e.target.value)}
            />
          </label>
          <label>
            Through
            <input
              type="date"
              value={last}
              onChange={(e) => to(e.target.value)}
            />
          </label>
          <button
            className="primary"
            disabled={pending || !keys.length}
            onClick={() =>
              task(async () => {
                const a = await request("history", {
                  key: keys[0],
                  first,
                  last,
                });
                pick(a.symbol);
                seek(Math.min(100, Math.floor(a.count / 2) + 2));
                go(s.unavailable ? 10 : 1);
              })
            }
          >
            {pending ? "Working…" : "Fetch verified history"}
          </button>
        </div>
        <p>
          40+ completed sessions required. The first download opens a paused
          historical replay. Subsequent downloads are available in Strategy lab.
        </p>
        <div className="row">
          <select
            aria-label="Chart interval"
            value={interval}
            onChange={(e) => frame(e.target.value)}
          >
            {["1m", "5m", "15m", "30m", "1h", "1D", "1W", "1M"].map((i) => (
              <option key={i}>{i}</option>
            ))}
          </select>
          <button
            disabled={pending || !keys.length}
            onClick={() =>
              task(async () => {
                view(null);
                view(
                  await request("monitor", {
                    key: keys[0],
                    first,
                    last,
                    interval,
                  }),
                );
              })
            }
          >
            Inspect chart
          </button>
          <small>Equities & indices · up to 28 days intraday</small>
        </div>
        {chart && (
          <>
            <h3>
              {chart.instrument} · {chart.interval} · HISTORICAL · IST
            </h3>
            <p>
              Upstox · {chart.bars.length} bars · {chart.gaps.length} intraday
              gaps · received {chart.bars[0].received}
            </p>
            <Plot s={chart} />
          </>
        )}
        <label>
          Verify a daily CSV against Upstox · date,open,high,low,close,volume
          <input
            type="file"
            accept=".csv"
            disabled={pending || !keys.length}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file)
                task(async () => {
                  if (file.size > 750000) throw Error("CSV too large");
                  const a = await request("import", {
                    key: keys[0],
                    csv: await file.text(),
                  });
                  pick(a.symbol);
                  seek(Math.min(100, Math.floor(a.count / 2) + 2));
                  go(s.unavailable ? 10 : 1);
                });
            }}
          />
        </label>
        <p>
          Parquet storage{" "}
          {feed ? (feed.storage / 1048576).toFixed(2) + " MB" : "unavailable"} ·
          API cooldown {feed ? feed.cooldown + " s" : "unavailable"}
        </p>
        {s.kiteEnabled && (
          <details>
            <summary>Kite Connect · authenticated daily history</summary>
            <p>
              Use the exchange and dates above. Your API key and access token
              are sent to the local service only for this request. Requires your
              own data entitlement.
            </p>
            <form
              className="row"
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const fields = Object.fromEntries(new FormData(form));
                form.reset();
                task(async () => {
                  const a = await request("kite/history", {
                    ...fields,
                    exchange,
                    first,
                    last,
                  });
                  pick(a.symbol);
                  seek(Math.min(100, Math.floor(a.count / 2) + 2));
                  go(s.unavailable ? 10 : 1);
                });
              }}
            >
              <input required name="symbol" placeholder="Exact cash symbol" />
              <input
                autoComplete="off"
                required
                name="apiKey"
                type="password"
                placeholder="Kite API key"
              />
              <input
                autoComplete="off"
                required
                name="token"
                type="password"
                placeholder="Kite access token"
              />
              <button disabled={pending}>Fetch Kite history</button>
            </form>
          </details>
        )}
        {s.markets && (
          <Table
            head="Local dataset|Source|Bars|Last date|Update"
            rows={s.markets.map((m: any) => [
              m.symbol,
              m.source,
              m.count,
              m.last,
              <button
                key={m.symbol}
                disabled={pending || m.source.startsWith("Kite")}
                onClick={() =>
                  task(async () => {
                    const fresh = await request("extend", { symbol: m.symbol });
                    pick(fresh.symbol);
                    seek(Math.min(100, fresh.count - 1));
                    go(1);
                  })
                }
              >
                Refresh
              </button>,
            ])}
          />
        )}
      </section>
      <section>
        <h2>Live market · {feed?.connection || "Unavailable"}</h2>
        <p>
          Use a free read-only Upstox Analytics token on this computer only.
          Held in process memory. Connecting also requests instrument news and
          company reports every six hours. Disconnect to end the subscription.
          Never share the token.
        </p>
        <div className="row">
          <input
            ref={token}
            type="password"
            autoComplete="off"
            placeholder="Upstox Analytics token"
          />
          <button
            disabled={!keys.length || pending}
            onClick={() =>
              task(async () => {
                const value = token.current!.value.trim();
                token.current!.value = "";
                await request("connect", { keys, token: value });
              })
            }
          >
            Connect / reconnect
          </button>
          <button onClick={() => act(() => request("disconnect", {}))}>
            Disconnect
          </button>
        </div>
        {feed?.transport && (
          <details>
            <summary>
              Stream diagnostics · {feed.transport.received} /{" "}
              {feed.transport.requested} instruments received
            </summary>
            <Stats
              items={{
                "Socket opened IST": feed.transport.connectedAt
                  ? at(feed.transport.connectedAt)
                  : "—",
                "Last frame IST": feed.transport.lastPacket
                  ? at(feed.transport.lastPacket)
                  : "—",
                Frames: feed.transport.packets,
                "Reconnect attempts": feed.transport.retries,
                "Repeated trade clocks": feed.transport.duplicates,
                "Warm-up resets after gaps": feed.transport.resets,
                "Last error": feed.transport.failure || "—",
              }}
            />
            <p>
              Counts cover this subscription. A socket connection alone cannot
              qualify a quote for paper execution.
            </p>
          </details>
        )}
        {!q ? (
          <p>DATA UNAVAILABLE · Live paper execution suspended</p>
        ) : (
          <>
            <Table
              head="Instrument|Feed|Last ₹|Change|Volume|Bid ₹|Ask ₹|Trade time IST|Received IST"
              rows={feed.quotes.map((a: any) => [
                a.symbol,
                a.classification,
                a.classification === "LIVE" ? a.ltp : "—",
                a.classification === "LIVE" ? pct(a.pct) : "—",
                a.classification === "LIVE" ? (a.volume ?? "—") : "—",
                a.classification === "LIVE" ? (a.depth?.[0]?.bid ?? "—") : "—",
                a.classification === "LIVE" ? (a.depth?.[0]?.ask ?? "—") : "—",
                a.ltt ? at(a.ltt) : "—",
                a.received ? at(a.received) : "—",
              ])}
            />
            {movers.length > 0 && (
              <>
                <h3>Live watchlist breadth · cash only</h3>
                <Stats
                  items={{
                    Advancing: movers.filter((m: any) => m.pct > 0).length,
                    Declining: movers.filter((m: any) => m.pct < 0).length,
                    "Top gainer": movers[0].pct > 0 ? movers[0].symbol : "—",
                    "Top loser":
                      movers.at(-1).pct < 0 ? movers.at(-1).symbol : "—",
                  }}
                />
              </>
            )}
            {q.classification === "LIVE" && q.daily && (
              <Stats
                items={{
                  ...q.daily,
                  Previous: q.previous,
                  Latency: q.received
                    ? (q.received - q.ltt).toFixed(2) + "s"
                    : "—",
                }}
              />
            )}
            {q.classification === "LIVE" && q.depth?.length > 0 && (
              <Table
                head="Bid qty|Bid ₹|Ask ₹|Ask qty"
                rows={q.depth.map((d: any) => [
                  d.bidQty,
                  d.bid,
                  d.ask,
                  d.askQty,
                ])}
              />
            )}
            {q.classification === "LIVE" && feed.bars.length > 0 && (
              <>
                <h3>
                  {q.symbol} · Observed one-minute bars · {q.classification}
                </h3>
                <Plot
                  s={{
                    session: q.key,
                    bars: feed.bars.map((x: any) => ({ ...x, time: x.minute })),
                    fills: [],
                  }}
                />
                <Stats items={feed.indicators} />
              </>
            )}
          </>
        )}
        <h3>Live paper · {feed?.armed ? "Enabled" : "Disabled"}</h3>
        <p>
          Arm with a paused or completed historical account, open session and
          fresh depth. Entries wait for 35 consecutive completed minutes and a
          fresh quote. Trend 8/21 · stop 2% · target 4% · estimated intraday
          brokerage, exchange fees and taxes plus 5 bp slippage. Positions
          freeze on disconnect.
        </p>
        <div className="row">
          <label>
            Virtual ₹
            <input
              value={capital}
              type="number"
              onChange={(e) => setCapital(+e.target.value)}
            />
          </label>
          <button
            disabled={
              s.unavailable ||
              feed?.armed ||
              !feed?.ranking?.some(
                (r: { freshness: string }) => r.freshness === "LIVE",
              )
            }
            onClick={() => act(() => request("enable", { capital }))}
          >
            Enable live paper
          </button>
          <button onClick={() => act(() => request("disable", {}))}>
            Pause live paper
          </button>
          <b>{feed?.decision}</b>
        </div>
        {p && (
          <>
            <h3>{p.symbol} · Simulated ledger</h3>
            <Stats
              items={{
                Cash: money(p.cash),
                Shares: p.qty,
                "Last equity": money(p.equity),
                "Net at last mark": money(p.equity - p.config.capital * 100),
                Costs: money(p.fees),
              }}
            />
            <Ledger s={p} />
          </>
        )}
      </section>
      <section>
        <div className="row">
          <h2>Official releases</h2>
          <select
            aria-label="Publisher"
            value={publisher}
            onChange={(e) => {
              changePublisher(e.target.value);
            }}
            disabled={pending}
          >
            {["RBI", "SEBI", "BSE", "NSE", "PIB"].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
          <button
            disabled={pending}
            onClick={() =>
              task(async () => {
                await request("news?source=" + publisher, {});
                articles((n) => n + 1);
              })
            }
          >
            Fetch releases
          </button>
        </div>
      </section>
      <Sources feed={feed} revision={news} />
    </>
  );
}
