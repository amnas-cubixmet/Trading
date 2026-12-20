import test from "node:test";
import assert from "node:assert/strict";
import { guardFeed, validUntil } from "../apps/web/app/freshness.ts";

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
      { key: "A", eligible: true, intraday: { score: 67 } },
      { key: "B", eligible: true },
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
