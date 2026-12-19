import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AskForm } from "./AskForm.tsx";

describe("AskForm", () => {
  it("submits on Enter and clears the box", async () => {
    const onAsk = vi.fn();
    render(<AskForm onAsk={onAsk} disabled={false} />);
    const box = screen.getByLabelText("Your question");
    await userEvent.type(box, "  What is quorum?  {Enter}");
    expect(onAsk).toHaveBeenCalledWith("What is quorum?");
    expect(box).toHaveValue("");
  });

  it("says that each question is answered on its own", () => {
    render(<AskForm onAsk={vi.fn()} disabled={false} />);
    expect(screen.getByLabelText("Your question")).toHaveAccessibleDescription(
      /Each question is answered on its own\. For a follow-up, name the Act and section\./,
    );
  });

  it("blocks questions over 1,000 characters", async () => {
    render(<AskForm onAsk={vi.fn()} disabled={false} />);
    await userEvent.click(screen.getByLabelText("Your question"));
    await userEvent.paste("x".repeat(1001));
    expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
    expect(screen.getByText(/1,001 \/ 1,000 characters/)).toBeInTheDocument();
  });
});
