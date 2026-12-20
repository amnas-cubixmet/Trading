import { useState } from "react";
import { Plot } from "./chart";
import { Table, money, pct } from "./ui";
import { useResource, fmt, type Equity, type Study } from "./intel-data";

export function FormationView({ item }: { item: Equity }) {
  const [filter, choose] = useState(""),
    [index, focus] = useState(0);
  const { data, error } = useResource<Study>(
    "intelligence/patterns?dataset=" + encodeURIComponent(item.dataset),
  );
  if (!data)
    return <section>{error || "Evaluating historical patterns…"}</section>;
  const list = data.events.filter((e) => !filter || e.id === filter);
  const hit = list[index];
  return (
    <>
      <section className="instrument">
        <div className="identity">
          <h2>
            {item.symbol} · {Object.keys(data.detectors).length} detectors
          </h2>
          <select
            aria-label="Pattern"
            value={filter}
            onChange={(e) => {
              choose(e.target.value);
              focus(0);
            }}
          >
            <option value="">All patterns</option>
            {Object.entries(data.detectors).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
        {!hit ? (
          <p>NO VALID SIGNAL · No occurrence in this history.</p>
        ) : (
          <>
            <div className="row">
              <strong>{hit.name}</strong>
              <small>
                {hit.direction} · {hit.category} · {hit.start} – {hit.end} ·{" "}
                {hit.sessions} sessions
              </small>
            </div>
            <Plot
              s={{
                session: data.digest + hit.id + hit.end,
                bars: data.bars
                  .filter((b) => String(b.time) <= hit.end)
                  .slice(-85),
                fills: [],
                tick: data.tick,
                levels: [
                  { label: "Breakout", price: hit.breakout, time: hit.end },
                  {
                    label: "Invalidation",
                    price: hit.invalidation,
                    time: hit.end,
                  },
                ],
              }}
            />
            <div className="legend">
              <span>
                Formation range {money(hit.low)} – {money(hit.high)} · volume{" "}
                {fmt(hit.volume)} · {fmt(hit.relativeVolume)}× prior mean
              </span>
              <span>{hit.previous} prior occurrences</span>
            </div>
            <p>
              Detected at the completed session close. Chart ends at detection.
              The provider labels this candle {hit.exchangeTime}. Later returns
              are shown only in the study below.
            </p>
          </>
        )}
      </section>
      <section>
        <h2>Occurrence history · {list.length}</h2>
        <small>
          Gross close-to-close changes after detection. Overlapping observations
          can share returns. A dash means the horizon has not elapsed.
        </small>
        <div className="occurrences">
          <Table
            head="Detection session|Pattern|Breakout|Invalidation|After 5|After 20"
            rows={list.map((r, i) => [
              <button
                aria-pressed={i === index}
                key={r.end}
                onClick={() => focus(i)}
              >
                {r.end}
              </button>,
              r.name,
              money(r.breakout),
              money(r.invalidation),
              pct(r.after5),
              pct(r.after20),
            ])}
          />
        </div>
        <details>
          <summary>Historical averages by pattern</summary>
          <Table
            head="Pattern|Found|Completed|Mean 5-session return"
            rows={data.statistics.map((r) => [
              r.name,
              r.occurrences,
              r.completed,
              pct(r.average5),
            ])}
          />
        </details>
      </section>
    </>
  );
}
