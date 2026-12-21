import { useState } from "react";
import type { Summary } from "./stocks.types";
import { at, money, pct, request, Table } from "./ui";
type Study = {
  key: string;
  provider: string;
  first: string;
  last: string;
  received: string;
  version: string;
  trials: {
    capital: number;
    closed: number;
    fees: number;
    net: number;
    netPct: number;
    maxDD: number;
    expectancy: number | null;
    open: boolean;
    rejected: number;
  }[];
};
export function HistoricalBudget({
  capital,
  stocks,
  valid,
}: {
  capital: number;
  stocks: Summary[];
  valid: boolean;
}) {
  const [picked, pick] = useState(""),
    [busy, setBusy] = useState(false),
    [error, warn] = useState(""),
    [result, setResult] = useState<{
      dataset: string;
      capital: number;
      study: Study;
    }>();
  const dataset =
    stocks.find((s) => s.dataset === picked)?.dataset || stocks[0]?.dataset;
  const study =
    result?.dataset === dataset && result?.capital === capital
      ? result.study
      : undefined;
  async function run() {
    setBusy(true);
    warn("");
    setResult(undefined);
    try {
      const study: Study = await request("budget/research", {
        capital,
        dataset,
      });
      setResult({ capital, dataset, study });
    } catch (e) {
      warn((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="budget-history">
      <summary>Historical budget study</summary>
      <p>
        Compare the same daily trend rule on the final fifth of a verified
        history. Each run starts flat. Signals use completed sessions and can
        first fill at the next open. This study cannot trigger paper orders.
      </p>
      {dataset ? (
        <div className="row">
          <select
            aria-label="Budget study stock"
            disabled={busy}
            value={dataset}
            onChange={(e) => {
              pick(e.target.value);
              warn("");
            }}
          >
            {stocks.map((r) => (
              <option key={r.dataset} value={r.dataset}>
                {r.exchange} · {r.symbol || r.key}
              </option>
            ))}
          </select>
          <button disabled={busy || !valid} onClick={run}>
            {busy ? "Evaluating…" : "Compare budgets"}
          </button>
        </div>
      ) : (
        <p>
          Load a verified equity history with at least 180 completed sessions in
          Stocks.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {study && (
        <>
          <p>
            HISTORICAL · {study.key} · {study.provider} · {study.first} –{" "}
            {study.last} · {study.version}
          </p>
          <Table
            head="Starting cash|Closed trades|Rejected orders|Fees|Net change|Net return|Mean net per close|Max drawdown|Open at end"
            rows={study.trials.map((t) => [
              money(t.capital * 100),
              t.closed,
              t.rejected,
              money(t.fees),
              money(t.net),
              pct(t.netPct),
              t.expectancy == null
                ? "Insufficient evidence"
                : money(t.expectancy),
              pct(t.maxDD),
              t.open ? "Yes" : "No",
            ])}
          />
          <p>
            Five-session hold rule · 10 bp fees and 5 bp slippage per side. Net
            change includes open marks. Average results use closed trades only.
            Intraday results can differ.
          </p>
          <small>Retrieved {at(Date.parse(study.received) / 1000)} IST</small>
        </>
      )}
    </details>
  );
}
