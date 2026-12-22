import { Shield, X } from "lucide-react";
import type { TurnState } from "./Answer.tsx";
import { CitationCard } from "./CitationCard.tsx";

interface Props {
  turn: TurnState;
  onToggle: (n: number) => void;
  onClose: () => void;
}

/** Right-hand pane with the passages behind one answer. An overlay on narrow screens. */
export function SourcesPane({ turn, onToggle, onClose }: Props) {
  const passages = turn.sources?.passages ?? [];
  const cited = new Set(turn.sentences.flatMap((s) => s.citations));
  return (
    <aside
      aria-label="Sources"
      className="fixed inset-y-0 right-0 z-40 flex w-[min(100%,20rem)] shrink-0 flex-col overflow-hidden border-l border-line bg-sunken shadow-2xl lg:static lg:z-auto lg:w-[300px] lg:shadow-none"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-3.5">
        <div>
          <h2 className="text-[11px] font-semibold tracking-wider text-ink-2">SOURCES</h2>
          <p className="mt-0.5 text-[10px] text-dim">
            {passages.length} passages retrieved{cited.size > 0 ? ` · ${cited.size} cited` : ""}
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close sources"
          className="rounded p-1 text-dim hover:text-body focus-visible:outline-2 focus-visible:outline-accent"
        >
          <X aria-hidden="true" size={14} />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-3.5">
        <p className="mb-3.5 flex items-start gap-2 rounded-lg border border-accent/20 bg-accent/5 px-3 py-2.5 text-[11px] leading-relaxed text-muted">
          <Shield aria-hidden="true" size={13} className="mt-px shrink-0 text-accent" />
          These are the passages the model was given for “{turn.question}”. Every sentence in the answer
          cites one of them; green numbers are the ones it cites.
        </p>
        <h3 className="mb-2.5 text-[10px] font-semibold tracking-[0.08em] text-dim">STATUTORY PASSAGES</h3>
        <ol className="space-y-2.5">
          {passages.map((p) => (
            <CitationCard
              key={p.number}
              passage={p}
              turnId={turn.id}
              cited={cited.has(p.number)}
              open={turn.openPassage === p.number}
              onToggle={() => onToggle(p.number)}
            />
          ))}
        </ol>
      </div>
    </aside>
  );
}
