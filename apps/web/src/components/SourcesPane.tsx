import { X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { TurnState } from "./Answer.tsx";
import { CitationCard } from "./CitationCard.tsx";

interface Props {
  turn: TurnState;
  onToggle: (n: number) => void;
  onClose: () => void;
  /** Covers the chat (narrow screens) rather than sitting beside it. */
  overlay?: boolean;
  /** Sliding shut: still drawn, but out of reach. */
  closing?: boolean;
}

/** Right-hand pane with the passages behind one answer. An overlay on narrow screens. */
export function SourcesPane({ turn, onToggle, onClose, overlay = false, closing = false }: Props) {
  const pane = useRef<HTMLElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const opener = useRef<Element | null>(null);
  const startsAsOverlay = useRef(overlay);

  // An overlay takes the focus; closing the pane hands it back to where it came from.
  useEffect(() => {
    opener.current = document.activeElement;
    if (startsAsOverlay.current) closeButton.current?.focus();
  }, []);
  useEffect(() => {
    if (!closing) return;
    const active = document.activeElement;
    const lost = !active || active === document.body || pane.current?.contains(active);
    if (lost && opener.current instanceof HTMLElement) opener.current.focus({ preventScroll: true });
  }, [closing]);

  const passages = turn.sources?.passages ?? [];
  const cited = new Set(turn.sentences.flatMap((s) => s.citations));
  return (
    <aside
      ref={pane}
      aria-label="Sources"
      inert={closing}
      data-closing={closing ? "" : undefined}
      className="pane fixed inset-y-0 right-0 z-40 shrink-0 bg-sunken shadow-2xl [--pane:min(100vw,24rem)] lg:static lg:z-auto lg:shadow-none lg:[--pane:21rem] xl:[--pane:23rem]"
    >
      <div className="flex h-full w-(--pane) flex-col">
        <div className="flex items-start justify-between gap-3 px-5 pb-2 pt-4">
          <div>
            <h2 className="text-[15px] font-semibold text-ink">Sources</h2>
            <p className="mt-0.5 text-[13px] text-dim">
              {passages.length} passages retrieved{cited.size > 0 ? ` · ${cited.size} cited` : ""}
            </p>
          </div>
          <button
            ref={closeButton}
            type="button"
            onClick={onClose}
            aria-label="Close sources"
            className="-mr-2 flex size-9 items-center justify-center rounded-lg text-muted transition-colors hover:bg-line hover:text-ink"
          >
            <X aria-hidden="true" size={16} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto overscroll-contain px-2 pb-5">
          <p className="mb-2 px-3 text-[13px] leading-relaxed text-muted">
            The model was given only these passages. The answer cites the ones with blue numbers.
          </p>
          <ol className="space-y-1">
            {passages.map((p) => (
              <CitationCard
                key={`${turn.id}-${p.number}`}
                passage={p}
                turnId={turn.id}
                cited={cited.has(p.number)}
                open={turn.openPassage === p.number}
                onToggle={() => onToggle(p.number)}
              />
            ))}
          </ol>
        </div>
      </div>
    </aside>
  );
}
