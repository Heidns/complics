/** Per-tab session id: survives reloads of the same tab, new tabs get a new one. */
const KEY = "complics.session";

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function getSessionId(storage: Pick<Storage, "getItem" | "setItem"> = sessionStorage): string {
  try {
    const existing = storage.getItem(KEY);
    if (existing && /^[A-Za-z0-9-]{1,64}$/.test(existing)) return existing;
    const id = newId();
    storage.setItem(KEY, id);
    return id;
  } catch {
    // Storage can be blocked (privacy mode); fall back to an in-memory id.
    return newId();
  }
}
