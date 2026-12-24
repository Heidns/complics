import examples from "../../public/example-answers.json";
import type { SavedExamples } from "./api.ts";
import { closestClause } from "./trace.ts";

const saved = examples as unknown as SavedExamples;

function clauseFor(question: RegExp, sentence: RegExp): string | null {
  const answer = saved.answers.find((a) => question.test(a.question));
  const s = answer?.sentences.find((x) => sentence.test(x.text));
  const p = answer?.sources.passages.find((x) => x.number === s?.citations[0]);
  if (!s || !p) throw new Error("the saved examples changed: update this test");
  const span = closestClause(s.text, p.text);
  return span && p.text.slice(span.start, span.end);
}

describe("closestClause on the saved examples", () => {
  it.each([
    [/director at the same time/, /dormant/, /^\[Explanation II\./],
    [/director at the same time/, /public companies .* is ten/, /shall not exceed ten\.$/],
    [/quorum/, /interested directors/, /^\(3\) Where at any time/],
    [/quorum/, /vacant/, /whose places are vacant\.$/],
    [/social responsibility/, /fifty lakh/, /^\[\(9\) Where the amount/],
  ])("%s %s", (question, sentence, clause) => {
    expect(clauseFor(question, sentence)).toMatch(clause);
  });

  it("points at nothing when no clause shares the sentence's words", () => {
    expect(clauseFor(/resigned/, /later amendments/)).toBeNull();
  });
});
