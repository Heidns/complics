import {
  ArrowRight,
  Briefcase,
  Building2,
  CircleDot,
  Database,
  FileText,
  Layers,
  MessageSquare,
  Scale,
  Shield,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import type { SavedAnswer, Stats } from "../lib/api.ts";
import { formatDate } from "../lib/format.ts";
import type { Theme } from "../lib/useTheme.ts";
import { Logo, ServerBanner, ThemeToggle } from "./Brand.tsx";
import type { ServerState } from "../lib/useServer.ts";

interface Props {
  stats: Stats | null;
  /** A saved example answer, shown in the preview card. */
  preview: SavedAnswer | null;
  server: ServerState;
  theme: Theme;
  onToggleTheme: () => void;
  onEnter: () => void;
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

const STEPS: { icon: LucideIcon; tone: string; title: string; desc: string }[] = [
  {
    icon: MessageSquare,
    tone: "text-sky bg-sky/10 border-sky/20",
    title: "Ask in plain English",
    desc: "Type your question the way you'd ask a colleague. Naming a section or rule helps, but you don't have to.",
  },
  {
    icon: Database,
    tone: "text-violet bg-violet/10 border-violet/20",
    title: "Find the right sections",
    desc: "Exact section references, keyword search and Gemini embeddings are combined, then a cross-encoder reranks the passages.",
  },
  {
    icon: Sparkles,
    tone: "text-accent bg-accent/10 border-accent/20",
    title: "A cited, checked answer",
    desc: "The model writes from those passages only. A sentence is shown only once its citation checks out, and CompliCS says so when the passages don't answer the question.",
  },
];

const AUDIENCES: { icon: LucideIcon; title: string; desc: string }[] = [
  {
    icon: Scale,
    title: "Company Secretaries",
    desc: "Quick answers on filings, board meetings and director appointments, with the section to check.",
  },
  {
    icon: Briefcase,
    title: "Corporate Lawyers",
    desc: "A fast first pass over the Acts and Rules, with the passage and its India Code link beside each answer.",
  },
  {
    icon: Building2,
    title: "Founders & CFOs",
    desc: "Understand an obligation before your next board meeting, then read the section or ask a professional.",
  },
];

const primaryBtn =
  "inline-flex items-center gap-2 rounded-[10px] bg-accent-fill font-semibold text-white transition hover:-translate-y-px hover:bg-accent-fill-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export function Landing({ stats, preview, server, theme, onToggleTheme, onEnter }: Props) {
  const asOf = stats ? lawAsOf(stats) : null;
  const firstSentence = preview?.sentences[0];
  const firstSource = preview?.sources.passages.find((p) => firstSentence?.citations.includes(p.number));
  return (
    <div className="min-h-screen overflow-x-hidden bg-page text-ink-2 transition-colors duration-300">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-[200] focus:rounded focus:bg-surface focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to the main content
      </a>
      <header className="sticky top-0 z-[100] border-b border-line bg-page/90 backdrop-blur-md">
        <nav aria-label="Main" className="mx-auto flex h-[60px] max-w-[1100px] items-center justify-between px-4 sm:px-8">
          <Logo />
          <div className="flex items-center gap-2.5">
            <span className="mr-1 hidden text-xs text-dim md:inline">
              Companies Act 2013 · LLP Act 2008 · Directors' Rules 2014
            </span>
            <ThemeToggle theme={theme} onToggle={onToggleTheme} />
            <button type="button" onClick={onEnter} className={`${primaryBtn} px-4 py-[7px] text-[13px]`}>
              Open the workspace
            </button>
          </div>
        </nav>
      </header>

      <main id="main">
        {/* Hero */}
        <section className="mx-auto max-w-[1100px] px-4 pb-16 pt-16 sm:px-8 sm:pt-20">
          {server !== "ready" && (
            <div className="mb-6 max-w-2xl">
              <ServerBanner server={server} />
            </div>
          )}
          <p className="mb-7 inline-flex animate-fade-up items-center gap-1.5 rounded-full border border-accent/20 bg-accent/10 px-3.5 py-1.5 [animation-delay:0.1s]">
            <CircleDot aria-hidden="true" size={11} className="text-accent" />
            <span className="text-xs font-medium tracking-wider text-accent">
              EVERY SENTENCE CITED · SAYS SO WHEN IT DOESN'T KNOW
            </span>
          </p>
          <h1 className="mb-5 max-w-[800px] animate-fade-up font-serif text-[clamp(40px,6vw,68px)] leading-[1.1] tracking-tight text-ink [animation-delay:0.2s]">
            Indian company law answers,{" "}
            <em className="text-accent">cited to the section.</em>
          </h1>
          <p className="mb-9 max-w-[580px] animate-fade-up text-[17px] font-light leading-relaxed text-muted [animation-delay:0.35s]">
            Ask about the Companies Act, 2013, the LLP Act, 2008 or the Directors' Rules, 2014. Every
            sentence cites the <strong className="font-medium text-body">section it comes from</strong>, and
            CompliCS says so when the law it holds doesn't answer your question.
          </p>
          <div className="flex animate-fade-up flex-wrap gap-3 [animation-delay:0.5s]">
            <button type="button" onClick={onEnter} className={`${primaryBtn} px-7 py-3.5 text-sm`}>
              Open the workspace <ArrowRight aria-hidden="true" size={15} />
            </button>
            <a
              href="#how-it-works"
              className="inline-flex items-center gap-2 rounded-[10px] border border-line-strong px-6 py-3.5 text-sm text-muted transition hover:-translate-y-px hover:border-accent hover:bg-accent/5 focus-visible:outline-2 focus-visible:outline-accent"
            >
              <Layers aria-hidden="true" size={14} /> How it works
            </a>
          </div>

          {/* Preview card: the first saved example answer */}
          <figure className="mt-14 animate-fade-up overflow-hidden rounded-2xl border border-line-strong bg-surface/80 backdrop-blur [animation-delay:0.65s]">
            <div className="flex items-center gap-2 border-b border-line px-4 py-3" aria-hidden="true">
              <span className="size-2.5 rounded-full bg-red-500" />
              <span className="size-2.5 rounded-full bg-amber-500" />
              <span className="size-2.5 rounded-full bg-emerald-500" />
              <span className="ml-2 text-[11px] tracking-wider text-dim">COMPLICS WORKSPACE</span>
              <span className="ml-auto flex items-center gap-1.5 text-[10px] font-medium text-accent">
                <CircleDot size={9} /> SAVED EXAMPLE
              </span>
            </div>
            {preview && firstSentence ? (
              <div className="grid md:grid-cols-2">
                <div className="border-b border-line p-7 md:border-b-0 md:border-r">
                  <p className="mb-3.5 text-[11px] font-medium tracking-wider text-dim">QUESTION</p>
                  <p className="rounded-[10px] border border-accent/20 bg-accent/5 px-4 py-3.5 text-sm leading-normal text-body">
                    “{preview.question}”
                  </p>
                  <p className="mt-4 flex items-center gap-1.5 text-[11px] text-sky">
                    <Database aria-hidden="true" size={12} /> Searched {stats?.documents.length ?? 3} Acts and Rules
                  </p>
                  <p className="mt-2 flex items-center gap-1.5 text-[11px] text-violet">
                    <Sparkles aria-hidden="true" size={12} /> {preview.sources.passages.length} passages reranked, citations checked
                  </p>
                </div>
                <div className="p-7">
                  <p className="mb-3.5 text-[11px] font-medium tracking-wider text-dim">CITED ANSWER</p>
                  <p className="mb-3.5 text-[13.5px] leading-relaxed text-body">
                    {firstSentence.text.replace(/\s*\[\d+\]/g, "").replace(/\*\*/g, "")}
                  </p>
                  {firstSource && (
                    <div className="flex flex-wrap gap-1.5">
                      <span className="inline-flex items-center gap-1.5 rounded-md border border-accent/25 bg-accent/10 px-2.5 py-1 text-[11px] font-medium text-accent">
                        <Shield aria-hidden="true" size={10} /> {firstSource.citation.split(", ").slice(0, 2).join(", ")}
                      </span>
                      <span className="inline-flex items-center gap-1.5 rounded-md border border-sky/25 bg-sky/10 px-2.5 py-1 text-[11px] font-medium text-sky">
                        <FileText aria-hidden="true" size={10} /> {firstSource.citation.split(", ").slice(2).join(", ")}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div aria-hidden="true" className="space-y-2 p-7">
                {["w-full", "w-4/5", "w-11/12", "w-3/5"].map((w) => (
                  <div key={w} className={`h-3 animate-pulse rounded bg-line ${w}`} />
                ))}
              </div>
            )}
          </figure>

          {/* Coverage */}
          <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="What CompliCS covers">
            <Stat label="Acts and Rules" value={stats ? String(stats.documents.length) : "…"} />
            <Stat label="Citable provisions" value={stats ? stats.citable_nodes.toLocaleString("en-IN") : "…"} />
            <Stat label="Indexed passages" value={stats ? stats.chunks.toLocaleString("en-IN") : "…"} />
            <Stat label="Law as of" value={asOf ? asOf.value : "…"} note={asOf?.note} />
          </dl>
        </section>

        {/* How it works */}
        <section
          id="how-it-works"
          aria-labelledby="how-title"
          className="scroll-mt-16 border-y border-line bg-sunken/60 px-4 py-20 sm:px-8"
        >
          <div className="mx-auto max-w-[1100px]">
            <div className="mb-14 text-center">
              <p className="mb-3 text-[11px] font-semibold tracking-[0.1em] text-accent">HOW IT WORKS</p>
              <h2 id="how-title" className="font-serif text-[clamp(28px,4vw,44px)] tracking-tight text-ink">
                How CompliCS keeps answers checkable
              </h2>
              <p className="mx-auto mt-3 max-w-[520px] text-[15px] text-dim">
                The model sees only the retrieved statutory text, and every sentence it writes has to point
                back to it.
              </p>
            </div>
            <ol className="grid gap-4 md:grid-cols-3 md:gap-0.5">
              {STEPS.map((s, i) => (
                <li key={s.title} className="relative rounded-[14px] border border-line bg-surface/80 px-7 py-8">
                  <div className="mb-5 flex items-start justify-between">
                    <span aria-hidden="true" className={`flex size-11 items-center justify-center rounded-xl border ${s.tone}`}>
                      <s.icon size={20} />
                    </span>
                    {/* Decorative watermark, drawn in CSS so it isn't page text. */}
                    <span
                      aria-hidden="true"
                      data-step={`0${i + 1}`}
                      className="font-serif text-[28px] text-slate-400/30 before:content-[attr(data-step)]"
                    />
                  </div>
                  <h3 className="mb-2.5 text-base font-semibold tracking-tight text-ink-2">{s.title}</h3>
                  <p className="text-[13.5px] leading-relaxed text-dim">{s.desc}</p>
                  {i < STEPS.length - 1 && (
                    <span
                      aria-hidden="true"
                      className="absolute -right-3 top-1/2 z-[2] hidden size-6 -translate-y-1/2 items-center justify-center rounded-full border border-line-strong bg-sunken md:flex"
                    >
                      <ArrowRight size={11} className="text-dim" />
                    </span>
                  )}
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Audience */}
        <section aria-labelledby="who-title" className="mx-auto max-w-[1100px] px-4 py-20 sm:px-8">
          <div className="mb-12 text-center">
            <p className="mb-3 text-[11px] font-semibold tracking-[0.1em] text-accent">WHO IT'S FOR</p>
            <h2 id="who-title" className="font-serif text-[clamp(26px,3vw,38px)] tracking-tight text-ink">
              Built for India's corporate law work
            </h2>
          </div>
          <ul className="grid gap-4 md:grid-cols-3">
            {AUDIENCES.map((a) => (
              <li
                key={a.title}
                className="group rounded-[14px] border border-line bg-surface px-6 py-7 transition hover:border-accent/35 hover:bg-accent/5"
              >
                <span
                  aria-hidden="true"
                  className="mb-4 flex size-10 items-center justify-center rounded-[10px] bg-slate-400/10 text-dim transition group-hover:bg-accent/15 group-hover:text-accent"
                >
                  <a.icon size={18} />
                </span>
                <h3 className="mb-2 text-[15px] font-semibold text-ink-2">{a.title}</h3>
                <p className="text-[13px] leading-relaxed text-dim">{a.desc}</p>
              </li>
            ))}
          </ul>
        </section>

        {/* Call to action */}
        <section aria-labelledby="cta-title" className="border-t border-line px-4 py-20 text-center sm:px-8">
          <div className="mx-auto max-w-[600px]">
            <h2 id="cta-title" className="mb-4 font-serif text-[clamp(28px,4vw,46px)] tracking-tight text-ink">
              Ask your first question.
            </h2>
            <p className="mb-8 text-[15px] leading-relaxed text-dim">
              Answers come from the statutory text, with the section beside every sentence.
            </p>
            <button
              type="button"
              onClick={onEnter}
              className={`${primaryBtn} rounded-xl px-10 py-4 text-base shadow-[0_4px_24px_rgba(16,185,129,0.25)] dark:shadow-[0_0_40px_rgba(16,185,129,0.25)]`}
            >
              Open the workspace <ArrowRight aria-hidden="true" size={18} />
            </button>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto max-w-[1100px] space-y-1 px-4 py-5 text-xs text-dim sm:px-8">
          <p>
            <strong className="font-semibold text-body">Not legal advice.</strong> CompliCS explains the
            text of the law and can be wrong or out of date; the Directors' Rules are the 2014 text without
            later amendments. Check the cited section, and consult a professional before acting.
          </p>
          <p>
            Your questions are sent to third-party AI services (Groq, Google Gemini) to write the answer.
            Don't include personal or confidential details.
          </p>
        </div>
      </footer>
    </div>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-xl border border-line bg-surface px-4 py-3">
      <dt className="text-xs text-dim">{label}</dt>
      <dd className="mt-1 font-serif text-2xl text-ink">{value}</dd>
      {note && <dd className="mt-1 text-xs text-dim">{note}</dd>}
    </div>
  );
}
