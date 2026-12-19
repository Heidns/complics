import { SSEParser, readSSE } from "./sse.ts";

describe("SSEParser", () => {
  it("joins messages split across chunks at any point", () => {
    const p = new SSEParser();
    const text = 'event: sources\ndata: {"a":1}\n\nevent: sentence\ndata: {"text":"x [1]."}\n\n';
    const out = [...text].flatMap((ch) => p.push(ch));
    expect(out).toEqual([
      { event: "sources", data: '{"a":1}' },
      { event: "sentence", data: '{"text":"x [1]."}' },
    ]);
  });

  it("handles CRLF, comments, multi-line data and a missing trailing blank line", () => {
    const p = new SSEParser();
    expect(p.push(": keep-alive\r\n\r\nevent: done\r\ndata: a\r\ndata: b")).toEqual([]);
    expect(p.flush()).toEqual([{ event: "done", data: "a\nb" }]);
  });

  it("defaults the event name to message", () => {
    expect(new SSEParser().push("data: hi\n\n")).toEqual([{ event: "message", data: "hi" }]);
  });
});

describe("readSSE", () => {
  it("decodes multi-byte characters split between network chunks", async () => {
    const bytes = new TextEncoder().encode("event: sentence\ndata: Rs. 1,00,000 — ₹ [1].\n\n");
    const cut = bytes.indexOf(0xe2) + 1; // inside the em dash
    const body = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(bytes.slice(0, cut));
        c.enqueue(bytes.slice(cut));
        c.close();
      },
    });
    const out = [];
    for await (const m of readSSE(body)) out.push(m);
    expect(out).toEqual([{ event: "sentence", data: "Rs. 1,00,000 — ₹ [1]." }]);
  });
});
