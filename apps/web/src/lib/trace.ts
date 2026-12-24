/** Finds the clause of a statutory passage whose wording is closest to an answer sentence.
 *  Word overlap only, worked out in the browser: a reading aid on the landing page's saved
 *  examples, not a second citation check. */

export interface Span {
  start: number;
  end: number;
}

const COMMON = new Set(
  ("a an the of in on at to for from by with and or not no is are be been was were as if it its this that these those " +
    "which who whom any all such other than has have had shall may must can under also you your their his her they " +
    "act rules section sub-section companies company 2013 2014 2008").split(" "),
);

const stem = (w: string) => w.replace(/(ships?|ings?|ed|es|s|e)$/, "");

function words(text: string): Set<string> {
  const all = text.toLowerCase().match(/[a-z0-9][a-z0-9-]*/g) ?? [];
  return new Set(all.filter((w) => w.length > 1 && !COMMON.has(w)).map(stem));
}

/** Splits a passage into clauses at line breaks and after semicolons, colons and full stops. */
export function clauses(text: string): Span[] {
  const out: Span[] = [];
  for (const m of text.matchAll(/[^\n]+?(?:[;:.](?=\s)(?!\s*--)|(?=\n)|$)/g)) {
    const lead = m[0].length - m[0].trimStart().length;
    const body = m[0].trim();
    if (body.length > 12) out.push({ start: m.index + lead, end: m.index + lead + body.length });
  }
  return out;
}

/** Null when no clause shares enough words to be worth pointing at. */
export function closestClause(sentence: string, passage: string): Span | null {
  const parts = clauses(passage).map((span) => ({ span, words: words(passage.slice(span.start, span.end)) }));
  const wanted = words(sentence.replace(/\[\d+\]/g, ""));
  let best: Span | null = null;
  let bestScore = 0;
  for (const part of parts) {
    let shared = 0;
    let count = 0;
    for (const w of wanted) {
      if (!part.words.has(w)) continue;
      count += 1;
      // A word found in few clauses says more about which clause is meant.
      shared += Math.log(1 + parts.length / parts.filter((p) => p.words.has(w)).length);
    }
    const score = shared / Math.sqrt(part.words.size + 4);
    if (count >= 2 && score > bestScore) {
      best = part.span;
      bestScore = score;
    }
  }
  return best;
}
