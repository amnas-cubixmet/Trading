import { Table, money } from "./ui";
import { fmt } from "./intel-data";

export type Cohort = {
  label: string;
  count: number;
  wins: number;
  losses: number;
  flat: number;
  averageWin: number | null;
  averageLoss: number | null;
  fees: number;
  doubledFeesNet: number;
  feeReversals: number;
  net: number;
  targets: number;
  stops: number;
  expectancy: number;
  profitFactor: number | null;
};

export function Performance({ groups }: { groups: Cohort[] }) {
  if (!groups.length)
    return (
      <p>
        INSUFFICIENT EVIDENCE · No completed simulated trades in this window.
      </p>
    );
  return (
    <>
      <p>
        Closed positions only. Each group uses evidence available at the
        decision. A fee reversal means costs turned a flat or positive result
        into a loss. Small groups may reflect chance.
      </p>
      <Table
        head="Entry conditions|Closed|Won|Lost|Flat|Mean win|Mean loss|Net|Net per trade|Fees|Fee reversals|Net at double fees|Profit factor|Target exits|Stop exits"
        rows={groups.map((r) => [
          r.label,
          r.count,
          r.wins,
          r.losses,
          r.flat,
          money(r.averageWin),
          money(r.averageLoss),
          money(r.net),
          money(r.expectancy),
          money(r.fees),
          r.feeReversals,
          money(r.doubledFeesNet),
          fmt(r.profitFactor),
          r.targets,
          r.stops,
        ])}
      />
    </>
  );
}
