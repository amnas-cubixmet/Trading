"use client";
import { useState, useEffect, useRef } from "react";
import { Microscope, Layers, Clock3 } from "lucide-react";
type Market = { symbol: string; count: number; source: string };
type Props = {
  markets: Market[];
  current: string;
  api: (path: string, body?: object) => Promise<any>;
  Table: any;
  Stats: any;
};
const num = (a: number) => (a == null ? "—" : a.toFixed(2));
const pct = (a: number) => (a == null ? "—" : num(a) + "%");
const date = (n: number) =>
  new Date(n * 1000).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });
export function Desk({ markets, current, api, Table, Stats }: Props) {
  const [info, setInfo] = useState<any>(),
    [id, select] = useState(0),
    [study, setStudy] = useState<any>(),
    [picked, pick] = useState<string[]>(
      markets.find((m) => m.symbol === current && m.count >= 121)
        ? [current]
        : [],
    ),
    [error, fail] = useState(""),
    [working, busy] = useState(false),
    [models, list] = useState<string[]>([]),
    [choices, choose] = useState<string[]>([]),
    [panel, review] = useState<any>(),
    [lost, offline] = useState(false);
  const selected = useRef(0);
  function open(key: number) {
    selected.current = key;
    select(key);
    setStudy(null);
    review(null);
  }
  useEffect(() => {
    let active = true,
      timer: any;
    async function load() {
      try {
        let d = await api("research/runs");
        if (!active) return;
        setInfo(d);
        offline(false);
        if (!id && d.runs.length) open(d.runs[0].id);
        if (id) {
          let a = await api("research/runs/" + id);
          if (active && selected.current === id) setStudy(a);
        }
      } catch {
        if (active) offline(true);
      }
      if (active) timer = setTimeout(load, 2000);
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id, api]);
  async function run(fn: () => Promise<void>) {
    busy(true);
    fail("");
    try {
      await fn();
    } catch (e: any) {
      fail(e.message);
    } finally {
      busy(false);
    }
  }
  const r = study?.result,
    d = r?.discovery,
    p = r?.portfolio;
  return (
    <div className="desk">
      <section>
        <div className="row">
          <Microscope size={19} />
          <h2>Quantitative research</h2>
          <span className={info?.online && !lost ? "green" : "red"}>
            {lost
              ? "Disconnected · cached view"
              : info?.online
                ? "Research worker online"
                : "Waiting for worker"}
          </span>
        </div>
        <p>
          Choose the primary history first. Add other instruments to compare
          allocations over shared sessions. Each history needs at least 121
          bars. Research uses the full snapshot, including future replay dates.
        </p>
        <div className="choices">
          {markets.map((m) => (
            <button
              key={m.symbol}
              className={picked.includes(m.symbol) ? "active" : ""}
              disabled={m.count < 121}
              onClick={() =>
                pick(
                  picked.includes(m.symbol)
                    ? picked.filter((n) => n !== m.symbol)
                    : [...picked, m.symbol].slice(0, 8),
                )
              }
            >
              {picked.includes(m.symbol)
                ? picked.indexOf(m.symbol) + 1 + " · "
                : ""}
              {m.symbol} <small>{m.count} bars</small>
            </button>
          ))}
        </div>
        <div className="row">
          <button
            disabled={working || !picked.length || lost}
            className="primary"
            onClick={() =>
              run(async () => {
                const x = await api("research/runs", { datasets: picked });
                open(x.id);
              })
            }
          >
            <Layers size={16} />
            Run study
          </button>
          {info && (
            <button
              disabled={working || lost}
              onClick={() =>
                run(async () => {
                  let a = await api("research/automation", {
                    enabled: !info.automatic,
                  });
                  setInfo({ ...info, automatic: a.enabled });
                })
              }
            >
              {info.automatic
                ? "Disable automatic studies"
                : "Enable automatic studies"}
            </button>
          )}
          <small>
            Automatic mode evaluates each eligible unstudied snapshot once.
          </small>
        </div>
        {error && (
          <p className="red" role="alert">
            {error}
          </p>
        )}
      </section>
      {info && (
        <section>
          <div className="row">
            <Clock3 size={16} />
            <h2>Study archive</h2>
            <select
              aria-label="Study archive"
              value={id}
              onChange={(e) => open(+e.target.value)}
            >
              {info.runs.map((x: any) => (
                <option key={x.id} value={x.id}>
                  #{x.id} · {x.instrument} · {date(x.created)} IST · {x.origin}{" "}
                  · {x.state}
                </option>
              ))}
            </select>
          </div>
          {!info.runs.length && <p>No studies yet.</p>}
          {study && (
            <>
              <div className="row">
                <b>
                  #{id} · {study.state}
                </b>
                {study.problem && <span className="red">{study.problem}</span>}
              </div>
              {study.inputs.map((x: any) => (
                <p key={x.instrument}>
                  {x.name} · {x.provider} · {x.count} sessions ·{" "}
                  <code title={x.digest}>{x.digest.slice(0, 12)}</code>
                </p>
              ))}
            </>
          )}
          {r && (
            <div className="finding">
              <b>{r.assessment.status}</b> {r.assessment.issues.join(" · ")}
              <p>
                Historical evidence only. No study can activate a strategy or
                submit orders.
              </p>
            </div>
          )}
        </section>
      )}
      {r && (
        <>
          <section>
            <h2>Walk-forward evaluation</h2>
            <p>
              One-session return estimates. Lower errors are better. Each model
              refits every 20 observations using earlier labels only.
            </p>
            <Table
              head="Model or agent|Test rows|Scored|Direction|MAE (bp)|RMSE (bp)|Last estimate (bp)"
              rows={r.models.map((m: any) => [
                m.name,
                m.n,
                m.scored,
                pct(m.hit),
                num(m.maeBP),
                num(m.rmseBP),
                num(m.lastEstimateBP),
              ])}
            />
            {r.calibration && (
              <details>
                <summary>Direction calibration · logistic regression</summary>
                <p>
                  {r.calibration.n} chronological tests. Brier score{" "}
                  {r.calibration.brier.toFixed(4)} versus{" "}
                  {r.calibration.baseline.toFixed(4)} for the past up-session
                  rate. Lower is better. These grouped historical observations
                  do not estimate trade profitability.
                </p>
                <Table
                  head="Observations|Mean model estimate|Observed up sessions"
                  rows={r.calibration.bins.map(
                    (r: { n: number; estimate: number; observed: number }) => [
                      r.n,
                      pct(r.estimate),
                      pct(r.observed),
                    ],
                  )}
                />
              </details>
            )}
            <Stats
              items={{
                "Annualised volatility": pct(r.statistics.annualVolPct),
                "Worst drawdown": pct(r.statistics.maxDrawdownPct),
                "5% tail mean": pct(r.statistics.expectedShortfallPct),
                "Lag 1 correlation": num(r.statistics.autocorrelation),
                "Gaps over 5 days": r.quality.gaps.length,
                "Open jumps over 15%": r.quality.largeGaps.length,
              }}
            />
          </section>
          <section>
            <h2>Strategy discovery</h2>
            <p>
              Development through {d.trainEnd} · validation through{" "}
              {d.validationEnd} · final period reserved for one candidate. Score
              equals validation return minus drawdown in percentage points.
            </p>
            <Table
              head="Rule|Fast / slow|Development|Validation|Trades|Score|Eligible"
              rows={d.candidates.map((a: any) => [
                a.strategy,
                a.fast + " / " + a.slow,
                pct(a.train),
                pct(a.validation),
                a.trades,
                num(a.score),
                a.eligible ? "Yes" : "No",
              ])}
            />
            {d.holdout ? (
              <>
                <h3>{d.candidates[0].strategy} · holdout</h3>
                <Stats
                  items={{
                    "Net return": pct(d.holdout.netPct),
                    "Closed trades": d.holdout.closed,
                    Drawdown: pct(d.holdout.maxDD),
                    "Doubled costs": pct(d.stress.netPct),
                    "Bootstrap loss frequency": d.simulation
                      ? pct(d.simulation.lossPct)
                      : "Too few trades",
                  }}
                />
              </>
            ) : (
              <p>No candidate met the minimum trade count.</p>
            )}
          </section>
          {p && (
            <section>
              <h2>Minimum variance · research weights</h2>
              <p>
                Training through {p.trainThrough}. The last {p.testSessions}{" "}
                common sessions compare daily rebalancing before trading costs.
              </p>
              {Object.entries(p.weights).map(([name, value]: any) => (
                <div key={name} className="weight">
                  <b>{name}</b>
                  <progress value={value} max={100} />
                  <span>{pct(value)}</span>
                </div>
              ))}
              <Table
                head="Allocation|Annualised volatility|Cumulative return"
                rows={[
                  [
                    "Minimum variance",
                    pct(p.optimised.volatility),
                    pct(p.optimised.total),
                  ],
                  ["Equal weight", pct(p.equal.volatility), pct(p.equal.total)],
                ]}
              />
            </section>
          )}
          <section>
            <div className="row">
              <h2>Local model review</h2>
              <button
                disabled={working}
                onClick={() =>
                  run(async () => {
                    let names = await api("models");
                    list(names);
                    choose([]);
                    if (!names.length) throw Error("No installed local models");
                  })
                }
              >
                Discover models
              </button>
            </div>
            <p>
              Automatic studies can run the first three available local models.
              The extraction check compares regime, momentum direction and
              relative volume with computed evidence. It does not grade all
              commentary. Select up to three installed Ollama models. Commentary
              stays outside execution.
            </p>
            <div className="row">
              {models.map((m) => (
                <button
                  key={m}
                  className={choices.includes(m) ? "active" : ""}
                  onClick={() =>
                    choose(
                      choices.includes(m)
                        ? choices.filter((x) => x !== m)
                        : [...choices, m].slice(0, 3),
                    )
                  }
                >
                  {m}
                </button>
              ))}
              {choices.length > 0 && (
                <button
                  disabled={working}
                  onClick={() =>
                    run(async () => {
                      const out = await api("research/runs/" + id + "/panel", {
                        models: choices,
                      });
                      if (selected.current === id) review(out);
                    })
                  }
                >
                  Compare commentary
                </button>
              )}
            </div>
            {(panel || study?.panel) && (
              <p>
                {(panel || study.panel).instrument} ·{" "}
                {(panel || study.panel).source} · {(panel || study.panel).asof}{" "}
                · HISTORICAL · {(panel || study.panel).conclusion}.{" "}
                {(panel || study.panel).uncertainty}
              </p>
            )}
            {(panel || study?.panel)?.reports.map((m: any) => (
              <article key={m.model}>
                <b>
                  {m.model} · {m.role} ·{" "}
                  {date((panel || study.panel).timestamp)} IST
                </b>
                <p>{m.problem || m.observation}</p>
                <p>{m.limitation}</p>
                <small>
                  {m.structure} · {num(m.seconds)} s · {m.usage?.tokens ?? "—"}{" "}
                  generated tokens ·{" "}
                  {m.audit
                    ? m.audit.matched +
                      " / " +
                      m.audit.checked +
                      " facts matched"
                    : "extraction check unavailable"}
                </small>
              </article>
            ))}
          </section>
        </>
      )}
      {info && (
        <>
          <section>
            <h2>Skill registry</h2>
            <Table
              head="Research agent|Skill|Version|Runtime (ms)"
              rows={info.skills.map((x: any) => [
                x.agent,
                x.id,
                x.version,
                r?.timing[x.id] ?? "—",
              ])}
            />
            <details>
              <summary>Model registry</summary>
              {info.models.map((m: any) => (
                <p key={m.name}>
                  {m.name} · {m.method}
                </p>
              ))}
            </details>
          </section>
          <section>
            <h2>Live paper decisions</h2>
            <p>
              Recorded on changes, fills and minute boundaries. All balances are
              virtual.
            </p>
            <Table
              head="Exchange time IST|Instrument|Outcome|Order|Shares|Equity ₹|Fees ₹|Drawdown"
              rows={info.decisions.map((a: any) => [
                date(a.exchange_time),
                a.instrument,
                a.outcome,
                a.order_id ?? "—",
                a.qty,
                num(a.equity / 100),
                num(a.fees / 100),
                pct(a.drawdown),
              ])}
            />
          </section>
        </>
      )}
    </div>
  );
}
