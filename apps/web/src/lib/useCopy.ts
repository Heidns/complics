import { useEffect, useState } from "react";

export type CopyState = "idle" | "copied" | "failed";

/** Copies text and reports for two seconds how it went. */
export function useCopy(): [CopyState, (text: string) => void] {
  const [state, setState] = useState<CopyState>("idle");
  useEffect(() => {
    if (state === "idle") return;
    const t = setTimeout(() => setState("idle"), 2000);
    return () => clearTimeout(t);
  }, [state]);
  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed"); // no permission, or not a secure page
    }
  }
  return [state, (text) => void copy(text)];
}

export const COPY_FAILED = "Couldn't copy. Select the text instead.";
