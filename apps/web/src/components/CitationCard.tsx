import { Check, ChevronDown, Copy, ExternalLink } from "lucide-react";
import { useEffect, useRef } from "react";
import type { Passage } from "../lib/api.ts";
import { scrollBehavior } from "../lib/motion.ts";
import { COPY_FAILED, useCopy } from "../lib/useCopy.ts";

interface Props {
  passage: Passage;
  open: boolean;
  onToggle: () => void;
  turnId: string;
  cited: boolean;
}

export function CitationCard({ passage, open, onToggle, turnId, cited }: Props) {
  const ref = useRef<HTMLLIElement>(null);
  const [copyState, copy] = useCopy();
  const bodyId = `${turnId}-passage-${passage.number}`;
  useEffect(() => {
    if (!open) return;
    // Once the previous passage has folded away, so the position is final.
    const t = setTimeout(() => ref.current?.scrollIntoView?.({ block: "start", behavior: scrollBehavior() }), 360);
    return () => clearTimeout(t);
  }, [open]);

  const heading = passage.label.split(" > ").slice(1).at(-1)?.replace(/^(Section|Rule|Schedule) [\w-]+: /, "");
  return (
    <li
      ref={ref}
      className={`scroll-mt-2 rounded-lg transition-colors duration-300 ${open ? "bg-surface" : "hover:bg-line"}`}
    >
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        aria-controls={bodyId}
        className="flex w-full items-start gap-2.5 rounded-lg px-3 py-2.5 text-left"
      >
        <span
          className={`inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded-[5px] text-xs font-semibold ${
            cited ? "bg-accent-fill text-white" : "bg-line text-muted"
          }`}
        >
          {passage.number}
        </span>
        <span className="min-w-0 flex-1 leading-snug">
          <span className="block text-sm font-medium text-ink">{passage.citation}</span>
          {heading && <span className="mt-0.5 block text-[13px] text-dim">{heading}</span>}
        </span>
        <ChevronDown
          aria-hidden="true"
          size={15}
          className={`mt-0.5 shrink-0 text-dim transition-transform duration-300 ease-fluid ${open ? "rotate-180" : ""}`}
        />
      </button>
      <div id={bodyId} aria-hidden={!open} className="fold" data-open={open ? "" : undefined}>
        <div>
          <div className="px-4 pb-4 pt-0.5">
            <p className="whitespace-pre-line font-law text-[15px] leading-[1.65] text-body">{passage.text}</p>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[13px]">
              {passage.source_url && (
                <a
                  href={passage.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 font-medium text-accent underline underline-offset-4 hover:no-underline"
                >
                  Read the official text on India Code
                  <ExternalLink aria-hidden="true" size={12} />
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              )}
              <button
                type="button"
                onClick={() => copy(`${passage.citation}\n\n${passage.text}`)}
                className="inline-flex items-center gap-1.5 rounded-full py-1 font-medium text-muted hover:text-ink"
              >
                {copyState === "copied" ? <Check aria-hidden="true" size={13} /> : <Copy aria-hidden="true" size={13} />}
                <span aria-live="polite">
                  {copyState === "copied" ? "Copied" : copyState === "failed" ? COPY_FAILED : "Copy"}
                </span>
                {copyState === "idle" && <span className="sr-only"> passage {passage.number}</span>}
              </button>
            </div>
          </div>
        </div>
      </div>
    </li>
  );
}
