import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { done, sources } from "../test/fixtures.ts";
import { Answer, type TurnState } from "./Answer.tsx";

const base: TurnState = { id: "t1", question: "How many directorships?", sentences: [], openPassage: null };

function show(turn: TurnState, onCite = vi.fn(), onShowSources = vi.fn()) {
  render(<Answer turn={turn} onCite={onCite} onShowSources={onShowSources} />);
  return { onCite, onShowSources };
}

describe("Answer", () => {
  it("says it is writing once the sources arrive, but offers them only with a cited sentence", async () => {
    show({ ...base, sources });
    expect(screen.getByText(/writing a cited answer/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /View \d+ sources/ })).not.toBeInTheDocument();
  });

  it("offers the sources behind a cited answer", async () => {
    const { onShowSources } = show({ ...base, sources, sentences: [{ text: "Twenty [1].", citations: [1] }], done: done() });
    await userEvent.click(screen.getByRole("button", { name: /View 2 sources/ }));
    expect(onShowSources).toHaveBeenCalled();
  });

  it("renders citation chips named after their source, without the [n] markers", async () => {
    const { onCite } = show({
      ...base,
      sources,
      sentences: [{ text: "A person can be a director of at most twenty companies [1].", citations: [1] }],
      done: done(),
    });
    expect(screen.getByText(/at most twenty companies\.$/)).toBeInTheDocument();
    expect(screen.queryByText(/\[1\]/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Source 1: Companies Act, 2013, Section 165" }));
    expect(onCite).toHaveBeenCalledWith(1);
  });

  it("copies the whole answer with its citations", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    show({ ...base, sources, sentences: [{ text: "Twenty [1].", citations: [1] }], done: done() });
    await userEvent.click(screen.getByRole("button", { name: "Copy answer" }));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("Twenty [1]."));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("[1] Companies Act, 2013, Section 165"));
    expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("splits the answer into paragraphs where it moves to another source", () => {
    show({
      ...base,
      sources,
      sentences: [
        { text: "One [1].", citations: [1] },
        { text: "Two [1].", citations: [1] },
        { text: "Three [2].", citations: [2] },
      ],
      done: done(),
    });
    const paras = screen.getAllByTestId("answer-paragraph");
    expect(paras.map((p) => p.textContent?.replace(/\s+/g, " ").trim())).toEqual(["One.1 Two.1", "Three.2"]);
  });

  it("names the retrieved sections the answer did not use", () => {
    show({ ...base, sources, sentences: [{ text: "Twenty [1].", citations: [1] }], done: done() });
    expect(screen.getByText(/Also retrieved, not used in this answer/).parentElement).toHaveTextContent(
      "Companies Act, 2013, Section 164",
    );
  });

  it("does not render HTML from the model", () => {
    show({
      ...base,
      sources,
      sentences: [{ text: 'See <img src=x onerror="alert(1)"> **twenty** [1].', citations: [1] }],
      done: done(),
    });
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("twenty").tagName).toBe("STRONG");
  });

  it("explains an abstention honestly and offers no sources for it", () => {
    show({ ...base, sources, done: done({ abstained: true, abstain_reason: "low_retrieval_score", citations: [] }) });
    expect(screen.getByText(/may belong to a different area of law/)).toBeInTheDocument();
    expect(screen.getByText("No answer")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /View \d+ sources/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/passages retrieved/)).not.toBeInTheDocument();
  });

  it("hides the sources of an answer withheld after sentences arrived", () => {
    show({
      ...base,
      sources,
      sentences: [{ text: "Twenty [1].", citations: [1] }],
      done: done({ abstained: true, abstain_reason: "unsupported_answer", citations: [] }),
    });
    expect(screen.queryByRole("button", { name: /View \d+ sources/ })).not.toBeInTheDocument();
  });

  it("shows the busy message when the daily limit is spent", () => {
    show({
      ...base,
      sources: { passages: [], top_rerank_score: null, dense: false },
      done: done({ abstained: true, abstain_reason: "busy", provider: null }),
    });
    expect(screen.getByText(/today's free limit/)).toBeInTheDocument();
    expect(screen.queryByText(/Reduced mode/)).not.toBeInTheDocument();
  });

  it("counts hidden unsupported sentences and flags reduced mode", () => {
    show({
      ...base,
      sources: { ...sources, dense: false },
      sentences: [{ text: "Twenty [1].", citations: [1] }],
      done: done({ sentences_held: 2 }),
    });
    expect(screen.getByText(/2 unsupported sentences hidden/)).toBeInTheDocument();
    expect(screen.getByText(/Reduced mode/)).toBeInTheDocument();
  });
});
