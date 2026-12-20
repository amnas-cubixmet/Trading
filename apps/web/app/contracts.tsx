import { useState } from "react";
import { Table, money, request } from "./ui";
import { fmt, useResource, type Equity } from "./intel-data";

type Observation = {
  key: string;
  close: number;
  oi: number | null;
  volume: number;
  exchangeTime: string;
  received: string;
};
type Session = {
  underlying: Observation;
  legs: Partial<Record<"CE" | "PE" | "FUT", Observation>>;
  ratio: number | null;
};
type Sheet = {
  underlying: string;
  directoryDate: string;
  expiry: string;
  expiries: string[];
  strikes: number[];
  strike: number | null;
  contracts: Record<string, string>;
  sessions: Session[];
};

export function Contracts() {
  const [asset, choose] = useState("NSE_INDEX|Nifty 50"),
    [pending, wait] = useState(false),
    [issue, show] = useState(""),
    [data, set] = useState<Sheet>();
  const { data: rows } =
    useResource<Pick<Equity, "key" | "symbol" | "exchange" | "source">[]>(
      "stocks",
    );
  async function load(expiry?: string, strike?: number) {
    wait(true);
    show("");
    set(undefined);
    try {
      set(
        await request("intelligence/contracts", {
          underlying: asset,
          expiry,
          strike,
        }),
      );
    } catch (e) {
      show((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <section className="intel">
      <details>
        <summary>Futures &amp; options · Historical monitor</summary>
        <p>
          Upstox · Completed sessions only · No orders. Select an underlying to
          inspect its listed contracts. Default to a nearby futures expiry and
          the paired strike nearest the last recorded spot close.
        </p>
        <div className="row">
          <select
            aria-label="Underlying"
            value={asset}
            disabled={pending}
            onChange={(e) => {
              choose(e.target.value);
              set(undefined);
              show("");
            }}
          >
            <option value="NSE_INDEX|Nifty 50">NIFTY 50</option>
            <option value="NSE_INDEX|Nifty Bank">BANK NIFTY</option>
            <option value="BSE_INDEX|SENSEX">SENSEX</option>
            {rows
              ?.filter((r) => r.source === "Upstox" && r.key.includes("_EQ|"))
              .map((r) => (
                <option key={r.key} value={r.key}>
                  {r.exchange} · {r.symbol}
                </option>
              ))}
          </select>
          {data && (
            <>
              <label>
                Expiry{" "}
                <select
                  aria-label="Expiry"
                  value={data.expiry}
                  onChange={(e) => load(e.target.value)}
                >
                  {data.expiries.map((d) => (
                    <option key={d}>{d}</option>
                  ))}
                </select>
              </label>
              {data.strikes.length > 0 && (
                <label>
                  Strike{" "}
                  <select
                    aria-label="Strike"
                    value={data.strike}
                    onChange={(e) => load(data.expiry, +e.target.value)}
                  >
                    {data.strikes.map((s) => (
                      <option key={s} value={s}>
                        {fmt(s / 100)}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </>
          )}
          <button
            disabled={pending}
            onClick={() => load(data?.expiry, data?.strike)}
          >
            {pending ? "Reading contracts…" : "Fetch contract history"}
          </button>
        </div>
        {issue && <p role="alert">DATA UNAVAILABLE · {issue}</p>}
        {data && (
          <>
            <h3>
              HISTORICAL · {data.underlying} · {data.expiry}
            </h3>
            <p>
              Directory date {data.directoryDate} · {data.strikes.length} paired
              strikes · Selected strike{" "}
              {fmt(data.strike == null ? null : data.strike / 100)}. OI is
              reported open interest. PCR divides put OI by call OI at this
              strike only.
            </p>
            <Table
              head="Session IST|Spot|Future|Fut OI|Call|Call OI|Put|Put OI|Strike PCR"
              rows={data.sessions.map(({ underlying: u, legs: l, ratio }) => [
                u.exchangeTime.slice(0, 10),
                fmt(u.close / 100),
                money(l.FUT?.close),
                fmt(l.FUT?.oi),
                money(l.CE?.close),
                fmt(l.CE?.oi),
                money(l.PE?.close),
                fmt(l.PE?.oi),
                fmt(ratio),
              ])}
            />
            <p>
              Missing legs have no verified trading volume or no matched candle.
              Implied volatility and Greeks are unavailable from this daily
              source.
            </p>
            <details>
              <summary>Contract identifiers, activity and timestamps</summary>
              <Table
                head="Contract|Session label|Volume|Receipt"
                rows={data.sessions.flatMap((s) =>
                  [s.underlying, ...Object.values(s.legs)]
                    .filter(Boolean)
                    .map((r) => [
                      r.key,
                      r.exchangeTime,
                      fmt(r.volume),
                      r.received,
                    ]),
                )}
              />
            </details>
          </>
        )}
      </details>
    </section>
  );
}
