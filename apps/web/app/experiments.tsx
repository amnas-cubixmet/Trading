import { RegimePolicy, type RegimeStudy } from "./regime-policy";
import { Performance, type Cohort } from "./performance";
import { PanelStudy } from "./panel-study";
import { useState } from "react";
import { useResource, fmt, type Equity } from "./intel-data";
import { at, request, Table, money, pct } from "./ui";

type Metrics = {
  cohorts?: Cohort[];
  netPct: number;
  winRate: number;
  closed: number;
  maxDD: number;
  profitFactor: number;
  fees: number;
  targets: number;
  stops: number;
  sharpe: number;
  expectancy: number;
  rejected: number;
  through: string;
  start: string;
  benchmark: number;
  open: boolean;
};
type Trial = {
  regimePolicy?: RegimeStudy;
  benchmarkSource?: { key: string; received: string };
  id: number;
  kind: string;
  holding: number;
  created: number;
  problem?: string;
  outcome: string;
  validationEnd?: string;
  n?: number;
  coverage?: number;
  crossed: number;
  models?: { name: string; validation: number; holdout: number }[];
  strategies?: {
    name: string;
    description: string;
    validation: Metrics;
    holdout: Metrics;
  }[];
};

export function Experiments({ item }: { item: Equity }) {
  const [hold, choose] = useState(5),
    [revision, bump] = useState(0),
    [selected, select] = useState(0),
    [rule, setRule] = useState(0),
    [pending, wait] = useState(false),
    [issue, show] = useState("");
  const { data, error } = useResource<Trial[]>(
    "intelligence/experiments?dataset=" + encodeURIComponent(item.dataset),
    revision,
  );
  const t = data?.find((r) => r.id === selected) || data?.[0];
  const strategy = t?.strategies?.[rule] || t?.strategies?.[0];
  async function run(kind: string) {
    wait(true);
    show("");
    try {
      const r = await request("intelligence/experiments", {
        dataset: item.dataset,
        kind,
        holding: hold,
      });
      select(r.id);
      bump((v) => v + 1);
    } catch (e) {
      show((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <section>
        <h2>{item.symbol} · Research experiments</h2>
        <p>
          Choose the maximum holding period. Signals use completed sessions,
          then the simulator attempts entry at the next open. The final fifth
          starts flat. Stop and target checks start after the entry bar.
        </p>
        <div className="row">
          <label>
            Sessions{" "}
            <input
              type="number"
              aria-label="Holding sessions"
              value={hold}
              min={1}
              max={90}
              onChange={(e) => choose(+e.target.value)}
            />
          </label>
          <button
            className="primary"
            disabled={
              pending || !Number.isInteger(hold) || hold < 1 || hold > 90
            }
            onClick={() => run("strategies")}
          >
            Compare strategies
          </button>
          <button disabled={pending} onClick={() => run("models")}>
            Evaluate models
          </button>
        </div>
        <small>
          Daily hold v1 · ₹10,000 virtual · 2% stop · 4% target · 5 bp slippage
          and 10 bp estimated cost per side · no deployment
        </small>
        {pending && <p role="status">Evaluating chronological windows…</p>}
        {(error || issue) && <p role="alert">{error || issue}</p>}
      </section>
      <PanelStudy item={item} />
      {t && (
        <section>
          <div className="row">
            <h2>Trial #{t.id}</h2>
            <select
              aria-label="Recorded trial"
              value={t.id}
              onChange={(e) => select(+e.target.value)}
            >
              {data.map((r) => (
                <option key={r.id} value={r.id}>
                  #{r.id} · {r.kind} {r.holding ? r.holding + " sessions" : ""}{" "}
                  · {r.outcome} · {at(r.created)}
                </option>
              ))}
            </select>
          </div>
          {t.problem && <p>INSUFFICIENT EVIDENCE · {t.problem}</p>}
          {t.models && (
            <>
              <p>
                Mean absolute error in basis points. Two expanding validation
                windows through {t.validationEnd}. The final {t.n} observations
                use a frozen fit. Lower error is better.
              </p>
              <Table
                head="Model|Validation MAE|Holdout MAE"
                rows={t.models.map((m) => [
                  m.name,
                  fmt(m.validation),
                  fmt(m.holdout),
                ])}
              />
              <p>
                Nominal 80% quantile interval · observed coverage{" "}
                {pct(t.coverage)} · {t.crossed} crossed intervals. No automated
                model promotion.
              </p>
            </>
          )}
          {t.strategies && (
            <>
              <p>
                Final window {t.strategies[0]?.holdout.start} –{" "}
                {t.strategies[0]?.holdout.through}. Net returns include open
                marks. Win rate and expectancy use closed trades. A short or
                empty sample is inconclusive.
              </p>
              <Table
                head="Strategy|Validation|Holdout|Closed|Win rate|Max DD|Fees|Expectancy|Profit factor|Sharpe|Targets|Stops|Rejected|Open"
                rows={t.strategies.map(({ name, validation, holdout: h }) => [
                  name,
                  pct(validation.netPct),
                  pct(h.netPct),
                  h.closed,
                  pct(h.winRate),
                  pct(h.maxDD),
                  money(h.fees),
                  money(h.expectancy),
                  fmt(h.profitFactor),
                  fmt(h.sharpe),
                  h.targets,
                  h.stops,
                  h.rejected,
                  h.open ? "Yes" : "No",
                ])}
              />
              {t.regimePolicy && <RegimePolicy study={t.regimePolicy} />}
              {strategy?.holdout.cohorts && (
                <details>
                  <summary>Holdout results by market regime</summary>
                  <div className="row">
                    <label>
                      Strategy{" "}
                      <select
                        value={strategy.name}
                        onChange={(e) => setRule(e.target.selectedIndex)}
                      >
                        {t.strategies.map((r) => (
                          <option key={r.name} value={r.name}>
                            {r.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <p>
                    {t.benchmarkSource
                      ? t.benchmarkSource.key +
                        " · Upstox · received " +
                        t.benchmarkSource.received
                      : "No aligned benchmark available."}{" "}
                    Trend compares the last 20 benchmark returns with their
                    volatility. Volatility compares those 20 sessions with the
                    previous 60. Missing observations stay unclassified.
                  </p>
                  <Performance groups={strategy.holdout.cohorts} />
                </details>
              )}
              <details>
                <summary>Rule definitions and benchmark</summary>
                <p>
                  Underlying gross return{" "}
                  {pct(t.strategies[0]?.holdout.benchmark)}. Relative strength
                  requires a benchmark on every required date.
                </p>
                <Table
                  head="Family|Entry test"
                  rows={t.strategies.map((r) => [r.name, r.description])}
                />
              </details>
            </>
          )}
        </section>
      )}
    </>
  );
}
