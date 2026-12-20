import { useState } from "react";
import {
  Activity,
  BookOpen,
  ChartCandlestick,
  FlaskConical,
  Database,
  Wallet,
  NotebookPen,
  BrainCircuit,
  FileChartLine,
  Microscope,
  Star,
  ListFilter,
  ChartNoAxesCombined,
  History,
  Brain,
  ScanSearch,
  Shapes,
  TrendingUp,
  Landmark,
  Grid2X2,
  Factory,
  Workflow,
  Newspaper,
  Settings2,
} from "lucide-react";
export const tabs = [
  "Replay",
  "Strategy lab",
  "Portfolio",
  "Reports",
  "Data center",
  "Journal",
  "Local AI",
  "System",
  "Learn",
  "Research",
  "Stocks",
  "Opportunities",
  "Watchlist",
  "Paper Trades",
  "Stock AI",
  "Advanced Scans",
  "Chart Patterns",
  "Momentum",
  "Fundamentals",
  "Sectors",
  "Industries",
  "Strategies",
  "News",
];
const icons = [
  ChartCandlestick,
  FlaskConical,
  Wallet,
  FileChartLine,
  Database,
  NotebookPen,
  BrainCircuit,
  Activity,
  BookOpen,
  Microscope,
  ChartNoAxesCombined,
  ListFilter,
  Star,
  History,
  Brain,
  ScanSearch,
  Shapes,
  TrendingUp,
  Landmark,
  Grid2X2,
  Factory,
  Workflow,
  Newspaper,
];
export function Navigation({
  tab,
  go,
  small,
}: {
  tab: number;
  go: (n: number) => void;
  small: boolean;
}) {
  const [expanded, toggle] = useState(false);
  function item(i: number) {
    const Icon = icons[i],
      name = tabs[i];
    return (
      <button
        key={i}
        aria-label={name}
        title={name}
        className={(tab === i ? "active " : "") + (i === 0 ? "secondary" : "")}
        aria-current={tab === i ? "page" : undefined}
        onClick={() => go(i)}
      >
        <Icon size={17} />
        {!small && name}
      </button>
    );
  }
  return (
    <aside>
      <div className="brand">
        <Activity size={26} />
        {!small && (
          <b>
            TRADING <em>OS</em>
          </b>
        )}
      </div>
      <nav>
        {[
          10, 14, 15, 11, 16, 17, 18, 19, 20, 21, 22, 12, 13, 9, 0, 1, 2, 3, 8,
        ].map(item)}
        <button
          aria-label="Settings"
          aria-expanded={expanded}
          onClick={() => toggle(!expanded)}
        >
          <Settings2 size={17} />
          {!small && "Settings"}
        </button>
        {expanded && [4, 6, 5, 7].map(item)}
      </nav>
    </aside>
  );
}
