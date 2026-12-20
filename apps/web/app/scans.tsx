import { useState } from "react";
import { request, at, Table, download } from "./ui";
import { useResource, fmt, type Navigate } from "./intel-data";

type Rule = {
  id: string;
  description: string;
  category: string;
  formula: string;
  inputs: string[];
  timeframe: string;
  last?: { at: number; day: string; count: number; covered: number };
};
type Registry = {
  scans: Rule[];
  fields: string[];
  builtins: number;
  standalone: number;
};
type Results = {
  matches: {
    symbol: string;
    key: string;
    source: string;
    exchangeTime: string;
    received: string;
    values: Record<string, number>;
  }[];
  day: string;
  at: number;
  exchange: string;
  covered: number;
  unavailable: string[];
  rule: Rule;
};
const cell = (x: unknown) => {
  const s = String(x);
  return (
    '"' +
    (typeof x === "string" && /^[\s=+@-]/.test(s) ? "'" : "") +
    s.replaceAll('"', '""') +
    '"'
  );
};
function csv(r: Results) {
  const fields = r.rule.inputs;
  const data = [
    [
      "instrument",
      "symbol",
      "provider",
      "exchange time",
      "receipt",
      "classification",
      "scan",
      ...fields,
    ],
    ...r.matches.map((m) => [
      m.key,
      m.symbol,
      m.source,
      m.exchangeTime,
      m.received,
      "HISTORICAL",
      r.rule.id,
      ...fields.map((f) => m.values[f]),
    ]),
  ];
  download(
    "private-scan-" + r.day + ".csv",
    data.map((row) => row.map(cell).join(",")).join("\r\n"),
  );
}
export function ScanDesk({
  exchange,
  open,
}: {
  exchange: string;
  open: Navigate;
}) {
  const [revision, refresh] = useState(0);
  const { data, error } = useResource<Registry>(
    "intelligence/scans?exchange=" + exchange,
    revision,
  );
  const [id, select] = useState("channel20.up"),
    [category, filter] = useState("All"),
    [query, search] = useState(""),
    [edited, edit] = useState<string>(),
    [title, name] = useState(""),
    [result, show] = useState<Results>(),
    [notice, tell] = useState(""),
    [pending, wait] = useState(false);
  if (!data) return <section>{error || "Reading the registry…"}</section>;
  const items = data.scans.filter(
    (r) =>
      (category === "All" || r.category === category) &&
      [r.id, r.description, r.formula]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const rule = data.scans.find((r) => r.id === id);
  const formula = edited ?? rule?.formula ?? "";
  async function execute(save: boolean) {
    wait(true);
    tell("");
    show(undefined);
    try {
      if (save) {
        const r = await request("intelligence/scans/save", {
          name: title,
          formula,
        });
        select(r.id);
        edit(undefined);
        filter("Saved");
        search("");
        tell("Saved on this computer");
      } else
        show(
          await request("intelligence/scans/run", {
            formula,
            exchange,
            rule: formula === rule?.formula ? rule.id : null,
          }),
        );
      refresh((i) => i + 1);
    } catch (e) {
      tell((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="scan-layout">
      <section>
        <h2>Scan library</h2>
        <small>
          {data.standalone} base rules · {data.builtins - data.standalone}{" "}
          combinations · {data.builtins} tested configurations
        </small>
        <div className="row">
          <select
            aria-label="Scan category"
            value={category}
            onChange={(e) => filter(e.target.value)}
          >
            {["All", ...new Set(data.scans.map((r) => r.category))].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <input
            aria-label="Find scan"
            placeholder="Find a scan"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
        </div>
        <div className="scan-list">
          {items.map((r) => (
            <button
              key={r.id}
              disabled={pending}
              aria-pressed={id === r.id}
              onClick={() => {
                select(r.id);
                edit(undefined);
                show(undefined);
                tell("");
              }}
            >
              <span>
                {r.description}
                <small>
                  {r.category} · {r.timeframe}
                </small>
              </span>
              <span title="Matches / covered">
                {r.last ? r.last.count + "/" + r.last.covered : "—"}
              </span>
            </button>
          ))}
          {!items.length && <p>No matching rules.</p>}
        </div>
      </section>
      <div>
        <section>
          <h2>{edited === undefined ? rule?.description : "Custom rule"}</h2>
          <small>
            {edited === undefined
              ? rule?.id + " · " + rule?.inputs.join(", ")
              : "A rule with missing inputs cannot match."}
          </small>
          <textarea
            aria-label="Scan formula"
            value={formula}
            maxLength={480}
            disabled={pending}
            onChange={(e) => {
              edit(e.target.value);
              show(undefined);
            }}
          />
          <div className="row">
            <button
              disabled={pending || !formula}
              className="primary"
              onClick={() => execute(false)}
            >
              Run scan
            </button>
            <input
              placeholder="Name this scan"
              aria-label="Scan name"
              value={title}
              onChange={(e) => name(e.target.value)}
              maxLength={80}
            />
            <button
              disabled={pending || !title.trim() || !formula}
              onClick={() => execute(true)}
            >
              Save scan
            </button>
          </div>
          <details>
            <summary>Combine two scans</summary>
            <select
              disabled={pending}
              aria-label="Combine with"
              value=""
              onChange={(e) => {
                const r = data.scans.find((r) => r.id === e.target.value);
                if (r) {
                  edit("(" + formula + ") AND (" + r.formula + ")");
                  show(undefined);
                }
              }}
            >
              <option value="">Add another rule…</option>
              {items
                .filter((r) => r.id !== id)
                .map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.description}
                  </option>
                ))}
            </select>
            <p>
              Edit AND to OR, or wrap a comparison in NOT (…). Only fields,
              numeric comparisons and parentheses are allowed.
            </p>
          </details>
          <details>
            <summary>Available fields and units</summary>
            <p>
              OHLC, averages, bands, MACD and VWAP in rupees. Change, return,
              excess, growth, margins, volatility and ATR are percentages.
              Turnover is close × volume in crore. Momentum and relative
              comparisons use 21 sessions. Pattern fields equal 1 when detected.
            </p>
            <p className="fields">{data.fields.join(" · ")}</p>
          </details>
          {!result && edited === undefined && rule?.last && (
            <p>
              Last run {at(rule.last.at)} IST · {rule.last.count} matches across{" "}
              {rule.last.covered} covered instruments · session {rule.last.day}
            </p>
          )}
          {notice && <p role="status">{notice}</p>}
        </section>
        {result && (
          <section>
            <h2>
              {result.matches.length} matches · {result.covered} covered
            </h2>
            <small>
              HISTORICAL · {result.day} · evaluated {at(result.at)} IST ·{" "}
              {result.unavailable.length} missing inputs
            </small>
            {result.matches.length ? (
              <>
                <Table
                  head="Stock|Source|Observed inputs"
                  rows={result.matches.map((r) => [
                    <button key={r.key} onClick={() => open(r.key)}>
                      {r.symbol}
                    </button>,
                    r.source,
                    Object.entries(r.values)
                      .map(([k, v]) => k + " " + fmt(v))
                      .join(" · "),
                  ])}
                />
                <button onClick={() => csv(result)}>Export private CSV</button>
                <small>
                  Keep files local and observe provider permissions.
                </small>
              </>
            ) : (
              <p>
                {result.covered
                  ? "No stocks satisfied this rule."
                  : "INSUFFICIENT EVIDENCE"}
              </p>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
