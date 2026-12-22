import { readSSE } from "./sse.ts";

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) || "/api";

export interface Passage {
  number: number;
  chunk_id: string;
  label: string;
  text: string;
  citation: string;
  source_url: string;
}

export interface SourcesEvent {
  passages: Passage[];
  top_rerank_score: number | null;
  dense: boolean;
}

export interface SentenceEvent {
  text: string;
  citations: number[];
}

export type AbstainReason =
  | "low_retrieval_score"
  | "insufficient_context"
  | "unsupported_answer"
  | "provider_error"
  | "busy";

export interface DoneEvent {
  abstained: boolean;
  abstain_reason: AbstainReason | null;
  citations: number[];
  sentences_sent: number;
  sentences_held: number;
  /** Of those, held because they stated a number their cited passage does not. */
  sentences_held_numbers?: number;
  first_sentence_ms: number | null;
  total_ms: number;
  provider: string | null;
  model: string | null;
  prompt_tokens: number;
  completion_tokens: number;
}

export interface Stats {
  documents: { doc_id: string; title: string; short_title: string; law_as_of: string }[];
  chunks: number;
  citable_nodes: number;
  law_as_of: string;
}

export type StreamEvent =
  | { kind: "sources"; data: SourcesEvent }
  | { kind: "sentence"; data: SentenceEvent }
  | { kind: "done"; data: DoneEvent };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function errorFrom(resp: Response): Promise<ApiError> {
  let detail = "";
  try {
    const body = (await resp.json()) as { detail?: unknown };
    if (typeof body.detail === "string") detail = body.detail;
  } catch {
    /* not JSON */
  }
  if (resp.status === 429) {
    const wait = resp.headers.get("Retry-After");
    return new ApiError(
      `You're asking quickly. Please wait${wait ? ` ${wait} seconds` : " a moment"} and try again.`,
      429,
    );
  }
  if (resp.status === 422) return new ApiError("Please ask a question of 3 to 1,000 characters.", 422);
  return new ApiError(detail || `The server returned an error (${resp.status}).`, resp.status);
}

export async function getJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  const resp = await fetch(`${API_URL}${path}`, { signal });
  if (!resp.ok) throw await errorFrom(resp);
  return (await resp.json()) as T;
}

export async function* streamQuery(
  question: string,
  sessionId: string,
  signal?: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const resp = await fetch(`${API_URL}/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, session_id: sessionId }),
    signal,
  });
  if (!resp.ok || !resp.body) throw await errorFrom(resp);
  for await (const message of readSSE(resp.body)) {
    if (message.event === "sources" || message.event === "sentence" || message.event === "done") {
      yield { kind: message.event, data: JSON.parse(message.data) } as StreamEvent;
    }
  }
}

export interface SavedAnswer {
  question: string;
  sources: SourcesEvent;
  sentences: SentenceEvent[];
  done: DoneEvent;
}

export interface SavedExamples {
  stats: Stats;
  answers: SavedAnswer[];
}

/** Static file next to the site: works while the API is asleep. */
export async function getSavedExamples(signal?: AbortSignal): Promise<SavedExamples | null> {
  try {
    const resp = await fetch("/example-answers.json", { signal });
    if (!resp.ok) return null;
    return (await resp.json()) as SavedExamples;
  } catch {
    return null;
  }
}
