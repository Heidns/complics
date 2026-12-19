import ReactMarkdown from "react-markdown";
import rehypeSanitize from "rehype-sanitize";
import type { AbstainReason, DoneEvent, SentenceEvent, SourcesEvent } from "../lib/api.ts";
import { CitationCard } from "./CitationCard.tsx";

export interface TurnState {
  id: string;
  question: string;
  sources?: SourcesEvent;
  sentences: SentenceEvent[];
  done?: DoneEvent;
  error?: string;
  openPassage: number | null;
  /** Answer loaded from the saved example file rather than streamed live. */
  saved?: boolean;
}

const ABSTAIN: Record<AbstainReason, string> = {
  low_retrieval_score:
    "I couldn't find this in the Companies Act, 2013, the LLP Act, 2008 or the Directors' Rules, 2014, so I won't guess.",
  insufficient_context:
    "The passages I found don't answer this question, so I won't guess. Try naming the section or rephrasing.",
  unsupported_answer:
    "The draft answer wasn't supported by the cited passages, so it was withheld.",
  provider_error: "The answer service is unavailable right now. Please try again in a minute.",
  busy: "CompliCS has reached today's free limit for new questions. Please try again tomorrow, or pick one of the example questions.",
};

/** Sentence text without its [n] markers; markers are shown as chips instead. */
function stripMarkers(text: string): string {
  return text.replace(/\s*\[\d+\]/g, "").trim();
}

interface Props {
  turn: TurnState;
  onOpen: (turnId: string, n: number | null) => void;
}

export function Answer({ turn, onOpen }: Props) {
  const { done, sources } = turn;
  const streaming = !done && !turn.error;
  const cited = new Set(turn.sentences.flatMap((s) => s.citations));
  const passages = sources?.passages ?? [];
  const byNumber = new Map(passages.map((p) => [p.number, p]));
  return (
    <article className="space-y-4" aria-labelledby={`${turn.id}-q`}>
      <h2
        id={`${turn.id}-q`}
        className="rounded-lg bg-slate-100 px-4 py-3 text-base font-medium text-slate-900 dark:bg-slate-800 dark:text-slate-100"
      >
        {turn.question}
      </h2>

      <div aria-live="polite" aria-busy={streaming} className="space-y-3">
        {turn.error && (
          <p role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-red-900 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200">
            {turn.error}
          </p>
        )}
        {streaming && turn.sentences.length === 0 && (
          <p className="text-slate-600 dark:text-slate-400">
            {sources ? "Checking the passages and writing a cited answer…" : "Searching the Acts…"}
          </p>
        )}
        {turn.sentences.length > 0 && (
          <div className="leading-7 text-slate-900 dark:text-slate-100">
            {turn.sentences.map((s, i) => (
              <span key={i}>
                <ReactMarkdown
                  rehypePlugins={[rehypeSanitize]}
                  components={{ p: ({ children }) => <>{children}</> }}
                >
                  {stripMarkers(s.text)}
                </ReactMarkdown>
                {s.citations.map((n) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => onOpen(turn.id, turn.openPassage === n ? null : n)}
                    aria-label={`Source ${n}: ${byNumber.get(n)?.citation ?? ""}`}
                    aria-expanded={turn.openPassage === n}
                    className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-0.5 items-center justify-center rounded bg-indigo-600 px-1 align-middle text-xs font-semibold text-white hover:bg-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-indigo-500"
                  >
                    {n}
                  </button>
                ))}{" "}
              </span>
            ))}
          </div>
        )}
        {done?.abstained && done.abstain_reason && (
          <p
            className={`rounded-lg border px-4 py-3 ${
              done.abstain_reason === "busy" || done.abstain_reason === "provider_error"
                ? "border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100"
                : "border-slate-300 bg-slate-50 text-slate-800 dark:border-slate-600 dark:bg-slate-800/60 dark:text-slate-200"
            }`}
          >
            {ABSTAIN[done.abstain_reason]}
          </p>
        )}
        {done && done.sentences_held > 0 && !done.abstained && (
          <p className="text-sm text-slate-600 dark:text-slate-400">
            {done.sentences_held} unsupported {done.sentences_held === 1 ? "sentence" : "sentences"} hidden
            (no valid citation).
          </p>
        )}
        {sources && !sources.dense && done?.abstain_reason !== "busy" && (
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Reduced mode: answered with keyword search only.
          </p>
        )}
      </div>

      {passages.length > 0 && (
        <section aria-label="Sources">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
            Sources
          </h3>
          <ol className="space-y-2">
            {passages.map((p) => (
              <CitationCard
                key={p.number}
                passage={p}
                turnId={turn.id}
                cited={cited.has(p.number)}
                open={turn.openPassage === p.number}
                onToggle={() => onOpen(turn.id, turn.openPassage === p.number ? null : p.number)}
              />
            ))}
          </ol>
        </section>
      )}

      {turn.saved && (
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Saved answer from the evaluation run, shown instantly. Ask your own question for a live answer.
        </p>
      )}
      {done && !done.abstained && !turn.saved && (
        <p className="text-xs text-slate-600 dark:text-slate-400">
          {(done.total_ms / 1000).toFixed(1)} s · {done.prompt_tokens + done.completion_tokens} tokens
          {done.provider ? ` · ${done.provider}` : ""}
        </p>
      )}
    </article>
  );
}
