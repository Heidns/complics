import type { TurnState } from "../components/Answer.tsx";
import type { AbstainReason, SavedAnswer, SentenceEvent } from "./api.ts";

/** What the reader is told when there is no answer. */
export const ABSTAIN: Record<AbstainReason, string> = {
  low_retrieval_score:
    "This one may belong to a different area of law. Have a company or LLP question? Ask away.",
  insufficient_context:
    "This one may need a little more detail. Try naming the section, the form or the type of company.",
  unsupported_answer: "The draft answer wasn't supported by the cited passages, so it was withheld.",
  provider_error: "The answer service is unavailable right now. Please try again in a minute.",
  busy: "CompliCS has reached today's free limit for new questions. Please try again tomorrow, or pick one of the example questions.",
};

/** A saved example as a finished turn. */
export function savedTurn(id: string, a: SavedAnswer): TurnState {
  return {
    id,
    question: a.question,
    sources: a.sources,
    sentences: a.sentences,
    done: a.done,
    openPassage: null,
    saved: true,
  };
}

/** Sentence text without its [n] markers or Markdown emphasis. */
export function plainSentence(text: string): string {
  return text
    .replace(/\s*\[\d+\]/g, "")
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/(^|[^*])\*(?!\s)(.+?)\*/g, "$1$2")
    .trim();
}

/** Most sentences in one paragraph, so a one-source answer is not a wall of text. */
export const MAX_PARAGRAPH = 3;

/** Groups an answer's sentences into paragraphs for reading. A new paragraph starts
 *  when a sentence cites none of the sources the current paragraph cites (the answer
 *  moved on to another provision), or when the paragraph is full. Display only: the
 *  sentences and their citations are unchanged. Depends only on earlier sentences, so
 *  paragraphs stay put while an answer streams in. */
export function paragraphs(sentences: SentenceEvent[]): SentenceEvent[][] {
  const out: SentenceEvent[][] = [];
  let cited = new Set<number>();
  for (const s of sentences) {
    const current = out.at(-1);
    const sameSource = s.citations.length === 0 || s.citations.some((n) => cited.has(n));
    if (current && sameSource && current.length < MAX_PARAGRAPH) {
      current.push(s);
      s.citations.forEach((n) => cited.add(n));
    } else {
      out.push([s]);
      cited = new Set(s.citations);
    }
  }
  return out;
}

/** Sections that were retrieved and given to the model but that the answer does not
 *  cite: shown under the answer so a reader can see what it may have left out. */
export function uncitedSections(turn: TurnState): string[] {
  const passages = turn.sources?.passages ?? [];
  const cited = new Set(turn.sentences.flatMap((s) => s.citations));
  const citedNames = new Set(passages.filter((p) => cited.has(p.number)).map((p) => p.citation));
  const out: string[] = [];
  for (const p of passages) {
    if (!cited.has(p.number) && !citedNames.has(p.citation) && !out.includes(p.citation)) out.push(p.citation);
  }
  return out;
}

/** Sources are shown only behind a real answer: at least one cited sentence and no
 *  abstention. An abstained answer's passages were judged not to answer the question,
 *  so showing them would look like evidence for an answer that was withheld. */
export function showsSources(turn: TurnState): boolean {
  return (turn.sources?.passages.length ?? 0) > 0 && turn.sentences.length > 0 && !turn.done?.abstained;
}

/** The answer as plain text for the clipboard: sentences with their [n] markers, then the
 *  cited sources with their official links, so the citations survive the paste. */
export function answerAsText(turn: TurnState): string {
  const sentence = (s: SentenceEvent) => {
    const text = plainSentence(s.text);
    const marks = s.citations.map((n) => `[${n}]`).join("");
    return marks ? `${text.replace(/([.!?:;])$/, "")} ${marks}${/[.!?:;]$/.exec(text)?.[0] ?? ""}` : text;
  };
  const body = paragraphs(turn.sentences)
    .map((p) => p.map(sentence).join(" "))
    .join("\n\n");
  const cited = new Set(turn.sentences.flatMap((s) => s.citations));
  const sources = (turn.sources?.passages ?? [])
    .filter((p) => cited.has(p.number))
    .map((p) => `[${p.number}] ${p.citation}${p.source_url ? `: ${p.source_url}` : ""}`);
  return [
    `Q: ${turn.question}`,
    "",
    body,
    ...(sources.length ? ["", "Sources:", ...sources] : []),
    "",
    "From CompliCS. Not legal advice; check the cited sections.",
  ].join("\n");
}
