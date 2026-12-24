import file from "../../public/law-index.json";
import saved from "../../public/example-answers.json";
import { getLawIndex, questionFor } from "./lawIndex.ts";

describe("the index of the law", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("holds every section the saved examples cite", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json(file)));
    const ids = new Set((await getLawIndex()).map((e) => e.id));
    for (const a of saved.answers) {
      const first = a.sources.passages.find((p) => p.number === a.sentences[0]?.citations[0]);
      expect(ids).toContain(first?.chunk_id.split("#")[0]);
    }
  });

  it("is empty, not an error, when the file is missing", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 404 })));
    expect(await getLawIndex()).toEqual([]);
  });

  it("names the section and its text in the question", () => {
    expect(questionFor({ id: "DIR-R2014:r15", name: "Rule 15", title: "", size: 1, docId: "DIR-R2014" })).toBe(
      "What does rule 15 of the Directors' Rules, 2014 say?",
    );
  });
});
