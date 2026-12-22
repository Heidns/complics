import { CheckCheck, ChevronRight, Copy, FileText, MessageSquare, Scale, Shield } from "lucide-react";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeSanitize from "rehype-sanitize";
import type { AbstainReason, DoneEvent, SentenceEvent, SourcesEvent } from "../lib/api.ts";
import { answerAsText, paragraphs, showsSources, uncitedSections } from "../lib/turn.ts";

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
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const t = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(t);
  }, [copied]);
  function copy() {
    void navigator.clipboard?.writeText(answerAsText(turn)).then(() => setCopied(true));
  }
  return (
    <article className="mx-auto max-w-[760px] space-y-5" aria-labelledby={`${turn.id}-q`}>
      {/* The question */}
      <div className="flex animate-fade-in flex-row-reverse gap-3">
        <span
          aria-hidden="true"
          className="flex size-7 shrink-0 items-center justify-center rounded-lg border border-sky/25 bg-sky/10"
        >
          <MessageSquare size={13} className="text-sky" />
        </span>
        <h2
          id={`${turn.id}-q`}
          className="max-w-full rounded-[10px] border border-sky/15 bg-sky/5 px-4 py-3 text-sm font-normal leading-relaxed text-ink-2"
        >
          {turn.question}
        </h2>
      </div>

      {/* The answer */}
      <div className="flex animate-fade-in gap-3">
        <span aria-hidden="true" className="brand-gradient flex size-7 shrink-0 items-center justify-center rounded-full">
          <Scale size={13} color="#fff" />
        </span>
        <div className="min-w-0 flex-1 rounded-xl border border-line bg-surface px-5 py-[18px]">
          <div className="mb-3 flex items-center gap-1.5 border-b border-line pb-2.5">
            {streaming ? (
              <span
                aria-hidden="true"
                className="size-2 animate-spin rounded-full border-[1.5px] border-accent border-t-transparent"
              />
            ) : (
              <Shield aria-hidden="true" size={11} className="text-accent" />
            )}
            <span className="text-[10px] font-semibold tracking-wider text-accent">
              {done?.abstained ? "NO ANSWER" : turn.saved ? "SAVED EXAMPLE ANSWER" : "CITED ANSWER"}
            </span>
            {withSources && (
              <span className="ml-auto text-[10px] text-dim">{passages.length} passages retrieved</span>
            )}
          </div>

          <div aria-live="polite" aria-busy={streaming} className="space-y-3">
            {turn.error && (
              <p role="alert" className="rounded-lg border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
                {turn.error}
              </p>
            )}
            {streaming && turn.sentences.length === 0 && (
              <div>
                <p className="mb-3 text-[11px] text-accent">
                  {sources ? "Checking the passages and writing a cited answer…" : "Searching the Acts…"}
                </p>
                <div aria-hidden="true" className="space-y-2">
                  {["w-full", "w-4/5", "w-11/12", "w-3/5"].map((w, i) => (
                    <div
                      key={w}
                      className={`h-3 animate-pulse rounded bg-line ${w} ${["", "[animation-delay:0.1s]", "[animation-delay:0.2s]", "[animation-delay:0.3s]"][i]}`}
                    />
                  ))}
                </div>
              </div>
            )}
            {turn.sentences.length > 0 && (
              <div className="space-y-3 text-[14.5px] leading-7 text-body [&_strong]:font-semibold [&_strong]:text-ink-2">
                {paragraphs(turn.sentences).map((para, pi) => (
                  <p key={pi} data-testid="answer-paragraph">
                    {para.map((s, i) => (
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
                            onClick={() => onCite(n)}
                            aria-label={`Source ${n}: ${byNumber.get(n)?.citation ?? ""}`}
                            aria-expanded={turn.openPassage === n}
                            className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-0.5 items-center justify-center rounded bg-accent-fill px-1 align-middle text-xs font-semibold text-white hover:bg-accent-fill-hover focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent"
                          >
                            {n}
                          </button>
                        ))}{" "}
                      </span>
                    ))}
                  </p>
                ))}
              </div>
            )}
            {done?.abstained && done.abstain_reason && (
              <p
                className={`rounded-lg border px-4 py-3 text-sm ${
                  done.abstain_reason === "busy" || done.abstain_reason === "provider_error"
                    ? "border-warn/30 bg-warn/5 text-warn"
                    : "border-line-strong bg-sunken text-body"
                }`}
              >
                {ABSTAIN[done.abstain_reason]}
              </p>
            )}
            {done && done.sentences_held > 0 && !done.abstained && (
              <p className="text-xs text-dim">
                {done.sentences_held} unsupported {done.sentences_held === 1 ? "sentence" : "sentences"} hidden
                (no valid citation).
              </p>
            )}
            {sources && !sources.dense && done?.abstain_reason !== "busy" && (
              <p className="text-xs text-dim">Reduced mode: answered with keyword search only.</p>
            )}
            {done && !done.abstained && withSources && uncited.length > 0 && (
              <p className="text-xs leading-relaxed text-dim">
                <span className="font-medium text-muted">Also retrieved, not used in this answer:</span>{" "}
                {uncited.join("; ")}. Check them if your situation may fall under them.
              </p>
            )}
          </div>

          {withSources && (
            <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onShowSources}
              className="inline-flex items-center gap-1.5 rounded-md border border-sky/20 bg-sky/5 px-3 py-1 text-[11.5px] text-sky transition hover:bg-sky/10 focus-visible:outline-2 focus-visible:outline-sky"
            >
              <FileText aria-hidden="true" size={11} /> View {passages.length} sources{" "}
              <ChevronRight aria-hidden="true" size={10} />
            </button>
            {done && (
              <button
                type="button"
                onClick={copy}
                className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1 text-[11.5px] transition focus-visible:outline-2 focus-visible:outline-accent ${
                  copied ? "border-accent/30 bg-accent/10 text-accent" : "border-line-strong text-muted hover:text-body"
                }`}
              >
                {copied ? <CheckCheck aria-hidden="true" size={11} /> : <Copy aria-hidden="true" size={11} />}
                {copied ? "Copied" : "Copy answer"}
              </button>
            )}
            </div>
          )}

          {turn.saved && (
            <p className="mt-3 text-[11px] text-dim">
              Saved answer from the evaluation run, shown instantly. Ask your own question for a live answer.
            </p>
          )}
          {done && !done.abstained && !turn.saved && (
            <p className="mt-3 text-[11px] text-dim">
              {(done.total_ms / 1000).toFixed(1)} s · {done.prompt_tokens + done.completion_tokens} tokens
              {done.provider ? ` · ${done.provider}` : ""}
            </p>
          )}
        </div>
      </div>
    </article>
  );
}
