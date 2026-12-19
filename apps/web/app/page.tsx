"use client";
import { useEffect, useState, useRef } from "react";
import {
  Activity,
  BookOpen,
  ChartCandlestick,
  FlaskConical,
  Database,
  Wallet,
  NotebookPen,
  PanelLeft,
  OctagonX,
  Play,
  Pause,
  StepForward,
  BrainCircuit,
  ShieldCheck,
  FileChartLine,
  Radio,
  Microscope,
} from "lucide-react";
import { Desk } from "./desk";
import { Plot } from "./chart";
const api = "http://127.0.0.1:8000/api/v1/";
const tabs = [
  "Terminal",
  "Strategy lab",
  "Portfolio",
  "Reports",
  "Data center",
  "Journal",
  "Local AI",
  "System",
  "Learn",
  "Research",
];
const icons = [
  ChartCandlestick,
  FlaskConical,
  Wallet,
  FileChartLine,
  Database,
  NotebookPen,
  BrainCircuit,
  Activity,
  BookOpen,
  Microscope,
];
const money = (v: number) =>
  v == null
    ? "—"
    : (v / 100).toLocaleString("en-IN", { style: "currency", currency: "INR" });
const pct = (n: number) => (n == null ? "—" : n.toFixed(2) + "%");
const at = (n: number) =>
  new Date(n * 1000).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });
async function request(path: string, body?: object) {
  const r = await fetch(
    api + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Trading": "paper" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.[0]?.msg || "Request failed",
    );
  return data;
}
function Table({ head, rows }: { head: string; rows: any[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {head.split("|").map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p>No records yet.</p>}
    </div>
  );
}
function download(name: string, text: string) {
  const el = document.createElement("a");
  el.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  el.download = name;
  el.click();
  setTimeout(() => URL.revokeObjectURL(el.href), 1000);
}
function Stats({ items }: { items: Record<string, any> }) {
  return (
    <div className="stats">
      {Object.entries(items).map(([k, v]) => (
        <div key={k}>
          <small>{k}</small>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}
function Ledger({ s }: { s: any }) {
  return (
    <>
      <section>
        <h2>Fill ledger</h2>
        <Table
          head="Order|Session date|Side|Shares|Price|Fees|Trigger"
          rows={s.fills
            .slice()
            .reverse()
            .map((f: any) => [
              f.id,
              f.time,
              f.side,
              f.qty,
              money(f.price),
              money(f.fee),
              f.reason,
            ])}
        />
      </section>
      <section>
        <h2>Order history</h2>
        <Table
          head="ID|Signal date|Side|Limit|Status|Risk|Reason|Transitions"
          rows={s.orders
            .slice()
            .reverse()
            .map((o: any) => [
              o.id,
              o.time,
              o.side,
              o.limit ? money(o.limit) : "Market",
              o.status,
              o.risk || "—",
              o.reason,
              o.history.join(" → "),
            ])}
        />
      </section>
    </>
  );
}
function Report({ s }: { s: any }) {
  const r = s.report,
    m = s.simulation;
  return (
    <>
      <section>
        <div className="row">
          <h2>
            {s.symbol} · {s.config.strategy} ·{" "}
            {s.comparison ? "Historical test" : "Paper replay"}
          </h2>
          <button
            onClick={() => download("report.json", JSON.stringify(s, null, 2))}
          >
            JSON
          </button>
          <button
            onClick={() =>
              download(
                "fills.csv",
                [
                  "id,time,side,price_paise,qty,fee_paise,reason",
                  ...s.fills.map((f: any) =>
                    [
                      f.id,
                      f.time,
                      f.side,
                      f.price,
                      f.qty,
                      f.fee,
                      f.reason,
                    ].join(","),
                  ),
                ].join("\n"),
              )
            }
          >
            Fills CSV
          </button>
          <button onClick={() => window.print()}>Print</button>
        </div>
        <Stats
          items={{
            "Net P&L": money(r.net),
            "Gross P&L": money(r.gross),
            Costs: money(r.fees),
            "Max drawdown": pct(r.maxDD),
            Return: pct(r.netPct),
            "Buy & hold": pct(r.benchmark),
            "Closed trades": r.closed,
            "Win rate": pct(r.winRate),
            "Profit factor": r.profitFactor?.toFixed(2) ?? "—",
            Exposure: pct(r.exposure),
            Rejected: r.rejected,
            Turnover: money(r.turnover),
          }}
        />
      </section>
      {s.curve.length > 0 && (
        <div className="pair">
          {["equity", "drawdown"].map((k) => (
            <section key={k}>
              <h2>{k === "equity" ? "Equity (₹)" : "Drawdown (%)"}</h2>
              <Plot metric={k} s={s} />
            </section>
          ))}
        </div>
      )}
      {s.comparison && (
        <section>
          <h2>Strategy comparison</h2>
          <p>
            Full history and three successive 20% windows. Each window starts
            flat with earlier indicator history.
          </p>
          <Table
            head="Strategy|Return|Drawdown|Costs|Trades|Window 1|Window 2|Window 3"
            rows={s.comparison.map((a: any) => [
              a.strategy,
              pct(a.netPct),
              pct(a.maxDD),
              money(a.fees),
              a.closed,
              ...a.windows.map(pct),
            ])}
          />
          <h2>Monte Carlo · closed trades</h2>
          {m ? (
            <>
              <Stats
                items={{
                  "5th percentile": money(m.p05),
                  Median: money(m.median),
                  "95th percentile": money(m.p95),
                  "Loss frequency": pct(m.lossPct),
                  "95th pct. drawdown": pct(m.dd95),
                }}
              />
              <p>
                {m.runs} resampled paths · fixed trade amounts · seed 42. These
                frequencies do not predict future returns.
              </p>
            </>
          ) : (
            <p>At least three completed trades required.</p>
          )}
        </section>
      )}
      <Ledger s={s} />
    </>
  );
}
function Center({ s, act, go, pick, seek, feed }: any) {
  const [exchange, setExchange] = useState("NSE"),
    [query, setQuery] = useState(""),
    [matches, found] = useState<any[]>([]),
    [keys, select] = useState<string[]>([]),
    [pending, working] = useState(false),
    [news, articles] = useState<any[]>([]),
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
          Add up to 20 instruments for monitoring. Only the first cash equity in
          slot 1 can trade virtually.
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
                go(s.unavailable ? 0 : 1);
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
                  go(s.unavailable ? 0 : 1);
                });
            }}
          />
        </label>
        <p>
          Parquet storage{" "}
          {feed ? (feed.storage / 1048576).toFixed(2) + " MB" : "unavailable"} ·
          API cooldown {feed ? feed.cooldown + " s" : "unavailable"}
        </p>
        <details>
          <summary>Kite Connect · authenticated daily history</summary>
          <p>
            Use the exchange and dates above. Your API key and access token are
            sent to the local service only for this request. Requires your own
            data entitlement.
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
                go(s.unavailable ? 0 : 1);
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
          Use your own Upstox access token on this computer only. Held in
          process memory. Disconnect to end the subscription. Never share the
          token.
        </p>
        <div className="row">
          <input
            ref={token}
            type="password"
            autoComplete="off"
            placeholder="Upstox access token"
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
        {!q ? (
          <p>DATA UNAVAILABLE · Live paper execution suspended</p>
        ) : (
          <>
            <Table
              head="Instrument|Feed|Last ₹|Change|Volume|Bid ₹|Ask ₹|Trade time IST|Received IST"
              rows={feed.quotes.map((a: any) => [
                a.symbol,
                a.classification,
                a.ltp ?? "—",
                pct(a.pct),
                a.volume ?? "—",
                a.depth?.[0]?.bid ?? "—",
                a.depth?.[0]?.ask ?? "—",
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
            {q.daily && (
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
            {q.depth?.length > 0 && (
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
            {feed.bars.length > 0 && (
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
          Requires a paused or completed historical account, open session, fresh
          depth and 35 uninterrupted completed bars. Trend 8/21 · stop 2% ·
          target 4% · estimated intraday brokerage, exchange fees and taxes plus
          5 bp slippage. Positions freeze on disconnect.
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
              q?.classification !== "LIVE" ||
              feed?.bars?.length < 35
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
              articles([]);
              changePublisher(e.target.value);
            }}
            disabled={pending}
          >
            {["RBI", "SEBI", "BSE", "NSE"].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
          <button
            disabled={pending}
            onClick={() =>
              task(async () => {
                articles([]);
                articles(await request("news?source=" + publisher, {}));
              })
            }
          >
            Fetch releases
          </button>
        </div>
        {news.map(([url, title, pub, got]) => (
          <article key={url}>
            <a href={url} target="_blank" rel="noreferrer">
              {title}
            </a>
            <p>
              Published {pub} · retrieved {got}
            </p>
          </article>
        ))}
      </section>
    </>
  );
}

export default function Page() {
  const [feed, updateFeed] = useState<any>(),
    [liveAI, source] = useState(false);
  useEffect(() => {
    let active = true,
      t: any;
    async function check() {
      try {
        let f = await request("feed");
        if (active) updateFeed(f);
      } catch {
        if (active) updateFeed(null);
      }
      if (active) t = setTimeout(check, 1000);
    }
    check();
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, []);

  const [s, set] = useState<any>(),
    [tab, go] = useState(0),
    [error, err] = useState(""),
    [offline, off] = useState(true),
    [small, collapse] = useState(false),
    [speed, rate] = useState(1),
    [overlay, toggle] = useState(true);
  const [cfg, edit] = useState<any>(),
    [symbol, pick] = useState(""),
    [start, seek] = useState(100),
    [runs, count] = useState(1000),
    [result, show] = useState<any>(),
    [busy, wait] = useState(false);
  const [note, write] = useState(""),
    [models, list] = useState<string[]>([]),
    [insight, review] = useState<any>(),
    [filter, search] = useState("");
  const latest = useRef<any>(null),
    seq = useRef(0);
  async function refresh() {
    const id = ++seq.current;
    try {
      const next = await request("state");
      if (id !== seq.current) return;
      if (next.session !== latest.current?.session) {
        edit(next.config);
        pick(next.symbol);
        seek(next.start);
        review(null);
      }
      set(next);
      latest.current = next;
      off(false);
    } catch {
      off(true);
    }
  }
  useEffect(() => {
    let alive = true,
      ws: WebSocket,
      timer: any;
    function connect() {
      ws = new WebSocket("ws://127.0.0.1:8000/ws/system");
      ws.onmessage = (e) => {
        let h = JSON.parse(e.data);
        if (
          h.version !== latest.current?.version ||
          h.worker !== latest.current?.worker
        )
          refresh();
      };
      ws.onclose = () => {
        if (alive) timer = setTimeout(connect, 2500);
      };
    }
    refresh();
    connect();
    let interval = setInterval(refresh, 5000);
    return () => {
      alive = false;
      clearInterval(interval);
      clearTimeout(timer);
      ws.close();
    };
  }, []);
  async function act(fn: () => Promise<any>) {
    err("");
    try {
      await fn();
      await refresh();
    } catch (e: any) {
      err(e.message);
      await refresh();
    }
  }
  if (!s)
    return (
      <main>
        <h1>Trading OS</h1>
        <p>
          {offline ? "Connecting to the local API on port 8000…" : "Loading…"}
        </p>
        <button onClick={refresh}>Retry</button>
      </main>
    );
  const center = <Center {...{ s, act, go, pick, seek, feed }} />;
  if (s.unavailable)
    return (
      <main>
        <header>
          <h1>Trading OS · Data center</h1>
          <span className="tag">PAPER ONLY</span>
        </header>
        <h2>DATA UNAVAILABLE</h2>
        <p>No verified daily history. Execution suspended.</p>
        {error && (
          <p role="alert" className="red">
            {error}
          </p>
        )}
        {center}
      </main>
    );
  const cmd = (action: string, extra = {}) =>
    request("control", {
      action,
      session: s.session,
      version: s.version,
      ...extra,
    });
  const b = s.bars.at(-1),
    change = 100 * (b.close / s.bars.at(-2).close - 1),
    running = s.status === "Running",
    locked = ["Stopped", "Fault"].includes(s.status),
    ready = s.status === "Paused" && s.worker && !offline;
  const market = s.markets.find((m: any) => m.symbol === s.symbol),
    tested =
      result?.comparison &&
      result.symbol === symbol &&
      JSON.stringify(result.config) === JSON.stringify(cfg);
  const fields: Record<string, string> = {
    capital: "Capital (₹)",
    fast: "Fast SMA",
    slow: "Slow SMA",
    allocation: "Max allocation (%)",
    risk_bp: "Risk per trade (bp)",
    daily_bp: "Daily limit (bp)",
    drawdown_pct: "Drawdown limit (%)",
    stop_bp: "Stop (bp)",
    target_bp: "Target (bp)",
    fee_bp: "Fee per side (bp)",
    slip_bp: "Slippage (bp)",
    limit_bp: "Entry discount (bp)",
  };
  return (
    <div className={small ? "shell small" : "shell"}>
      <aside>
        <div className="brand">
          <Activity size={28} />
          {!small && (
            <b>
              TRADING <em>OS</em>
            </b>
          )}
        </div>
        <nav>
          {tabs.map((t, i) => {
            let Icon = icons[i];
            return (
              <button
                key={t}
                aria-label={t}
                title={t}
                className={tab === i ? "active" : ""}
                onClick={() => go(i)}
              >
                <Icon size={18} />
                {!small && t}
              </button>
            );
          })}
        </nav>
      </aside>
      <main>
        <header>
          <button aria-label="Toggle sidebar" onClick={() => collapse(!small)}>
            <PanelLeft size={17} />
          </button>
          <h1>{tabs[tab]}</h1>
          <span className="tag">PAPER ONLY</span>
          <span className={s.worker && !offline ? "green" : "red"}>
            <Radio size={15} />{" "}
            {offline
              ? "Disconnected"
              : s.worker
                ? "Worker online"
                : "Worker offline"}
          </span>
          <button
            className="stop"
            onClick={() => act(() => request("emergency-stop", {}))}
          >
            <OctagonX size={16} />
            Emergency stop
          </button>
        </header>
        <div className="row sub">
          <span>
            Upstox ·{" "}
            {offline ? "Disconnected" : feed?.connection || "Unavailable"} ·{" "}
            {offline
              ? "UNAVAILABLE"
              : feed?.quotes?.[0]?.classification || "LIVE DATA UNAVAILABLE"}
          </span>
          <span>
            {feed?.quotes?.[0]?.received
              ? "Received " + at(feed.quotes[0].received) + " IST"
              : "Historical receipt " +
                at(Date.parse(b.received) / 1000) +
                " IST"}
          </span>
          <button onClick={() => go(4)}>Market connections</button>
          <button onClick={() => go(9)}>Open research</button>
        </div>
        {error && (
          <p role="alert" className="red">
            {error}
          </p>
        )}
        {offline && (
          <p className="red">
            Disconnected · last known state. The worker may still be running.
          </p>
        )}
        {locked && (
          <section className="row">
            <b className="red">{s.status} · Orders blocked</b>Positions frozen{" "}
            <button onClick={() => act(() => cmd("recover"))}>
              Check health & unlock
            </button>
          </section>
        )}
        {tab === 9 && (
          <Desk
            markets={s.markets}
            current={s.symbol}
            api={request}
            Table={Table}
            Stats={Stats}
          />
        )}
        {tab === 0 && (
          <>
            <Stats
              items={{
                "Paper equity": money(s.equity),
                "Available cash": money(s.cash),
                "Net P&L": (
                  <span className={s.report.net < 0 ? "red" : "green"}>
                    {money(s.report.net)}
                  </span>
                ),
                "Open shares": s.qty,
                "Max drawdown": pct(s.maxDD),
              }}
            />
            <div className="split">
              <section>
                <div className="row">
                  <h2>
                    {s.symbol}{" "}
                    <small>
                      1D · {market.source} · {b.time}
                    </small>
                  </h2>
                  <b>{money(b.close)}</b>
                  <span className={change >= 0 ? "green" : "red"}>
                    {pct(change)}
                  </span>
                </div>
                <div className="row sub">
                  <span>O {money(b.open)}</span>
                  <span>H {money(b.high)}</span>
                  <span>L {money(b.low)}</span>
                  <span>RSI {b.rsi ?? "—"}</span>
                  <button onClick={() => toggle(!overlay)}>
                    {overlay ? "Hide" : "Show"} SMA {s.config.fast} /{" "}
                    {s.config.slow}
                  </button>
                </div>
                <Plot s={s} overlay={overlay} />
                <a
                  href="https://www.tradingview.com/"
                  target="_blank"
                  rel="noreferrer"
                >
                  Charts by TradingView
                </a>
              </section>
              <section>
                <h2>
                  Paper replay <em>{s.status}</em>
                </h2>
                <p>
                  Historical daily candles · {s.i} / {s.total}
                </p>
                <progress value={s.i} max={s.total} />
                <div className="row">
                  <button
                    className="primary"
                    disabled={!running && !ready}
                    onClick={() =>
                      act(() =>
                        running ? cmd("pause") : cmd("start", { speed }),
                      )
                    }
                  >
                    {running ? <Pause size={15} /> : <Play size={15} />}
                    {running ? "Pause" : "Start"}
                  </button>
                  <button
                    disabled={!ready}
                    onClick={() => act(() => cmd("step"))}
                  >
                    <StepForward size={15} />
                    Step
                  </button>
                  <select
                    aria-label="Bars per second"
                    value={running ? s.speed : speed}
                    disabled={running}
                    onChange={(e) => rate(+e.target.value)}
                  >
                    {[1, 2, 5].map((v) => (
                      <option key={v} value={v}>
                        {v}×
                      </option>
                    ))}
                  </select>
                </div>
                <h3>
                  <ShieldCheck size={17} /> Risk controls
                </h3>
                {Object.entries({
                  Strategy: s.config.strategy,
                  "Last signal": s.signal,
                  "Planned risk": pct(s.config.risk_bp / 100),
                  "Daily limit": pct(s.config.daily_bp / 100),
                  "Position cap": pct(s.config.allocation),
                  "Pending order": s.pending ? "#" + s.pending : "None",
                }).map(([k, v]) => (
                  <div className="kv" key={k}>
                    {k}
                    <b>{v}</b>
                  </div>
                ))}
                {s.pending && (
                  <button onClick={() => act(() => cmd("cancel"))}>
                    Cancel pending
                  </button>
                )}
                <button onClick={() => go(1)}>Configure replay →</button>
              </section>
            </div>
            <section>
              <h2>Technical analysis · historical</h2>
              <Stats items={s.indicators} />
              <h2>Recent activity</h2>
              <Table
                head="Time (IST)|Event|Bar"
                rows={s.log.slice(0, 5).map(([t, e, i]: any) => [at(t), e, i])}
              />
            </section>
          </>
        )}
        {tab === 1 && (
          <section>
            <h2>Strategy & risk settings</h2>
            <p>
              Test on the full dataset before creating a paper account. Testing
              reveals future replay data. 100 bp = 1%. Zero entry discount
              selects a market order.
            </p>
            <div className="form">
              <label>
                Dataset
                <select
                  value={symbol}
                  onChange={(e) => {
                    pick(e.target.value);
                    seek(
                      Math.min(
                        100,
                        s.markets.find((m: any) => m.symbol === e.target.value)
                          .count - 1,
                      ),
                    );
                  }}
                >
                  {s.markets.map((m: any) => (
                    <option key={m.symbol} value={m.symbol}>
                      {m.symbol} · {m.source} · {m.count}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Strategy
                <select
                  value={cfg.strategy}
                  onChange={(e) => edit({ ...cfg, strategy: e.target.value })}
                >
                  {["Trend", "Breakout", "Reversion", "Momentum"].map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
              </label>
              {Object.entries(fields).map(([k, v]) => (
                <label key={k}>
                  {v}
                  <input
                    type="number"
                    value={cfg[k]}
                    onChange={(e) => edit({ ...cfg, [k]: +e.target.value })}
                  />
                </label>
              ))}
              <label>
                Warm-up bars
                <input
                  type="number"
                  value={start}
                  onChange={(e) => seek(+e.target.value)}
                />
              </label>
              <label>
                Monte Carlo runs
                <input
                  type="number"
                  value={runs}
                  onChange={(e) => count(+e.target.value)}
                />
              </label>
            </div>
            <div className="row">
              <button
                disabled={busy}
                className="primary"
                onClick={() =>
                  act(async () => {
                    wait(true);
                    try {
                      show(
                        await request("backtests", {
                          symbol,
                          config: cfg,
                          runs,
                        }),
                      );
                      go(3);
                    } finally {
                      wait(false);
                    }
                  })
                }
              >
                {busy ? "Testing…" : "Run backtest"}
              </button>
              <button
                disabled={!tested || running || locked || offline}
                onClick={() => {
                  if (
                    confirm(
                      "Archive current account and approve this tested configuration for a new paused replay?",
                    )
                  )
                    act(async () => {
                      await cmd("reset", {
                        config: cfg,
                        symbol,
                        start,
                        test_id: result.test_id,
                      });
                      go(0);
                    });
                }}
              >
                Create paper account
              </button>
            </div>
          </section>
        )}
        {tab === 2 && (
          <>
            <Stats
              items={{
                Shares: s.qty,
                "Open value": money(s.qty * b.close),
                "Cost basis": money(s.cost),
                Stop: s.qty ? money(s.stop) : "—",
                Target: s.qty ? money(s.target) : "—",
              }}
            />
            <Ledger s={s} />
          </>
        )}
        {tab === 3 && (
          <>
            <section className="row">
              <button onClick={() => show(null)}>Current paper account</button>
              <button onClick={() => go(1)}>Strategy lab</button>
              <select
                aria-label="Open report"
                value=""
                onChange={(e) => {
                  const k = e.target.value;
                  if (k) act(async () => show(await request("reports/" + k)));
                }}
              >
                <option value="">Saved reports ({s.archive.length})</option>
                {s.archive.map(([id, t, k, n]: any) => (
                  <option key={id} value={id}>
                    {n} · {k} · {at(t)}
                  </option>
                ))}
              </select>
            </section>
            <Report s={result || s} />
          </>
        )}
        {tab === 4 && center}
        {tab === 5 && (
          <section>
            <h2>Session journal · {s.symbol}</h2>
            <textarea
              maxLength={1000}
              placeholder="Record a hypothesis or review a fill…"
              value={note}
              onChange={(e) => write(e.target.value)}
            />
            <button
              disabled={!note.trim()}
              onClick={() =>
                act(async () => {
                  await cmd("note", { note });
                  write("");
                })
              }
            >
              Save note
            </button>
            {s.notes.map(([t, n]: any) => (
              <p key={t}>
                {at(t)} IST · {n}
              </p>
            ))}
          </section>
        )}
        {tab === 6 && (
          <section>
            <h2>Local research assistant</h2>
            <p>
              Ollama · 127.0.0.1:11434 · Only technical context is sent to the
              local model. Commentary is untrusted text and cannot place orders.
            </p>
            <button
              onClick={() =>
                act(async () => {
                  let m = await request("models");
                  list(m);
                  if (!m.length) throw Error("No installed models");
                })
              }
            >
              Find installed models
            </button>
            <label>
              <input
                type="checkbox"
                checked={liveAI}
                onChange={(e) => source(e.target.checked)}
              />
              Use live evidence
            </label>
            {models.map((m) => (
              <button
                key={m}
                onClick={() =>
                  act(async () =>
                    review({
                      ...(await request("review", { model: m, live: liveAI })),
                      model: m,
                    }),
                  )
                }
              >
                Review with {m}
              </button>
            ))}
            {insight && (
              <>
                <h3>{insight.model}</h3>
                <p>
                  {insight.conclusion} · {insight.instrument} · {insight.source}{" "}
                  · {insight.timestamp} · {insight.freshness} ·{" "}
                  {insight.strategy}
                </p>
                <p>{insight.risk}</p>
                {insight.evidence && <Stats items={insight.evidence} />}
                <p>{insight.observation}</p>
                <p>{insight.limitation}</p>
              </>
            )}
          </section>
        )}
        {tab === 7 && (
          <section>
            <h2>
              Validation programme · day{" "}
              {1 + Math.floor((Date.now() / 1000 - s.created) / 86400)}
            </h2>
            <p>
              1–15 Validate data · 16–30 Compare strategies · 31–60 Paper replay
              · 61–90 Stress test and review. Calendar days since account
              creation. No live trading unlock.
            </p>
            <h2>System audit</h2>
            <Table
              head="Time (IST)|Action|Bar"
              rows={s.log.map(([t, e, i]: any) => [at(t), e, i])}
            />
          </section>
        )}
        {tab === 8 && (
          <section>
            <h2>Learn · പഠിക്കാം</h2>
            {[
              [
                "Cash equities",
                "A share represents ownership in a company. This replay buys whole shares using virtual cash.",
                "ഓഹരി കമ്പനിയിലെ ഉടമസ്ഥാവകാശത്തിന്റെ ഒരു ഭാഗമാണ്. ഇവിടെ ഉപയോഗിക്കുന്നത് സാങ്കൽപ്പിക പണമാണ്.",
              ],
              [
                "Candles & trends",
                "Each candle shows open, high, low and close. Trend buys when the fast average exceeds the slow one.",
                "ഒരു ദിവസത്തെ തുടക്കവില, ഏറ്റവും കൂടിയതും കുറഞ്ഞതുമായ വിലകൾ, അവസാനവില എന്നിവയാണ് കാൻഡിൽ കാണിക്കുന്നത്.",
              ],
              [
                "Orders & risk",
                "Market orders model the next open. Limits may expire. A gap can cross a stop and exceed planned loss.",
                "വില പെട്ടെന്ന് മാറിയാൽ സ്റ്റോപ്പ് നിശ്ചയിച്ച വിലയിൽ വിൽക്കാൻ കഴിയണമെന്നില്ല.",
              ],
              [
                "Backtest discipline",
                "Costs reduce results. Review losing trades and test untouched periods before drawing conclusions.",
                "പഴയ ഫലങ്ങൾ ഭാവിയിലെ ലാഭം ഉറപ്പാക്കുന്നില്ല.",
              ],
            ].map(([k, a, b]) => (
              <article key={k}>
                <h3>{k}</h3>
                <p>{a}</p>
                <p lang="ml">{b}</p>
              </article>
            ))}
          </section>
        )}
        <footer>
          Local workstation · Virtual orders only · No real execution
        </footer>
      </main>
    </div>
  );
}
