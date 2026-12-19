import { useEffect, useRef } from "react";
import type { Passage } from "../lib/api.ts";

interface Props {
  passage: Passage;
  open: boolean;
  onToggle: () => void;
  turnId: string;
  cited: boolean;
}

export function CitationCard({ passage, open, onToggle, turnId, cited }: Props) {
  const ref = useRef<HTMLLIElement>(null);
  const bodyId = `${turnId}-passage-${passage.number}`;
  useEffect(() => {
    if (open) ref.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [open]);
  return (
    <li
      ref={ref}
      className={`rounded-lg border text-sm transition-colors ${
        open
          ? "border-indigo-400 bg-indigo-50/60 dark:border-indigo-400 dark:bg-indigo-950/40"
          : "border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900"
      }`}
    >
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        aria-controls={bodyId}
        className="flex w-full items-start gap-2 rounded-lg px-3 py-2 text-left focus-visible:outline-2 focus-visible:outline-indigo-500"
      >
        <span
          className={`mt-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded px-1 text-xs font-semibold ${
            cited
              ? "bg-indigo-600 text-white"
              : "bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-100"
          }`}
        >
          {passage.number}
        </span>
        <span className="flex-1">
          <span className="font-medium text-slate-900 dark:text-slate-100">{passage.citation}</span>
          <span className="block text-xs text-slate-600 dark:text-slate-400">
            {passage.label.split(" > ").slice(1).join(" › ")}
          </span>
        </span>
        <span aria-hidden="true" className="text-slate-500 dark:text-slate-400">
          {open ? "−" : "+"}
        </span>
      </button>
      {open && (
        <div id={bodyId} className="border-t border-slate-200 px-3 py-2 dark:border-slate-700">
          <p className="whitespace-pre-line text-slate-800 dark:text-slate-200">{passage.text}</p>
          {passage.source_url && (
            <a
              href={passage.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 inline-block text-indigo-700 underline underline-offset-2 hover:text-indigo-900 dark:text-indigo-300 dark:hover:text-indigo-200"
            >
              Read the official text on India Code
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          )}
        </div>
      )}
    </li>
  );
}
