import { PublicationsView } from "./evidence";
import { useEffect, useState, useRef } from "react";
import { Expand, Star } from "lucide-react";
import type { Stock, Bar, Fill } from "./stocks.types";
import { Plot } from "./chart";
import { request, money, pct, at, Stats, Table } from "./ui";

type Account = {
  intent: string;
  qty: number;
  stop: number;
  target: number;
  cash: number;
  equity: number;
  fees: number;
  fill?: Fill;
};
type Frame = {
  trace?: Account[];
  session: string;
  bars: Bar[];
  gaps?: string[];
};
const intervals = ["1m", "5m", "15m", "30m", "1h", "1D", "1W", "1M", "Live"];
export function Instrument({
  a,
  onLive,
  saved,
  onReplay,
  toggle,
  refresh,
}: {
  a: Stock;
  onLive: () => void;
  saved: boolean;
  onReplay: (snapshot: Stock | undefined) => void;
  toggle: () => void;
  refresh: () => void;
}) {
  const [frame, select] = useState("1D"),
    [chart, setChart] = useState<Frame>(),
    [issue, error] = useState(""),
    [structure, swings] = useState(false),
    [lines, annotate] = useState(true);
  const [cursor, seek] = useState(0),
    [play, start] = useState(false);
  useEffect(() => {
    if (cursor) {
      onReplay(a);
      return () => onReplay(undefined);
    }
  }, [!!cursor, a.session]);
  useEffect(() => {
    const timer = setInterval(() => {
      if (!cursor) refresh();
    }, 60000);
    return () => clearInterval(timer);
  }, [!!cursor]);
  const full = useRef<HTMLElement>(null);
  const daily = frame === "1D";
  const bars = daily ? a.bars : chart?.bars || [];
  useEffect(() => {
    let disposed = false;
    setChart(undefined);
    error("");
    seek(0);
    start(false);
    if (daily) return;
    const duration =
      frame.endsWith("m") || frame.endsWith("h")
        ? 6
        : Math.min(
            1799,
            Math.ceil(
              (Date.parse(a.day) - Date.parse(String(a.bars[0].time))) /
                86400000,
            ),
          );
    const first = new Date(Date.parse(a.day) - duration * 86400000)
      .toISOString()
      .slice(0, 10);
    async function fetchChart() {
      try {
        const c: Frame = await request("monitor", {
          key: a.key,
          first,
          last: a.day,
          interval: frame,
        });
        if (!disposed) {
          setChart(c);
          error(c.bars.length ? "" : "DATA UNAVAILABLE");
        }
      } catch (e) {
        if (!disposed) {
          error((e as Error).message);
          setChart(undefined);
        }
      }
    }
    fetchChart();
    return () => {
      disposed = true;
    };
  }, [a.session, frame]);
  useEffect(() => {
    if (!play) return;
    if (cursor >= bars.length) {
      start(false);
      return;
    }
    const id = setTimeout(() => seek(cursor + 1), 450);
    return () => clearTimeout(id);
  }, [cursor, play, bars.length]);
  const visible = cursor ? bars.slice(0, cursor) : bars;
  const last = visible.at(-1);
  const replay = cursor ? chart?.trace?.[cursor - 1] : undefined;
  const fills: Fill[] = replay
    ? chart.trace.slice(0, cursor).flatMap((t) => (t.fill ? [t.fill] : []))
    : [];
  const price = a.last.close,
    prev = a.previous,
    change = a.change;
  const value = (k: "open" | "high" | "low") => money(a.last[k]);
  const disabled = !!cursor;
  return (
    <>
      <section className="instrument" ref={full}>
        <div className="identity">
          <div>
            <div className="row">
              <h2>{a.symbol}</h2>
              <small>
                {a.exchange} · {a.isin}
              </small>
              <button
                className="pin"
                onClick={toggle}
                aria-pressed={saved}
                aria-label={
                  saved ? "Remove from watchlist" : "Add to watchlist"
                }
              >
                <Star size={16} fill={saved ? "currentColor" : "none"} />
              </button>
            </div>
            <small>{a.name || "Company metadata unavailable"}</small>
          </div>
          {!disabled && (
            <div className="quote">
              <b>{money(price)}</b>
              <span className={change < 0 ? "red" : "green"}>
                {money(price - prev)} · {pct(change)}
              </span>
            </div>
          )}
        </div>
        {!disabled && (
          <>
            <div className="tape">
              {[
                ["Open", value("open")],
                ["High", value("high")],
                ["Low", value("low")],
                ["Prev close", money(prev)],
                ["Volume", a.last.volume?.toLocaleString("en-IN")],
              ].map(([key, v]) => (
                <small key={key}>
                  {key} <strong>{v || "—"}</strong>
                </small>
              ))}
            </div>
            <p className="source">
              {a.source} · HISTORICAL CLOSE · {a.day} · received{" "}
              {at(Date.parse(a.received) / 1000)} IST
            </p>
          </>
        )}
        <div className="frames">
          {intervals
            .filter((i) => a.source === "Upstox" || i === "1D")
            .map((i) => (
              <button
                key={i}
                disabled={disabled}
                className={frame === i ? "active" : ""}
                onClick={() => {
                  if (i === "Live") {
                    onLive();
                    return;
                  }
                  if (i !== frame) {
                    setChart(undefined);
                    select(i);
                  }
                }}
              >
                {i}
              </button>
            ))}
          {daily && a.plan && (
            <button
              aria-pressed={lines}
              onClick={() => annotate(!lines)}
              className={lines ? "active" : ""}
            >
              Levels
            </button>
          )}
          {daily && a.structure && (
            <button
              aria-pressed={structure}
              className={structure ? "active" : ""}
              onClick={() => swings(!structure)}
            >
              Swing zones
            </button>
          )}
          <button
            aria-label="Full screen chart"
            onClick={() =>
              document.fullscreenElement
                ? document.exitFullscreen()
                : full.current
                    ?.requestFullscreen()
                    .catch(() => error("Full screen unavailable"))
            }
          >
            <Expand size={16} />
          </button>
        </div>
        {daily && lines && a.plan && (
          <p className="source">
            <span className="status">{a.group}</span> · Conditional levels as of{" "}
            {a.day} · No order
          </p>
        )}
        {last ? (
          <Plot
            s={{
              session: daily ? a.session : chart.session,
              bars: visible,
              fills,
              tick: a.tick,
              qty: replay?.qty,
              stop: replay?.stop,
              target: replay?.target,
              levels: daily && lines ? a.plan?.levels : [],
              structure: daily && structure ? a.structure : undefined,
            }}
          />
        ) : (
          <div className="no-data">
            {issue || "Retrieving verified candles…"}
          </div>
        )}
        {last && (
          <div className="legend">
            <span>
              HISTORICAL · {frame} ·{" "}
              {typeof last.time === "number"
                ? at(last.time) + " IST"
                : last.time}
            </span>
            <span>
              {" "}
              <b>SMA 8</b> / <em>SMA 21</em> · Volume
            </span>
          </div>
        )}
        {daily && structure && a.structure && (
          <div>
            <p>
              Solid lines join confirmed swing prices. Dashed zones run from
              confirmation to the current bar if still intact. These candle
              ranges do not measure resting orders.
            </p>
            {a.structure.swings.length > 0 ? (
              <Table
                head="Swing|Pivot|Confirmed|Wick range|Status"
                rows={a.structure.swings.map((r) => [
                  r.name,
                  r.pivot,
                  r.confirmed,
                  money(r.low) + " – " + money(r.high),
                  r.active ? "Intact" : "Inactive",
                ])}
              />
            ) : (
              <p>INSUFFICIENT EVIDENCE</p>
            )}
            {a.structure.breaks.map((r) => (
              <p key={r.direction}>
                {r.direction} prior 20-session range · {money(r.level)} ·{" "}
                {r.origin} · {r.status} on {r.observed}
              </p>
            ))}
            {!a.structure.breaks.length && (
              <p>
                No closing break of a prior 20-session range in the last six
                sessions.
              </p>
            )}
          </div>
        )}
        {replay && (
          <div className="replay-paper">
            <h3>Historical paper · 8/21 trend · simulated</h3>
            <p>
              {replay.intent} · {replay.qty} shares · equity{" "}
              {money(replay.equity)} · cash {money(replay.cash)} · costs{" "}
              {money(replay.fees)}{" "}
              {replay.fill &&
                " · " + replay.fill.side + " at " + money(replay.fill.price)}
            </p>
          </div>
        )}
        {chart?.gaps?.length > 0 && (
          <p className="red">
            {chart.gaps.length} interval gaps. Replay disabled.
          </p>
        )}
        {!!last && !daily && !chart?.gaps?.length && (
          <div className="row">
            {cursor ? (
              <>
                <button
                  onClick={() => start(!play)}
                  disabled={cursor === bars.length}
                >
                  {play ? "Pause" : "Play"}
                </button>
                <button
                  disabled={cursor === bars.length}
                  onClick={() => seek(cursor + 1)}
                >
                  Next candle
                </button>
                <span>
                  {cursor} / {bars.length}
                </span>
                <button
                  onClick={() => {
                    seek(0);
                    start(false);
                  }}
                >
                  Finish replay
                </button>
              </>
            ) : (
              <button onClick={() => seek(1)}>Replay candles</button>
            )}
          </div>
        )}
      </section>
      {!cursor && <Research a={a} refresh={refresh} />}
    </>
  );
}

function Research({ a, refresh }: { a: Stock; refresh: () => void }) {
  const [section, open] = useState("Why this stock");
  const f = a.forecast,
    p = a.plan,
    v = a.validation;
  const [status, update] = useState("");
  const fails = Object.entries(a.checks)
    .filter(([, pass]) => !pass)
    .map(([k]) => k);
  return (
    <section className="research">
      <div className="frames">
        {[
          "Why this stock",
          "Trade levels",
          "Outlook",
          "Company & news",
          "Validation",
        ].map((k) => (
          <button
            key={k}
            className={section === k ? "active" : ""}
            onClick={() => open(k)}
          >
            {k}
          </button>
        ))}
      </div>
      <p className="source">
        Daily research · {a.day} · {a.version} · {a.source} · generated{" "}
        {at(Date.parse(a.created) / 1000)} IST
      </p>
      {section === "Why this stock" && (
        <>
          <h2>
            {a.group}{" "}
            <small>
              {a.score != null ? a.score + " / 7 checks passed" : "No score"}
            </small>
          </h2>
          <p>
            {a.evidence.regime} · The last five sessions returned{" "}
            {pct(a.evidence.momentumBP / 100)}. Trading volume was{" "}
            {a.evidence.relativeVolume ?? "unavailable"}× the prior 20-session
            average.{" "}
            {fails.length
              ? "Some conditions failed. Wait for new evidence."
              : "The closing setup qualifies for further research."}
          </p>
          {a.issues.map((t) => (
            <p key={t} className="red">
              {t}
            </p>
          ))}
          <div className="checks">
            {Object.entries(a.checks).map(([k, v]) => (
              <div key={k}>
                <span className={v ? "green" : "amber"}>
                  {v ? "Pass" : "Review"}
                </span>{" "}
                {k}
              </div>
            ))}
          </div>
          <p>
            {a.context.sectorMean == null
              ? "Sector comparison · DATA UNAVAILABLE."
              : a.context.sector +
                " peers in this universe averaged " +
                pct(a.context.sectorMean) +
                " for the session."}{" "}
            Gaps, thin liquidity and trend reversals can invalidate a setup.
            Daily scores cannot place orders.
          </p>
          {!!a.context.peers.length && (
            <details>
              <summary>
                Same-session peers ·{" "}
                {a.context.peers.filter((r) => r.change > 0).length} of{" "}
                {a.context.peers.length} advanced
              </summary>
              <Table
                head="Verified snapshot|Change|Sector"
                rows={a.context.peers.map((r) => [
                  r.dataset,
                  pct(r.change),
                  r.sameSector ? a.context.sector : "—",
                ])}
              />
            </details>
          )}
          <details>
            <summary>Indicators and quantitative estimates</summary>
            <Stats items={a.technical} />
            <Table
              head="Model|Next-session estimate (bp)"
              rows={Object.entries(a.evidence.models || {}).map(([k, v]) => [
                k,
                v,
              ])}
            />
          </details>
          <details>
            <summary lang="ml">മലയാളത്തിൽ</summary>
            <p lang="ml">
              {a.group === "Eligible"
                ? "കൂടുതൽ പഠിക്കാൻ യോഗ്യമാണ്."
                : "ഇപ്പോൾ പ്രവേശിക്കാൻ മതിയായ തെളിവില്ല."}{" "}
              {a.score != null &&
                "ഏഴ് പരിശോധനകളിൽ " + a.score + " എണ്ണം വിജയിച്ചു."}{" "}
              ഇത് പഴയ വിപണി വിവരങ്ങൾ അടിസ്ഥാനമാക്കിയുള്ള പഠനമാണ്. ലാഭത്തിന് ഉറപ്പില്ല.
            </p>
          </details>
        </>
      )}
      {section === "Trade levels" &&
        (p ? (
          <>
            <h2>Conditional breakout · {a.group}</h2>
            <p>
              Historical scenario only. The next session must clear the larger
              of the last high and prior 20-session resistance by one tick. Skip
              above the entry cap or below support. The stop invalidates the
              setup. Targets are one, two and three times the distance from the
              cap to the stop.
            </p>
            <div className="levels">
              {p.levels.map((l) => (
                <div key={l.label}>
                  <small>{l.label}</small>
                  <b>{money(l.price)}</b>
                </div>
              ))}
            </div>
            <p>
              One session · latest directory tick {money(a.tick)} · reference
              budget {money(p.capital * 100)} · size ceiling {p.quantity} shares
              · risk {money(p.risk)} · T2 reward/risk {p.rr}× · estimated
              round-trip fees {money(p.cost)} and slippage {money(p.slippage)}.
              No order or fill implied. A gap can exceed the stop.
            </p>
          </>
        ) : (
          <p>Insufficient evidence for tick-aligned levels.</p>
        ))}
      {section === "Outlook" && (
        <>
          <h2>Next session close · conditional ranges</h2>
          {f.reason ? (
            <p>{f.reason}</p>
          ) : (
            <Table
              head="Scenario|Lower|Upper|Condition"
              rows={Object.entries(f.ranges).map(([k, [low, high]]) => [
                k,
                money(low),
                money(high),
                k === "Bullish"
                  ? "Strength continues"
                  : k === "Neutral"
                    ? "Limited net movement"
                    : "Selling pressure persists",
              ])}
            />
          )}
          <p>
            The model assumes the historical distribution of changes scaled by
            the trailing 14-session true range remains stable. Reassess after a
            large opening gap, corporate action or volatility shift. These
            scenarios describe possible outcomes, with tails outside the ranges.
          </p>
          {f.n && (
            <p>
              Frozen through {f.trainEnd} · {f.n} later observations · interval
              coverage {pct(f.coverage)} · median forecast MAE {money(f.mae)} ·
              unchanged-close baseline {money(f.baseline)}.
            </p>
          )}
          <h2>Forward record · {a.outcomes.n} settled outlooks</h2>
          {a.outcomes.n ? (
            <>
              <p>
                Mean absolute error {money(a.outcomes.mae)} · unchanged close{" "}
                {money(a.outcomes.baseline)} · interval coverage{" "}
                {pct(a.outcomes.coverage)} · direction{" "}
                {pct(a.outcomes.accuracy)} across {a.outcomes.calls} non-flat
                calls.
              </p>
              <Table
                head="Created (IST)|Origin|Median|Interval|Session|Actual close|Error|Covered|Source|Retrieved"
                rows={a.outcomes.latest.map((o) => [
                  o.created.slice(0, 19).replace("T", " "),
                  o.origin,
                  money(o.median),
                  money(o.low) + " – " + money(o.high),
                  o.day,
                  money(o.actual),
                  money(o.error),
                  o.covered ? "Yes" : "No",
                  o.provider,
                  o.received,
                ])}
              />
            </>
          ) : (
            <p>
              INSUFFICIENT EVIDENCE · Only outlooks saved before the next
              session opened count. Refresh the equity and its exchange
              benchmark after that session closes. The background worker checks
              for matches hourly.
            </p>
          )}
        </>
      )}
      {section === "Company & news" && (
        <>
          <PublicationsView data={a.news} />
          <h2>{a.name || a.symbol}</h2>
          {!!a.conflicts.length && (
            <p className="red">
              CONFLICTING REPORTS · {a.conflicts.join(" / ")}. Entries blocked
              until independently resolved.
            </p>
          )}
          {!Object.keys(a.company).length && (
            <p>
              Fundamentals · DATA UNAVAILABLE. Retrieve consolidated results,
              profile, ratios and corporate actions using your own read-only
              token.
            </p>
          )}
          {Object.entries(a.company).map(([part, r]) => (
            <article key={part}>
              <h3>{part}</h3>
              {Array.isArray(r.data) ? (
                !r.data.length ? (
                  <p>DATA UNAVAILABLE</p>
                ) : (
                  <Table
                    head={Object.keys(r.data[0] || {}).join("|")}
                    rows={r.data.map((row) => Object.values(row))}
                  />
                )
              ) : (
                <p>
                  {r.data.sector} · {r.data.company_profile}
                </p>
              )}
              <a href={r.source} target="_blank" rel="noreferrer">
                Upstox source ↗
              </a>{" "}
              <small>Retrieved {r.retrieved}</small>
            </article>
          ))}
          {a.source === "Upstox" && (
            <form
              className="row"
              onSubmit={async (e) => {
                e.preventDefault();
                const token = new FormData(e.currentTarget).get("token");
                e.currentTarget.reset();
                update("Retrieving…");
                try {
                  const result = await request("stocks/company", {
                    dataset: a.dataset,
                    token,
                  });
                  update(
                    Object.entries(result)
                      .map(([k, v]) => k + " · " + v)
                      .join(" / "),
                  );
                  refresh();
                } catch (e) {
                  update((e as Error).message);
                }
              }}
            >
              <input
                name="token"
                required
                type="password"
                autoComplete="off"
                placeholder="Upstox Analytics token"
              />
              <button disabled={status === "Retrieving…"}>
                Refresh company report
              </button>
              <small>{status}</small>
            </form>
          )}
          <details>
            <summary>Official release sources</summary>
            {a.feeds.map((r) => (
              <p key={r.source}>
                {r.source} · {r.status} · {at(r.at)} IST
              </p>
            ))}
          </details>
        </>
      )}
      {section === "Validation" &&
        (v ? (
          <>
            <h2>Reference strategy · last 20% of sessions</h2>
            <p>
              Fixed 8/21 trend rules from {v.start}. This test assesses the
              daily trend filter only. Paper monitoring uses a separate
              one-minute strategy.
            </p>
            <Stats
              items={{
                "Closed trades": v.closed,
                "Net after costs": money(v.net),
                Benchmark: pct(v.benchmark),
                "Net return": pct(v.netPct),
                "Maximum drawdown": pct(v.maxDD),
                "Win rate": pct(v.winRate),
                "Profit factor": v.profitFactor?.toFixed(2) ?? "—",
                "Mean gain": money(v.averageGain),
                "Mean loss": money(v.averageLoss),
                Expectancy: money(v.expectancy),
                Costs: money(v.fees),
                "Target fills": v.targets,
                "Stop fills": v.stops,
              }}
            />
          </>
        ) : (
          <p>Insufficient evidence for validation.</p>
        ))}
    </section>
  );
}
