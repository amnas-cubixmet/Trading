import { Table, pct } from "./ui";
import { fmt } from "./intel-data";
type Summary = {
  volatility: number;
  total: number;
  drawdown?: number;
  sharpe?: number;
};
type Portfolio = {
  weights: Record<string, number>;
  trainThrough: string;
  trainSessions?: number;
  end: string;
  testSessions: number;
  equal: Summary;
  optimised: Summary;
  pairs?: {
    first: string;
    second: string;
    train: number | null;
    holdout: number | null;
  }[];
};
function metrics(label: string, r: Summary) {
  return [
    label,
    pct(r.volatility),
    pct(r.total),
    pct(r.drawdown),
    fmt(r.sharpe),
  ];
}
export function Allocation({ result: p }: { result: Portfolio }) {
  return (
    <section>
      <h2>Minimum variance · research weights</h2>
      <p>
        Training through {p.trainThrough}. The last {p.testSessions} shared
        sessions through {p.end} compare daily rebalancing before trading costs.
        Sharpe uses zero cash yield and 252 sessions per year.
      </p>
      {Object.entries(p.weights).map(([name, value]) => (
        <div key={name} className="weight">
          <b>{name}</b>
          <progress value={value} max={100} />
          <span>{pct(value)}</span>
        </div>
      ))}
      <Table
        head="Allocation|Annualised volatility|Cumulative return|Max drawdown|Sharpe"
        rows={[
          metrics("Minimum variance", p.optimised),
          metrics("Equal weight", p.equal),
        ]}
      />
      {p.pairs?.length > 0 && (
        <details>
          <summary>Return correlations · {p.pairs.length} pairs</summary>
          <p>
            Pearson correlation between aligned daily returns. Compare the
            fitting window with later observations. A dash means a series has no
            measurable variation.
          </p>
          <Table
            head={
              "First|Second|Training · " +
              p.trainSessions +
              "|Holdout · " +
              p.testSessions
            }
            rows={p.pairs.map((pair) => [
              pair.first,
              pair.second,
              fmt(pair.train),
              fmt(pair.holdout),
            ])}
          />
        </details>
      )}
    </section>
  );
}
