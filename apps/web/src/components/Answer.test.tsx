import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { done, sources } from "../test/fixtures.ts";
import { Answer, type TurnState } from "./Answer.tsx";

function Harness({ initial }: { initial: TurnState }) {
  const [turn, setTurn] = useState(initial);
  return <Answer turn={turn} onOpen={(_, n) => setTurn((t) => ({ ...t, openPassage: n }))} />;
}

const base: TurnState = { id: "t1", question: "How many directorships?", sentences: [], openPassage: null };

describe("Answer", () => {
  it("shows source cards before any sentence arrives", () => {
    render(<Harness initial={{ ...base, sources }} />);
    expect(screen.getByText("Companies Act, 2013, Section 165")).toBeInTheDocument();
    expect(screen.getByText(/writing a cited answer/)).toBeInTheDocument();
  });

  it("renders citation chips that expand the cited passage with its official link", async () => {
    render(
      <Harness
        initial={{
          ...base,
          sources,
          sentences: [{ text: "A person can be a director of at most twenty companies [1].", citations: [1] }],
          done: done(),
        }}
      />,
    );
    expect(screen.getByText(/at most twenty companies\.$/)).toBeInTheDocument();
    expect(screen.queryByText(/\[1\]/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Source 1: Companies Act, 2013, Section 165" }));
    expect(screen.getByText(/more than twenty companies/)).toBeInTheDocument();
    const link = screen.getByRole("link", { name: /official text on India Code/ });
    expect(link).toHaveAttribute("href", "https://indiacode.gov.in/items/example-165");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("does not render HTML from the model", () => {
    render(
      <Harness
        initial={{
          ...base,
          sources,
          sentences: [{ text: 'See <img src=x onerror="alert(1)"> **twenty** [1].', citations: [1] }],
          done: done(),
        }}
      />,
    );
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("twenty").tagName).toBe("STRONG");
  });

  it("explains an abstention honestly", () => {
    render(
      <Harness
        initial={{
          ...base,
          sources,
          done: done({ abstained: true, abstain_reason: "low_retrieval_score", citations: [] }),
        }}
      />,
    );
    expect(screen.getByText(/so I won't guess/)).toBeInTheDocument();
  });

  it("shows the busy message when the daily limit is spent", () => {
    render(
      <Harness
        initial={{
          ...base,
          sources: { passages: [], top_rerank_score: null, dense: false },
          done: done({ abstained: true, abstain_reason: "busy", provider: null }),
        }}
      />,
    );
    expect(screen.getByText(/today's free limit/)).toBeInTheDocument();
    expect(screen.queryByText(/Reduced mode/)).not.toBeInTheDocument();
  });

  it("counts hidden unsupported sentences and flags reduced mode", () => {
    render(
      <Harness
        initial={{
          ...base,
          sources: { ...sources, dense: false },
          sentences: [{ text: "Twenty [1].", citations: [1] }],
          done: done({ sentences_held: 2 }),
        }}
      />,
    );
    expect(screen.getByText(/2 unsupported sentences hidden/)).toBeInTheDocument();
    expect(screen.getByText(/Reduced mode/)).toBeInTheDocument();
  });
});
