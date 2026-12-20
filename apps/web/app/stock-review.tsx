import { useState } from "react";
import { PublicationsView } from "./evidence";
import {
  useResource,
  fmt,
  periods,
  type Equity,
  type Market,
} from "./intel-data";
import type { Feed, Stock } from "./stocks.types";
import { Table, Stats, money, pct, request, at } from "./ui";

type Response = {
  digest: string;
  at: string;
  reports: {
    role: string;
    model: string;
    problem?: string;
    observation: string;
    limitation: string;
    seconds: number;
    audit: { matched: number; checked: number };
  }[];
};
function LocalPanel({ item, roles }: { item: Equity; roles: string[] }) {
  const [selected, pick] = useState<string[]>([]),
    [role, choose] = useState(roles[0]),
    [waiting, wait] = useState(false),
    [issue, show] = useState(""),
    [data, set] = useState<Response>();
  const { data: models, error } = useResource<string[]>("models");
  return (
    <section>
      <h2>Local AI review</h2>
      {!models?.length ? (
        <p>
          {error || "No installed local model available"} · The calculations
          above are deterministic.
        </p>
      ) : (
        <>
          <div className="row">
            <select
              aria-label="Research role"
              value={role}
              onChange={(e) => choose(e.target.value)}
            >
              {roles.map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
            {models.map((m) => (
              <button
                key={m}
                aria-pressed={selected.includes(m)}
                disabled={!selected.includes(m) && selected.length >= 3}
                onClick={() =>
                  pick(
                    selected.includes(m)
                      ? selected.filter((x) => x !== m)
                      : [...selected, m],
                  )
                }
              >
                {m}
              </button>
            ))}
            <button
              disabled={waiting || !selected.length}
              onClick={async () => {
                wait(true);
                show("");
                set(undefined);
                try {
                  set(
                    await request("intelligence/explain", {
                      dataset: item.dataset,
                      models: selected,
                      role,
                    }),
                  );
                } catch (e) {
                  show((e as Error).message);
                } finally {
                  wait(false);
                }
              }}
            >
              {waiting ? "Reviewing…" : "Ask local models"}
            </button>
          </div>
          <small>
            Models receive numerical summaries. No article text or account data.
            Each interpretation is unverified and has no order permissions.
          </small>
          {issue && <p>{issue}</p>}
          {data?.digest === item.digest &&
            data.reports.map((r) => (
              <article key={r.model}>
                <h3>
                  {r.role} · {r.model}
                </h3>
                {r.problem ? (
                  <p>{r.problem}</p>
                ) : (
                  <>
                    <p>{r.observation}</p>
                    <p>{r.limitation}</p>
                    <small>
                      Three technical extraction checks passed ·{" "}
                      {fmt(r.seconds)} s · {data.at}
                    </small>
                  </>
                )}
              </article>
            ))}
        </>
      )}
    </section>
  );
}

export function StockReview({
  item,
  feed,
  market,
}: {
  item: Equity;
  feed?: Feed;
  market: Market;
}) {
  const [ml, translate] = useState(false);
  const { data: a, error } = useResource<Stock>(
    "stocks/detail?dataset=" + encodeURIComponent(item.dataset),
  );
  const ranking = feed?.ranking.find((r) => r.key === item.key),
    quote = feed?.quotes.find(
      (r) => r.key === item.key && r.classification === "LIVE",
    );
  const held =
    feed?.paper?.symbol === item.key && feed.paper.qty > 0 ? feed.paper : null;
  if (!a || a.session !== item.digest)
    return <section>{error || "Reading stock evidence…"}</section>;
  const labels: Record<string, string> = {
    "8-session average above 21":
      "8 ദിവസത്തെ ശരാശരി 21 ദിവസത്തെ ശരാശരിയേക്കാൾ ഉയർന്നതാണ്",
    "Positive five-session return": "അഞ്ച് സെഷനിൽ വില ഉയർന്നു",
    "Volume at least the prior 20-session mean":
      "വ്യാപാര അളവ് മുൻ 20 ദിവസത്തെ ശരാശരിയിൽ കുറവല്ല",
    "Close above the previous 20-session high":
      "കഴിഞ്ഞ 20 ദിവസത്തെ ഉയർന്ന വിലയ്ക്കു മുകളിലാണ് ക്ലോസ്",
    "14-session ATR below 4% of close":
      "വിലയിലെ ശരാശരി വ്യതിയാനം നാല് ശതമാനത്തിൽ താഴെയാണ്",
    "Ridge and nearest neighbours both positive": "രണ്ട് മോഡലുകളും അനുകൂലമാണ്",
    "Reference trend profitable after costs with at least 3 closed holdout trades":
      "പരിശോധനയിൽ കുറഞ്ഞത് മൂന്ന് ഇടപാടുകൾ പൂർത്തിയാക്കി ചെലവിനു ശേഷം ലാഭമുണ്ട്",
  };
  return (
    <>
      <section>
        <div className="identity">
          <h2>{a.name || a.symbol}</h2>
          <button aria-pressed={ml} onClick={() => translate(!ml)}>
            {ml ? "English" : "മലയാളം"}
          </button>
        </div>
        <p>
          {a.exchange} · {a.symbol} · {a.isin} · {a.source} · historical close{" "}
          {money(a.last.close)} on {a.day} · {pct(a.change)}
        </p>
        <div className="review-cols">
          <div>
            <h3>{ml ? "പുതിയ പ്രവേശനം" : "New entry"}</h3>
            <strong>
              {a.group} ·{" "}
              {a.score == null ? "INSUFFICIENT EVIDENCE" : a.score + " / 7"}
            </strong>
            <p>
              {ml
                ? "ഇത് പഴയ വിലകളുടെ അടിസ്ഥാനത്തിലുള്ള പഠനമാണ്. പുതിയ വ്യാപാരത്തിന് തത്സമയ വിലയും സ്വതന്ത്ര റിസ്ക് പരിശോധനയും വേണം."
                : "The historical screen uses seven checks. Only fresh quotes and independent risk approval can permit a paper entry."}
            </p>
            {a.issues.map((x) => (
              <p key={x}>{x}</p>
            ))}
          </div>
          <div>
            <h3>{ml ? "നിലവിലെ പേപ്പർ നിക്ഷേപം" : "Existing paper holding"}</h3>
            {!feed ? (
              "DATA UNAVAILABLE"
            ) : held ? (
              <p>
                {held.qty} shares · entry {money(held.entry)} · stop{" "}
                {money(held.stop)} · trailing {money(held.trailing)} · target{" "}
                {money(held.target)} · unrealised {money(held.unrealised)}
              </p>
            ) : ml ? (
              "ഈ ഓഹരി കൈവശമില്ല."
            ) : (
              "No open paper position for this instrument."
            )}
            <h3>{ml ? "ഇന്നത്തെ നില" : "Intraday"}</h3>
            {quote ? (
              <p>
                LIVE · {money(Math.round(quote.ltp * 100))} · {pct(quote.pct)} ·{" "}
                {at(quote.ltt)} IST · {ranking?.action} {ranking?.reason}
              </p>
            ) : (
              "DATA UNAVAILABLE"
            )}
          </div>
        </div>
        <div className="review-cols">
          {[true, false].map((pass) => (
            <div key={String(pass)}>
              <h3>
                {pass
                  ? ml
                    ? "അനുകൂല തെളിവുകൾ"
                    : "Supporting evidence"
                  : ml
                    ? "സ്ഥിരീകരിക്കാത്ത നിബന്ധനകൾ"
                    : "Unmet conditions"}
              </h3>
              {Object.entries(a.checks)
                .filter(([, v]) => v === pass)
                .map(([k]) => (
                  <p key={k}>{ml ? labels[k] || k : k}</p>
                ))}
            </div>
          ))}
        </div>
        <small>
          Daily screen · {a.version} · {a.created} · provisional · see the stock
          chart for conditional entries and exits.
        </small>
      </section>
      <section>
        <h2>Research horizons</h2>
        <Table
          head="Horizon|Observed trailing return|Evidence"
          rows={Object.entries(periods).map(([n, label]) => [
            label,
            pct(item.returns[+n]),
            item.returns[+n] == null
              ? "INSUFFICIENT EVIDENCE"
              : item.returns[+n] > 0
                ? "Positive historical momentum"
                : "Flat or negative momentum",
          ])}
        />
        <p>
          These are realised changes through {a.day}. Longer-horizon forecasts
          have insufficient validation.
        </p>
        <h3>Conditional next-session close</h3>
        {Object.keys(a.forecast.ranges).length ? (
          <>
            <Table
              head="Scenario|Lower|Upper"
              rows={Object.entries(a.forecast.ranges).map(([k, v]) => [
                k,
                money(v[0]),
                money(v[1]),
              ])}
            />
            <small>
              Historical interval coverage {pct(a.forecast.coverage)} · MAE{" "}
              {money(a.forecast.mae)} · unchanged baseline{" "}
              {money(a.forecast.baseline)}. A gap or volatility shift can
              invalidate this range.
            </small>
          </>
        ) : (
          <p>INSUFFICIENT EVIDENCE</p>
        )}
        <Stats
          items={{
            Sector: item.financial.sector || "—",
            "Annual quality": item.financial.score ?? "—",
            "Month vs sector": pct(item.values.sector_excess),
            "Volume vs normal": fmt(item.values.relative_volume) + "×",
            ATR: pct(item.values.atr_pct),
          }}
        />
        <p>
          Risks include adverse gaps, thin liquidity and stale information. A
          stop cannot guarantee an exit price.
        </p>
      </section>
      <LocalPanel item={item} roles={market.roles} />
      <section>
        <PublicationsView data={a.news} />
      </section>
    </>
  );
}
