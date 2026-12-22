import { CheckCheck, ChevronDown, Copy, ExternalLink, Hash } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Passage } from "../lib/api.ts";

interface Props {
  passage: Passage;
  open: boolean;
  onToggle: () => void;
  turnId: string;
  cited: boolean;
}

const PREVIEW_CHARS = 160;

export function CitationCard({ passage, open, onToggle, turnId, cited }: Props) {
  const ref = useRef<HTMLLIElement>(null);
  const [copied, setCopied] = useState(false);
  const bodyId = `${turnId}-passage-${passage.number}`;
  useEffect(() => {
    if (open) ref.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [open]);
  useEffect(() => {
    if (!copied) return;
    const t = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(t);
  }, [copied]);

  function copy() {
    void navigator.clipboard?.writeText(`${passage.citation}\n\n${passage.text}`).then(() => setCopied(true));
  }

  const path = passage.label.split(" > ").slice(1).join(" › ");
  const preview =
    passage.text.length > PREVIEW_CHARS ? `${passage.text.slice(0, PREVIEW_CHARS).trimEnd()}…` : passage.text;
  return (
    <li
      ref={ref}
      className={`rounded-[10px] border text-sm transition-colors ${
        open ? "border-accent/40 bg-accent/5" : "border-line-strong bg-surface"
      }`}
    >
      <div className="flex items-start gap-1 px-3.5 pt-3">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={open}
          aria-controls={bodyId}
          className="flex min-w-0 flex-1 items-start gap-2 rounded text-left focus-visible:outline-2 focus-visible:outline-accent"
        >
          <span
            className={`mt-0.5 inline-flex size-5 shrink-0 items-center justify-center rounded text-[10px] font-bold ${
              cited ? "bg-accent-fill text-white" : "bg-slate-400/15 text-muted"
            }`}
          >
            {passage.number}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block text-xs font-semibold text-ink-2">{passage.citation}</span>
            {path && (
              <span className="mt-0.5 flex items-start gap-1 text-[11px] text-dim">
                <Hash aria-hidden="true" size={9} className="mt-[3px] shrink-0" />
                <span>{path}</span>
              </span>
            )}
          </span>
          <ChevronDown
            aria-hidden="true"
            size={14}
            className={`mt-0.5 shrink-0 text-dim transition-transform ${open ? "rotate-180" : ""}`}
          />
        </button>
        <button
          type="button"
          onClick={copy}
          aria-label={copied ? `Passage ${passage.number} copied` : `Copy passage ${passage.number}`}
          className={`shrink-0 rounded p-1 focus-visible:outline-2 focus-visible:outline-accent ${copied ? "text-accent" : "text-dim hover:text-body"}`}
        >
          {copied ? <CheckCheck aria-hidden="true" size={13} /> : <Copy aria-hidden="true" size={13} />}
        </button>
      </div>
      <div id={bodyId} className="mx-3.5 mt-2 border-t border-line pb-3 pt-2">
        {open ? (
          <>
            <p className="whitespace-pre-line font-passage text-[13px] leading-relaxed text-body">{passage.text}</p>
            {passage.source_url && (
              <a
                href={passage.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 inline-flex items-center gap-1 text-xs text-accent underline underline-offset-2 hover:opacity-80"
              >
                Read the official text on India Code
                <ExternalLink aria-hidden="true" size={11} />
                <span className="sr-only"> (opens in a new tab)</span>
              </a>
            )}
          </>
        ) : (
          <p className="font-passage text-[11.5px] leading-relaxed text-dim">“{preview}”</p>
        )}
      </div>
    </li>
  );
}
