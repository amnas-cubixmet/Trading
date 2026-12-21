import { useState } from "react";
import type { Feed, Summary } from "./stocks.types";
import { money, pct, at, Table } from "./ui";
import { HistoricalBudget } from "./budget-study";

type Charges = {
  brokerage: number;
  transaction: number;
  sebi: number;
  gst: number;
  stt: number;
  stamp: number;
};
type Leg = {
  key: string;
  name: string;
  exchange: string;
  qty: number;
  entry: number;
  ask: number;
  bid: number;
  initialStop: number;
  initialTarget: number;
  breakEven: number;
  required: number;
  stopFill: number;
  netReward: number;
  plannedLoss: number;
  gapLoss: number;
  gapFill: number;
  rewardRisk: number;
  fees: number;
  targetExitFees: number;
  stopExitFees: number;
  slippage: number;
  buyCharges: Charges;
  targetCharges: Charges;
};
type Comparison = {
  legs: Leg[];
  count: number;
  shares: number;
  required: number;
  remaining: number;
  utilisation: number;
  largestWeight: number;
  gross: number;
  costs: number;
  netReward: number;
  plannedLoss: number;
  gapLoss: number;
  rewardRisk: number;
};
export type Budget = {
  policy: string;
  version: string;
  scope: string;
  capital: number;
  cash: number;
  reserve: number | null;
  deployable: number;
  riskBudget: number;
  status: string;
  provider: string;
  minReward: number;
  gapBP: number;
  closed: number;
  expectancy: number | null;
  expires: number | null;
  reason: string | null;
  comparisons: Comparison[];
  rows: {
    key: string;
    name: string;
    exchange: string;
    price: number;
    timestamp: number;
    received: number;
    maxAffordable: number;
    eligible: boolean;
    qty: number;
    depth: number;
    score: number | null;
    technical: number | null;
    reason: string;
  }[];
};
export const validBudget = (n: number) =>
  Number.isSafeInteger(n) && n >= 100 && n <= 10000000;
const presets = [100, 500, 600, 1000, 5000, 10000];

function ComparisonView({ plan }: { plan: Budget }) {
  const [count, choose] = useState(1);
  const shown =
    plan.comparisons.find((c) => c.count === count) || plan.comparisons[0];
  if (!shown) return <p className="budget-empty">{plan.reason}</p>;
  return (
    <>
      <h3>Allocation comparison</h3>
      <p>
        Select a row for details. The simulator holds one stock at a time.
        Research baskets share one loss budget. More holdings do not guarantee a
        better return.
      </p>
      <Table
        head="Companies|Shares|Entry debit|Cash left|Used|Largest weight|Gross at target|Costs|Net at target|Stop loss|Gap loss|Net reward / risk"
        rows={plan.comparisons.map((c) => [
          <button
            key={c.count}
            aria-pressed={shown.count === c.count}
            onClick={() => choose(c.count)}
          >
            {c.count} {c.count === 1 ? "stock" : "stocks"}
          </button>,
          c.shares,
          money(c.required),
          money(c.remaining),
          pct(c.utilisation),
          pct(c.largestWeight),
          money(c.gross),
          money(c.costs),
          money(c.netReward),
          money(c.plannedLoss),
          money(c.gapLoss),
          c.rewardRisk.toFixed(2) + " R",
        ])}
      />
      <h3>
        {shown.count === 1 ? "Conditional paper entry" : "Research basket"} ·{" "}
        {shown.legs.map((l) => l.name).join(" / ")}
      </h3>
      <Table
        head="Stock|Shares|Entry|Debit incl. fees|Break-even bid|Stop|Target|Net at target|Stop loss|Gap loss|Reward / risk"
        rows={shown.legs.map((l) => [
          l.exchange + " · " + l.name,
          l.qty,
          money(l.entry),
          money(l.required),
          money(l.breakEven),
          money(l.initialStop),
          money(l.initialTarget),
          money(l.netReward),
          money(l.plannedLoss),
          money(l.gapLoss),
          l.rewardRisk.toFixed(2) + " R",
        ])}
      />
      <details>
        <summary>Brokerage, charges and slippage</summary>
        <Table
          head="Stock|Side|Brokerage|Exchange|SEBI|GST|STT|Stamp|Total"
          rows={shown.legs.flatMap((l) =>
            [l.buyCharges, l.targetCharges].map((q, i) => [
              l.name,
              i ? "Target sale" : "Buy",
              money(q.brokerage),
              money(q.transaction),
              money(q.sebi),
              money(q.gst),
              money(q.stt),
              money(q.stamp),
              money(i ? l.targetExitFees : l.fees),
            ]),
          )}
        />
        <Table
          head="Stock|Bid|Ask|Round-trip slippage at target|Stop fill|Stop sale fees|Gap fill"
          rows={shown.legs.map((l) => [
            l.name,
            money(l.bid),
            money(l.ask),
            money(l.slippage),
            money(l.stopFill),
            money(l.stopExitFees),
            money(l.gapFill),
          ])}
        />
        <p>
          Entry uses the ask plus adverse slippage. Gross results include
          slippage. Net results also deduct estimated fees and taxes. Break-even
          is the lowest bid covering both sides after rounding.
        </p>
      </details>
      <p>
        Scenarios assume the target or stop is available at the bid before
        slippage. Gap loss tests a further {plan.gapBP / 100}% decline through
        the stop and twice the exit slippage. Actual losses can be higher. No
        return probability is established.
      </p>
    </>
  );
}

function Screening({ plan }: { plan: Budget }) {
  return (
    <>
      <dl className="funds">
        <div>
          <dt>Cash</dt>
          <dd>{money(plan.cash)}</dd>
        </div>
        <div>
          <dt>Minimum reserve</dt>
          <dd>
            {plan.reserve == null ? "Position open" : money(plan.reserve)}
          </dd>
        </div>
        <div>
          <dt>Allocation ceiling</dt>
          <dd>{money(plan.deployable)}</dd>
        </div>
        <div>
          <dt>Planned loss ceiling</dt>
          <dd>{money(plan.riskBudget)}</dd>
        </div>
        <div>
          <dt>Mean net · {plan.closed} paper closes</dt>
          <dd>
            {plan.expectancy == null
              ? "Insufficient evidence"
              : money(plan.expectancy)}
          </dd>
        </div>
      </dl>
      {plan.rows.length ? (
        <>
          <h3>
            Live screening · {plan.rows.filter((r) => r.eligible).length}{" "}
            eligible of {plan.rows.length} listings
          </h3>
          <Table
            head="Stock|Price|Cash maximum|Guarded shares|Book size|Evidence|Budget score|Decision|Exchange time IST|Received IST"
            rows={plan.rows.map((r) => [
              r.exchange + " · " + r.name,
              money(r.price),
              r.maxAffordable,
              r.qty,
              r.depth,
              r.technical ?? "—",
              r.score?.toFixed(2) ?? "—",
              r.eligible ? "Eligible for review" : r.reason,
              at(r.timestamp),
              at(r.received),
            ])}
          />
          <p>
            Cash maximum includes buy fees. Guarded shares also require a valid
            setup, liquidity and risk checks. Rankings discount the technical
            score for costs and low net reward. Scores measure evidence, not
            probabilities.
          </p>
        </>
      ) : (
        <p>
          Fresh, aligned cash-equity quotes and verified depth are required.
          Historical prices cannot qualify a trade.
        </p>
      )}
      <ComparisonView plan={plan} />
    </>
  );
}

export function BudgetPlanner({
  capital,
  change,
  stocks,
  feed,
  go,
}: {
  capital: number;
  change: (n: number) => void;
  stocks: Summary[];
  feed?: Feed;
  go: (t: number) => void;
}) {
  const plan = feed?.budget?.capital === capital ? feed.budget : undefined;
  const existing = feed?.paper?.config.capital;
  const valid = validBudget(capital);
  return (
    <section className="budget">
      <div className="row">
        <h2>Budget planner</h2>
        <span className="tag">PAPER ONLY</span>
        <small>
          {plan?.provider || "Upstox"} · {plan?.status || "DATA UNAVAILABLE"}
        </small>
      </div>
      <div className="row">
        <label>
          Virtual capital (₹){" "}
          <input
            type="number"
            inputMode="numeric"
            min={100}
            max={10000000}
            step={1}
            value={capital || ""}
            onChange={(e) => change(Number(e.target.value))}
          />
        </label>
        {presets.map((n) => (
          <button
            key={n}
            aria-pressed={capital === n}
            onClick={() => change(n)}
          >
            ₹{n.toLocaleString("en-IN")}
          </button>
        ))}
      </div>
      {!valid ? (
        <p role="alert">Enter whole rupees from ₹100 to ₹1,00,00,000.</p>
      ) : (
        <>
          {existing != null && existing !== capital ? (
            <div className="row">
              <span>
                Comparison only. Your paper account keeps its original starting
                capital.
              </span>
              <button onClick={() => change(existing)}>
                Use account budget
              </button>
            </div>
          ) : (
            <p>
              {!feed
                ? "Waiting for account status."
                : existing == null
                  ? "This budget carries over to Data center when you arm a new paper account."
                  : "After each exit the next calculation uses settled paper cash."}{" "}
              Changing the preview never places an order.
            </p>
          )}
          {plan ? (
            <Screening plan={plan} />
          ) : (
            <p className="budget-empty">
              NO SUITABLE OPPORTUNITY FOR CURRENT BUDGET.
            </p>
          )}
          <div className="row">
            <button onClick={() => go(4)}>Paper account settings</button>
            <button onClick={() => go(13)}>Track capital</button>
            {plan && (
              <small>
                {plan.version} · {plan.policy} · minimum {plan.minReward} R
              </small>
            )}
          </div>
          <details>
            <summary>How much can be used? · മലയാളം</summary>
            <p>
              The standard rule keeps at least 75% in reserve and limits planned
              loss to 0.25% of equity. Fees, depth and the daily loss limit may
              reduce size further. A low share price alone never qualifies.
            </p>
            <p lang="ml">
              ബജറ്റിന്റെ 75% എങ്കിലും മാറ്റിവയ്ക്കും. ഒരു ഇടപാടിൽ കണക്കാക്കുന്ന നഷ്ടം പരമാവധി
              0.25% ആണ്. വില പെട്ടെന്ന് ഇടിഞ്ഞാൽ നഷ്ടം കൂടാം. ചെലവും അപകടസാധ്യതയും
              പരിശോധിച്ച ശേഷം അനുയോജ്യമായ ഓഹരി ഇല്ലെങ്കിൽ പണം മാറ്റിവയ്ക്കും.
            </p>
          </details>
        </>
      )}
      <HistoricalBudget {...{ capital, stocks, valid }} />
    </section>
  );
}
