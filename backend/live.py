"""Private read-only Upstox V3 subscription. No broker order transport."""

import json
import threading
import time
import uuid
from datetime import datetime
from urllib.parse import urlsplit

from websockets.sync.client import connect

from . import store as st
from .engine import Config, account, execute, signal, submit
from .market import features
from .provider import API, IST, get, now, resolve
from .quote_pb2 import Packet
from .risk import reconcile_live
from .technical import indicators


def session(t, open_segment, calendar):
    return (
        open_segment
        and t.weekday() < 5
        and 555 <= t.hour * 60 + t.minute < 930
        and calendar == t.date()
    )


def classify(q, connected, opened, ts):
    if not connected or not q:
        return "UNAVAILABLE"
    if not opened:
        return "MARKET CLOSED"
    age = ts - q["ltt"]
    if age < 0 or age > 10 or ts - q["received"] > 5:
        return "STALE"
    if age > 3 or not q["stream"]:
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
    levels = (
        [
            dict(bid=d.bid, ask=d.ask, bidQty=d.bidQty, askQty=d.askQty)
            for d in node.book.levels
        ]
        if item["kind"] == "EQ"
        else []
    )
    daily = next(
        (
            dict(open=b.open, high=b.high, low=b.low, close=b.close)
            for b in node.ohlc.bars
            if b.interval == "1d"
        ),
        None,
    )
    return dict(
        **item,
        provider="Upstox",
        ltp=p.ltp,
        ltt=p.ltt / 1000,
        received=ts,
        previous=p.cp,
        volume=getattr(node, "volume", None),
        change=p.ltp - p.cp,
        pct=(p.ltp / p.cp - 1) * 100,
        depth=levels,
        daily=daily,
        stream=packet.type == 1,
    )


def transact(s, q, bars):
    if not q["depth"] or len(bars) < 35:
        return "NO VALID SIGNAL"
    d = q["depth"][0]
    if (
        not 0 < d["bid"] <= q["ltp"] * 1.005
        or not d["bid"] <= d["ask"] <= d["bid"] * 1.003
        or d["ask"] < q["ltp"] * 0.995
        or min(d["bidQty"], d["askQty"]) <= 0
    ):
        return "INVALID BOOK"
    clock = datetime.fromtimestamp(q["ltt"], IST)
    minute = int(q["ltt"] // 60) * 60
    if minute - bars[-1]["minute"] != 60 or q["ltt"] <= s.get("last", 0):
        return "STALE"
    if s.get("day") != str(clock.date()):
        s.update(day=str(clock.date()), opening=s["equity"])
    mark = round(q["ltp"] * 100)
    s["equity"] = s["cash"] + s["qty"] * mark
    s["peak"] = max(s["peak"], s["equity"])
    s["drawdown"] = 100 * (1 - s["equity"] / s["peak"])
    cfg = s["config"]
    s["maxDD"] = max(s["maxDD"], s["drawdown"])
    decision = signal(bars, len(bars) - 1, cfg, s["qty"])
    reason = "Trend"
    if s["qty"] and (
        mark <= s["stop"]
        or mark >= s["target"]
        or clock.hour * 60 + clock.minute >= 925
    ):
        decision = "Sell"
        reason = "PROTECTIVE"
    if decision not in ("Buy", "Sell"):
        return decision
    buy = decision == "Buy"
    if buy and (
        clock.hour * 60 + clock.minute >= 920 or s.get("entryMinute", 0) >= minute - 60
    ):
        return "ENTRY BLOCKED"
    if buy and (s["opening"] - s["equity"]) * 10000 >= s["opening"] * cfg["daily_bp"]:
        return "DAILY LIMIT"
    if buy:
        remaining = (
            s["opening"] * cfg["daily_bp"] - max(0, s["opening"] - s["equity"]) * 10000
        )
        if remaining <= s["equity"] * cfg["risk_bp"]:
            return "DAILY LIMIT"
    base = round(d["ask" if buy else "bid"] * 100)
    b = dict(
        time=clock.isoformat(),
        minute=minute,
        open=mark,
        volume=bars[-1]["volume"],
        depth=d["askQty" if buy else "bidQty"],
        classification="LIVE",
        exchange=q["exchange"],
    )
    submit(s, b, decision, reason)
    execute(s, b, bars[-1], base)
    if buy:
        s["entryMinute"] = minute
    s.update(last=q["ltt"], equity=s["cash"] + s["qty"] * mark)
    s["drawdown"] = 100 * (1 - s["equity"] / s["peak"])
    s["maxDD"] = max(s["maxDD"], s["drawdown"])
    if (
        s["cash"] < 0
        or s["qty"] < 0
        or s["cash"] != cfg["capital"] * 100 + sum(s["trades"]) + s["pnl"] - s["cost"]
    ):
        raise RuntimeError("Ledger")
    return s["orders"][-1]["status"] + " · " + s["orders"][-1]["reason"]


class Stream:
    def __init__(self):
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.items = []
        self.quotes = {}
        self.connected = self.armed = False
        self.info = "Disconnected"
        self.bars = []
        self.status = {}
        self.calendar = {}
        self.current = None
        self.decision = "NO VALID SIGNAL"
        self.healthy = lambda: False

    def disconnect(self):
        with self.lock:
            self.cancel.set()
            self.connected = self.armed = False
            self.info = "Disconnected"
            self.bars = []
            self.current = None
            self.quotes = {}
            self.items = []

    def start(self, keys, token):
        with self.lock:
            self.disconnect()
            self.cancel = threading.Event()
            ticket = self.cancel
        items = [resolve(k) for k in dict.fromkeys(keys)]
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
        return classify(
            self.quotes.get(item["key"]),
            self.connected,
            session(
                now(),
                self.status.get(exchange + "_EQ") == 2,
                self.calendar.get(exchange),
            ),
            time.time(),
        )

    def watchdog(self):
        with self.lock:
            if self.armed and (
                not self.healthy()
                or not self.items
                or self.classification(self.items[0]) != "LIVE"
            ):
                self.armed = False

    def snapshot(self):
        with self.lock:
            quotes = [
                dict(
                    **self.quotes.get(a["key"], a),
                    classification=self.classification(a),
                )
                for a in self.items
            ]
            if (
                not quotes
                or quotes[0]["classification"] != "LIVE"
                or not self.healthy()
            ):
                self.armed = False
            with st.transaction() as db:
                record = db.execute("select body from live where id=1").fetchone()
            paper = json.loads(record[0]) if record else None
            if (
                paper
                and quotes
                and quotes[0]["classification"] == "LIVE"
                and paper["symbol"] == quotes[0]["key"]
            ):
                paper["equity"] = paper["cash"] + paper["qty"] * round(
                    quotes[0]["ltp"] * 100
                )
            return dict(
                connection=self.info,
                armed=self.armed,
                quotes=quotes,
                bars=self.bars[-150:],
                decision=self.decision if self.armed else "NO VALID SIGNAL",
                paper=paper,
                indicators=indicators(self.bars),
            )

    def arm(self, capital):
        with self.lock:
            if (
                not self.items
                or self.items[0]["kind"] != "EQ"
                or self.classification(self.items[0]) != "LIVE"
                or len(self.bars) < 35
                or not self.healthy()
            ):
                raise ValueError(
                    "Need fresh cash quotes and 35 consecutive completed minutes"
                )
            with st.transaction() as db:
                if not db.execute("select 1 from state").fetchone():
                    raise ValueError("Create historical account first")
                a = st.read(db)
                if a["status"] in ("Stopped", "Fault", "Running"):
                    raise ValueError("Unlock or pause replay")
                key = self.items[0]["key"]
                quote = self.quotes.get(key)
                if (
                    not quote
                    or not quote["depth"]
                    or not quote["volume"]
                    or int(quote["ltt"] // 60) * 60 - self.bars[-1]["minute"] != 60
                ):
                    raise ValueError("Depth, volume or last completed bar unavailable")
                record = db.execute("select body from live where id=1").fetchone()
                if record:
                    s = json.loads(record[0])
                    reconcile_live(s)
                    if s["symbol"] != key or s["config"]["capital"] != capital:
                        raise ValueError(
                            "Resume existing paper account with same instrument and capital"
                        )
                else:
                    s = account(key, Config(capital=capital).model_dump())
                    s["status"] = "Paper"
                    db.execute("insert into live values(1,?)", (json.dumps(s),))
                st.save(db, a, "Live paper enabled")
            self.armed = True

    def update(self, q):
        prev = self.quotes.get(q["key"])
        if prev and q["ltt"] < prev["ltt"]:
            self.armed = False
            self.bars = []
            self.current = None
            return
        if prev and q["ltt"] == prev["ltt"]:
            if q["ltp"] != prev["ltp"]:
                self.armed = False
            return
        self.quotes[q["key"]] = q
        if q["key"] != self.items[0]["key"]:
            return
        if self.classification(q) != "LIVE":
            self.armed = False
            self.current = None
            self.bars = []
            return
        minute = int(q["ltt"] // 60) * 60
        price = round(q["ltp"] * 100)
        volume = q["volume"] or 0
        if prev and (volume < (prev["volume"] or 0) or q["ltt"] - prev["ltt"] > 3):
            self.armed = False
            self.bars = []
            self.current = None
        delta = volume - (prev["volume"] or 0) if prev else 0
        if not self.current or minute != self.current["minute"]:
            if (
                self.current
                and not self.current["partial"]
                and minute - self.current["minute"] == 60
            ):
                self.bars = features((self.bars + [self.current])[-375:], 8, 21)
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
        if self.armed and (not q["depth"] or volume <= 0):
            self.armed = False
            self.decision = "MISSING DEPTH OR VOLUME"
        if self.armed:
            with st.transaction() as db:
                if (
                    not self.healthy()
                    or st.read(db)["status"] in ("Stopped", "Fault", "Running")
                    or self.classification(q) != "LIVE"
                ):
                    self.armed = False
                    return
                s = json.loads(
                    db.execute("select body from live where id=1").fetchone()[0]
                )
                if s["symbol"] != q["key"]:
                    raise ValueError("Instrument mismatch")
                before = len(s["orders"])
                self.decision = transact(s, q, self.bars)
                minute = int(q["ltt"] // 60)
                order_id = len(s["orders"]) if len(s["orders"]) > before else None
                if order_id:
                    reconcile_live(s)
                    s["orders"][-1]["evidence"] = {
                        "provider": "Upstox",
                        "ltt": q["ltt"],
                        "received": q["received"],
                        "instrument": q["key"],
                        "best": q["depth"][0],
                        "ltp": q["ltp"],
                        "bar": self.bars[-1],
                    }
                if order_id or s.get("event") != [minute, self.decision]:
                    s["event"] = [minute, self.decision]
                    db.execute(
                        "INSERT INTO decisions(at,instrument,exchange_time,outcome,equity,cash,qty,fees,drawdown,order_id) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (
                            time.time(),
                            q["key"],
                            q["ltt"],
                            self.decision,
                            s["equity"],
                            s["cash"],
                            s["qty"],
                            s["fees"],
                            s["drawdown"],
                            order_id,
                        ),
                    )
                if self.decision in (
                    "INVALID BOOK",
                    "STALE",
                    "DAILY LIMIT",
                ) or self.decision.startswith("Rejected"):
                    self.armed = False
                db.execute("update live set body=? where id=1", (json.dumps(s),))

    def loop(self, items, token, cancel):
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
                    while not cancel.is_set():
                        packet = Packet.FromString(ws.recv(timeout=12))
                        with self.lock:
                            if cancel.is_set():
                                return
                            if packet.type == 2:
                                self.status.update(packet.market.status)
                            for item in items:
                                if item["key"] in packet.feeds:
                                    self.update(
                                        decode(
                                            packet.feeds[item["key"]],
                                            item,
                                            packet,
                                            time.time(),
                                        )
                                    )
                                    self.info = "Connected · full subscription"
                                    delay = 2
            except Exception as e:
                with self.lock:
                    if cancel.is_set():
                        return
                    self.connected = self.armed = False
                    self.bars = []
                    self.current = None
                    self.quotes = {}
                    if str(e) in ("Provider HTTP 401", "Provider HTTP 403"):
                        self.info = "Authentication failed"
                        return
                    self.info = f"Feed unavailable · retry in {delay}s"
                cancel.wait(delay)
                delay = min(60, delay * 2)


stream = Stream()
