import { done, sources } from "../test/fixtures.ts";
import { answerAsText, paragraphs } from "./turn.ts";

const cite = (...citations: number[]) => ({ text: `S${citations.join("")}.`, citations });

describe("answerAsText", () => {
  it("keeps the citations as [n] and lists only the cited sources with their links", () => {
    const text = answerAsText({
      id: "t1",
      question: "How many directorships?",
      sources,
      sentences: [
        { text: "At most **twenty** companies [1].", citations: [1] },
        { text: "Alternate directorships count [1].", citations: [1] },
      ],
      done: done(),
      openPassage: null,
    });
    expect(text).toBe(
      [
        "Q: How many directorships?",
        "",
        "At most twenty companies [1]. Alternate directorships count [1].",
        "",
        "Sources:",
        "[1] Companies Act, 2013, Section 165: https://indiacode.gov.in/items/example-165",
        "",
        "From CompliCS. Not legal advice; check the cited sections.",
      ].join("\n"),
    );
  });
});

describe("paragraphs", () => {
  it("starts a new paragraph when the answer moves to another source", () => {
    // The Board's report answer: [5] | [2] [2] | [4] [4] | [1]
    const groups = paragraphs([cite(5), cite(2), cite(2), cite(4), cite(4), cite(1)]);
    expect(groups.map((p) => p.map((s) => s.citations[0]))).toEqual([[5], [2, 2], [4, 4], [1]]);
  });

  it("keeps sentences that share a source together, up to three", () => {
    const groups = paragraphs([cite(1), cite(1, 2), cite(2), cite(2), cite(1)]);
    expect(groups.map((p) => p.length)).toEqual([3, 1, 1]);
  });

  it("never regroups earlier sentences as more arrive", () => {
    const all = [cite(1), cite(1), cite(3), cite(3), cite(1)];
    for (let n = 1; n < all.length; n++) {
      const before = paragraphs(all.slice(0, n));
      const after = paragraphs(all.slice(0, n + 1));
      expect(after.slice(0, before.length - 1)).toEqual(before.slice(0, -1));
    }
  });
});
