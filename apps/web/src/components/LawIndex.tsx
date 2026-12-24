import { useEffect, useEffectEvent, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { matches } from "../lib/format.ts";
import { createField, type Field } from "../lib/lawField.ts";
import { questionFor, type LawEntry } from "../lib/lawIndex.ts";
import type { Theme } from "../lib/useTheme.ts";

interface Props {
  entries: LawEntry[];
  /** Id of the chosen section. */
  pinned: string | undefined;
  /** Section id → saved example question that cites it. */
  examples: Map<string, string>;
  theme: Theme;
  onPin: (id: string) => void;
  /** Take a question about a section to the workspace, not sent yet. */
  onDraft: (question: string) => void;
  onOpenExample: (question: string) => void;
}

/** Every section of the three texts as one line each. Move over it to read titles, press to
 *  keep one; the arrow keys do the same. */
export function LawIndex({ entries, pinned, examples, theme, onPin, onDraft, onOpenExample }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const field = useRef<Field | null>(null);
  const [over, setOver] = useState<number | null>(null);
  const found = entries.findIndex((e) => e.id === pinned);
  const pin = found < 0 ? 0 : found;

  const sync = useEffectEvent(() => {
    field.current?.set({
      pinned: pin,
      marked: new Set(entries.flatMap((e, i) => (examples.has(e.id) ? [i] : []))),
    });
  });
  useEffect(() => {
    if (!canvas.current || entries.length === 0 || typeof ResizeObserver === "undefined") return;
    field.current = createField(canvas.current, entries, matches("(prefers-reduced-motion: reduce)"));
    sync();
    return () => {
      field.current?.destroy();
      field.current = null;
    };
  }, [entries]);
  useEffect(() => sync(), [pin, examples]);
  useEffect(() => field.current?.recolor(), [theme]);

  const shown = entries[over ?? pin];
  if (!shown) return <div className="h-[330px]" aria-hidden="true" />;
  const example = examples.get(shown.id);

  function at(e: PointerEvent) {
    const box = e.currentTarget.getBoundingClientRect();
    return { x: e.clientX - box.left, y: e.clientY - box.top };
  }
  function move(e: PointerEvent) {
    const p = at(e);
    field.current?.point(p);
    setOver(field.current?.hit(p.x, p.y) ?? null);
  }
  function leave() {
    field.current?.point(null);
    setOver(null);
  }
  function choose(i: number) {
    const entry = entries[Math.min(entries.length - 1, Math.max(0, i))];
    if (entry) onPin(entry.id);
  }
  function onKey(e: KeyboardEvent) {
    const to: Record<string, number> = {
      ArrowRight: pin + 1,
      ArrowUp: pin + 1,
      ArrowLeft: pin - 1,
      ArrowDown: pin - 1,
      PageUp: pin + 20,
      PageDown: pin - 20,
      Home: 0,
      End: entries.length - 1,
    };
    const next = to[e.key];
    if (next === undefined) return;
    e.preventDefault();
    setOver(null);
    choose(next);
  }

  return (
    <div>
      <div
        role="slider"
        tabIndex={0}
        aria-label="Browse every section"
        aria-valuemin={1}
        aria-valuemax={entries.length}
        aria-valuenow={pin + 1}
        aria-valuetext={`${entries[pin]?.name ?? ""}: ${entries[pin]?.title ?? ""}`}
        onKeyDown={onKey}
        onPointerMove={move}
        onPointerDown={move}
        onPointerLeave={leave}
        onPointerCancel={leave}
        onClick={(e) => {
          const box = e.currentTarget.getBoundingClientRect();
          const i = field.current?.hit(e.clientX - box.left, e.clientY - box.top);
          if (i !== undefined) choose(i);
        }}
        className="cursor-crosshair touch-pan-y rounded-lg outline-offset-8"
      >
        <canvas ref={canvas} aria-hidden="true" className="block h-[232px] w-full sm:h-[190px]" />
      </div>
      <div className="mt-5 flex min-h-[6.5rem] flex-wrap items-start justify-between gap-x-10 gap-y-3 sm:min-h-[4.5rem]">
        <p className="min-w-0 max-w-[62ch]">
          <span className="text-sm font-medium text-accent">{shown.name}</span>
          <span className="mt-0.5 line-clamp-2 font-law text-xl leading-snug text-ink">{shown.title}</span>
        </p>
        <button
          type="button"
          onClick={() => (example ? onOpenExample(example) : onDraft(questionFor(shown)))}
          className="rounded-lg border border-line-strong px-3.5 py-2 text-sm font-medium text-ink transition-colors hover:border-accent hover:text-accent"
        >
          {example ? "Read the example answer" : `Ask about ${shown.name}`}
        </button>
      </div>
    </div>
  );
}
