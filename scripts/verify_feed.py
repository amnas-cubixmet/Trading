"""Observe an already connected, disarmed workstation. No broker API or token access."""

import argparse
import math
import sys
import time
from datetime import datetime

import httpx

from backend.live import classify, session
from backend.provider import IST
from backend.selection import book


class Incomplete(ValueError):
    pass


class Observation:
    """Reject the entire observation on a gap, stale mark, missing depth or reconnect."""

    def __init__(self):
        self.identity = None
        self.clocks = {}
        self.samples = 0
        self.max_ms = 0
        self.frames = 0

    def observe(self, feed, now):
        if feed["armed"]:
            raise Incomplete("Pause live paper before observing")
        t = feed["transport"]
        if not t["connected"] or not t["connectedAt"]:
            raise Incomplete("DISCONNECTED")
        if not 0 <= now - feed["sampledAt"] < 2.5 or not 0 <= now - t["lastPacket"] < 5:
            raise Incomplete("STALE local snapshot or frame")
        quotes = feed["quotes"]
        keys = {q["key"] for q in quotes}
        if (
            not keys
            or len(keys) != len(quotes)
            or len(keys) != t["requested"]
            or t["received"] != len(keys)
        ):
            raise Incomplete("Subscription coverage incomplete")
        ident = (t["connectedAt"], t["retries"], t["resets"], frozenset(keys))
        if self.identity and self.identity != ident:
            raise Incomplete("Coverage changed or stream restarted")
        if self.frames > t["packets"]:
            raise Incomplete("Frame count regressed")
        clock = datetime.fromtimestamp(now, IST)
        for q in quotes:
            if q["classification"] != "LIVE":
                raise Incomplete("A subscription is not live")
            e = q["exchange"]
            calendar = t["calendars"].get(e)
            if (
                e not in ("NSE", "BSE")
                or not calendar
                or not session(
                    clock,
                    t["segments"].get(e + "_EQ") == 2,
                    datetime.fromisoformat(calendar).date(),
                )
            ):
                raise Incomplete("Open session unverified")
            if (
                q["provider"] != "Upstox"
                or q["kind"] not in ("INDEX", "EQ")
                or not q["key"].startswith(e + "_" + q["kind"] + "|")
            ):
                raise Incomplete("Unverified instrument")
            if (
                not 100 <= q["freshnessMs"] <= 3000
                or classify(q, True, True, now, q["freshnessMs"] / 1000) != "LIVE"
            ):
                raise Incomplete("Quote has expired")
            if not (
                q["ltt"] <= q["providerTime"] <= q["received"] + 1
                and q["received"] <= feed["sampledAt"]
                and math.isfinite(q["ltp"])
                and q["ltp"] > 0
            ):
                raise Incomplete("Inconsistent price or timestamps")
            if q["kind"] == "EQ" and not book(q):
                raise Incomplete("Missing or invalid equity depth")
            previous, count = self.clocks.get(q["key"], (0, 0))
            if q["ltt"] < previous:
                raise Incomplete("Exchange clock regressed")
            self.clocks[q["key"]] = (q["ltt"], count + int(q["ltt"] > previous))
            self.max_ms = max(self.max_ms, (q["received"] - q["ltt"]) * 1000)
        self.identity = ident
        self.frames = t["packets"]
        self.samples += 1

    def result(self):
        if self.samples < 2 or min((n for _, n in self.clocks.values()), default=0) < 2:
            raise Incomplete("Insufficient advancing trade clocks")
        return (
            f"Observed {len(self.clocks)} subscriptions across {self.samples} checks. "
            f"Maximum sampled trade-to-receipt age {self.max_ms:.0f} ms. "
            "This observation does not establish future availability or order readiness."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if not 5 <= args.seconds <= 3600:
        parser.error("Choose 5 to 3600 seconds")
    observation = Observation()
    try:
        with httpx.Client(
            base_url="http://127.0.0.1:8000/api/v1/",
            trust_env=False,
            follow_redirects=False,
            timeout=2,
        ) as client:
            end = time.monotonic() + args.seconds
            while True:
                start = time.monotonic()
                if not client.get("health").raise_for_status().json()["worker"]:
                    raise Incomplete("Worker health failed")
                data = client.get("feed").raise_for_status().json()
                if time.monotonic() - start >= 2.5:
                    raise Incomplete("Local request stalled")
                observation.observe(data, time.time())
                if time.monotonic() >= end:
                    break
                time.sleep(max(0, 1 + start - time.monotonic()))
        print(observation.result())
        return 0
    except Incomplete as exc:
        print("NOT VERIFIED ·", exc)
    except (
        httpx.HTTPError,
        ValueError,
        IndexError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
    ):
        print("NOT VERIFIED · local API or required data unavailable")
    return 1


if __name__ == "__main__":
    sys.exit(main())
