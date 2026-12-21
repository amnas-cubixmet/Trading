import type { Feed, Quote } from "./stocks.types";

// The workstation and browser run on the same computer. A snapshot cannot
// extend the exchange clock, even if a subsequent HTTP request never finishes.
const maxSnapshotAge = 2500;
function deadline(q: Quote) {
  return q.ltt * 1000 + Math.min(3000, q.freshnessMs);
}
export function validUntil(f: Feed) {
  const times = f.quotes
    .filter((q) => q.classification === "LIVE")
    .map(deadline)
    .filter(Number.isFinite);
  const proposals = f.ranking
    .filter((r) => r.eligible && Number.isFinite(r.expires))
    .map((r) => r.expires! * 1000);
  if (f.budget?.expires) proposals.push(f.budget.expires * 1000);
  return Math.min(f.sampledAt * 1000 + maxSnapshotAge, ...times, ...proposals);
}

export function guardFeed(f: Feed, now: number): Feed | undefined {
  const age = now - f.sampledAt * 1000;
  if (!Number.isFinite(age) || age < 0 || age >= maxSnapshotAge) return;
  const quotes = f.quotes.map((q) => {
    if (q.classification !== "LIVE") return q;
    if (
      f.transport?.connected &&
      q.stream === true &&
      q.ltt > 0 &&
      q.received >= q.ltt &&
      q.received <= f.sampledAt &&
      q.freshnessMs >= 100 &&
      q.freshnessMs <= 3000 &&
      now < deadline(q) &&
      Number.isFinite(q.ltp) &&
      q.ltp > 0
    )
      return q;
    return { ...q, classification: "STALE" };
  });
  const active = new Set(
    quotes.filter((q) => q.classification === "LIVE").map((q) => q.key),
  );
  const blocked = quotes.some((q) => q.kind === "EQ" && !active.has(q.key));
  const ranking = f.ranking.map((r) => {
    const status =
      quotes.find((q) => q.key === r.key)?.classification || "UNAVAILABLE";
    const expired =
      r.eligible && (!Number.isFinite(r.expires) || now >= r.expires! * 1000);
    if (status === "LIVE" && (!blocked || !r.eligible) && !expired) return r;
    return {
      ...r,
      freshness: status,
      intraday: status === "LIVE" ? r.intraday : undefined,
      eligible: false,
      risk: "BLOCKED",
      action: "REJECT",
      reason:
        status !== "LIVE"
          ? status
          : blocked
            ? "UNIVERSE DATA UNAVAILABLE"
            : "SIGNAL EXPIRED",
      score: null,
    };
  });
  const plan = f.budget;
  const budget =
    plan?.status === "LIVE" &&
    (blocked ||
      !plan.expires ||
      !Number.isFinite(plan.expires) ||
      now >= plan.expires * 1000 ||
      plan.rows.some((r) => !active.has(r.key)))
      ? {
          ...plan,
          status: "STALE",
          rows: [],
          comparisons: [],
          expires: null,
          reason: "NO SUITABLE OPPORTUNITY FOR CURRENT BUDGET.",
        }
      : plan;
  const p = f.paper;
  const paper =
    p?.qty && !active.has(p.symbol)
      ? { ...p, fresh: false, unrealised: null }
      : p;
  return {
    ...f,
    budget,
    quotes,
    ranking,
    paper,
    entryReady: !!f.entryReady && !blocked && !!ranking[0]?.eligible,
    decision: blocked ? "NO VALID SIGNAL" : f.decision,
  };
}

export function liveBreadth(
  feed: Feed | undefined,
  exchange: string,
  profiles: Record<string, string> = {},
) {
  // Only use guardFeed output. No persisted price or historical change is joined.
  const listed =
    feed?.quotes.filter(
      (q) =>
        q.kind === "EQ" &&
        q.exchange === exchange &&
        q.key.startsWith(exchange + "_EQ|"),
    ) || [];
  const rows = listed
    .filter(
      (q) =>
        q.classification === "LIVE" &&
        Number.isFinite(q.previous) &&
        q.previous > 0 &&
        Number.isFinite(q.ltp) &&
        q.ltp > 0,
    )
    .map((q) => ({
      key: q.key,
      symbol: q.symbol,
      change: 100 * (q.ltp / q.previous - 1),
      ltp: q.ltp,
      ltt: q.ltt,
      received: q.received,
      sector: profiles[q.key],
    }))
    .sort((a, b) => b.change - a.change || a.key.localeCompare(b.key));
  const up = rows.filter((q) => q.change > 0).length,
    down = rows.filter((q) => q.change < 0).length;
  const groups = new Map<string, number[]>();
  for (const row of rows)
    if (row.sector)
      groups.set(row.sector, [...(groups.get(row.sector) || []), row.change]);
  const sectors = Array.from(groups)
    .filter(([, v]) => v.length >= 2)
    .map(([name, v]) => ({
      name,
      count: v.length,
      change: v.reduce((s, n) => s + n, 0) / v.length,
    }))
    .sort((a, b) => b.change - a.change);
  return {
    rows,
    requested: listed.length,
    up,
    down,
    flat: rows.length - up - down,
    sectors,
  };
}
