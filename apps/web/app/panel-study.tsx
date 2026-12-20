import { useState } from "react";
import { fmt, useResource, type Equity } from "./intel-data";
import { at, pct, request, Table } from "./ui";

type Window = {
  trainThrough: string;
  first: string;
  last: string;
  origins: number;
  brier: number;
  baseBrier: number;
  calibrationError: number;
  ewmaErrorBP: number;
  rollingErrorBP: number;
};
type Report = {
  id: number;
  mode: string;
  created: number;
  horizon?: number;
  outcome: string;
  problem?: string;
  through: string;
  inputs?: Record<string, string>;
  versions?: Record<string, string>;
  excluded?: string[];
  adapter?: string;
  comparison?: {
    name: string;
    validation: number;
    mae: number;
    direction: number | null;
    rankIC: number | null;
    topExcessBP: number;
    beatsBaselines: boolean;
    changeBP: number;
    driftReview?: boolean;
  }[];
  windows?: Window[];
  ranks?: {
    key: string;
    disagree: boolean;
    volatilityBP: number;
    momentumBP: number;
  }[];
  allocation?: {
    costBP: number;
    netPct: number;
    maxDD: number;
    sharpe: number;
    costINR: number;
    fills: number;
  }[];
  first?: string;
  equalWeightGrossPct?: number;
  steps?: number;
  findings?: {
    source: string;
    published: string;
    url: string;
    title: string;
    tone: string;
    topic: string;
    verdict: string;
    impact: string;
    counterargument: string;
  }[];
};

export function PanelStudy({ item }: { item: Equity }) {
  const [horizon, choose] = useState(1),
    [revision, reload] = useState(0),
    [selected, pick] = useState(0),
    [pending, wait] = useState(false),
    [error, show] = useState("");
  const { data, error: readError } = useResource<Report[]>(
    "intelligence/panel?dataset=" + encodeURIComponent(item.dataset),
    revision,
  );
  const t = data?.find((a) => a.id === selected) || data?.[0];
  async function run() {
    wait(true);
    show("");
    try {
      const r = await request("intelligence/panel", {
        dataset: item.dataset,
        horizon,
      });
      pick(r.id);
      reload((v) => v + 1);
    } catch (e) {
      show((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <section>
      <h2>Cross-sectional research</h2>
      <p>
        Compare stocks on the same exchange and session dates. Use three or more
        complete histories and the matching benchmark. Results stay in the
        research account.
      </p>
      <div className="row">
        <select
          aria-label="Research horizon"
          value={horizon}
          onChange={(e) => choose(+e.target.value)}
        >
          {[1, 5, 20].map((n) => (
            <option key={n} value={n}>
              {n} {n === 1 ? "session" : "sessions"}
            </option>
          ))}
        </select>
        <button disabled={pending} onClick={run}>
          {pending ? "Evaluating…" : "Compare stocks"}
        </button>
        {!!data?.length && (
          <select
            aria-label="Research record"
            value={t.id}
            onChange={(e) => pick(+e.target.value)}
          >
            {data.map((r) => (
              <option key={r.id} value={r.id}>
                #{r.id} · {r.mode} · {at(r.created)}
              </option>
            ))}
          </select>
        )}
      </div>
      {(error || readError) && <p role="alert">{error || readError}</p>}
      {t?.problem && <p>INSUFFICIENT EVIDENCE · {t.problem}</p>}
      {t?.comparison && (
        <>
          <p>
            HISTORICAL · {t.adapter} · {t.through} · {t.horizon} session horizon
            · {t.ranks.length} aligned · {t.excluded.length} excluded. Final
            window has {t.windows.at(-1).origins} non-overlapping dates.
          </p>
          <Table
            head="Return model|Validation MAE|Final MAE|Error change|Direction|Rank correlation|Top excess (bp)|Beat both baselines throughout"
            rows={t.comparison.map((m) => [
              m.name,
              fmt(m.validation),
              fmt(m.mae),
              fmt(m.changeBP) + (m.driftReview ? " · Review" : ""),
              pct(m.direction),
              fmt(m.rankIC),
              fmt(m.topExcessBP),
              ["Mean", "Unchanged"].includes(m.name)
                ? "Baseline"
                : m.beatsBaselines
                  ? "Yes"
                  : "No",
            ])}
          />
          <p>
            Lower mean absolute error is better. Errors use basis points. Top
            excess compares the highest ranked stocks with equal weights, before
            costs. Results depend on today’s selected universe. Review flags
            mark an error increase above 25%.
          </p>
          <details>
            <summary>Research order and conflicting evidence</summary>
            <p>
              Sorted by final model estimates. Direction disagreement includes
              the logistic classifier. No probability or trade is implied.
            </p>
            <Table
              head="Instrument|5-session move (bp)|Weighted volatility (bp)|Signs disagree"
              rows={t.ranks.map((r) => [
                r.key,
                fmt(r.momentumBP),
                fmt(r.volatilityBP),
                r.disagree ? "Yes" : "No",
              ])}
            />
          </details>
          <details>
            <summary>Validation dates, calibration and volatility</summary>
            <Table
              head="Training ends|First origin|Last outcome|Dates|Brier|Base Brier|Calibration gap|Weighted error (bp)|Rolling error (bp)"
              rows={t.windows.map((w) => [
                w.trainThrough,
                w.first,
                w.last,
                w.origins,
                fmt(w.brier),
                fmt(w.baseBrier),
                fmt(w.calibrationError),
                fmt(w.ewmaErrorBP),
                fmt(w.rollingErrorBP),
              ])}
            />
            <p>
              The Brier score measures squared direction error against a
              training-frequency baseline. The gap uses five probability groups.
              Both are diagnostics. Stocks can move together even on separate
              dates.
            </p>
          </details>
        </>
      )}
      {t?.allocation && (
        <>
          <h3>FinRL · Historical allocation</h3>
          <p>
            {t.steps} training steps · {t.first} to {t.through} · gross
            equal-weight reference {pct(t.equalWeightGrossPct)}. End holdings
            marked at the final open. No strategy promotion.
          </p>
          <Table
            head="Cost per side (bp)|Return|Drawdown|Sharpe|Costs (₹)|Fills"
            rows={t.allocation.map((r) => [
              r.costBP,
              pct(r.netPct),
              pct(r.maxDD),
              fmt(r.sharpe),
              fmt(r.costINR),
              r.fills,
            ])}
          />
        </>
      )}
      {t?.findings && (
        <>
          <h3>Archived language assessment</h3>
          {t.findings.map((r) => (
            <article key={r.url}>
              <a href={r.url} rel="noreferrer" target="_blank">
                {r.title}
              </a>
              <p>
                {r.source} · {r.published} · {r.verdict} · {r.topic}
              </p>
              <p>
                Model tone {r.tone} · possible impact {r.impact}.{" "}
                {r.counterargument}
              </p>
            </article>
          ))}
        </>
      )}
      {t?.versions && (
        <details>
          <summary>Research versions and inputs</summary>
          <Table
            head="Library or instrument|Version or snapshot digest"
            rows={Object.entries({ ...t.versions, ...t.inputs })}
          />
        </details>
      )}
      <small>
        Optional Qlib, boosting, FinRL and local sentiment studies run
        separately. This record cannot change strategy or risk settings.
      </small>
    </section>
  );
}
