"""Private read-only Upstox V3 subscription. No broker order transport."""

import json
import math
import threading
import time
import uuid
from datetime import datetime
from urllib.parse import urlsplit

from websockets.sync.client import connect

from . import budget, company, evidence, review, sources
from . import store as st
from .engine import Config, account, execute, signal, submit
from .intel.scores import momentum
from .market import features
from .provider import API, IST, get, now, resolve
from .quote_pb2 import Packet
from .risk import reconcile_live
from .selection import (
    ACTIONS,
    MIN_BARS,
    TRAIL_BP,
    VERSION,
    analysis,
    approved,
    book,
    exit_rule,
    rank,
)
from .technical import indicators


def session(t, open_segment, calendar):
    return (
        open_segment
        and t.weekday() < 5
        and 555 <= t.hour * 60 + t.minute < 930
        and calendar == t.date()
    )


def classify(q, connected, opened, ts, threshold=3):
    if not connected or not q:
        return "UNAVAILABLE"
    if not opened:
        return "MARKET CLOSED"
    if (
        not all(
            math.isfinite(t) and t > 0 for t in (ts, q["ltt"], q["received"], threshold)
        )
        or q["ltt"] > q["received"]
    ):
        return "STALE"
    age = ts - q["ltt"]
    if age < 0 or age > 10 or ts - q["received"] > 5 or q["received"] > ts + 1:
        return "STALE"
    if age > min(threshold, 3) or not q["stream"]:
        return "DELAYED"
    return "LIVE"


def decode(feed, item, packet, ts):
    node = feed.full.equity if item["kind"] == "EQ" else feed.full.index
    p = node.price
    if not (
        0 < p.ltp <= 1000000
        and 0 < p.cp <= 1000000
        and 0 < p.ltt <= packet.ts <= ts * 1000 + 1000
    ):
        raise ValueError("Invalid price clock")
    if p.ltt > ts * 1000 or getattr(node, "volume", 0) < 0:
        raise ValueError("Invalid trade time or volume")
    levels = (
        [
            dict(bid=d.bid, ask=d.ask, bidQty=d.bidQty, askQty=d.askQty)
            for d in node.book.levels
        ]
        if item["kind"] == "EQ"
        else []
    )
    if item.get("tick") and any(
        v and (abs(v * 100 - round(v * 100)) > 1e-5 or round(v * 100) % item["tick"])
        for v in [p.ltp] + [level[k] for level in levels for k in ("ask", "bid")]
    ):
        raise ValueError("Off-tick quote")
    daily = next(
        (
            dict(open=b.open, high=b.high, low=b.low, close=b.close)
            for b in node.ohlc.bars
            if b.interval == "1d"
        ),
        None,
    )
    if daily and not (
        0
        < daily["low"]
        <= min(daily["open"], daily["close"])
        <= max(daily["open"], daily["close"])
        <= daily["high"]
        <= 1000000
    ):
        raise ValueError("Inconsistent daily OHLC")
    if daily and not daily["low"] <= p.ltp <= daily["high"]:
        raise ValueError("Trade outside daily range")
    for side in ("bid", "ask"):
        depth = [r[side] for r in levels if r[side] > 0]
        if depth != sorted(depth, reverse=side == "bid") or any(
            bool(d[side]) != bool(d[side + "Qty"]) for d in levels
        ):
            raise ValueError("Invalid depth ladder")
    if any(
        d["bidQty"] < 0
        or d["askQty"] < 0
        or not 0 <= d["bid"] <= 1000000
        or not 0 <= d["ask"] <= 1000000
        or 0 < d["ask"] < d["bid"]
        for d in levels
    ):
        raise ValueError("Inconsistent market depth")
    return dict(
        **item,
        provider="Upstox",
        ltp=p.ltp,
        ltt=p.ltt / 1000,
        received=ts,
        providerTime=packet.ts / 1000,
        previous=p.cp,
        volume=getattr(node, "volume", None),
        change=p.ltp - p.cp,
        pct=(p.ltp / p.cp - 1) * 100,
        depth=levels,
        daily=daily,
        stream=packet.type == 1,
    )


def transact(s, q, bars):
    """Called under the stream lock and inside the account transaction."""
    buy = not s["qty"]
    if type(q.get("tick")) is not int or q["tick"] <= 0:
        return "MISSING TICK"
    if not q.get("depth") or (buy and len(bars) < MIN_BARS):
        return "NO VALID SIGNAL"
    if q.get("key", s["symbol"]) != s["symbol"]:
        return "INSTRUMENT MISMATCH"
    d = q["depth"][0]
    if (
        not 0 < d["bid"] <= d["ask"]
        or d["bidQty"] <= 0
        or d["bid"] > q["ltp"] * 1.005
        or d["ask"] < q["ltp"] * 0.995
    ):
        return "INVALID BOOK"
    if buy and (not approved(s) or d["ask"] > d["bid"] * 1.003 or d["askQty"] <= 0):
        return "INVALID ENTRY"
    clock = datetime.fromtimestamp(q["ltt"], IST)
    minute = int(q["ltt"] // 60) * 60
    if q["ltt"] <= s.get("last", 0) or (buy and minute - bars[-1]["minute"] != 60):
        return "STALE"
    if s.get("day") != str(clock.date()):
        s.update(day=str(clock.date()), opening=s["equity"])
    mark = round(q["ltp"] * 100)
    s["equity"] = s["cash"] + s["qty"] * mark
    s["peak"] = max(s["peak"], s["equity"])
    s["drawdown"] = 100 * (1 - s["equity"] / s["peak"])
    s["maxDD"] = max(s["maxDD"], s["drawdown"])
    if buy:
        if (
            not 555 <= clock.hour * 60 + clock.minute < 920
            or s.get("entryMinute", 0) >= minute - 60
            or s.get("exitMinute", 0) >= minute
        ):
            return "ENTRY BLOCKED"
        if signal(bars, len(bars) - 1, s["config"], False) != "Buy":
            return "WAIT"
        reason = "Trend"
    else:
        reason = exit_rule(s, q, bars)
        if not reason:
            return "HOLD"
        s["reduce"] = reason
    base = round(d["ask" if buy else "bid"] * 100)
    b = dict(
        time=clock.isoformat(),
        minute=minute,
        open=mark,
        volume=bars[-1]["volume"] if bars else 0,
        depth=min(d["askQty"], d["bidQty"]) if buy else d["bidQty"],
        classification="LIVE",
        exchange=q["exchange"],
        tick=q["tick"],
    )
    submit(s, b, "Buy" if buy else "Sell", reason)
    before = len(s["fills"])
    execute(s, b, bars[-1] if bars else None, base)
    s["orders"][-1].update(instrument=s["symbol"], version=VERSION, trigger=reason)
    if buy:
        s["entryMinute"] = minute
    if len(s["fills"]) > before:
        f = s["fills"][-1]
        f.update(instrument=s["symbol"], version=VERSION)
        if buy:
            s.update(
                opened=q["ltt"],
                highWater=f["price"],
                trailing=f["price"]
                * (10000 - TRAIL_BP)
                // 10000
                // b["tick"]
                * b["tick"],
            )
            s.pop("reduce", None)
        elif not s["qty"]:
            s["exitMinute"] = minute
            s.pop("reduce", None)
    s.update(last=q["ltt"], equity=s["cash"] + s["qty"] * mark)
    s["drawdown"] = 100 * (1 - s["equity"] / s["peak"])
    s["maxDD"] = max(s["maxDD"], s["drawdown"])
    reconcile_live(s)
    if (
        s["cash"]
        != s["config"]["capital"] * 100 + sum(s["trades"]) + s["pnl"] - s["cost"]
    ):
        raise RuntimeError("Ledger mismatch")
    return s["orders"][-1]["status"] + " · " + s["orders"][-1]["reason"]


class Window:
    def __init__(self):
        self.id = uuid.uuid4().hex
        self.bars = []
        self.current = None
        self.evidence = {}
        self.strength = None

    def append(self, q, prev):
        minute = int(q["ltt"] // 60) * 60
        price = round(q["ltp"] * 100)
        delta = q["volume"] - prev["volume"] if prev else 0
        if not self.current or minute != self.current["minute"]:
            if (
                self.current
                and not self.current["partial"]
                and minute - self.current["minute"] == 60
            ):
                self.bars = features((self.bars + [self.current])[-375:], 8, 21)
                self.evidence = analysis(self.bars)
                self.strength = (
                    momentum(self.bars, 21) if len(self.bars) >= 35 else None
                )
            self.current = dict(
                time=datetime.fromtimestamp(minute, IST).isoformat(),
                minute=minute,
                open=price,
                high=price,
                low=price,
                close=price,
                volume=delta,
                partial=self.current is None,
                instrument=q["key"],
                exchange=q["exchange"],
                provider="Upstox",
                received=q["received"],
                classification="LIVE",
                freshness="Observed",
            )
        else:
            b = self.current
            b.update(
                high=max(b["high"], price),
                low=min(b["low"], price),
                close=price,
                volume=b["volume"] + delta,
                received=q["received"],
            )


class Stream:
    def __init__(self):
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.items = []
        self.quotes = {}
        self.connected = self.armed = False
        self.info = "Disconnected"
        self.windows = {}
        self.status = {}
        self.calendar = {}
        self.events = {}
        self.decision = "NO VALID SIGNAL"
        self.healthy = lambda: False
        self.clock = time.time
        self.reset_metrics()

    def reset_metrics(self):
        self.last_packet = None
        self.connected_at = None
        self.packet_count = self.reconnects = self.duplicates = self.gaps = 0
        self.failure = None

    def clear_session(self):
        self.connected = self.armed = False
        self.status.clear()
        self.calendar.clear()
        self.windows.clear()
        self.events.clear()
        self.quotes.clear()
        self.connected_at = self.last_packet = None
        self.decision = "NO VALID SIGNAL"

    def disconnect(self):
        with self.lock:
            self.cancel.set()
            self.clear_session()
            self.reset_metrics()
            self.info = "Disconnected"
            self.items = []

    def start(self, keys, token):
        with self.lock:
            self.disconnect()
            self.cancel = threading.Event()
            ticket = self.cancel
        items = [
            dict(resolve(k), freshnessMs=sources.clock_limit(k))
            for k in dict.fromkeys(keys)
        ]
        with self.lock:
            if ticket.is_set() or self.cancel is not ticket:
                raise ValueError("Subscription superseded")
            self.items = items
            self.info = "Authorising"
            threading.Thread(
                target=self.loop, args=(items, token, self.cancel), daemon=True
            ).start()

    def classification(self, item):
        exchange = item["exchange"]
        if not self.connected:
            return "DISCONNECTED"
        if exchange + "_EQ" not in self.status:
            return "UNAVAILABLE"
        return classify(
            self.quotes.get(item["key"]),
            self.connected,
            session(
                now(),
                self.status.get(exchange + "_EQ") == 2,
                self.calendar.get(exchange),
            ),
            time.time(),
            item.get("freshnessMs", 3000) / 1000,
        )

    @property
    def universe(self):
        return [item for item in self.items if item.get("kind", "EQ") == "EQ"]

    @property
    def bars(self):
        return (
            self.windows.get(self.items[0]["key"], Window()).bars if self.items else []
        )

    def watchdog(self):
        with self.lock:
            if self.armed and (not self.healthy() or not self.items):
                self.armed = False
                self.decision = "REJECT"

    def rankings(self, s, db=None):
        rows = []
        for item in self.universe:
            key = item["key"]
            w = self.windows.get(key, Window())
            rows.append(
                rank(
                    item,
                    self.quotes.get(key),
                    w.bars,
                    w.evidence,
                    self.classification(item),
                    s,
                )
            )
            row = rows[-1]
            if db is not None and row["eligible"]:
                verdict = evidence.audit(
                    db,
                    item,
                    datetime.fromtimestamp(row["timestamp"], IST),
                    s.get("requiresNews", False),
                )
                row["financialEvidence"] = verdict
                if not verdict["allowed"]:
                    row.update(
                        eligible=False,
                        risk="BLOCKED",
                        reason=verdict["reason"],
                        action="REJECT",
                    )
        rows.sort(
            key=lambda r: (
                not r["eligible"],
                -r.get("budgetScore", 0),
                -(r["score"] if r["score"] is not None else -1e9),
                r["key"],
            )
        )
        for n, r in enumerate(rows, 1):
            r["rank"] = n
        return rows

    def snapshot(self, capital=None):
        with self.lock:
            quotes = [
                dict(
                    **(self.quotes.get(a["key"], {}) | a),
                    window=self.windows[a["key"]].id
                    if a["key"] in self.windows
                    else None,
                    classification=self.classification(a),
                )
                for a in self.items
            ]
            with st.transaction() as db:
                record = db.execute("select body from live where id=1").fetchone()
            paper = json.loads(record[0]) if record else None
            if paper:
                quote = next(
                    (
                        r
                        for r in quotes
                        if r["key"] == paper["symbol"] and r["classification"] == "LIVE"
                    ),
                    None,
                )
                paper["fresh"] = bool(quote) or not paper["qty"]
                if quote:
                    paper["equity"] = paper["cash"] + paper["qty"] * round(
                        quote["ltp"] * 100
                    )
                paper["realised"] = sum(paper["trades"]) + paper["pnl"]
                paper["unrealised"] = (
                    paper["equity"] - paper["cash"] - paper["cost"]
                    if paper["fresh"]
                    else None
                )
            planner = None
            with st.transaction() as db:
                if paper and self.armed:
                    active, _ = budget.preview_account(
                        paper, paper["config"]["capital"], self.clock()
                    )
                else:
                    active = None
                rows = self.rankings(active, db)
                if capital is not None:
                    if paper:
                        reconcile_live(paper)
                    simulated, scope = budget.preview_account(
                        paper, capital, self.clock()
                    )
                    screened = (
                        rows
                        if active and scope == "Account"
                        else self.rankings(simulated, db)
                    )
                    blocked = None
                    if db.execute("select 1 from state").fetchone():
                        state = st.read(db)["status"]
                        if state in ("Running", "Stopped", "Fault"):
                            blocked = (
                                "REPLAY RUNNING" if state == "Running" else "HALTED"
                            )
                    if paper and paper["qty"]:
                        blocked = "POSITION LIMIT"
            if capital is not None:
                planner = budget.compare(
                    simulated,
                    scope,
                    screened,
                    self.universe,
                    self.quotes,
                    self.connected and self.ready(screened),
                    self.clock(),
                    blocked,
                )
                if planner["expires"] and self.clock() >= planner["expires"]:
                    planner.update(
                        status="STALE",
                        rows=[],
                        comparisons=[],
                        expires=None,
                        reason=budget.EMPTY,
                    )
            # The displayed 0–100 statistic has no input to order selection.
            for r in rows:
                window = self.windows.get(r["key"])
                if (
                    r["freshness"] == "LIVE"
                    and window
                    and window.strength
                    and window.bars[-1]["minute"] == int(r["timestamp"] // 60) * 60 - 60
                ):
                    r["intraday"] = window.strength
            if not self.ready(rows):
                for r in rows:
                    if r["eligible"]:
                        r.update(
                            eligible=False,
                            risk="BLOCKED",
                            reason="UNIVERSE DATA UNAVAILABLE",
                            action="REJECT",
                        )
            return dict(
                connection=self.info,
                budget=planner,
                transport=dict(
                    connected=self.connected,
                    connectedAt=self.connected_at,
                    lastPacket=self.last_packet,
                    packets=self.packet_count,
                    retries=self.reconnects,
                    duplicates=self.duplicates,
                    resets=self.gaps,
                    failure=self.failure,
                    received=len(self.quotes),
                    requested=len(self.items),
                    calendars={k: v.isoformat() for k, v in self.calendar.items()},
                    segments=self.status.copy(),
                ),
                sampledAt=time.time(),
                armed=self.armed,
                quotes=quotes,
                bars=self.bars[-150:],
                decision=self.decision if self.armed else "NO VALID SIGNAL",
                paper=paper,
                indicators=indicators(self.bars),
                ranking=rows,
                version=VERSION,
                events=list(self.events.values()),
                entryReady=self.armed
                and self.ready(rows)
                and rows[0]["eligible"]
                and len({int(r["timestamp"] // 60) for r in rows}) == 1,
            )

    def ready(self, rows):
        return (
            bool(rows)
            and self.healthy()
            and all(
                r["freshness"] == "LIVE" and book(self.quotes[r["key"]]) for r in rows
            )
        )

    def arm(self, capital):
        with self.lock:
            if not self.universe or not self.healthy():
                raise ValueError("Select cash equities and check worker")
            with st.transaction() as db:
                if not db.execute("select 1 from state").fetchone():
                    raise ValueError("Create historical account first")
                a = st.read(db)
                if a["status"] in ("Stopped", "Fault", "Running"):
                    raise ValueError("Unlock or pause replay")
                record = db.execute("select body from live where id=1").fetchone()
                if record:
                    s = json.loads(record[0])
                    reconcile_live(s)
                    if s["config"]["capital"] != capital:
                        raise ValueError("Use existing virtual capital")
                    if not approved(s) and not s["qty"]:
                        raise ValueError("Unapproved strategy")
                    for old in s["orders"] + s["fills"]:
                        old.setdefault("instrument", s["symbol"])
                else:
                    s = account(
                        self.universe[0]["key"], Config(capital=capital).model_dump()
                    )
                    s["status"] = "Paper"
                    s["version"] = VERSION
                if s["qty"]:
                    if not any(
                        i["key"] == s["symbol"] and self.classification(i) == "LIVE"
                        for i in self.universe
                    ):
                        raise ValueError("Include held instrument with fresh quotes")
                elif not self.ready(self.rankings(s)):
                    raise ValueError(
                        "Need fresh quotes and depth for all cash equities"
                    )
                db.execute("insert or replace into live values(1,?)", (json.dumps(s),))
                st.save(db, a, "Live paper enabled")
            self.armed = True
            self.decision = "WAIT"

    def consume(self, packet, received):
        """Process one transport frame under the stream lock, before evaluating any order."""
        if packet.type == 2:
            self.status.update(packet.market.status)
            for item in self.items:
                if self.status.get(item["exchange"] + "_EQ") != 2:
                    self.windows.pop(item["key"], None)
        elif packet.type in (0, 1):
            # A malformed second quote must not let the first trigger a fill.
            quotes = [
                decode(packet.feeds[i["key"]], i, packet, received)
                for i in self.items
                if i["key"] in packet.feeds
            ]
            pending = [q for q in quotes if self.update(q, defer=True)]
            if quotes:
                self.info = (
                    "Connected · full subscription"
                    if len(self.quotes) == len(self.items)
                    else "Connected · partial coverage"
                )
            for q in pending:
                if self.armed:
                    self.evaluate(q)
        else:
            raise ValueError("Unknown packet type")
        self.last_packet = received
        self.packet_count += 1

    def update(self, q, defer=False):
        key = q["key"]
        item = next((i for i in self.items if i["key"] == key), None)
        if not item:
            return
        prev = self.quotes.get(key)
        if prev and q["ltt"] <= prev["ltt"]:
            if (
                q["ltt"] == prev["ltt"]
                and q["ltp"] == prev["ltp"]
                and q.get("volume") == prev.get("volume")
            ):
                self.duplicates += 1
                # A depth-only update can invalidate a prior book, never trigger an order.
                self.quotes[key] = q
                return
            if q["ltt"] <= prev["ltt"]:
                self.windows.pop(key, None)
                self.quotes.pop(key, None)
                self.armed = False
                self.decision = "REJECT"
            return
        self.quotes[key] = q
        if item.get("kind") == "INDEX":
            return
        if (
            self.classification(item) != "LIVE"
            or not q.get("volume")
            or ("tick" in item and not item["tick"])
        ):
            self.windows.pop(key, None)
            self.decision = "REJECT"
            return
        if prev and q["volume"] < (prev.get("volume") or 0):
            self.windows.pop(key, None)
            self.quotes.pop(key, None)
            self.armed = False
            self.decision = "REJECT"
            return
        if prev and q["ltt"] - prev["ltt"] > item.get("freshnessMs", 3000) / 1000:
            self.gaps += 1
            self.windows.pop(key, None)
            if not self.healthy():
                self.armed = False
            prev = None
        w = self.windows.setdefault(key, Window())
        w.append(q, prev)
        if defer:
            return True
        if self.armed:
            try:
                self.evaluate(q)
            except Exception:
                self.armed = False
                self.decision = "REJECT"
                raise

    def evaluate(self, q):
        key = q["key"]
        minute = int(q["ltt"] // 60) * 60
        with st.transaction() as db:
            if not self.healthy() or st.read(db)["status"] in (
                "Stopped",
                "Fault",
                "Running",
            ):
                self.armed = False
                return
            s = json.loads(db.execute("select body from live where id=1").fetchone()[0])
            if s.get("day") != str(datetime.fromtimestamp(q["ltt"], IST).date()):
                s.update(
                    day=str(datetime.fromtimestamp(q["ltt"], IST).date()),
                    opening=s["equity"],
                )
            rows = self.rankings(s, db)
            held = s["qty"] > 0
            row = next(r for r in rows if r["key"] == key)
            item = next(i for i in self.items if i["key"] == key)
            bars = self.windows[key].bars
            if held and s["symbol"] != key:
                self.record(db, s, row, minute)
                return
            if not held:
                if not self.ready(rows):
                    row.update(
                        action="REJECT",
                        reason="UNIVERSE DATA UNAVAILABLE",
                        risk="BLOCKED",
                    )
                elif row["eligible"] and any(
                    int(r["timestamp"] // 60) * 60 != minute for r in rows
                ):
                    row.update(action="WAIT", reason="ALIGNING MINUTES", risk="BLOCKED")
                elif row["eligible"] and row["rank"] > 1:
                    row.update(action="WAIT", reason="OUTRANKED", risk="BLOCKED")
                if (
                    row["action"] == "REJECT"
                    or not row["eligible"]
                    or row["risk"] == "BLOCKED"
                ):
                    self.record(db, s, row, minute)
                    return
                s["symbol"] = key
            # Reduce-only decisions must not depend on slow or missing news.
            if held:
                row["financialEvidence"] = {
                    "reason": "Protective monitoring",
                    "references": s.get("entryReferences", []),
                }
            # Recheck all market clocks after evidence I/O.
            if (
                self.classification(item) != "LIVE"
                or not self.healthy()
                or (not held and not self.ready(self.rankings(s)))
            ):
                row.update(action="REJECT", reason="STALE", risk="BLOCKED")
                self.record(db, s, row, minute)
                return
            before = len(s["orders"])
            fills = len(s["fills"])
            if not held and self.clock() >= row["expires"]:
                row.update(action="REJECT", risk="BLOCKED", reason="SIGNAL EXPIRED")
                self.record(db, s, row, minute)
                return
            result = transact(s, q, bars)
            order_id = None
            if len(s["orders"]) > before:
                o = s["orders"][-1]
                order_id = o["id"]
                o["evidence"] = {
                    "provider": "Upstox",
                    "ltt": q["ltt"],
                    "received": q["received"],
                    "instrument": key,
                    "best": q["depth"][0],
                    "ltp": q["ltp"],
                    "bar": bars[-1] if bars else None,
                    "rank": row["rank"],
                    "budgetScore": row.get("budgetScore"),
                    "analysis": row["evidence"],
                    "financialEvidence": row.get("financialEvidence"),
                }
                if len(s["fills"]) > fills:
                    action = (
                        "BUY"
                        if not held
                        else ("SELL" if o["trigger"] == "TREND REVERSAL" else "EXIT")
                    )
                    row.update(
                        action=action,
                        reason=o["trigger"],
                        risk=o["risk"],
                        fill=s["fills"][-1],
                    )
                    if not held:
                        s["entryForecast"] = row["evidence"]
                        s["entryReferences"] = row["financialEvidence"]["references"]
                    elif not s["qty"]:
                        review.close_trade(db, s, q, o["trigger"], bars)
                else:
                    row.update(action="REJECT", reason=o["reason"], risk="BLOCKED")
            elif result == "HOLD":
                row.update(
                    action="HOLD", reason="POSITION WITHIN LIMITS", risk="MONITORED"
                )
            else:
                row.update(action="REJECT", reason=result, risk="BLOCKED")
            self.record(db, s, row, minute, order_id)
            db.execute("update live set body=? where id=1", (json.dumps(s),))

    def record(self, db, s, row, minute, order_id=None):
        key = row["key"]
        event = dict(
            row,
            orderId=order_id,
            at=time.time(),
            position=s["qty"],
            stop=s.get("stop") if key == s["symbol"] and s["qty"] else None,
            trail=s.get("trailing") if key == s["symbol"] and s["qty"] else None,
            target=s.get("target") if key == s["symbol"] and s["qty"] else None,
            equity=s["equity"],
        )
        if event["action"] not in ACTIONS:
            raise ValueError("Invalid action")
        last = self.events.get(key)
        if (
            not order_id
            and last
            and last["reason"] == event["reason"]
            and (
                not s["qty"]
                or key != s["symbol"]
                or (
                    last.get("price") == event["price"]
                    and last.get("trail") == event["trail"]
                )
            )
            and int(last["timestamp"] // 60) * 60 == minute
        ):
            return
        if not s["qty"] or key == s["symbol"]:
            self.decision = event["action"]
        cur = db.execute(
            "insert into decisions(at,instrument,exchange_time,outcome,equity,cash,qty,fees,drawdown,order_id) values(?,?,?,?,?,?,?,?,?,?)",
            (
                event["at"],
                key,
                event["timestamp"],
                event["action"],
                s["equity"],
                s["cash"],
                s["qty"],
                s["fees"],
                s["drawdown"],
                order_id,
            ),
        )
        db.execute(
            "insert into evidence values(?,?)",
            (cur.lastrowid, json.dumps(event, allow_nan=False)),
        )
        self.events[key] = event

    def collect_company(self, items, token, cancel):
        while not cancel.is_set():
            for item in items:
                if cancel.is_set():
                    return
                if item["kind"] != "EQ" or not item.get("isin"):
                    continue
                try:
                    states = company.retrieve(item, token, cancel)
                    if "Provider HTTP 401" in states.values():
                        with self.lock:
                            if self.cancel is cancel:
                                self.disconnect()
                                self.info = "Authentication failed"
                        return
                    if any(
                        v in states.values()
                        for v in ("Provider HTTP 403", "Provider HTTP 429")
                    ):
                        return
                except ValueError:
                    continue
            cancel.wait(21600)

    def loop(self, items, token, cancel):
        started = False
        delay = 2
        while not cancel.is_set():
            try:
                holidays = get(API + "v2/market/holidays").json()["data"]
                today = now().date()
                calendar = {
                    e: today
                    for e in ("NSE", "BSE")
                    if any(
                        h["date"][:4] == str(today.year) and e in h["closed_exchanges"]
                        for h in holidays
                    )
                    and not any(
                        h["date"] == str(today) and e in h["closed_exchanges"]
                        for h in holidays
                    )
                }
                uri = get(API + "v3/feed/market-data-feed/authorize", token).json()[
                    "data"
                ]["authorized_redirect_uri"]
                if urlsplit(uri).scheme != "wss" or not (
                    urlsplit(uri).hostname or ""
                ).endswith(".upstox.com"):
                    raise ValueError("Untrusted socket")
                with connect(
                    uri,
                    open_timeout=8,
                    ping_interval=10,
                    ping_timeout=5,
                    close_timeout=2,
                ) as ws:
                    with self.lock:
                        if cancel.is_set():
                            return
                        self.calendar = calendar
                        self.status = {}
                        self.connected = True
                        self.connected_at = time.time()
                        self.info = "Connected · waiting for quotes"
                    ws.send(
                        json.dumps(
                            dict(
                                guid=uuid.uuid4().hex,
                                method="sub",
                                data=dict(
                                    mode="full",
                                    instrumentKeys=[a["key"] for a in items],
                                ),
                            )
                        ).encode()
                    )
                    if not started:
                        threading.Thread(
                            target=self.collect_company,
                            args=(items, token, cancel),
                            daemon=True,
                        ).start()
                        started = True
                    while not cancel.is_set():
                        raw = ws.recv(timeout=12)
                        received = time.time()
                        if datetime.fromtimestamp(received, IST).date() != today:
                            raise ValueError("Session date changed")
                        packet = Packet.FromString(raw)
                        with self.lock:
                            if cancel.is_set():
                                return
                            self.consume(packet, received)
                            if self.quotes:
                                delay = 2
            except Exception as e:
                with self.lock:
                    if cancel.is_set():
                        return
                    self.clear_session()
                    # Never include upstream exceptions or authenticated URLs in diagnostics.
                    self.failure = "Transport or integrity check failed"
                    if isinstance(e, TimeoutError):
                        self.failure = "Feed timeout"
                    elif str(e) == "Session date changed":
                        self.failure = "Session date changed"
                    elif str(e) == "Provider HTTP 429":
                        self.failure = "Rate limited"
                        delay = 60
                    if str(e) in ("Provider HTTP 401", "Provider HTTP 403"):
                        cancel.set()
                        self.failure = self.info = "Authentication failed"
                        return
                    self.reconnects += 1
                    self.info = f"Feed unavailable · retry in {delay}s"
                cancel.wait(delay)
                delay = min(60, delay * 2)


stream = Stream()
