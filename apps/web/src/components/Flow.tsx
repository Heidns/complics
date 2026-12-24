import { useEffect, useRef, useState } from "react";
import type { SavedAnswer } from "../lib/api.ts";
import { plainSentence } from "../lib/turn.ts";

/** The example the page is showing, as a diagram: the question, the provisions found for it,
 *  and the first sentence of the answer joined to the provision it cites. */
export function Flow({ example }: { example: SavedAnswer }) {
  const root = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState(typeof IntersectionObserver === "undefined");
  useEffect(() => {
    if (!root.current || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting)) return;
        setSeen(true);
        io.disconnect();
      },
      { threshold: 0.4 },
    );
    io.observe(root.current);
    return () => io.disconnect();
  }, []);

  const { passages } = example.sources;
  const first = example.sentences[0];
  const cited = new Set(passages.filter((p) => first?.citations.includes(p.number)).map((p) => p.citation));
  // Two passages can come from one section; the diagram names it once.
  const found = [...new Set(passages.map((p) => p.citation))];
  const middle = found.map((_, i) => ((i + 0.5) / found.length) * 100);

  return (
    <div
      ref={root}
      data-seen={seen ? "" : undefined}
      className="flow grid lg:grid-cols-[minmax(0,1fr)_5rem_minmax(0,1fr)_5rem_minmax(0,1.15fr)]"
    >
      <Heading className="lg:col-start-1" title="You ask" text="In plain words, or by section number." />
      <div className="mt-4 flex items-center lg:col-start-1 lg:row-start-2">
        <p className="w-full rounded-xl border border-line-strong bg-surface px-5 py-4 text-[17px] leading-snug text-ink">
          {example.question}
        </p>
      </div>

      <Lines className="lg:col-start-2" paths={middle.map((y) => ({ from: 50, to: y, strong: false }))} />

      <Heading className="lg:col-start-3" title="It finds the closest law" text="The answer is written only from these." />
      <ol className="mt-4 grid auto-rows-fr lg:col-start-3 lg:row-start-2">
        {found.map((citation) => (
          <li key={citation} className="flex items-center py-1">
            <span
              className={`w-full rounded-lg px-3.5 py-2 text-[15px] leading-snug ${
                cited.has(citation) ? "bg-marker font-medium text-marker-ink" : "text-muted"
              }`}
            >
              {citation}
            </span>
          </li>
        ))}
      </ol>

      <Lines
        late
        className="lg:col-start-4"
        paths={found.flatMap((c, i) => (cited.has(c) ? [{ from: middle[i] ?? 50, to: 50, strong: true }] : []))}
      />

      <Heading
        className="lg:col-start-5"
        title="Every sentence shows its source"
        text="If a citation doesn't check out, the sentence is held back."
      />
      <div className="mt-4 flex items-center lg:col-start-5 lg:row-start-2">
        {first && (
          <div className="w-full rounded-xl border border-line-strong bg-surface px-5 py-4">
            <p className="leading-relaxed text-ink">{plainSentence(first.text)}</p>
            <p className="mt-3 text-sm font-medium text-accent">{[...cited].join("; ")}</p>
          </div>
        )}
      </div>
    </div>
  );
}

function Heading({ title, text, className }: { title: string; text: string; className: string }) {
  return (
    <div className={`${className} lg:row-start-1`}>
      <h3 className="font-semibold text-ink">{title}</h3>
      <p className="text-[15px] leading-snug text-muted">{text}</p>
    </div>
  );
}

/** Curves across the gap between two columns; heights are percentages of the row, so they
 *  meet the evenly spaced list without measuring. On phones, one short upright line. */
function Lines({
  paths,
  className,
  late = false,
}: {
  paths: { from: number; to: number; strong: boolean }[];
  className: string;
  late?: boolean;
}) {
  return (
    <>
      <div aria-hidden="true" className="my-3 ml-6 h-8 w-px bg-line-strong lg:hidden" />
      <svg
        aria-hidden="true"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        data-late={late ? "" : undefined}
        className={`flow-lines mt-4 hidden h-[calc(100%-1rem)] w-full fill-none lg:row-start-2 lg:block ${className}`}
      >
        {paths.map((p, i) => (
          <path
            key={i}
            d={`M0 ${p.from} C50 ${p.from} 50 ${p.to} 100 ${p.to}`}
            vectorEffect="non-scaling-stroke"
            strokeWidth={1.5}
            className={p.strong ? "stroke-accent" : "stroke-line-strong"}
          />
        ))}
      </svg>
    </>
  );
}
