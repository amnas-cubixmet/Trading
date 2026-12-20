import { Table, money, pct } from "./ui";
import { Performance, type Cohort } from "./performance";

type WindowResult = {
  closed: number;
  net: number;
  fees: number;
  open: boolean;
  maxDD: number;
};

export type RegimeStudy = {
  plan: {
    version: string;
    minClosed: number;
    periods: [string, string][];
    trials: {
      regime: string;
      selected: string | null;
      comparisons: { name: string; passed: boolean; windows: WindowResult[] }[];
    }[];
  };
  benchmarkDigest: string;
  holdoutStart: string;
  through: string;
  matches: Record<string, number>;
  missingLabels: number;
  holdout:
    | (WindowResult & { netPct: number; benchmark: number; cohorts: Cohort[] })
    | null;
  outcome: string;
};

export function RegimePolicy({ study }: { study: RegimeStudy }) {
  const { plan, holdout } = study;
  return (
    <details>
      <summary>Strategy selection by market regime</summary>
      <p>
        Historical research only · {plan.version}. Each market condition gets a
        rule only if exactly one passes both earlier windows. Missing evidence
        or multiple qualifying rules mean no entry. The selection stays fixed
        during the final test.
      </p>
      <p>
        <strong>{study.outcome}</strong> · Final test {study.holdoutStart} –{" "}
        {study.through}. {study.missingLabels} signal dates lacked an aligned
        market label.
      </p>
      {holdout && (
        <>
          <p>
            Net return {pct(holdout.netPct)} · Underlying gross return{" "}
            {pct(holdout.benchmark)} · Maximum drawdown {pct(holdout.maxDD)} ·
            Fees {money(holdout.fees)} ·{" "}
            {holdout.open ? "Includes an open position" : "No open position"}.
          </p>
          <p>
            Signal matches before risk checks and position limits ·{" "}
            {Object.entries(study.matches)
              .map(([rule, n]) => rule + " " + n)
              .join(" · ")}
          </p>
          <Performance groups={holdout.cohorts} />
        </>
      )}
      {plan.trials.length ? (
        <>
          <p>
            Each window requires at least {plan.minClosed} closed trades,
            positive net results after doubling fees, drawdown under 10% and no
            position left open. These research thresholds do not establish
            profitability.
          </p>
          <p>
            {plan.periods
              .map(([a, b], i) => "Window " + (i + 1) + " · " + a + " – " + b)
              .join(" / ")}
          </p>
          {plan.trials.map((t) => (
            <details key={t.regime}>
              <summary>
                {t.regime} · {t.selected || "Abstain"}
              </summary>
              <Table
                head="Rule|Window|Closed|Net|Fees|Double-fee net|Max DD|Open|Both windows"
                rows={t.comparisons.flatMap((c) =>
                  c.windows.map((w, i) => [
                    c.name,
                    i + 1,
                    w.closed,
                    money(w.net),
                    money(w.fees),
                    money(w.net - w.fees),
                    pct(w.maxDD),
                    w.open ? "Yes" : "No",
                    c.passed ? "Pass" : "Fail",
                  ]),
                )}
              />
            </details>
          ))}
          <small>
            Benchmark snapshot digest · {study.benchmarkDigest.slice(0, 16)}
          </small>
        </>
      ) : (
        <p>
          No aligned benchmark window. Refresh the matching index under
          Momentum.
        </p>
      )}
    </details>
  );
}
