import { useEffect, useState } from "react";
import { Search, ArrowUpRight } from "lucide-react";
import { BudgetPlanner } from "./budget";
import { Sources } from "./evidence";
import { LiveWorkspace } from "./live-workspace";
import { Instrument } from "./instrument";
import { request, money, pct, Table, at } from "./ui";
import type { Directory, Summary, Stock, Feed } from "./stocks.types";

const date = (days: number) =>
  new Date(Date.now() + 19800000 - days * 86400000).toISOString().slice(0, 10);
function Find({ load }: { load: (key: string) => Promise<void> }) {
  const [matches, list] = useState<Directory[]>([]),
    [message, show] = useState(""),
    [busy, wait] = useState(false);
  async function search(form: FormData) {
    wait(true);
    show("");
    list([]);
    try {
      const result: Directory[] = (
        await request(
          "search?exchange=" +
            form.get("market") +
            "&q=" +
            encodeURIComponent(String(form.get("query")).trim()),
        )
      ).filter((r: Directory) => r.kind === "EQ");
      list(result);
      if (!result.length) show("No supported cash equities found.");
    } catch (e) {
      show((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <form
        className="row find"
        onSubmit={(e) => {
          e.preventDefault();
          search(new FormData(e.currentTarget));
        }}
      >
        <select
          aria-label="Market"
          name="market"
          disabled={busy}
          onChange={() => list([])}
        >
          <option>NSE</option>
          <option>BSE</option>
        </select>
        <input
          required
          name="query"
          disabled={busy}
          placeholder="Search company or symbol"
          aria-label="Company or symbol"
          onChange={() => list([])}
        />
        <button className="primary" disabled={busy}>
          <Search size={15} />
          Search
        </button>
      </form>
      {message && <p role="status">{message}</p>}
      {!!matches.length && (
        <div className="matches">
          {matches.map((r) => (
            <button
              key={r.key}
              disabled={busy}
              onClick={async () => {
                wait(true);
                show("Retrieving up to three years of verified daily history…");
                try {
                  await load(r.key);
                  list([]);
                  show("");
                } catch (e) {
                  show((e as Error).message);
                } finally {
                  wait(false);
                }
              }}
            >
              <b>{r.symbol}</b>
              {r.name}
              <ArrowUpRight size={14} />
            </button>
          ))}
        </div>
      )}
    </>
  );
}
export function Stocks({
  tab,
  go,
  feed,
  refresh,
  revision,
  capital,
  setCapital,
}: {
  capital: number;
  setCapital: (n: number) => void;
  tab: number;
  go: (i: number) => void;
  feed?: Feed;
  refresh: () => Promise<void>;
  revision: number;
}) {
  const [rows, list] = useState<Summary[]>([]),
    [key, pick] = useState(""),
    [a, inspect] = useState<Stock>(),
    [pinned, pin] = useState<Stock>(),
    [notice, error] = useState(""),
    [saved, save] = useState<string[]>([]),
    [rev, update] = useState(0),
    [group, filter] = useState("All");
  const [mode, setMode] = useState<"history" | "live" | "news">();
  const [liveKey, focusLive] = useState("");
  const view = tab === 10,
    watch = tab === 12;
  useEffect(() => {
    if (
      view &&
      !mode &&
      !pinned &&
      feed?.quotes.some((q) => q.classification === "LIVE")
    )
      setMode("live");
  }, [mode, view, !!pinned, feed]);

  useEffect(() => {
    try {
      save(JSON.parse(localStorage.getItem("watchlist") || "[]"));
    } catch {}
    const route = () => {
      try {
        pick(decodeURIComponent(location.hash.slice(1)));
      } catch {
        pick("");
      }
    };
    route();
    window.addEventListener("hashchange", route);
    return () => window.removeEventListener("hashchange", route);
  }, [tab]);
  useEffect(() => {
    let active = true;
    request("stocks")
      .then((r) => {
        if (active) list(r);
      })
      .catch((e) => {
        if (active) {
          list([]);
          error(e.message);
        }
      });
    return () => {
      active = false;
    };
  }, [revision, rev]);
  const selected =
    pinned && (!key || pinned.key === key)
      ? pinned
      : key
        ? rows.find((r) => r.key === key)
        : rows[0];
  useEffect(() => {
    let active = true;
    error("");
    if (!selected || !view || mode === "live" || mode === "news") return;
    request("stocks/detail?dataset=" + encodeURIComponent(selected.dataset))
      .then((s) => {
        if (active) inspect(s);
      })
      .catch((e) => {
        if (active) {
          inspect(undefined);
          error(e.message);
        }
      });
    return () => {
      active = false;
    };
  }, [selected?.dataset, rev, view, mode]);
  function choose(k: string) {
    history.replaceState(null, "", "#" + encodeURIComponent(k));
    setMode("history");
    pick(k);
    go(10);
  }
  function toggle(k: string) {
    if (!saved.includes(k) && saved.length >= 20) {
      error("Watchlist limit reached. Remove an instrument first.");
      return;
    }
    const next = saved.includes(k)
      ? saved.filter((i) => i !== k)
      : [...saved, k];
    localStorage.setItem("watchlist", JSON.stringify(next));
    save(next);
  }
  async function load(k: string) {
    if (!rows.some((r) => r.key === k)) {
      await request("history", { key: k, first: date(1095), last: date(1) });
      await refresh();
      update((n) => n + 1);
    }
    choose(k);
  }
  const shown = rows.filter((r) =>
    watch ? saved.includes(r.key) : group === "All" || r.group === group,
  );
  const finder = <Find load={load} />;
  return (
    <>
      {tab === 11 && (
        <BudgetPlanner
          {...{ go, capital, feed }}
          change={setCapital}
          stocks={rows}
        />
      )}
      {notice && (
        <p className="red" role="alert">
          {notice}
        </p>
      )}
      {view && !pinned && (
        <div className="frames market-modes">
          <button
            className={!mode || mode === "history" ? "active" : ""}
            onClick={() => setMode("history")}
          >
            Session history
          </button>
          <button
            className={mode === "live" ? "active" : ""}
            onClick={() => {
              focusLive("");
              setMode("live");
            }}
          >
            Live only
          </button>
          <button
            className={mode === "news" ? "active" : ""}
            onClick={() => setMode("news")}
          >
            Today’s news
          </button>
        </div>
      )}
      {view && mode === "news" && (
        <Sources feed={feed} standalone openStock={load} />
      )}
      {view && mode === "live" && (
        <LiveWorkspace
          feed={feed}
          selected={liveKey}
          select={focusLive}
          connect={() => go(4)}
        />
      )}
      {view && (!mode || mode === "history") && (
        <div className={revision ? "workspace" : "welcome"}>
          <div className="directory">
            {!revision && (
              <>
                <small>INDIAN CASH EQUITIES · UPSTOX</small>
                <h2>Research a stock</h2>
                <p>
                  Find a company to open its chart and review its latest
                  completed sessions. Verified history stays on this computer.
                </p>
              </>
            )}
            {finder}
            {!revision && (
              <>
                <h3>DATA UNAVAILABLE</h3>
                <p>
                  No verified history loaded. Automatic entries are suspended.
                </p>
                <button onClick={() => go(4)}>
                  Choose dates or connect a feed
                </button>
              </>
            )}
            {!!rows.length && (
              <>
                <div className="caption">
                  Research universe <span>{rows.length}</span>
                </div>
                <div className="stock-list">
                  {rows.map((r) => {
                    const delta = r.change;
                    return (
                      <button
                        key={r.key}
                        aria-pressed={r.key === selected?.key}
                        onClick={() => choose(r.key)}
                      >
                        <span>
                          <b>{r.symbol}</b>
                          <small>
                            {r.exchange} · {r.day}
                          </small>
                        </span>
                        <span>
                          {money(r.last?.close)}
                          <small className={delta < 0 ? "red" : "green"}>
                            {pct(delta)}
                          </small>
                        </span>
                      </button>
                    );
                  })}
                </div>
                <button className="all" onClick={() => go(11)}>
                  Review opportunities <ArrowUpRight size={15} />
                </button>
              </>
            )}
          </div>
          {!!revision && (
            <div className="workbench">
              {a && a.dataset === selected?.dataset ? (
                <Instrument
                  key={a.session}
                  onReplay={pin}
                  a={a}
                  onLive={() => {
                    focusLive(a.key);
                    setMode("live");
                  }}
                  saved={saved.includes(a.key)}
                  toggle={() => toggle(a.key)}
                  refresh={() => update((n) => n + 1)}
                />
              ) : (
                <section>
                  {notice || (!selected && key && rows.length)
                    ? "DATA UNAVAILABLE · No matching stock history"
                    : "Reading verified history…"}
                </section>
              )}
            </div>
          )}
        </div>
      )}
      {!view && (
        <>
          {!watch && (
            <section>
              <h2>
                Live selection{" "}
                <small>{feed?.armed ? "Paper armed" : "Paper disarmed"}</small>
              </h2>
              <p>
                {feed?.version} ·{" "}
                {feed?.entryReady
                  ? "Feed checks passed. Each proposal still requires risk approval."
                  : "Automatic entries suspended."}
              </p>
              {feed?.ranking.length ? (
                <Table
                  head="Rank|Stock|Feed|Decision|Evidence score|Completed bars|Reason|Risk|Exchange time IST"
                  rows={feed.ranking.map((r) => [
                    r.rank,
                    r.name,
                    r.freshness,
                    r.action,
                    r.score ?? "—",
                    r.bars,
                    r.reason,
                    r.risk,
                    r.timestamp ? at(r.timestamp) : "—",
                  ])}
                />
              ) : (
                <button onClick={() => go(4)}>Connect watchlist</button>
              )}
            </section>
          )}
          <section>
            <h2>
              {watch ? "Saved instruments" : "Historical candidates"}{" "}
              <small>
                {watch
                  ? saved.length + " / 20"
                  : "Daily evidence · no execution"}
              </small>
            </h2>
            {watch ? (
              finder
            ) : (
              <>
                <p>
                  Each point represents one passed check. Eligibility is for
                  research only. Prices are historical closes. Compare session
                  dates before comparing stocks.
                </p>
                <div className="frames">
                  {[
                    "All",
                    "Eligible",
                    "Needs confirmation",
                    "Rejected",
                    "Insufficient data",
                  ].map((k) => (
                    <button
                      key={k}
                      className={group === k ? "active" : ""}
                      onClick={() => filter(k)}
                    >
                      {k}
                    </button>
                  ))}
                </div>
              </>
            )}
            <Table
              head="Stock|Session|Close|Change|Evidence|Status|Watchlist"
              rows={shown.map((r) => [
                <button key={r.key} onClick={() => choose(r.key)}>
                  {r.symbol} ↗
                </button>,
                r.day,
                money(r.last?.close),
                pct(r.change),
                r.score == null ? "—" : r.score + " / 7",
                r.group,
                <button key={r.key} onClick={() => toggle(r.key)}>
                  {saved.includes(r.key) ? "Remove" : "Save"}
                </button>,
              ])}
            />
            {watch &&
              saved
                .filter((k) => !rows.some((r) => r.key === k))
                .map((k) => (
                  <div key={k} className="row">
                    <small>{k}</small>
                    {k.includes("_EQ|") && (
                      <button
                        onClick={() => load(k).catch((e) => error(e.message))}
                      >
                        Load history
                      </button>
                    )}
                    <button onClick={() => toggle(k)}>Remove</button>
                  </div>
                ))}
            {watch && (
              <button onClick={() => go(4)}>Manage subscriptions</button>
            )}
          </section>
        </>
      )}
    </>
  );
}
