/** "2026-09-01" → "1 Sept 2026" (en-IN), or the input if it isn't a date. */
export function formatDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

/** Whether a media query matches now; false where matchMedia is missing (tests). */
export function matches(query: string): boolean {
  return window.matchMedia?.(query).matches ?? false;
}
