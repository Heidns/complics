import { Moon, Scale, Sun } from "lucide-react";
import type { Theme } from "../lib/useTheme.ts";

/** The scales mark on the green-to-blue gradient, with the wordmark. */
export function Logo({ size = "md" }: { size?: "sm" | "md" }) {
  const box = size === "sm" ? "size-6 rounded-md" : "size-[30px] rounded-lg";
  return (
    <span className="flex items-center gap-2.5">
      <span aria-hidden="true" className={`brand-gradient flex items-center justify-center ${box}`}>
        <Scale size={size === "sm" ? 13 : 16} color="#fff" />
      </span>
      <span className={`font-serif tracking-tight text-ink-2 ${size === "sm" ? "text-[15px]" : "text-lg"}`}>
        CompliCS
      </span>
    </span>
  );
}

export function ThemeToggle({ theme, onToggle }: { theme: Theme; onToggle: () => void }) {
  const dark = theme === "dark";
  const icon = "absolute transition-all duration-300 ease-[cubic-bezier(0.4,0,0.2,1)]";
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={`Switch to ${dark ? "light" : "dark"} theme`}
      title={`Switch to ${dark ? "light" : "dark"} theme`}
      className="relative flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-[10px] border border-line bg-amber-400/10 transition-colors hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent dark:bg-slate-400/5"
    >
      <Moon
        aria-hidden="true"
        size={16}
        className={`${icon} text-slate-400 ${dark ? "translate-y-0 rotate-0 opacity-100" : "-translate-y-7 -rotate-90 opacity-0"}`}
      />
      <Sun
        aria-hidden="true"
        size={16}
        className={`${icon} text-amber-500 ${dark ? "translate-y-7 rotate-90 opacity-0" : "translate-y-0 rotate-0 opacity-100"}`}
      />
    </button>
  );
}

const SERVER_TEXT = {
  checking: "Connecting to the server…",
  waking: "Waking the server. The free host sleeps when idle, so the first visit can take up to a minute.",
  down: "The server isn't responding. Please try again later.",
} as const;

/** Banner for any server state other than ready. */
export function ServerBanner({ server }: { server: "checking" | "waking" | "ready" | "down" }) {
  if (server === "ready") return null;
  return (
    <p
      role="status"
      className={`rounded-[10px] border px-4 py-3 text-sm ${
        server === "down"
          ? "border-danger/30 bg-danger/5 text-danger"
          : "border-line-strong bg-surface text-muted"
      }`}
    >
      {SERVER_TEXT[server]}
    </p>
  );
}
