import { Plot } from "./chart";
const api = "http://127.0.0.1:8000/api/v1/";
export const money = (v: number) =>
  v == null
    ? "—"
    : (v / 100).toLocaleString("en-IN", { style: "currency", currency: "INR" });
export const pct = (n: number) => (n == null ? "—" : n.toFixed(2) + "%");
export const at = (n: number) =>
  new Date(n * 1000).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });
export async function request(
  path: string,
  body?: object,
  signal?: AbortSignal,
) {
  const r = await fetch(
    api + path,
    body
      ? {
          method: "POST",
          signal,
          cache: "no-store",
          headers: { "Content-Type": "application/json", "X-Trading": "paper" },
          body: JSON.stringify(body),
        }
      : { signal, cache: "no-store" },
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.[0]?.msg || "Request failed",
    );
  return data;
}
export function Table({ head, rows }: { head: string; rows: any[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {head.split("|").map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p>No records yet.</p>}
    </div>
  );
}
export function download(name: string, text: string) {
  const el = document.createElement("a");
  el.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  el.download = name;
  el.click();
  setTimeout(() => URL.revokeObjectURL(el.href), 1000);
}
export function Stats({ items }: { items: Record<string, any> }) {
  return (
    <div className="stats">
      {Object.entries(items).map(([k, v]) => (
        <div key={k}>
          <small>{k}</small>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}
export function Ledger({ s }: { s: any }) {
  return (
    <>
      <section>
        <h2>Fill ledger</h2>
        <Table
          head="Order|Session date|Side|Shares|Price|Fees|Trigger"
          rows={s.fills
            .slice()
            .reverse()
            .map((f: any) => [
              f.id,
              f.time,
              f.side,
              f.qty,
              money(f.price),
              money(f.fee),
              f.reason,
            ])}
        />
      </section>
      <section>
        <h2>Order history</h2>
        <Table
          head="ID|Signal date|Side|Limit|Status|Risk|Reason|Transitions"
          rows={s.orders
            .slice()
            .reverse()
            .map((o: any) => [
              o.id,
              o.time,
              o.side,
              o.limit ? money(o.limit) : "Market",
              o.status,
              o.risk || "—",
              o.reason,
              o.history.join(" → "),
            ])}
        />
      </section>
    </>
  );
}
export function Report({ s }: { s: any }) {
  const r = s.report,
    m = s.simulation;
  return (
    <>
      <section>
        <div className="row">
          <h2>
            {s.symbol} · {s.config.strategy} ·{" "}
            {s.comparison ? "Historical test" : "Paper replay"}
          </h2>
          <button
            onClick={() => download("report.json", JSON.stringify(s, null, 2))}
          >
            JSON
          </button>
          <button
            onClick={() =>
              download(
                "fills.csv",
                [
                  "id,time,side,price_paise,qty,fee_paise,reason",
                  ...s.fills.map((f: any) =>
                    [
                      f.id,
                      f.time,
                      f.side,
                      f.price,
                      f.qty,
                      f.fee,
                      f.reason,
                    ].join(","),
                  ),
                ].join("\n"),
              )
            }
          >
            Fills CSV
          </button>
          <button onClick={() => window.print()}>Print</button>
        </div>
        <Stats
          items={{
            "Net P&L": money(r.net),
            "Gross P&L": money(r.gross),
            Costs: money(r.fees),
            "Max drawdown": pct(r.maxDD),
            Return: pct(r.netPct),
            "Buy & hold": pct(r.benchmark),
            "Closed trades": r.closed,
            "Win rate": pct(r.winRate),
            "Profit factor": r.profitFactor?.toFixed(2) ?? "—",
            Exposure: pct(r.exposure),
            Rejected: r.rejected,
            Turnover: money(r.turnover),
          }}
        />
      </section>
      {s.curve.length > 0 && (
        <div className="pair">
          {["equity", "drawdown"].map((k) => (
            <section key={k}>
              <h2>{k === "equity" ? "Equity (₹)" : "Drawdown (%)"}</h2>
              <Plot metric={k} s={s} />
            </section>
          ))}
        </div>
      )}
      {s.comparison && (
        <section>
          <h2>Strategy comparison</h2>
          <p>
            Full history and three successive 20% windows. Each window starts
            flat with earlier indicator history.
          </p>
          <Table
            head="Strategy|Return|Drawdown|Costs|Trades|Window 1|Window 2|Window 3"
            rows={s.comparison.map((a: any) => [
              a.strategy,
              pct(a.netPct),
              pct(a.maxDD),
              money(a.fees),
              a.closed,
              ...a.windows.map(pct),
            ])}
          />
          <h2>Monte Carlo · closed trades</h2>
          {m ? (
            <>
              <Stats
                items={{
                  "5th percentile": money(m.p05),
                  Median: money(m.median),
                  "95th percentile": money(m.p95),
                  "Loss frequency": pct(m.lossPct),
                  "95th pct. drawdown": pct(m.dd95),
                }}
              />
              <p>
                {m.runs} resampled paths · fixed trade amounts · seed 42. These
                frequencies do not predict future returns.
              </p>
            </>
          ) : (
            <p>At least three completed trades required.</p>
          )}
          {!!s.stress?.length && (
            <details>
              <summary>Execution stress · {m.runs} paths per scenario</summary>
              <p>
                Circular blocks of three actual closed trades preserve short
                losing streaks. Each row changes one cost, participation or loss
                assumption. The outage case charges only adverse movement to the
                following opening price. These are hypothetical sensitivities.
              </p>
              <Table
                head="Scenario|P&L p05|Median|P&L p95|Drawdown p95"
                rows={s.stress.map(
                  (x: {
                    case: string;
                    p05: number;
                    median: number;
                    p95: number;
                    dd95: number;
                  }) => [
                    x.case,
                    money(x.p05),
                    money(x.median),
                    money(x.p95),
                    pct(x.dd95),
                  ],
                )}
              />
            </details>
          )}
        </section>
      )}
      <Ledger s={s} />
    </>
  );
}
