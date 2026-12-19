import type { DoneEvent, SourcesEvent, Stats } from "../lib/api.ts";

export const stats: Stats = {
  documents: [
    { doc_id: "CA2013", title: "The Companies Act, 2013", short_title: "Companies Act, 2013", law_as_of: "2026-09-01" },
    { doc_id: "LLP2008", title: "The Limited Liability Partnership Act, 2008", short_title: "LLP Act, 2008", law_as_of: "2026-09-01" },
    { doc_id: "DIR-R2014", title: "The Companies (Appointment and Qualification of Directors) Rules, 2014", short_title: "Directors Rules, 2014", law_as_of: "2014-03-31" },
  ],
  chunks: 1437,
  citable_nodes: 4955,
  law_as_of: "2026-09-01",
};

export const sources: SourcesEvent = {
  dense: true,
  top_rerank_score: 6.2,
  passages: [
    {
      number: 1,
      chunk_id: "CA2013:s165#1",
      label:
        "Companies Act, 2013 > Chapter XI: Appointment and Qualifications of Directors > Section 165: Number of directorships.",
      text: "(1) No person, after the commencement of this Act, shall hold office as a director, including any alternate directorship, in more than twenty companies at the same time.",
      citation: "Companies Act, 2013, Section 165",
      source_url: "https://indiacode.gov.in/items/example-165",
    },
    {
      number: 2,
      chunk_id: "CA2013:s164#1",
      label:
        "Companies Act, 2013 > Chapter XI: Appointment and Qualifications of Directors > Section 164: Disqualifications for appointment of director.",
      text: "(1) A person shall not be eligible for appointment as a director of a company, if ...",
      citation: "Companies Act, 2013, Section 164",
      source_url: "https://indiacode.gov.in/items/example-164",
    },
  ],
};

export function done(over: Partial<DoneEvent> = {}): DoneEvent {
  return {
    abstained: false,
    abstain_reason: null,
    citations: [1],
    sentences_sent: 1,
    sentences_held: 0,
    first_sentence_ms: 1800,
    total_ms: 2000,
    provider: "groq",
    model: "m",
    prompt_tokens: 1500,
    completion_tokens: 40,
    ...over,
  };
}

/** A fetch Response whose body streams the given SSE events. */
export function sseResponse(events: [string, unknown][]): Response {
  const text = events.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join("");
  return new Response(text, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}
