import { useEffect, useState } from "react";
import { API_URL } from "./api.ts";

export type ServerState = "checking" | "waking" | "ready" | "down";

/** Pings the server until it answers. Free hosting sleeps when idle and can take up to a
 *  minute to start, so a slow first answer shows a "waking" message.
 *  Uses /version, not /health: ad blockers with EasyPrivacy block onrender.com/health. */
export function useServer(timeoutMs = 90_000, retryMs = 3_000): ServerState {
  const [state, setState] = useState<ServerState>("checking");
  useEffect(() => {
    let stopped = false;
    const started = Date.now();
    const slow = setTimeout(() => {
      if (!stopped) setState((s) => (s === "checking" ? "waking" : s));
    }, 1500);
    async function ping(): Promise<void> {
      while (!stopped) {
        try {
          const resp = await fetch(`${API_URL}/version`);
          if (resp.ok) {
            if (!stopped) setState("ready");
            return;
          }
        } catch {
          /* still asleep or unreachable */
        }
        if (Date.now() - started > timeoutMs) {
          if (!stopped) setState("down");
          return;
        }
        if (!stopped) setState("waking");
        await new Promise((r) => setTimeout(r, retryMs));
      }
    }
    void ping();
    return () => {
      stopped = true;
      clearTimeout(slow);
    };
  }, [timeoutMs, retryMs]);
  return state;
}
