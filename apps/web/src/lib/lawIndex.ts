/** One section or rule, as listed in /law-index.json (scripts/build_law_index.py). */
export interface LawEntry {
  id: string;
  /** "Section 165", "Rule 15". */
  name: string;
  title: string;
  /** Provisions under it, itself included. */
  size: number;
  docId: string;
}

interface LawIndexFile {
  docs: { doc_id: string; entries: [id: string, name: string, title: string, size: number][] }[];
}

export async function getLawIndex(signal?: AbortSignal): Promise<LawEntry[]> {
  try {
    const resp = await fetch("/law-index.json", { signal });
    if (!resp.ok) return [];
    const file = (await resp.json()) as LawIndexFile;
    return file.docs.flatMap((d) =>
      d.entries.map(([id, name, title, size]) => ({ id, name, title, size, docId: d.doc_id })),
    );
  } catch {
    return []; // the page works without it
  }
}

const DOC_IN_WORDS: Record<string, string> = {
  CA2013: "the Companies Act, 2013",
  LLP2008: "the LLP Act, 2008",
  "DIR-R2014": "the Directors' Rules, 2014",
};

/** A question about the entry that names it exactly, so the exact-reference search finds it. */
export function questionFor(e: LawEntry): string {
  return `What does ${e.name.replace(/^\w/, (c) => c.toLowerCase())} of ${DOC_IN_WORDS[e.docId] ?? e.docId} say?`;
}

/** "CA2013:s165#1" → "CA2013:s165": the section a passage was cut from. */
export const sectionOf = (chunkId: string) => chunkId.split("#")[0] ?? chunkId;
