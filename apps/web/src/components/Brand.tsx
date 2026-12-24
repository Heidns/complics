import { Moon, Scale, Sun } from "lucide-react";
import type { ServerState } from "../lib/useServer.ts";
import type { Theme } from "../lib/useTheme.ts";

/** The scales mark with the wordmark. */
export function Logo() {
  return (
    <span className="vt-brand flex items-center gap-2">
      <Scale aria-hidden="true" size={19} strokeWidth={1.75} className="text-accent" />
      <span translate="no" className="text-base font-semibold tracking-tight text-ink">
        CompliCS
      </span>
    </span>
  );
}

export function ThemeToggle({
  theme,
  onToggle,
}: {
  theme: Theme;
  onToggle: () => void;
}) {
  const dark = theme === "dark";
  const icon = "absolute transition duration-500 ease-fluid";
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={`Switch to ${dark ? "light" : "dark"} theme`}
      title={`Switch to ${dark ? "light" : "dark"} theme`}
      className="relative flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-lg text-muted transition-colors hover:bg-line hover:text-ink"
    >
      <Moon
        aria-hidden="true"
        size={16}
        className={`${icon} ${dark ? "" : "-translate-y-8 -rotate-90 opacity-0"}`}
      />
      <Sun aria-hidden="true" size={16} className={`${icon} ${dark ? "translate-y-8 rotate-90 opacity-0" : ""}`} />
    </button>
  );
}

const SERVER_TEXT = {
  checking: "Connecting to the server…",
  waking:
    "Waking the server. The free host sleeps when idle, so the first visit can take up to a minute. The example questions work now.",
  down: "The server isn't responding. Please try again later. The example questions still work.",
} as const;

/** Notice for any server state other than ready. */
export function ServerBanner({ server }: { server: ServerState }) {
  if (server === "ready") return null;
  const tone = server === "down" ? "text-danger" : "text-muted";
  const dot = server === "down" ? "bg-danger" : "bg-warn";
  return (
    <p role="status" className={`flex items-start gap-2 text-[13px] leading-relaxed ${tone}`}>
      <span
        aria-hidden="true"
        className={`mt-[7px] size-1.5 shrink-0 rounded-full ${dot} ${server === "down" ? "" : "animate-pulse"}`}
      />
      {SERVER_TEXT[server]}
    </p>
  );
}
