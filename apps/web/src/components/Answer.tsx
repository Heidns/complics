import { Check, Copy } from "lucide-react";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeSanitize from "rehype-sanitize";
import type { DoneEvent, SentenceEvent, SourcesEvent } from "../lib/api.ts";
import { COPY_FAILED, useCopy } from "../lib/useCopy.ts";
import { ABSTAIN, answerAsText, paragraphs, showsSources, uncitedSections } from "../lib/turn.ts";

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

/** Sentence text without its [n] markers; markers are shown as chips instead. */
function stripMarkers(text: string): string {
  return text.replace(/\s*\[\d+\]/g, "").trim();
}

/** Longer questions are set smaller, so they don't push the answer off the screen. */
const LONG_QUESTION = 180;

interface Props {
  turn: TurnState;
  /** A citation chip was pressed: open passage n of this turn in the sources pane. */
  onCite: (n: number) => void;
  /** Show this turn's passages in the sources pane. */
  onShowSources: () => void;
}

export function Answer({ turn, onCite, onShowSources }: Props) {
  const { done, sources } = turn;
  const streaming = !done && !turn.error;
  const passages = sources?.passages ?? [];
  const byNumber = new Map(passages.map((p) => [p.number, p]));
  const withSources = showsSources(turn);
  const uncited = uncitedSections(turn);
  const [copyState, copy] = useCopy();
  /** The sentence whose citation was pressed last, marked while its passage is open. */
  const [traced, setTraced] = useState<string | null>(null);
  const status = streaming
    ? sources
      ? "Checking the passages and writing a cited answer…"
      : "Searching the Acts…"
    : done?.abstained
      ? "No answer"
      : null;
  return (
    <article
      id={turn.id}
      className="mx-auto max-w-[680px] scroll-mt-8 last:min-h-[calc(100dvh-15rem)]"
      aria-labelledby={`${turn.id}-q`}
    >
      <h2
        id={`${turn.id}-q`}
        className={`animate-rise font-semibold text-ink [overflow-wrap:anywhere] ${
          turn.question.length > LONG_QUESTION
            ? "whitespace-pre-line text-[15px] leading-relaxed"
            : "text-pretty text-lg leading-snug tracking-tight"
        }`}
      >
        {turn.question}
      </h2>

      <div aria-live="polite" aria-busy={streaming} className="mt-3 space-y-3">
        {turn.error && (
          <p role="alert" className="rounded-lg bg-danger/10 px-4 py-3 text-[15px] text-danger">
            {turn.error}
          </p>
        )}
        {status && (
          <p className="flex items-center gap-2.5 text-sm text-muted">
            {streaming && <span aria-hidden="true" className="size-1.5 animate-pulse rounded-full bg-accent" />}
            {status}
          </p>
        )}
        {streaming && turn.sentences.length === 0 && (
          <div aria-hidden="true" className="space-y-2.5 pt-1">
            {["w-full", "w-4/5", "w-11/12", "w-3/5"].map((w) => (
              <div key={w} className={`h-3 animate-pulse rounded bg-line ${w}`} />
            ))}
          </div>
        )}
        {turn.sentences.length > 0 && (
          <div className="space-y-3 text-[15px] leading-[1.7] text-body [&_strong]:font-semibold [&_strong]:text-ink">
            {paragraphs(turn.sentences).map((para, pi) => (
              <p key={pi} data-testid="answer-paragraph" className="animate-rise">
                {para.map((s, i) => {
                  const key = `${pi}-${i}`;
                  const marked = traced === key && turn.openPassage !== null && s.citations.includes(turn.openPassage);
                  return (
                    <span key={i}>
                      <span className={marked ? "marker" : undefined}>
                        <ReactMarkdown
                          rehypePlugins={[rehypeSanitize]}
                          components={{ p: ({ children }) => <>{children}</> }}
                        >
                          {stripMarkers(s.text)}
                        </ReactMarkdown>
                      </span>
                      {s.citations.map((n) => (
                        <button
                          key={n}
                          type="button"
                          onClick={() => {
                            // Another sentence with the same source: move the mark, keep the passage.
                            if (turn.openPassage !== n || marked || traced === null) onCite(n);
                            setTraced(key);
                          }}
                          aria-label={`Source ${n}: ${byNumber.get(n)?.citation ?? ""}`}
                          aria-expanded={turn.openPassage === n}
                          title={byNumber.get(n)?.citation}
                          className="relative mx-0.5 inline-flex h-[18px] min-w-[18px] -translate-y-px items-center justify-center rounded-[5px] bg-marker px-1 align-middle text-[11px] font-semibold leading-none text-marker-ink transition-colors duration-200 after:absolute after:-inset-[3px] hover:bg-accent-fill hover:text-white aria-expanded:bg-accent-fill aria-expanded:text-white"
                        >
                          {n}
                        </button>
                      ))}{" "}
                    </span>
                  );
                })}
              </p>
            ))}
          </div>
        )}
        {done?.abstained && done.abstain_reason && (
          <p
            className={`rounded-lg px-4 py-3 text-[15px] leading-relaxed ${
              done.abstain_reason === "busy" || done.abstain_reason === "provider_error"
                ? "bg-warn/10 text-warn"
                : "bg-sunken text-body"
            }`}
          >
            {ABSTAIN[done.abstain_reason]}
          </p>
        )}
        {done && done.sentences_held > 0 && !done.abstained && (
          <p className="text-[13px] text-muted">
            {done.sentences_held} unsupported {done.sentences_held === 1 ? "sentence" : "sentences"} hidden (no valid
            citation).
          </p>
        )}
        {sources && !sources.dense && done?.abstain_reason !== "busy" && (
          <p className="text-[13px] text-muted">Reduced mode: answered with keyword search only.</p>
        )}
      </div>

      {withSources && (
        <div className="mt-4 flex flex-wrap items-center gap-1.5">
          <button type="button" onClick={onShowSources} className={`${action} border border-line-strong text-ink hover:bg-sunken`}>
            View {passages.length} sources
          </button>
          {done && (
            <button type="button" onClick={() => copy(answerAsText(turn))} className={`${action} text-muted hover:bg-sunken hover:text-ink`}>
              {copyState === "copied" ? <Check aria-hidden="true" size={14} /> : <Copy aria-hidden="true" size={14} />}
              <span aria-live="polite">
                {copyState === "copied" ? "Copied" : copyState === "failed" ? COPY_FAILED : "Copy answer"}
              </span>
            </button>
          )}
        </div>
      )}

      {done && !done.abstained && (
        <div className="mt-5 space-y-1.5 border-t border-line pt-3 text-[13px] leading-relaxed text-dim">
          {withSources && uncited.length > 0 && (
            <p>
              <span className="font-medium text-muted">Also retrieved, not used in this answer:</span>{" "}
              {uncited.join("; ")}. Check them if your situation may fall under them.
            </p>
          )}
          {turn.saved ? (
            <p>Saved answer from the evaluation run, shown instantly. Ask your own question for a live answer.</p>
          ) : (
            <p>
              {(done.total_ms / 1000).toFixed(1)}&nbsp;s · {(done.prompt_tokens + done.completion_tokens).toLocaleString("en-IN")}&nbsp;tokens
              {done.provider ? ` · ${done.provider}` : ""}
            </p>
          )}
        </div>
      )}
    </article>
  );
}

const action =
  "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] font-medium transition-colors duration-200";
