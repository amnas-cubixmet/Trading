import test from "node:test";
import assert from "node:assert/strict";
import {
  guardFeed,
  validUntil,
  liveBreadth,
} from "../apps/web/app/freshness.ts";

function feed(override = {}) {
  const q = {
    key: "A",
    kind: "EQ",
    classification: "LIVE",
    ltt: 100,
    received: 100.1,
    stream: true,
    ltp: 1,
    freshnessMs: 500,
    ...override,
  };
  return {
    sampledAt: 100.15,
    transport: { connected: true },
    entryReady: true,
    quotes: [q, { ...q, key: "B", freshnessMs: 3000 }],
    ranking: [
      { key: "A", eligible: true, expires: 100.5, intraday: { score: 67 } },
      { key: "B", eligible: true, expires: 103 },
    ],
    paper: { symbol: "A", qty: 1, fresh: true, unrealised: 100 },
  };
}

test("Tighter instrument expiry revokes entries and current marks even without a new response", () => {
  const live = guardFeed(feed(), 100200);
  assert.equal(validUntil(live), 100500);
  assert.ok(live.entryReady);
  const stale = guardFeed(live, 100500);
  assert.equal(stale.quotes[0].classification, "STALE");
  assert.equal(stale.quotes[1].classification, "LIVE");
  assert.ok(!stale.entryReady && !stale.ranking.some((r) => r.eligible));
  assert.equal(stale.paper.fresh, false);
  assert.equal(stale.ranking[0].intraday, undefined);
  assert.equal(stale.paper.unrealised, null);
  assert.equal(guardFeed(stale, 102650), undefined);
});

test("Clock rollback, invalid timestamps, disconnected transport and snapshots never grant live status", () => {
  assert.equal(guardFeed(feed(), 100000), undefined);
  for (const override of [
    { ltt: 100.11 },
    { ltp: NaN },
    { ltt: undefined },
    { stream: false },
    { freshnessMs: 0 },
    { classification: "DELAYED" },
  ]) {
    const result = guardFeed(feed(override), 100200);
    assert.notEqual(result.quotes[0].classification, "LIVE");
    assert.ok(!result.entryReady);
  }
  const data = feed();
  data.transport.connected = false;
  assert.ok(
    guardFeed(data, 100200).quotes.every((q) => q.classification !== "LIVE"),
  );
});

import {
  verifiedToday,
  untilMidnight,
} from "../apps/web/app/publication-clock.ts";
test("IST midnight hides previous-day headlines even when refreshed or materially updated today", () => {
  const now = Date.parse("2026-12-19T18:30:00Z");
  const article = {
    verdict: "PRIMARY SOURCE CONFIRMED",
    published: "2026-12-20T00:00:00+05:30",
    retrieved: "2026-12-19T18:30:00Z",
  };
  const data = {
    date: "2026-12-20",
    today: [
      article,
      {
        ...article,
        published: "2026-12-19T18:29:59Z",
        updated: article.retrieved,
      },
      { ...article, published: "2026-12-20" },
      { ...article, retrieved: "2026-12-20T01:00:00+05:30" },
      { ...article, verdict: "CONFLICTING REPORTS" },
    ],
  };
  assert.equal(untilMidnight(now - 1), 1);
  assert.deepEqual(verifiedToday(data, now), [article]);
  assert.deepEqual(verifiedToday(data, now + 86400000), []);
});

test("Proposal expires independently of the quote and the runner up cannot take its place", () => {
  const source = feed();
  source.ranking[0].expires = 100.25;
  const checked = guardFeed(source, 100200);
  assert.equal(validUntil(checked), 100250);
  const late = guardFeed(checked, 100250);
  assert.equal(late.ranking[0].reason, "SIGNAL EXPIRED");
  assert.equal(late.quotes[0].classification, "LIVE");
  assert.equal(late.entryReady, false);
  delete source.ranking[0].expires;
  assert.equal(guardFeed(source, 100200).entryReady, false);
});

test("Live breadth omits stale prices, indices, unknown closes and other venues", () => {
  const source = feed({ exchange: "NSE", previous: 100, ltp: 101 });
  const [a, b] = source.quotes;
  source.quotes = [
    { ...a, key: "NSE_EQ|A" },
    { ...b, key: "NSE_EQ|B", ltp: 99 },
    { ...a, key: "NSE_EQ|C", previous: 0 },
    { ...a, key: "BSE_EQ|D", exchange: "BSE" },
    { ...a, key: "NSE_INDEX|E", kind: "INDEX" },
  ];
  const profiles = { "NSE_EQ|A": "A", "NSE_EQ|B": "A" };
  const result = liveBreadth(guardFeed(source, 100200), "NSE", profiles);
  assert.deepEqual(
    [result.requested, result.up, result.down, result.flat],
    [3, 1, 1, 0],
  );
  assert.equal(result.sectors.length, 1);
  assert.equal(result.sectors[0].change, 0);
  const after = liveBreadth(guardFeed(source, 100501), "NSE", profiles);
  assert.equal(after.rows.length, 1);
  assert.equal(after.sectors.length, 0);
  assert.equal(liveBreadth(undefined, "NSE").rows.length, 0);
});

test("budget comparisons expire independently of feed polling", () => {
  const sample = feed();
  sample.budget = {
    status: "LIVE",
    expires: 100.32,
    rows: [{ key: "A" }],
    comparisons: [{ count: 1 }],
  };
  assert.equal(validUntil(sample), 100320);
  assert.equal(guardFeed(sample, 100300).budget.comparisons.length, 1);
  for (const result of [
    guardFeed(sample, 100320),
    guardFeed({ ...sample, transport: { connected: false } }, 100300),
    guardFeed(feedWithUnknownKey(), 100300),
  ]) {
    assert.deepEqual(result.budget.comparisons, []);
    assert.deepEqual(result.budget.rows, []);
    assert.equal(
      result.budget.reason,
      "NO SUITABLE OPPORTUNITY FOR CURRENT BUDGET.",
    );
  }
  function feedWithUnknownKey() {
    return {
      ...sample,
      budget: { ...sample.budget, rows: [{ key: "unknown" }] },
    };
  }
});
