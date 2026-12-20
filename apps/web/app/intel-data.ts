import { useState, useEffect } from "react";
import { request } from "./ui";
import type { Bar } from "./stocks.types";

export type Pattern = {
  id: string;
  name: string;
  category: string;
  direction: string;
  start: string;
  end: string;
  exchangeTime: string;
  sessions: number;
  low: number;
  high: number;
  breakout: number;
  invalidation: number;
  volume: number;
  relativeVolume: number;
  previous: number;
  after5: number | null;
  after20: number | null;
};
export type Study = {
  detectors: Record<string, string>;
  events: Pattern[];
  statistics: {
    name: string;
    occurrences: number;
    completed: number;
    average5: number;
  }[];
  bars: Bar[];
  tick: number;
  digest: string;
};
export type Financial = {
  sector?: string;
  industry?: string;
  score: number | null;
  reason: string;
  checks: Record<string, boolean>;
  sources: Record<string, { url: string; retrieved: string }>;
  observations: {
    metric: string;
    period: string;
    value: number;
    prior: number;
    change: number;
    unit: string;
  }[];
  periods: {
    period: string;
    revenue?: number;
    operating_profit?: number;
    net_profit?: number;
  }[];
};
export type Equity = {
  key: string;
  source: string;
  day: string;
  exchange: string;
  symbol: string;
  exchangeTime: string;
  received: string;
  dataset: string;
  digest: string;
  values: Record<string, number | null>;
  returns: Record<number, number>;
  patterns: Pattern[];
  financial: Financial;
  momentum?: {
    score: number;
    weight: number;
    components: Record<string, number>;
    change: number;
    excess: number;
    sectorExcess: number;
    volatility: number;
    start: string;
  };
};
export type Group = {
  name: string;
  count: number;
  score: number;
  change: number;
  excess: number;
  volatility: number;
  positive: number;
  previous: number;
  leader: string;
  laggard: string;
  growth: number;
  rank: number;
  shift: number;
  members: string[];
};
export type Market = {
  roles: string[];
  exchange: string;
  day: string;
  horizon: number;
  rows: Equity[];
  total: number;
  skipped: { key: string; reason: string; day: string }[];
  sectors: Group[];
  industries: Group[];
  benchmark?: {
    key: string;
    day: string;
    close: number;
    returns: Record<number, number>;
    received: string;
  };
  breadth: { up: number; down: number; flat: number };
  weights: Record<string, number>;
};
export type Navigate = (key: string) => void;
export function useResource<T>(path: string, revision = 0) {
  const [state, set] = useState<{ path: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!path) return;
    const ctrl = new AbortController();
    request(path, undefined, ctrl.signal)
      .then((data) => {
        if (!ctrl.signal.aborted) set({ path, data });
      })
      .catch((error) => {
        if (!ctrl.signal.aborted) set({ path, error: error.message });
      });
    return () => ctrl.abort();
  }, [path, revision]);
  return state?.path === path ? state : { path };
}
export function fmt(v?: number | null) {
  return v == null
    ? "—"
    : v.toLocaleString("en-IN", { maximumFractionDigits: 3 });
}
export const periods: Record<number, string> = {
  5: "1 week",
  21: "1 month",
  63: "3 months",
  126: "6 months",
  252: "1 year",
};
