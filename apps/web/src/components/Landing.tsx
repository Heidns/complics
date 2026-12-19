import type { Stats } from "../lib/api.ts";

interface Props {
  stats: Stats | null;
  examples: string[] | null; // null while loading
  onAsk: (q: string) => void;
  isDisabled: (q: string) => boolean;
}

function formatDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

/** The Acts' date, with older texts (the 2014 Rules) named separately. */
function lawAsOf(stats: Stats): { value: string; note: string } {
  const latest = stats.documents.reduce((m, d) => (d.law_as_of > m ? d.law_as_of : m), "");
  const older = stats.documents.filter((d) => d.law_as_of && d.law_as_of < latest);
  return {
    value: formatDate(latest || stats.law_as_of),
    note: older.map((d) => `${d.short_title}: ${formatDate(d.law_as_of)} text`).join("; "),
  };
}

export function Landing({ stats, examples, onAsk, isDisabled }: Props) {
  const asOf = stats ? lawAsOf(stats) : null;
  return (
    <section className="space-y-8">
      <div className="space-y-3">
        <h2 className="text-3xl font-semibold tracking-tight text-slate-900 dark:text-white">
          Company law answers you can check.
        </h2>
        <p className="max-w-2xl text-slate-700 dark:text-slate-300">
          Ask about the Companies Act, 2013, the LLP Act, 2008 or the Directors' Rules, 2014. Every
          sentence cites the section it comes from, and CompliCS says so when the law it holds
          doesn't answer your question.
        </p>
      </div>

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="What CompliCS covers">
        <Stat label="Acts and Rules" value={stats ? String(stats.documents.length) : "…"} />
        <Stat label="Citable provisions" value={stats ? stats.citable_nodes.toLocaleString("en-IN") : "…"} />
        <Stat label="Indexed passages" value={stats ? stats.chunks.toLocaleString("en-IN") : "…"} />
        <Stat label="Law as of" value={asOf ? asOf.value : "…"} note={asOf?.note} />
      </dl>

      {examples === null && (
        // Placeholders keep the layout still while the examples load.
        <div aria-hidden="true">
          <div className="mb-3 h-5" />
          <div className="grid gap-2 sm:grid-cols-2">
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} className="h-[4.75rem] animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800/60" />
            ))}
          </div>
        </div>
      )}
      {examples !== null && examples.length > 0 && (
        <div>
          <h3 className="mb-3 text-sm font-semibold text-slate-800 dark:text-slate-200">Try an example</h3>
          <ul className="grid gap-2 sm:grid-cols-2">
            {examples.map((q) => (
              <li key={q}>
                <button
                  type="button"
                  disabled={isDisabled(q)}
                  onClick={() => onAsk(q)}
                  className="h-full w-full rounded-lg border border-slate-200 bg-white px-4 py-3 text-left text-sm text-slate-800 shadow-sm transition hover:border-indigo-400 hover:bg-indigo-50 focus-visible:outline-2 focus-visible:outline-indigo-500 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-indigo-400 dark:hover:bg-slate-800"
                >
                  {q}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-4 py-3 dark:border-slate-700 dark:bg-slate-900">
      <dt className="text-xs text-slate-600 dark:text-slate-400">{label}</dt>
      <dd className="mt-1 text-lg font-semibold text-slate-900 dark:text-white">{value}</dd>
      {note && <dd className="mt-1 text-xs text-slate-600 dark:text-slate-400">{note}</dd>}
    </div>
  );
}
