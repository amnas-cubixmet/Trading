"use client";
import { useEffect, useState, useRef } from "react";
import {
  PanelLeft,
  OctagonX,
  Play,
  Pause,
  StepForward,
  ShieldCheck,
  Radio,
} from "lucide-react";
import { Navigation, tabs } from "./navigation";
import { Intelligence } from "./intelligence";
import { Sources } from "./evidence";
import { Contracts } from "./contracts";
import { Desk } from "./desk";
import { Plot } from "./chart";
import { Center } from "./connections";
import {
  request,
  money,
  pct,
  at,
  Table,
  Stats,
  Ledger,
  Report,
  download,
} from "./ui";
import { validBudget } from "./budget";
import { useFeed } from "./use-feed";
import { Stocks } from "./stocks";
import { Trades } from "./trades";
export default function Page() {
  const [liveAI, source] = useState(false);
  const [chosen, setCapital] = useState<number>();
  const capital = chosen ?? 10000;
  const [s, set] = useState<any>(),
    [tab, go] = useState(10),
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
  const sampled = useFeed(
    tab === 11 && validBudget(capital) ? capital : undefined,
  );
  useEffect(() => {
    if (chosen === undefined && sampled?.paper?.config.capital)
      setCapital(sampled.paper.config.capital);
  }, [chosen, sampled?.paper?.config.capital]);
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
  const feed = offline ? undefined : sampled;
  const center = (
    <Center {...{ s, act, go, pick, seek, feed, capital, setCapital }} />
  );
  const cmd = (action: string, extra = {}) =>
    request("control", {
      action,
      session: s.session,
      version: s.version,
      ...extra,
    });
  const b = s.bars?.at(-1),
    change = !b ? null : 100 * (b.close / s.bars.at(-2).close - 1),
    running = s.status === "Running",
    locked = ["Stopped", "Fault"].includes(s.status),
    ready = s.status === "Paused" && s.worker && !offline;
  const market = s.markets?.find((m: any) => m.symbol === s.symbol),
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
      <Navigation {...{ tab, go, small }} />
      <main>
        <header>
          <button aria-label="Toggle sidebar" onClick={() => collapse(!small)}>
            <PanelLeft size={17} />
          </button>
          <h1>{tabs[tab]}</h1>
          <span className="tag">PAPER ONLY</span>
          <span className={s.worker && !offline && feed ? "green" : "red"}>
            <Radio size={15} />{" "}
            {offline || !feed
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
              : feed?.quotes?.length
                ? feed.quotes.filter((q) => q.classification === "LIVE")
                    .length +
                  " / " +
                  feed.quotes.length +
                  " LIVE"
                : "LIVE DATA UNAVAILABLE"}
          </span>
          <span>
            {feed?.quotes?.[0]?.received && !offline
              ? "Received " + at(feed.quotes[0].received) + " IST"
              : !b
                ? "No completed sessions loaded"
                : "Replay receipt " +
                  at(Date.parse(b.received) / 1000) +
                  " IST"}
          </span>
          <button onClick={() => go(4)}>Market connections</button>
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
        {tab >= 10 && tab <= 12 && (
          <Stocks
            {...{ tab, go, refresh, capital, setCapital }}
            feed={offline ? null : feed}
            revision={s.markets?.length || 0}
          />
        )}
        {tab >= 14 && tab <= 21 && (
          <Intelligence
            tab={tab}
            go={go}
            feed={feed}
            revision={s.markets?.length || 0}
          />
        )}
        {tab === 22 && (
          <Sources
            feed={feed}
            standalone
            openStock={async (key) => {
              if (
                !s.markets?.length ||
                !(await request("stocks")).some(
                  (r: { key: string }) => r.key === key,
                )
              ) {
                const date = (n: number) =>
                  new Date(Date.now() + 19800000 - n * 86400000)
                    .toISOString()
                    .slice(0, 10);
                await request("history", {
                  key,
                  first: date(1095),
                  last: date(1),
                });
                await refresh();
              }
              history.replaceState(null, "", "#" + encodeURIComponent(key));
              go(10);
            }}
          />
        )}
        {tab === 13 && <Trades feed={offline ? null : feed} go={go} />}
        {s.unavailable && tab < 10 && tab !== 4 && (
          <section>
            <h2>DATA UNAVAILABLE</h2>
            <p>
              Load verified daily history to start a local research account.
            </p>
            <button onClick={() => go(10)}>Find stocks</button>
          </section>
        )}
        {tab === 9 && <Contracts />}
        {!s.unavailable && tab === 9 && (
          <Desk
            markets={s.markets}
            current={s.symbol}
            api={request}
            Table={Table}
            Stats={Stats}
          />
        )}
        {!s.unavailable && tab === 0 && (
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
        {!s.unavailable && tab === 1 && (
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
        {!s.unavailable && tab === 2 && (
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
        {!s.unavailable && tab === 3 && (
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
        {!s.unavailable && tab === 5 && (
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
        {!s.unavailable && tab === 6 && (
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
        {!s.unavailable && tab === 7 && (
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
        {!s.unavailable && tab === 8 && (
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
