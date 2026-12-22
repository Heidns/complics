import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App.tsx";
import { done, sources, sseResponse, stats } from "./test/fixtures.ts";

const examples = ["In how many companies can one person be a director at the same time?"];

function mockApi(stream: () => Response) {
  const calls: { url: string; body?: string }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body as string | undefined });
      if (url.endsWith("/health")) return Response.json({ status: "ok", version: "t" });
      if (url.endsWith("/stats")) return Response.json(stats);
      if (url.endsWith("/examples")) return Response.json({ questions: examples });
      if (url.endsWith("/query/stream")) return stream();
      return new Response("not found", { status: 404 });
    }),
  );
  return calls;
}

async function openWorkspace() {
  const [button] = screen.getAllByRole("button", { name: /Open the workspace/ });
  if (!button) throw new Error("no Open the workspace button");
  await userEvent.click(button);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("shows live stats, example questions and the disclaimers on the landing page", async () => {
    mockApi(() => sseResponse([]));
    render(<App />);
    expect(await screen.findByText("1 Sept 2026")).toBeInTheDocument();
    expect(screen.getByText("Directors Rules, 2014: 31 Mar 2014 text")).toBeInTheDocument();
    expect(screen.getByText("4,955")).toBeInTheDocument();
    expect(screen.getByText(/Not legal advice/)).toBeInTheDocument();
    expect(screen.getByText(/third-party AI services/)).toBeInTheDocument();
    await openWorkspace();
    expect(await screen.findByRole("button", { name: examples[0] })).toBeInTheDocument();
  });

  it("streams an answer for an example question and sends the tab's session id", async () => {
    const calls = mockApi(() =>
      sseResponse([
        ["sources", sources],
        ["sentence", { text: "One person can be a director of at most twenty companies [1].", citations: [1] }],
        ["done", done()],
      ]),
    );
    render(<App />);
    await openWorkspace();
    await userEvent.click(await screen.findByRole("button", { name: examples[0] }));
    expect(await screen.findByText(/at most twenty companies\./)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Source 1/ }));
    const pane = screen.getByRole("complementary", { name: "Sources" });
    expect(pane).toHaveTextContent(/more than twenty companies/);
    expect(screen.getByRole("link", { name: /official text on India Code/ })).toBeInTheDocument();
    const body = JSON.parse(calls.find((c) => c.url.endsWith("/query/stream"))?.body ?? "{}") as {
      session_id?: string;
    };
    expect(body.session_id).toBe(sessionStorage.getItem("complics.session"));
  });

  it("shows a friendly message on rate limiting", async () => {
    mockApi(
      () => new Response(JSON.stringify({ detail: "slow" }), { status: 429, headers: { "Retry-After": "12" } }),
    );
    render(<App />);
    await openWorkspace();
    await waitFor(() => expect(screen.getByRole("button", { name: examples[0] })).toBeEnabled());
    await userEvent.type(screen.getByLabelText("Your question"), "What is a small company?{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("wait 12 seconds");
  });

  it("on a wide screen, opens the sources pane for a cited answer but never for an abstention", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("min-width"), media: query }));
    let abstain = true;
    mockApi(() =>
      abstain
        ? sseResponse([
            ["sources", sources],
            ["done", done({ abstained: true, abstain_reason: "low_retrieval_score", citations: [] })],
          ])
        : sseResponse([
            ["sources", sources],
            ["sentence", { text: "At most twenty companies [1].", citations: [1] }],
            ["done", done()],
          ]),
    );
    render(<App />);
    await openWorkspace();
    const box = await screen.findByLabelText("Your question");
    await waitFor(() => expect(screen.getByRole("button", { name: examples[0] })).toBeEnabled());
    await userEvent.type(box, "an unrelated question{Enter}");
    expect(await screen.findByText(/so I won't guess/)).toBeInTheDocument();
    expect(screen.queryByRole("complementary", { name: "Sources" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /View \d+ sources/ })).not.toBeInTheDocument();

    abstain = false;
    await waitFor(() => expect(box).toBeEnabled());
    await userEvent.type(box, "How many directorships?{Enter}");
    expect(await screen.findByRole("complementary", { name: "Sources" })).toBeInTheDocument();
  });

  it("toggles the theme", async () => {
    mockApi(() => sseResponse([]));
    render(<App />);
    const before = document.documentElement.classList.contains("dark");
    await userEvent.click(screen.getByRole("button", { name: /Switch to (dark|light) theme/ }));
    expect(document.documentElement.classList.contains("dark")).toBe(!before);
  });
});

describe("App with the API asleep", () => {
  it("shows stats and a saved example answer from the static file without calling the API", async () => {
    const saved = {
      stats,
      answers: [
        {
          question: examples[0],
          sources,
          sentences: [{ text: "At most twenty companies [1].", citations: [1] }],
          done: done(),
        },
      ],
    };
    const urls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        urls.push(url);
        if (url === "/example-answers.json") return Response.json(saved);
        throw new TypeError("Failed to fetch"); // the API is still waking up
      }),
    );
    render(<App />);
    expect(await screen.findByText("1 Sept 2026")).toBeInTheDocument();
    expect(screen.getByText(/At most twenty companies\./)).toBeInTheDocument(); // the preview card
    await openWorkspace();
    await userEvent.click(await screen.findByRole("button", { name: examples[0] }));
    expect(screen.getByRole("heading", { name: examples[0] })).toBeInTheDocument();
    expect(screen.getByText(/Saved answer from the evaluation run/)).toBeInTheDocument();
    expect(urls.some((u) => u.endsWith("/query/stream"))).toBe(false);
  });
});
