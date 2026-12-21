import { useEffect, useState } from "react";
import type { Feed } from "./stocks.types";
import { guardFeed, validUntil } from "./freshness";
import { request } from "./ui";

export function useFeed(capital?: number) {
  const [feed, set] = useState<Feed>();
  useEffect(() => {
    let pending: AbortController | undefined;
    let poll: ReturnType<typeof setTimeout>,
      expiry: ReturnType<typeof setTimeout>;
    function publish(data?: Feed) {
      clearTimeout(expiry);
      const now = Date.now();
      const checked = data && guardFeed(data, now);
      set(checked);
      if (checked)
        expiry = setTimeout(
          () => publish(checked),
          Math.max(1, Math.ceil(validUntil(checked) - now)),
        );
    }
    function stop() {
      clearTimeout(poll);
      clearTimeout(expiry);
      pending?.abort();
      pending = undefined;
    }
    async function check() {
      if (document.hidden || !navigator.onLine) return;
      const requestId = new AbortController();
      pending = requestId;
      const timeout = setTimeout(() => requestId.abort(), 2000);
      try {
        const f: Feed = await request(
          capital === undefined ? "feed" : "budget",
          capital === undefined ? undefined : { capital },
          requestId.signal,
        );
        if (pending === requestId) publish(f);
      } catch {
        if (pending === requestId) publish();
      } finally {
        clearTimeout(timeout);
        if (pending === requestId) poll = setTimeout(check, 1000);
      }
    }
    function reset() {
      stop();
      publish();
      void check();
    }
    function offline() {
      stop();
      publish();
    }
    window.addEventListener("offline", offline);
    window.addEventListener("online", reset);
    window.addEventListener("pageshow", reset);
    document.addEventListener("visibilitychange", reset);
    reset();
    return () => {
      stop();
      window.removeEventListener("offline", offline);
      window.removeEventListener("online", reset);
      window.removeEventListener("pageshow", reset);
      document.removeEventListener("visibilitychange", reset);
    };
  }, [capital]);
  return feed;
}
