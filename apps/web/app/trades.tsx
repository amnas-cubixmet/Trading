import { Performance, type Cohort } from "./performance";
import { useState, useEffect } from "react";
import { request, at, money, pct, Stats, Table } from "./ui";
import type { Feed, Decision, Fill } from "./stocks.types";
type Timeline = {
  cohorts: Cohort[];
  events: Decision[];
  reviews: {
    key: string;
    opened: string;
    closed: string;
    gross: number;
    net: number;
    fees: number;
    entry: number;
    exit: number;
    reason: string;
    proposal: string;
    feeStressNet?: number;
    lossAfterFees?: boolean;
    diagnostic?: { actualBP: number; errorBP: Record<string, number> };
    fills: Fill[];
  }[];
  daily: {
    day: string;
    count: number;
    net: number;
    fees: number;
    losses: number;
  }[];
};
function CapitalHistory({ paper: p }: { paper: NonNullable<Feed["paper"]> }) {
  const start = p.config.capital * 100;
  let cash = start;
  const rows = p.trades.map((net, i) => {
    cash += net;
    return [i + 1, money(net), money(cash), pct(100 * (cash / start - 1))];
  });
  return (
    <details>
      <summary>Capital growth · {rows.length} closed trades</summary>
      <p>
        Starting virtual capital {money(start)}. Each close includes fees.
        Partial exits appear when the last share sells.
      </p>
      {rows.length ? (
        <Table
          head="Trade|Net result|Cash after exit|Growth from start"
          rows={rows.reverse()}
        />
      ) : (
        <p>No closed paper trades.</p>
      )}
    </details>
  );
}
export function Trades({ feed, go }: { feed: Feed; go: (i: number) => void }) {
  const [t, update] = useState<Timeline>(),
    [before, seek] = useState(0),
    [selected, inspect] = useState<Decision>();
  useEffect(() => {
    let active = true;
    const refresh = () =>
      request("stocks/timeline" + (before ? "?before=" + before : ""))
        .then((t) => {
          if (active) update(t);
        })
        .catch(() => {
          if (active) update(undefined);
        });
    refresh();
    const id = setInterval(refresh, 3000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [before]);
  const p = feed?.paper;
  return (
    <>
      <section>
        <div className="row">
          <h2>Live-market paper account</h2>
          <span className="tag">SIMULATED</span>
          <button onClick={() => go(4)}>Execution settings</button>
        </div>
        <p>
          {feed?.armed
            ? feed.entryReady
              ? "Monitoring · subject to risk checks"
              : "Armed · entries suspended"
            : "Disarmed or unavailable"}{" "}
          · {feed?.connection || "DISCONNECTED"}
        </p>
        {p ? (
          <>
            <Stats
              items={{
                "Available cash": money(p.cash),
                "Capital in use":
                  p.fresh && p.equity > 0
                    ? pct((100 * (p.equity - p.cash)) / p.equity)
                    : "Unavailable",
                "Current equity": p.fresh ? money(p.equity) : "Stale",
                Realised: money(p.realised),
                Unrealised: money(p.unrealised),
                Fees: money(p.fees),
              }}
            />
            <CapitalHistory paper={p} />
            {p.qty > 0 ? (
              <>
                <h3>
                  {p.symbol} · {p.qty} shares
                </h3>
                <p>
                  Entry {money(p.entry)} · stop {money(p.stop)} · trailing stop{" "}
                  {money(p.trailing)} · target {money(p.target)}
                </p>
              </>
            ) : (
              <p>No open position.</p>
            )}
          </>
        ) : (
          <p>
            No live paper account loaded. Historical replay has a separate
            ledger.
          </p>
        )}
        <button onClick={() => go(2)}>Replay portfolio</button>
      </section>
      <section>
        <h2>Decision timeline</h2>
        {!t ? (
          <p>DATA UNAVAILABLE</p>
        ) : (
          <>
            <Table
              head="Exchange time IST|Instrument|Action|Reason|Risk|Last ₹|Simulated fill|Evidence"
              rows={t.events.map((e) => [
                at(e.timestamp),
                e.name,
                e.action,
                e.reason,
                e.risk,
                e.price,
                e.fill ? money(e.fill.price) : "—",
                <button key={e.id} onClick={() => inspect(e)}>
                  Inspect #{e.id}
                </button>,
              ])}
            />
            <div className="row">
              {before > 0 && <button onClick={() => seek(0)}>Latest</button>}
              {t.events.length === 100 && (
                <button onClick={() => seek(t.events.at(-1).id)}>Older</button>
              )}
            </div>
            {selected && (
              <article>
                <h3>
                  #{selected.id} · {selected.version} · {selected.freshness}
                </h3>
                <p>
                  {selected.name} · {selected.action} · {selected.reason} ·{" "}
                  {selected.risk}
                </p>
                {selected.financialEvidence && (
                  <>
                    <p>
                      {selected.financialEvidence.reason} ·{" "}
                      {selected.invalidation} · {selected.risks}
                    </p>
                    {selected.financialEvidence.references.map((r) => (
                      <a
                        href={r.url}
                        key={r.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {r.source} · {r.published} · {r.verdict} ↗
                      </a>
                    ))}
                  </>
                )}
                <Table
                  head="Original evidence|Value"
                  rows={Object.entries({
                    ...selected.evidence,
                    spreadBP: selected.spreadBP,
                    proposedStop: money(selected.initialStop),
                    proposedTarget: money(selected.initialTarget),
                    plannedEntry: money(selected.entry),
                    proposedShares: selected.qty,
                    entryFees: money(selected.fees),
                    policy: selected.policy,
                    expiresIST: selected.expires ? at(selected.expires) : "—",
                    plannedLoss: money(selected.plannedLoss),
                    netReward: money(selected.netReward),
                    rewardRisk: selected.rewardRisk,
                    estimatedStopExitFees: money(selected.stopExitFees),
                    held: selected.position,
                    trailing: money(selected.trail),
                    stop: money(selected.stop),
                    target: money(selected.target),
                  }).map(([k, v]) => [
                    k,
                    typeof v === "object" ? JSON.stringify(v) : (v ?? "—"),
                  ])}
                />
              </article>
            )}
          </>
        )}
      </section>
      <section>
        <h2>Closed positions · after costs</h2>
        {t?.cohorts && (
          <details>
            <summary>Results by strategy, entry trend and volume</summary>
            <p>
              Latest {t.reviews.length} closed paper trades, grouped by the
              original minute evidence. Each comparison keeps strategy versions
              separate.
            </p>
            <Performance groups={t.cohorts} />
          </details>
        )}
        {t?.reviews.map((r) => (
          <article key={r.opened}>
            <h3>
              {r.key} · {r.reason} · {money(r.net)}
            </h3>
            <p>
              {r.opened} → {r.closed} · gross {money(r.gross)} · fees{" "}
              {money(r.fees)} · {r.proposal}
            </p>
            {r.feeStressNet != null && (
              <p>
                Net with doubled fees {money(r.feeStressNet)}.{" "}
                {r.lossAfterFees
                  ? "Costs turned the gross result into a loss."
                  : ""}
              </p>
            )}
            {r.diagnostic ? (
              <details>
                <summary>
                  Entry minute diagnostic · {r.diagnostic.actualBP.toFixed(2)}{" "}
                  bp observed
                </summary>
                <p>
                  The decision can follow the first trade of the minute. This
                  comparison cannot establish prospective accuracy.
                </p>
                <Table
                  head="Model|Absolute error (bp)"
                  rows={Object.entries(r.diagnostic.errorBP).map(([m, e]) => [
                    m,
                    e.toFixed(3),
                  ])}
                />
              </details>
            ) : (
              <p>Entry minute comparison · DATA UNAVAILABLE</p>
            )}
            <Table
              head="Time IST|Side|Shares|Price|Costs"
              rows={r.fills.map((f) => [
                f.time,
                f.side,
                f.qty,
                money(f.price),
                money(f.fee),
              ])}
            />
          </article>
        ))}
        <h3>Realised by closing session</h3>
        <Table
          head="Day|Round trips|Losses|Costs|Net"
          rows={(t?.daily || []).map((r) => [
            r.day,
            r.count,
            r.losses,
            money(r.fees),
            money(r.net),
          ])}
        />
      </section>
    </>
  );
}
