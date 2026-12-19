"""Ephemeral historical paper account. No credentials, I/O or mutable live state."""

from datetime import datetime

from .engine import Config, account, execute, finish, signal, submit
from .market import features
from .provider import IST


def replay(bars, seconds):
    """Generate the account trace one event at a time, observing only the prefix."""
    config = Config().model_dump()
    s = account(bars[0]["instrument"], config)
    trace = []
    seen = []
    prev = None
    session = None
    for raw in bars:
        clock = datetime.fromtimestamp(raw["time"], IST)
        if not (
            raw["classification"] == "HISTORICAL"
            and raw["instrument"] == s["symbol"]
            and raw["metadata"].get("tick")
            and clock.isoformat() == raw["exchangeTime"]
        ):
            raise ValueError("Invalid intraday evidence")
        b = dict(raw, time=raw["exchangeTime"], period=seconds, epoch=raw["time"])
        minute = clock.hour * 60 + clock.minute
        new_day = session != clock.date()
        if new_day:
            if s["pending"]:
                finish(s, "Cancelled", "SESSION END")
            session = clock.date()
            seen = []
            s["opening"] = s["equity"]
        elif b["epoch"] - prev["epoch"] != seconds:
            raise ValueError("Gap in replay")
        count = len(s["fills"])
        # An open fill may use the previous completed bar's volume only.
        if s["pending"] and (minute >= 920 or minute < 555) and not s["qty"]:
            finish(s, "Cancelled", "OUTSIDE ENTRY WINDOW")
        if s["qty"] and (new_day or minute >= 925):
            if not s["pending"]:
                submit(s, b, "Sell", "SESSION CLOSE")
            execute(s, dict(b, volume=prev["volume"]), prev, b["open"])
        elif s["pending"]:
            execute(s, dict(b, volume=prev["volume"]), prev, b["open"])
        elif s["qty"]:
            stop = b["low"] <= s["stop"]
            if stop or b["high"] >= s["target"]:
                submit(s, b, "Sell", "STOP" if stop else "TARGET")
                execute(
                    s,
                    b,
                    prev,
                    min(b["open"], s["stop"]) if stop else max(b["open"], s["target"]),
                )
        seen.append(b)
        # Only the latest SMA pair is used, reset each session.
        completed = features(seen[-21:], 8, 21)
        intent = signal(completed, len(completed) - 1, config, bool(s["qty"]))
        if intent == "Buy" and (minute + seconds // 60 >= 920 or minute < 555):
            intent = "Wait"
        if s["qty"] and minute + seconds // 60 >= 925:
            intent = "Sell"
        if intent in ("Buy", "Sell"):
            submit(s, b, intent, "Trend")
        s["equity"] = s["cash"] + s["qty"] * b["close"]
        s["peak"] = max(s["peak"], s["equity"])
        s["drawdown"] = 100 * (1 - s["equity"] / s["peak"])
        fill = None
        if len(s["fills"]) > count:
            fill = dict(s["fills"][-1], time=raw["time"], instrument=s["symbol"])
        trace.append(
            dict(
                intent=intent,
                fill=fill,
                qty=s["qty"],
                cash=s["cash"],
                equity=s["equity"],
                fees=s["fees"],
                stop=s.get("stop") if s["qty"] else None,
                target=s.get("target") if s["qty"] else None,
            )
        )
        prev = b
    return trace
