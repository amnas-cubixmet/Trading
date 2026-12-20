import { liveBreadth } from "./freshness";
import { useState } from "react";
import { Table, pct, at, money } from "./ui";
import {
  fmt,
  periods,
  useResource,
  type Equity,
  type Group,
  type Market,
  type Navigate,
} from "./intel-data";
import type { Feed } from "./stocks.types";

type Test = { n: number; strong: number; mean5: number; baseline: number };
function Forward({ item }: { item: Equity }) {
  const { data, error } = useResource<{
    digest: string;
    tests: Record<number, Test>;
  }>("intelligence/validation?dataset=" + encodeURIComponent(item.dataset));
  return (
    <section>
      <h2>{item.symbol} · Forward checks</h2>
      <p>
        Last fifth of the history, sampled every five sessions. Core score only.
        The conditional mean needs at least five readings of 70 or higher.
        Returns exclude costs.
      </p>
      {data?.digest === item.digest ? (
        <Table
          head="Lookback|Origins|Score ≥ 70|Next 5, score ≥ 70|Next 5, all"
          rows={Object.entries(data.tests).map(([k, t]) => [
            periods[+k],
            t.n,
            t.strong,
            pct(t.mean5),
            pct(t.baseline),
          ])}
        />
      ) : (
        <p>{error || "Reading history…"}</p>
      )}
    </section>
  );
}

export function Momentum({
  market,
  item,
  feed,
  choose,
}: {
  market: Market;
  item: Equity;
  feed?: Feed;
  choose: Navigate;
}) {
  const [scope, set] = useState("Universe");
  const { rows, benchmark: b, breadth } = market;
  let keys: string[] = [];
  try {
    const saved = JSON.parse(localStorage.getItem("watchlist") || "[]");
    if (Array.isArray(saved)) keys = saved;
  } catch {}
  const ranked = rows.filter(
    (r) =>
      scope === "Universe" ||
      (scope === "Watchlist"
        ? keys.includes(r.key)
        : feed?.paper?.qty > 0 && feed.paper.symbol === r.key),
  );
  const changes = rows
    .slice()
    .sort((a, b) => b.values.change - a.values.change);
  const leader = rows.reduce((a, b) =>
    a.values.volume >= b.values.volume ? a : b,
  );
  const highs = rows.filter((r) => r.values.high252 != null);
  const m = item.momentum;
  return (
    <>
      <section>
        <div className="identity">
          <h2>Session breadth</h2>
          <small>Local universe · {rows.length} covered</small>
        </div>
        <div className="breadth" aria-hidden>
          <i style={{ flex: breadth.up }} />
          <i style={{ flex: breadth.flat }} />
          <i style={{ flex: breadth.down }} />
        </div>
        <div className="legend">
          <span>
            {breadth.up} advances · {breadth.flat} unchanged · {breadth.down}{" "}
            declines
          </span>
          <span>
            Volume leader · {leader.symbol} {fmt(leader.values.volume)}
          </span>
        </div>
        <p>
          Highest change · {changes[0].symbol} {pct(changes[0].values.change)}{" "}
          &nbsp; Lowest · {changes.at(-1).symbol}{" "}
          {pct(changes.at(-1).values.change)}
        </p>
        <p>
          New 252-session highs and lows ·{" "}
          {highs.length
            ? highs.filter((r) => r.values.high > r.values.high252).length +
              " highs · " +
              highs.filter((r) => r.values.low < r.values.low252).length +
              " lows across " +
              highs.length +
              " histories"
            : "INSUFFICIENT EVIDENCE"}
        </p>
        {b ? (
          <small>
            {b.key} · {b.day} · {fmt(b.close / 100)} points · daily{" "}
            {pct(b.returns[1])} · {market.horizon} sessions{" "}
            {pct(b.returns[market.horizon])} · Upstox received {b.received}
          </small>
        ) : (
          <small>
            Benchmark unavailable for this session. Relative scores exclude it.
          </small>
        )}
      </section>
      <section>
        <div className="identity">
          <h2>Momentum ranking</h2>
          <select
            aria-label="Ranking scope"
            value={scope}
            onChange={(e) => set(e.target.value)}
          >
            {["Universe", "Watchlist", "Open paper position"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </div>
        <p>
          Score out of 100. Compare stocks with the same start date and
          component coverage. Excess returns are percentage points.
        </p>
        <Table
          head="Stock|Score|Weight used|Start|Return|Daily volatility|vs index|vs peers|Day|Volume"
          rows={ranked.map((r) => [
            <button
              key={r.key}
              aria-pressed={item.key === r.key}
              onClick={() => choose(r.key)}
            >
              {r.symbol}
            </button>,
            fmt(r.momentum?.score),
            fmt(r.momentum?.weight),
            r.momentum?.start || "—",
            pct(r.momentum?.change),
            pct(r.momentum?.volatility),
            fmt(r.momentum?.excess),
            fmt(r.momentum?.sectorExcess),
            pct(r.values.change),
            fmt(r.values.volume),
          ])}
        />
        {!ranked.length && (
          <p>No matching positions or instruments in the covered histories.</p>
        )}
        <h3>{item.symbol} · Score breakdown</h3>
        {m ? (
          <>
            <Table
              head="Component|Points|Weight"
              rows={Object.entries(market.weights).map(([k, v]) => [
                k,
                fmt(m.components[k]),
                v,
              ])}
            />
            <small>
              Points divided by available weight, scaled to 100. This measures
              historical strength. It gives no probability of profit.
            </small>
          </>
        ) : (
          <p>INSUFFICIENT EVIDENCE</p>
        )}
      </section>
      <Forward item={item} />
    </>
  );
}

export function Rotation({
  groups,
  field,
  open,
}: {
  groups: Group[];
  field: string;
  open: Navigate;
}) {
  return (
    <section>
      <h2>{field} rotation</h2>
      <p>
        Equal-weight returns from the selected histories. At least two companies
        must have the same start and end sessions and a verified classification.
        Membership reflects the latest profile available locally.
      </p>
      {!groups.length ? (
        <>
          <h3>INSUFFICIENT EVIDENCE</h3>
          <p>
            {field === "Industry"
              ? "The supported company profile has no verified industry field. Sector labels cannot establish an industry."
              : "Open a stock and refresh company evidence for other stocks in the same sector. Company data may require an entitled Upstox account."}
          </p>
        </>
      ) : (
        <>
          <div className="heat">
            {groups.map((g) => (
              <div
                key={g.name}
                style={{
                  backgroundColor:
                    "rgba(" +
                    (g.change >= 0 ? "20,170,141," : "209,64,88,") +
                    Math.min(0.45, 0.08 + Math.abs(g.change) / 40) +
                    ")",
                }}
              >
                <b>{g.name}</b>
                <strong>{pct(g.change)}</strong>
                <small>
                  {g.positive} of {g.count} advancing
                </small>
              </div>
            ))}
          </div>
          <Table
            head="Rank|Group|Rank change|Return|Prior window|vs index (pp)|Avg score|Avg volatility|Revenue growth|Leader|Laggard"
            rows={groups.map((g) => [
              g.rank,
              g.name,
              fmt(g.shift),
              pct(g.change),
              pct(g.previous),
              fmt(g.excess),
              fmt(g.score),
              pct(g.volatility),
              pct(g.growth),
              <button key="lead" onClick={() => open(g.members[0])}>
                {g.leader}
              </button>,
              <button key="lag" onClick={() => open(g.members.at(-1))}>
                {g.laggard}
              </button>,
            ])}
          />
          <p>
            Rank change compares the same lookback ending one session earlier.
            Growth requires all members to have annual results. Coverage is
            restricted to this universe.
          </p>
        </>
      )}
    </section>
  );
}

export function Fundamentals({
  item,
  rows,
  choose,
}: {
  item: Equity;
  rows: Equity[];
  choose: Navigate;
}) {
  const f = item.financial;
  return (
    <>
      <section>
        <h2>Annual quality</h2>
        <p>
          Latest available Upstox company snapshots. Financial reporting dates
          differ from chart dates. Missing inputs, unresolved conflicts and
          unsupported accounting prevent a score.
        </p>
        <Table
          head="Stock|Sector|Quality / 100|Revenue growth|Profit growth|Operating margin|ROE|ROCE|P/E|Sector P/E"
          rows={rows
            .slice()
            .sort(
              (a, b) => (b.financial.score ?? -1) - (a.financial.score ?? -1),
            )
            .map((r) => [
              <button
                key={r.key}
                aria-pressed={r.key === item.key}
                onClick={() => choose(r.key)}
              >
                {r.symbol}
              </button>,
              r.financial.sector || "—",
              fmt(r.financial.score),
              pct(r.values.revenue_growth),
              pct(r.values.profit_growth),
              pct(r.values.margin),
              pct(r.values.roe),
              pct(r.values.roce),
              fmt(r.values.pe),
              fmt(r.values.sector_pe),
            ])}
        />
      </section>
      <section>
        <h2>{item.symbol} · Consolidated annual results</h2>
        {f.reason ? (
          <p>
            {f.reason} · Use the stock chart’s Company &amp; news view to
            inspect sources and refresh evidence.
          </p>
        ) : (
          <>
            <p>
              Eight checks worth 12.5 points each. The result measures selected
              accounting and valuation criteria.
            </p>
            <Table
              head="Check|Assessment"
              rows={Object.entries(f.checks).map(([k, v]) => [
                k,
                v ? "Met" : "Unmet",
              ])}
            />
          </>
        )}
        {f.periods.length > 0 && (
          <Table
            head="Reporting period|Revenue ₹ cr|Operating profit ₹ cr|Net profit ₹ cr"
            rows={f.periods.map((p) => [
              p.period,
              fmt(p.revenue),
              fmt(p.operating_profit),
              fmt(p.net_profit),
            ])}
          />
        )}
        <h3>Cash flow and ownership</h3>
        {f.observations.length ? (
          <>
            <Table
              head="Measure|Period|Reported|Prior|Change|Unit"
              rows={f.observations.map((x) => [
                x.metric.replaceAll("_", " "),
                x.period,
                fmt(x.value),
                fmt(x.prior),
                fmt(x.change),
                x.unit === "percent" ? "% · change in points" : "₹ crore",
              ])}
            />
            <small>
              Operating cash compares annual periods. Ownership compares
              consecutive quarters. Missing comparisons are omitted from scans.
            </small>
          </>
        ) : (
          <p>DATA UNAVAILABLE</p>
        )}
        {Object.entries(f.sources).map(([k, r]) => (
          <p key={k}>
            <a target="_blank" rel="noreferrer" href={r.url}>
              {k}
            </a>{" "}
            · retrieved {r.retrieved}
          </p>
        ))}
      </section>
    </>
  );
}

export function Intraday({
  feed,
  profiles,
  exchange,
}: {
  feed?: Feed;
  profiles: Equity[];
  exchange: string;
}) {
  const rows =
    feed?.ranking
      .filter(
        (r) =>
          r.key.startsWith(exchange + "_EQ|") &&
          r.intraday &&
          r.freshness === "LIVE" &&
          feed.quotes.some(
            (q) => q.key === r.key && q.classification === "LIVE",
          ),
      )
      .sort((a, b) => b.intraday.score - a.intraday.score) || [];
  const holding = feed?.paper;
  const breadth = liveBreadth(
    feed,
    exchange,
    Object.fromEntries(
      profiles
        .filter((r) => r.financial?.sector)
        .map((r) => [r.key, r.financial.sector]),
    ),
  );

  return (
    <section>
      {breadth.requested > 0 && (
        <>
          <h2>Subscription breadth · {exchange}</h2>
          <p>
            {breadth.rows.length} of {breadth.requested} subscribed cash
            equities with fresh prices and previous closes. Coverage is limited
            to your list.
          </p>
          {breadth.rows.length > 0 ? (
            <>
              <p>
                LIVE · Upstox · {breadth.up} advancing · {breadth.down}{" "}
                declining · {breadth.flat} unchanged
              </p>
              <div className="heat">
                {breadth.rows.map((r) => (
                  <div
                    key={r.key}
                    style={{
                      background:
                        r.change === 0
                          ? "#25354a"
                          : `rgba(${r.change > 0 ? "11,122,91" : "168,43,65"},${Math.min(0.85, 0.24 + Math.abs(r.change) * 0.17)})`,
                    }}
                  >
                    <b>{r.symbol}</b>
                    <strong>
                      {r.change > 0 ? "+" : ""}
                      {pct(r.change)}
                    </strong>
                    <span>{money(Math.round(100 * r.ltp))}</span>
                    <small>Traded {at(r.ltt)} IST</small>
                  </div>
                ))}
              </div>
              {!!breadth.sectors.length && (
                <details>
                  <summary>Sector moves in this subscription</summary>
                  <p>
                    Mean change from previous close with at least two live
                    members per sector. Sector labels use the latest local
                    company profiles.
                  </p>
                  <Table
                    head="Sector|Covered|Mean change"
                    rows={breadth.sectors.map((r) => [
                      r.name,
                      r.count,
                      pct(r.change),
                    ])}
                  />
                </details>
              )}
            </>
          ) : (
            <p>DATA UNAVAILABLE</p>
          )}
        </>
      )}
      <h2>Intraday momentum · {exchange}</h2>
      {!rows.length ? (
        <p>
          DATA UNAVAILABLE · Requires a fresh Upstox subscription and 35
          consecutive completed minutes.
        </p>
      ) : (
        <>
          <small>
            LIVE · Upstox · Last 21 completed minute changes · core components
            only. The paper strategy has its own ranking.
          </small>
          <Table
            head="Stock|Score|Change|Minute volatility|Last complete bar begins|Last trade IST|Received IST"
            rows={rows.map((r) => [
              r.name,
              fmt(r.intraday.score),
              pct(r.intraday.change),
              pct(r.intraday.volatility),
              r.intraday.through,
              at(r.timestamp),
              at(r.received),
            ])}
          />
        </>
      )}
      {holding?.qty > 0 && holding.symbol.startsWith(exchange + "_EQ|") && (
        <p>
          Paper holding · {holding.symbol} · {holding.qty} shares ·{" "}
          {holding.fresh
            ? "Unrealised " +
              money(holding.unrealised) +
              " · equity exposure " +
              pct((100 * (holding.equity - holding.cash)) / holding.equity)
            : "Current mark unavailable"}
        </p>
      )}
    </section>
  );
}
