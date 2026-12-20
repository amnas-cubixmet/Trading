import { ArrowUpRight } from "lucide-react";
import { useState, useEffect } from "react";
import type { News, Feed, Publications } from "./stocks.types";
import { verifiedToday, untilMidnight, istDay } from "./publication-clock";
import { Table, pct, at, request } from "./ui";

function usePublicationClock() {
  const [now, set] = useState(() => Date.now());
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    function check() {
      clearTimeout(timer);
      const t = Date.now();
      set(t);
      timer = setTimeout(check, Math.min(30000, untilMidnight(t)));
    }
    check();
    document.addEventListener("visibilitychange", check);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, []);
  return now;
}
const dateTime = (value: string) => at(Date.parse(value) / 1000) + " IST";

type OpenStock = (key: string) => Promise<void>;
function Article({ n, openStock }: { n: News; openStock?: OpenStock }) {
  const [opening, wait] = useState(false);
  const [issue, show] = useState("");
  const r = n.reaction;
  return (
    <article className="evidence">
      <small>
        {n.source} · {n.verdict} · {n.topic}
      </small>
      <a href={n.url} rel="noreferrer" target="_blank">
        {n.title} <ArrowUpRight size={14} aria-hidden />
      </a>
      {n.summary && <p>{n.summary}</p>}
      <small>
        Published {dateTime(n.published)}{" "}
        {n.updated && " · Updated " + dateTime(n.updated)} · First retrieved{" "}
        {dateTime(n.retrieved)}
      </small>
      {openStock && n.source === "BSE" && n.isin && n.checked && (
        <div className="row">
          <button
            disabled={opening}
            onClick={async () => {
              wait(true);
              show("");
              try {
                await openStock("BSE_EQ|" + n.isin);
              } catch (e) {
                show("DATA UNAVAILABLE · " + (e as Error).message);
              } finally {
                wait(false);
              }
            }}
          >
            {opening ? "Opening history…" : "Research this stock"}{" "}
            <ArrowUpRight size={14} />
          </button>
          <small>{issue || "BSE · " + n.isin}</small>
        </div>
      )}
      <details>
        <summary>{n.impact} potential impact · interpretation</summary>
        <p>
          {n.interpretation} {n.counterargument}
        </p>
        <small>Document reference · {n.ref}</small>
        {n.source === "BSE" && (
          <small>
            BSE exchange time interpreted in IST · Scrip{" "}
            {n.code || "unavailable"}
          </small>
        )}
        {n.isin && (
          <small>
            Matched to {n.isin} ·{" "}
            <a href={n.directory} target="_blank" rel="noreferrer">
              Upstox directory ↗
            </a>{" "}
            · checked {dateTime(n.checked)}
          </small>
        )}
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
export function PublicationsView({
  data,
  openStock,
}: {
  data: Publications;
  openStock?: OpenStock;
}) {
  usePublicationClock();
  const now = Date.now();
  const current = istDay(now);
  const today = verifiedToday(data, now);
  return (
    <>
      <h3>
        Today’s News <small>{current} · IST</small>
      </h3>
      {data.date !== current && (
        <small>DATA UNAVAILABLE · Awaiting a current local snapshot</small>
      )}
      {!today.length && <p>NO VERIFIED NEWS TODAY.</p>}
      {today.map((n) => (
        <Article key={n.url} n={n} openStock={openStock} />
      ))}
      <details>
        <summary>Verified archive · {data.archive.length}</summary>
        {data.archive.map((n) => (
          <Article key={n.url} n={n} openStock={openStock} />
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
  health: {
    source: string;
    at: string;
    status: string;
    received: number;
    confirmed: number;
    matched: number;
  }[];
  roles: Record<string, string>;
  history: [number, string, number][];
  latest: Publications;
  counts: Record<string, number>;
};
export function Sources({
  feed,
  standalone = false,
  openStock,
}: {
  feed?: Feed;
  standalone?: boolean;
  openStock?: OpenStock;
}) {
  const [publisher, choose] = useState("BSE");
  const [pending, wait] = useState(false);
  const day = istDay(usePublicationClock());
  const [config, set] = useState<Registry>(),
    [status, show] = useState(""),
    [seq, bump] = useState(0);
  useEffect(() => {
    let active = true;
    const load = () =>
      request("stocks/sources", undefined, AbortSignal.timeout(8000))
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
  }, [seq, day]);
  async function collect() {
    wait(true);
    show("Checking " + publisher + "…");
    try {
      await request("news?source=" + publisher, {});
      show(publisher + " checked. See source status for coverage.");
    } catch (e) {
      show(publisher + " · " + (e as Error).message);
    } finally {
      bump((n) => n + 1);
      wait(false);
    }
  }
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
      <div className="row">
        <h2>Official releases</h2>
        <select
          aria-label="Publisher"
          value={publisher}
          disabled={pending}
          onChange={(e) => choose(e.target.value)}
        >
          {config?.sources
            .filter((s) => s.kind === "Official RSS")
            .map((s) => (
              <option key={s.name} disabled={!s.enabled}>
                {s.name}
              </option>
            ))}
        </select>
        <button
          disabled={
            pending ||
            !config?.sources.some((s) => s.name === publisher && s.enabled)
          }
          onClick={collect}
        >
          Fetch releases
        </button>
      </div>
      <small>
        Only original publications from today in India appear here. Source
        confirmation verifies origin. Impact is an interpretation.
      </small>
      {status && <p role="status">{status}</p>}
      {!config ? (
        <p>DATA UNAVAILABLE</p>
      ) : (
        <>
          <details open={!config.latest.today.length && standalone}>
            <summary>Source status · latest retrieval attempts</summary>
            <Table
              head="Publisher|Last attempt IST|Result|RSS items|Primary records|ISIN matches"
              rows={config.sources
                .filter((s) => s.kind === "Official RSS")
                .map((s) => {
                  const h = config.health.find((r) => r.source === s.name);
                  return [
                    s.name,
                    h ? at(Date.parse(h.at) / 1000) : "—",
                    s.enabled ? h?.status || "Not checked" : "Disabled",
                    h?.received ?? "—",
                    h?.confirmed ?? "—",
                    s.name === "BSE" ? (h?.matched ?? "—") : "—",
                  ];
                })}
            />
            <small>
              Counts describe the last poll before display filters and
              deduplication. A failed check leaves previous publications dated
              by their original publication time.
            </small>
          </details>
          <PublicationsView data={config.latest} openStock={openStock} />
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
          {!standalone && !!feed?.quotes.length && (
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
        </>
      )}
    </section>
  );
}
