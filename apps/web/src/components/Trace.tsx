import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Passage, SavedAnswer } from "../lib/api.ts";
import { scrollBehavior } from "../lib/motion.ts";
import { closestClause } from "../lib/trace.ts";
import { plainSentence } from "../lib/turn.ts";

interface Props {
  answers: SavedAnswer[];
  selected: number;
  onSelect: (i: number) => void;
  /** Open the selected example in the workspace. */
  onOpen: (question: string) => void;
}

/** "Companies Act, 2013, Section 165" → "Section 165". */
const shortName = (citation: string) => citation.split(", ").slice(2).join(", ") || citation;

/** A saved answer on the left, the statute it cites on the right. Choosing a sentence
 *  marks the closest clause and draws a line to it. */
export function Trace({ answers, selected, onSelect, onOpen }: Props) {
  const answer = answers[selected] ?? answers[0];
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const line = useRef<SVGPathElement>(null);
  const sentence = answer?.sentences[active] ?? answer?.sentences[0];
  const passage = answer?.sources.passages.find((p) => p.number === sentence?.citations[0]);
  const span = sentence && passage ? closestClause(sentence.text, passage.text) : null;

  // Bring the clause into view inside the sheet (never scrolls the page).
  useLayoutEffect(() => {
    const box = sheet.current;
    if (!box) return;
    const mark = box.querySelector<HTMLElement>("mark");
    const top = mark ? mark.offsetTop - Math.max(24, (box.clientHeight - mark.offsetHeight) / 2) : 0;
    box.scrollTo?.({ top, behavior: scrollBehavior() });
  }, [passage, span?.start]);

  // The line follows both ends while the sheet scrolls or the page changes size.
  useEffect(() => {
    const area = root.current;
    const box = sheet.current;
    if (!area || !box) return;
    function draw() {
      if (!area || !box || !line.current) return;
      const from = area.querySelector("[data-active] [data-end]")?.getBoundingClientRect();
      const to = box.querySelector("mark")?.getClientRects()[0];
      const frame = box.getBoundingClientRect();
      if (!from || !to || frame.width === 0) {
        line.current.setAttribute("d", "");
        return;
      }
      const o = area.getBoundingClientRect();
      const x1 = from.right - o.left + 6;
      const y1 = from.top + from.height / 2 - o.top;
      const x2 = to.left - o.left;
      const y2 = Math.min(Math.max(to.top + to.height / 2, frame.top + 12), frame.bottom - 12) - o.top;
      const bend = Math.max(40, (x2 - x1) * 0.5);
      line.current.setAttribute("d", `M${x1} ${y1} C${x1 + bend} ${y1} ${x2 - bend} ${y2} ${x2} ${y2}`);
    }
    draw();
    box.addEventListener("scroll", draw, { passive: true });
    const resize = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(draw);
    resize?.observe(area);
    void document.fonts?.ready.then(draw);
    return () => {
      box.removeEventListener("scroll", draw);
      resize?.disconnect();
    };
  }, [passage, span?.start, active, selected]);

  if (!answer || !sentence) return <TraceSkeleton />;

  return (
    <div ref={root} className="relative">
      <div role="group" aria-label="Choose an example" className="-mx-5 flex gap-1 overflow-x-auto px-5 py-1 [scrollbar-width:none] sm:-mx-3 sm:flex-wrap sm:px-0">
        {answers.map((a, i) => {
          const first = a.sources.passages.find((p) => p.number === a.sentences[0]?.citations[0]);
          return (
            <button
              key={a.question}
              type="button"
              aria-pressed={i === selected}
              title={a.question}
              onClick={() => {
                onSelect(i);
                setActive(0);
              }}
              className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors duration-200 ${
                i === selected ? "bg-marker text-marker-ink" : "text-muted hover:bg-sunken hover:text-ink"
              }`}
            >
              {first ? shortName(first.citation) : `Example ${i + 1}`}
            </button>
          );
        })}
      </div>

      <div className="mt-6 grid gap-x-20 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] xl:gap-x-28">
        <div key={answer.question} className="animate-rise">
          <h2 className="text-pretty text-lg font-semibold leading-snug tracking-tight text-ink">
            {answer.question}
          </h2>
          <p className="mt-1 text-sm text-dim">
            Saved answer. Choose a sentence to see the words it rests on.
          </p>
          <ol className="mt-4 space-y-0.5">
            {answer.sentences.map((s, i) => {
              const on = i === active;
              return (
                <li key={i} data-active={on ? "" : undefined}>
                  <button
                    type="button"
                    aria-pressed={on}
                    onClick={() => setActive(i)}
                    className="-mx-3 block w-[calc(100%+1.5rem)] rounded-lg px-3 py-2 text-left text-base leading-[1.65] text-body transition-colors duration-200 hover:bg-sunken"
                  >
                    <span data-end={on ? "" : undefined} className={on ? "marker" : undefined}>
                      {plainSentence(s.text)}
                    </span>
                  </button>
                  {on && passage && (
                    <blockquote className="mb-3 mt-2 animate-rise rounded-xl bg-sunken px-4 py-3.5 lg:hidden">
                      <p className="text-sm font-semibold text-ink">{passage.citation}</p>
                      <p className="mt-2 font-law text-base leading-relaxed text-body">
                        {span ? (
                          <mark className="marker">{passage.text.slice(span.start, span.end)}</mark>
                        ) : (
                          "No single clause matches this sentence closely. Open the example to read the whole passage."
                        )}
                      </p>
                    </blockquote>
                  )}
                </li>
              );
            })}
          </ol>
          <button
            type="button"
            onClick={() => onOpen(answer.question)}
            className="mt-4 rounded-lg border border-line-strong px-3.5 py-2 text-sm font-medium text-ink transition-colors hover:border-accent hover:text-accent"
          >
            See all {answer.sources.passages.length} passages
          </button>
        </div>

        {/* The sheet of statute */}
        <div className="hidden lg:block">
          {passage && <Sheet passage={passage} span={span} scroller={sheet} />}
        </div>
      </div>

      <svg aria-hidden="true" className="pointer-events-none absolute inset-0 hidden size-full overflow-visible lg:block">
        <path
          key={`${selected}-${active}`}
          ref={line}
          pathLength={1}
          className="thread fill-none stroke-accent"
          strokeWidth={1.5}
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
}

function Sheet({
  passage,
  span,
  scroller,
}: {
  passage: Passage;
  span: { start: number; end: number } | null;
  scroller: React.RefObject<HTMLDivElement | null>;
}) {
  const heading = passage.label.split(" > ").at(-1) ?? "";
  return (
    <div className="flex h-[440px] flex-col overflow-hidden rounded-xl border border-line bg-surface">
      <div className="px-8 pb-3 pt-6">
        <p className="text-[15px] font-semibold leading-snug text-ink">{heading}</p>
        <p className="mt-0.5 text-[13px] text-dim">{passage.citation.split(", ").slice(0, 2).join(", ")}</p>
      </div>
      <div
        ref={scroller}
        role="region"
        aria-label={`Text of ${passage.citation}`}
        tabIndex={0}
        className="relative flex-1 overflow-y-auto px-8 pb-8 -outline-offset-4"
      >
        <p className="whitespace-pre-line font-law text-base leading-[1.7] text-body">
          {span ? (
            <>
              {passage.text.slice(0, span.start)}
              <mark key={`${passage.chunk_id}-${span.start}`} className="marker">
                {passage.text.slice(span.start, span.end)}
              </mark>
              {passage.text.slice(span.end)}
            </>
          ) : (
            passage.text
          )}
        </p>
      </div>
      <p className="border-t border-line px-8 py-2.5 text-[13px] text-dim">
        {span ? "Marked: the closest wording, matched in your browser." : "No single clause matches this sentence closely."}
      </p>
    </div>
  );
}

function TraceSkeleton() {
  return (
    <div aria-hidden="true" className="grid gap-20 lg:grid-cols-2">
      <div className="space-y-4 pt-4">
        {["w-4/5", "w-full", "w-11/12", "w-3/5"].map((w) => (
          <div key={w} className={`h-5 animate-pulse rounded bg-line ${w}`} />
        ))}
      </div>
      <div className="hidden h-[440px] animate-pulse rounded-xl bg-line lg:block" />
    </div>
  );
}
