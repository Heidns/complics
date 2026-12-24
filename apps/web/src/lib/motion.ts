import { useEffect, useState, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";
import { matches } from "./format.ts";

const reduced = () => matches("(prefers-reduced-motion: reduce)");

/** Scrolling asked for in code ignores the CSS reduced-motion rule, so ask here. */
export const scrollBehavior = (): ScrollBehavior => (reduced() ? "auto" : "smooth");

/** A media query that re-renders when it changes; false where matchMedia is missing (tests). */
export function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (changed) => {
      const list = window.matchMedia?.(query);
      list?.addEventListener?.("change", changed);
      return () => list?.removeEventListener?.("change", changed);
    },
    () => matches(query),
  );
}

/** Applies a state change inside a view transition where the browser has them, or at
 *  once where it doesn't (and for people who asked for less motion). */
export function withTransition(change: () => void): void {
  if (typeof document.startViewTransition !== "function" || reduced()) {
    change();
    return;
  }
  document.startViewTransition(() => flushSync(change));
}

/** Keeps a pane mounted while it slides shut. */
export function usePresence(open: boolean, ms = 320): boolean {
  const [mounted, setMounted] = useState(open);
  if (open && !mounted) setMounted(true);
  useEffect(() => {
    if (open || !mounted) return;
    const t = setTimeout(() => setMounted(false), reduced() ? 0 : ms);
    return () => clearTimeout(t);
  }, [open, mounted, ms]);
  return open || mounted;
}
