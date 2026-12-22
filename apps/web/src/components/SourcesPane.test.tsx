import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { sources } from "../test/fixtures.ts";
import type { TurnState } from "./Answer.tsx";
import { SourcesPane } from "./SourcesPane.tsx";

function Harness({ onClose = () => undefined }: { onClose?: () => void }) {
  const [turn, setTurn] = useState<TurnState>({
    id: "t1",
    question: "How many directorships?",
    sources,
    sentences: [{ text: "Twenty [1].", citations: [1] }],
    openPassage: null,
  });
  return (
    <SourcesPane
      turn={turn}
      onToggle={(n) => setTurn((t) => ({ ...t, openPassage: t.openPassage === n ? null : n }))}
      onClose={onClose}
    />
  );
}

describe("SourcesPane", () => {
  it("lists every passage and expands one with its official link", async () => {
    render(<Harness />);
    expect(screen.getByText("Companies Act, 2013, Section 165")).toBeInTheDocument();
    expect(screen.getByText("Companies Act, 2013, Section 164")).toBeInTheDocument();
    expect(screen.getByText(/2 passages retrieved · 1 cited/)).toBeInTheDocument();
    const toggle = screen.getByRole("button", { name: /Section 165/ });
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const link = screen.getByRole("link", { name: /official text on India Code/ });
    expect(link).toHaveAttribute("href", "https://indiacode.gov.in/items/example-165");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("closes", async () => {
    const onClose = vi.fn();
    render(<Harness onClose={onClose} />);
    await userEvent.click(screen.getByRole("button", { name: "Close sources" }));
    expect(onClose).toHaveBeenCalled();
  });
});
