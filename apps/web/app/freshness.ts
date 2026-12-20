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
  return Math.min(f.sampledAt * 1000 + maxSnapshotAge, ...times);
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
    if (status === "LIVE" && (!blocked || !r.eligible)) return r;
    return {
      ...r,
      freshness: status,
      intraday: status === "LIVE" ? r.intraday : undefined,
      eligible: false,
      risk: "BLOCKED",
      action: "REJECT",
      reason: status === "LIVE" ? "UNIVERSE DATA UNAVAILABLE" : status,
      score: null,
    };
  });
  const p = f.paper;
  const paper =
    p?.qty && !active.has(p.symbol)
      ? { ...p, fresh: false, unrealised: null }
      : p;
  return {
    ...f,
    quotes,
    ranking,
    paper,
    entryReady: !!f.entryReady && !blocked && ranking.some((r) => r.eligible),
    decision: blocked ? "NO VALID SIGNAL" : f.decision,
  };
}
