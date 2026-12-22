import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";

const stats = {
  documents: [
    { doc_id: "CA2013", title: "The Companies Act, 2013", short_title: "Companies Act, 2013", law_as_of: "2026-09-01" },
    { doc_id: "LLP2008", title: "The Limited Liability Partnership Act, 2008", short_title: "LLP Act, 2008", law_as_of: "2026-09-01" },
    { doc_id: "DIR-R2014", title: "The Companies (Appointment and Qualification of Directors) Rules, 2014", short_title: "Directors Rules, 2014", law_as_of: "2014-03-31" },
  ],
  chunks: 1437,
  citable_nodes: 4955,
  law_as_of: "2026-09-01",
};
const example = "In how many companies can one person be a director at the same time?";
const passage = {
  number: 1,
  chunk_id: "CA2013:s165#1",
  label: "Companies Act, 2013 > Chapter XI: Appointment and Qualifications of Directors > Section 165: Number of directorships.",
  text: "(1) No person ... shall hold office as a director ... in more than twenty companies at the same time.",
  citation: "Companies Act, 2013, Section 165",
  source_url: "https://indiacode.gov.in/items/example-165",
};
const done = {
  abstained: false, abstain_reason: null, citations: [1], sentences_sent: 1, sentences_held: 0,
  first_sentence_ms: 1800, total_ms: 2000, provider: "groq", model: "m", prompt_tokens: 1500,
  completion_tokens: 40,
};

function sse(events: [string, unknown][]): string {
  return events.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join("");
}

async function openWorkspace(page: Page) {
  await page.getByRole("button", { name: /Open the workspace/ }).first().click();
}

async function mockApi(page: Page, stream: string) {
  await page.route("**/api/health", (r) => r.fulfill({ json: { status: "ok", version: "e2e" } }));
  await page.route("**/api/stats", (r) => r.fulfill({ json: stats }));
  await page.route("**/api/examples", (r) => r.fulfill({ json: { questions: [example] } }));
  await page.route("**/api/query/stream", (r) =>
    r.fulfill({ status: 200, contentType: "text/event-stream", body: stream }),
  );
}

test("landing → typed question → streamed cited answer → expand the source", async ({ page }) => {
  await mockApi(
    page,
    sse([
      ["sources", { passages: [passage], top_rerank_score: 6, dense: true }],
      ["sentence", { text: "One person can be a director of at most twenty companies [1].", citations: [1] }],
      ["done", done],
    ]),
  );
  await page.goto("/");
  await expect(page.getByText("1 Sept 2026")).toBeVisible();
  await expect(page.getByText("Not legal advice.")).toBeVisible();
  await openWorkspace(page);
  await page.getByLabel("Your question").fill("How many directorships can one person hold?");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText("One person can be a director of at most twenty companies.")).toBeVisible();
  await page.getByRole("button", { name: "Source 1: Companies Act, 2013, Section 165" }).click();
  await expect(page.getByText(/more than twenty companies/)).toBeVisible();
  await expect(page.getByRole("link", { name: /official text on India Code/ })).toHaveAttribute(
    "href",
    passage.source_url,
  );
});

test("busy state when the daily limit is spent", async ({ page }) => {
  await mockApi(
    page,
    sse([
      ["sources", { passages: [], top_rerank_score: null, dense: false }],
      ["done", { ...done, abstained: true, abstain_reason: "busy", citations: [], provider: null }],
    ]),
  );
  await page.goto("/");
  await openWorkspace(page);
  await page.getByLabel("Your question").fill("A brand new question about charges");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText(/today's free limit/)).toBeVisible();
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`no accessibility violations in the answered chat (${colorScheme})`, async ({ page }) => {
    // Reduced motion: axe must see final colours, not text mid fade-in.
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await mockApi(
      page,
      sse([
        ["sources", { passages: [passage], top_rerank_score: 6, dense: true }],
        ["sentence", { text: "One person can be a director of at most twenty companies [1].", citations: [1] }],
        ["done", { ...done, sentences_held: 1 }],
      ]),
    );
    await page.goto("/");
    const landing = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(landing.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([]);
    await openWorkspace(page);
    await page.getByLabel("Your question").fill("How many directorships can one person hold?");
    await page.getByRole("button", { name: "Ask" }).click();
    await page.getByRole("button", { name: /^Source 1:/ }).click();
    await expect(page.getByText(/more than twenty companies/)).toBeVisible();
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(results.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([]);
  });
}

test("saved example answers work while the API is asleep, under the production CSP", async ({ page }) => {
  const violations: string[] = [];
  page.on("console", (m) => {
    if (/Content Security Policy/i.test(m.text())) violations.push(m.text());
  });
  const csp = readFileSync("public/_headers", "utf-8").match(/Content-Security-Policy: (.+)/)?.[1] ?? "";
  expect(csp).toContain("default-src 'self'");
  await page.route("**/api/**", (r) => r.abort()); // the API is asleep
  await page.route("http://localhost:4173/", async (r) => {
    const resp = await r.fetch();
    await r.fulfill({ response: resp, headers: { ...resp.headers(), "content-security-policy": csp } });
  });
  await page.goto("/");
  await expect(page.getByText(/Waking the server/)).toBeVisible();
  await openWorkspace(page);
  await page.getByRole("button", { name: example }).click();
  await expect(page.getByText(/Saved answer from the evaluation run/)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Source 1:/ }).first()).toBeVisible();
  expect(violations).toEqual([]);
});
