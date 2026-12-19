import { getSessionId } from "./session.ts";

function memoryStorage(): Pick<Storage, "getItem" | "setItem"> {
  const data = new Map<string, string>();
  return { getItem: (k) => data.get(k) ?? null, setItem: (k, v) => void data.set(k, v) };
}

describe("getSessionId", () => {
  it("creates an id once per tab and then reuses it", () => {
    const storage = memoryStorage();
    const first = getSessionId(storage);
    expect(first).toMatch(/^[A-Za-z0-9-]{1,64}$/);
    expect(getSessionId(storage)).toBe(first);
  });

  it("gives a different tab (storage) a different id", () => {
    expect(getSessionId(memoryStorage())).not.toBe(getSessionId(memoryStorage()));
  });

  it("replaces a tampered value the API would reject", () => {
    const storage = memoryStorage();
    storage.setItem("complics.session", "<script>");
    expect(getSessionId(storage)).toMatch(/^[A-Za-z0-9-]+$/);
  });

  it("still works when storage throws", () => {
    const blocked = {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => undefined,
    };
    expect(getSessionId(blocked)).toMatch(/^[A-Za-z0-9-]+$/);
  });
});
