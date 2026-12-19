import { useState, useEffect } from "react";
import type { News, Feed, Publications } from "./stocks.types";
import { Table, pct, at, request } from "./ui";

function Article({ n }: { n: News }) {
  const r = n.reaction;
  return (
    <article className="evidence">
      <small>
        {n.source} · {n.verdict} · {n.topic}
      </small>
      <a href={n.url} rel="noreferrer" target="_blank">
        {n.title} ↗
      </a>
      {n.summary && <p>{n.summary}</p>}
      <small>
        Published {n.published} {n.updated && " · Updated " + n.updated} · First
        retrieved {n.retrieved}
      </small>
      <details>
        <summary>{n.impact} potential impact · interpretation</summary>
        <p>
          {n.interpretation} {n.counterargument}
        </p>
        <small>Document reference · {n.ref}</small>
        {r ? (
          <p>
            Observed in {r.provider} history · {r.instrument}. The change
            leading into {r.before} was {pct(r.previousPct)}. The close changed{" "}
            {pct(r.movePct)} from {r.before} to {r.after}. Volume changed by{" "}
            {r.volumeChange} shares, reaching {r.relativeVolume ?? "—"}× the
            preceding 20-session mean. Five-return volatility before and after
            was {pct(r.volBefore)} and {pct(r.volAfter)}. These observations
            cannot establish causation.
          </p>
        ) : (
          <p>Market reaction · INSUFFICIENT EVIDENCE</p>
        )}
      </details>
    </article>
  );
}
export function PublicationsView({ data }: { data: Publications }) {
  const current = new Date(Date.now() + 19800000).toISOString().slice(0, 10);
  const today = data.date === current ? data.today : [];
  return (
    <>
      <h3>
        Today’s News <small>{current} · IST</small>
      </h3>
      {!today.length && <p>NO VERIFIED NEWS TODAY.</p>}
      {today.map((n) => (
        <Article key={n.url} n={n} />
      ))}
      <details>
        <summary>Verified archive · {data.archive.length}</summary>
        {data.archive.map((n) => (
          <Article key={n.url} n={n} />
        ))}
        {!data.archive.length && <p>DATA UNAVAILABLE</p>}
      </details>
      {!!data.excluded.length && (
        <details>
          <summary>Excluded from signals · {data.excluded.length}</summary>
          {data.excluded.map((n, i) => (
            <article key={i}>
              <a href={n.url} rel="noreferrer" target="_blank">
                {n.source} · {n.title} ↗
              </a>
              <p>
                {n.verdict} · {n.reason || "Independent evidence unavailable"} ·
                Published {n.published} · Retrieved {n.retrieved}
              </p>
            </article>
          ))}
        </details>
      )}
    </>
  );
}
type Source = {
  name: string;
  enabled: boolean;
  url: string;
  permission: string;
  precision: string;
  kind: string;
  reliability: string;
};
type Registry = {
  sources: Source[];
  roles: Record<string, string>;
  history: [number, string, number][];
  latest: Publications;
  counts: Record<string, number>;
};
export function Sources({ feed, revision }: { feed: Feed; revision: number }) {
  const [config, set] = useState<Registry>(),
    [status, show] = useState(""),
    [seq, bump] = useState(0);
  useEffect(() => {
    let active = true;
    const load = () =>
      request("stocks/sources")
        .then((r) => {
          if (active) set(r);
        })
        .catch(() => {
          if (active) set(undefined);
        });
    load();
    const timer = setInterval(load, 30000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [seq, revision]);
  async function change(route: string, body: object) {
    try {
      await request("stocks/" + route, body);
      show("Saved locally");
      bump((i) => i + 1);
    } catch (e) {
      show((e as Error).message);
    }
  }
  return (
    <section>
      <h2>Financial evidence</h2>
      {!config ? (
        <p>DATA UNAVAILABLE</p>
      ) : (
        <>
          <PublicationsView data={config.latest} />
          <details>
            <summary>Source registry and audit</summary>
            <p>
              Controls affect publisher collection and matching. Upstox news and
              financials are independent of the price feed. A confirmed source
              identifies the publication. It cannot guarantee that every claim
              is correct.
            </p>
            <Table
              head="Source|Access|Publication precision|Classification|Collection"
              rows={config.sources.map((s) => [
                <a key={s.name} href={s.url} rel="noreferrer" target="_blank">
                  {s.name} · {s.kind} ↗
                </a>,
                s.permission,
                s.precision,
                s.reliability,
                <button
                  key={s.name}
                  onClick={() =>
                    change("sources", { source: s.name, enabled: !s.enabled })
                  }
                >
                  {s.enabled ? "Disable" : "Enable"}
                </button>,
              ])}
            />
            <Table
              head="Review state|Stored records"
              rows={Object.entries(config.counts)}
            />
            <Table
              head="Time IST|Setting|Recorded value"
              rows={config.history.map(([t, n, v]) => [at(t), n, v])}
            />
            <Table
              head="Research role|Responsibility"
              rows={Object.entries(config.roles)}
            />
          </details>
          {!!feed?.quotes.length && (
            <details>
              <summary>Quote freshness limits</summary>
              <p>
                Disarm before changing limits. A change restarts the instrument
                warm-up.
              </p>
              {feed.quotes.map((q) => (
                <form
                  className="row"
                  key={q.key}
                  onSubmit={(e) => {
                    e.preventDefault();
                    change("clock", {
                      key: q.key,
                      milliseconds: Number(
                        new FormData(e.currentTarget).get("ms"),
                      ),
                    });
                  }}
                >
                  <label>
                    {q.symbol} · maximum age in ms
                    <input
                      type="number"
                      min="100"
                      max="3000"
                      name="ms"
                      defaultValue={q.freshnessMs || 3000}
                    />
                  </label>
                  <button disabled={feed.armed}>Save limit</button>
                  <small>
                    Exchange to receipt ·{" "}
                    {q.ltt
                      ? Math.round((q.received - q.ltt) * 1000) + " ms"
                      : "—"}
                  </small>
                </form>
              ))}
            </details>
          )}
          <p role="status">{status}</p>
        </>
      )}
    </section>
  );
}
