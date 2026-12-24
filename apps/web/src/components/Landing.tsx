import { Check, Copy } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import type { SavedAnswer, Stats } from "../lib/api.ts";
import { formatDate } from "../lib/format.ts";
import { getLawIndex, sectionOf, type LawEntry } from "../lib/lawIndex.ts";
import { COPY_FAILED, useCopy } from "../lib/useCopy.ts";
import { ABSTAIN, answerAsText, plainSentence, savedTurn } from "../lib/turn.ts";
import { hrefFor } from "../lib/useRoute.ts";
import type { ServerState } from "../lib/useServer.ts";
import type { Theme } from "../lib/useTheme.ts";
import { MAX_CHARS } from "./AskForm.tsx";
import { Logo, ServerBanner, ThemeToggle } from "./Brand.tsx";
import { Flow } from "./Flow.tsx";
import { LawIndex } from "./LawIndex.tsx";
import { NavLink } from "./NavLink.tsx";
import { Trace } from "./Trace.tsx";

interface Props {
  stats: Stats | null;
  /** Saved example answers; empty while loading. */
  answers: SavedAnswer[];
  /** Which example the page is showing. */
  selected: number;
  onSelect: (i: number) => void;
  server: ServerState;
  theme: Theme;
  onToggleTheme: () => void;
  onEnter: () => void;
  /** Take a typed question to the workspace. */
  onAsk: (question: string) => void;
  onOpenExample: (question: string) => void;
  /** Take a question to the workspace without sending it. */
  onDraft: (question: string) => void;
}

/** Kinds of question outside the three texts, each with a real one from the committed
 *  answer-eval run (O01, O02, O04, O03, O05, O07). It abstained on all of them. */
const NOT_COVERED: { kind: string; question: string }[] = [
  { kind: "GST", question: "What is the GST registration threshold for a services business?" },
  { kind: "Income tax", question: "What is the income tax rate for a domestic company this year?" },
  { kind: "Labour law", question: "What is the minimum wage for office staff in Maharashtra?" },
  { kind: "Trademarks", question: "How do I register a trademark for my company's brand name?" },
  { kind: "Stamp duty", question: "How is stamp duty calculated when a company buys an office in Delhi?" },
  { kind: "Foreign investment", question: "What are the FEMA rules for foreign direct investment in an e\u2011commerce company?" },
];

/** Each audience with the saved example closest to its work. */
const AUDIENCES: { title: string; example: RegExp }[] = [
  { title: "Company secretaries", example: /resigned/ },
  { title: "Corporate lawyers", example: /social responsibility/ },
  { title: "Founders and CFOs", example: /personally/ },
];

const LIMITS: { title: string; text: string }[] = [
  { title: "Not legal advice.", text: "It can be wrong or out of date. Check the section, and ask a professional before acting." },
  { title: "The Rules are the 2014 text.", text: "Later amendments to the Directors' Rules aren't included." },
  { title: "Keep confidential details out.", text: "Questions go to third-party AI services (Groq, Google Gemini)." },
  { title: "One question at a time.", text: "Each is answered on its own, with a free daily limit on new ones." },
];

const WORKSPACE = hrefFor({ view: "workspace", example: 0 });

const wrap = "mx-auto w-full max-w-[1120px] px-5 sm:px-8";
const h2 = "text-balance text-[clamp(1.5rem,2.4vw,1.9rem)] font-medium leading-[1.2] tracking-[-0.02em] text-ink";
const button =
  "inline-flex items-center gap-2 rounded-lg bg-accent-fill px-4 py-2.5 text-[15px] font-medium text-white transition-colors hover:bg-accent-fill-hover";

function firstCited(a: SavedAnswer): string | undefined {
  const n = a.sentences[0]?.citations[0];
  const p = a.sources.passages.find((x) => x.number === n);
  return p && sectionOf(p.chunk_id);
}

export function Landing(props: Props) {
  const { stats, answers, server } = props;
  const example = answers[props.selected] ?? answers[0];
  const [law, setLaw] = useState<LawEntry[]>([]);
  /** Section chosen in the index; until then, the one the shown example cites. */
  const [pinned, setPinned] = useState<string | null>(null);
  const cited = useMemo(
    () => new Map(answers.flatMap((a) => (firstCited(a) ? [[firstCited(a) ?? "", a.question] as const] : []))),
    [answers],
  );
  useEffect(() => {
    const ctrl = new AbortController();
    void getLawIndex(ctrl.signal).then((entries) => {
      if (!ctrl.signal.aborted) setLaw(entries);
    });
    return () => ctrl.abort();
  }, []);

  return (
    <div className="overflow-x-clip bg-page text-base leading-relaxed text-body">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to the main content
      </a>

      <header className={`${wrap} flex h-16 items-center justify-between gap-2`}>
        <Logo />
        <nav aria-label="Main" className="flex items-center gap-1">
          <a
            href="#how-it-works"
            className="hidden rounded-lg px-3 py-2 text-[15px] text-muted transition-colors hover:text-ink md:block"
          >
            How it works
          </a>
          <ThemeToggle theme={props.theme} onToggle={props.onToggleTheme} />
          <NavLink
            id="open-workspace"
            href={WORKSPACE}
            onNavigate={props.onEnter}
            className="whitespace-nowrap rounded-lg border border-line-strong px-3 py-1.5 text-[15px] font-medium text-ink transition-colors hover:border-accent hover:text-accent"
          >
            Open the workspace
          </NavLink>
        </nav>
      </header>

      <main id="main" tabIndex={-1} className="outline-none">
        <section className={`${wrap} pb-16 pt-12 sm:pb-20 sm:pt-20`}>
          <div className="grid items-end gap-x-16 gap-y-7 lg:grid-cols-2">
            <h1 className="text-balance text-[clamp(2.1rem,4.4vw,3.25rem)] font-medium leading-[1.1] tracking-[-0.03em] text-ink">
              Indian company law answers, cited to the section
            </h1>
            <div>
              <p className="mb-5 max-w-[52ch]">
                Ask in plain words. Every sentence points to the section it comes from, and CompliCS says so when it
                can't answer.
              </p>
              <AskBox
                id="hero-question"
                label="Type a company law question"
                className="vt-ask"
                ready={server === "ready"}
                onAsk={props.onAsk}
              />
              {server !== "ready" && (
                <div className="mt-2.5">
                  <ServerBanner server={server} />
                </div>
              )}
            </div>
          </div>
          <div className="mt-14 sm:mt-20">
            <LawIndex
              entries={law}
              pinned={pinned ?? (example && firstCited(example))}
              examples={cited}
              theme={props.theme}
              onPin={(id) => {
                setPinned(id);
                const i = answers.findIndex((a) => firstCited(a) === id);
                if (i >= 0) props.onSelect(i);
              }}
              onDraft={props.onDraft}
              onOpenExample={props.onOpenExample}
            />
          </div>
          <Coverage stats={stats} law={law} />
        </section>

        <section aria-labelledby="trace-title" className="border-t border-line">
          <div className={`${wrap} py-16 sm:py-24`}>
            <h2 id="trace-title" className={`${h2} mb-7`}>
              Follow a sentence back to the law
            </h2>
            <Trace
              answers={answers}
              selected={props.selected}
              onSelect={(i) => {
                setPinned(null);
                props.onSelect(i);
              }}
              onOpen={props.onOpenExample}
            />
          </div>
        </section>

        <section id="how-it-works" aria-labelledby="how-title" className="border-y border-line bg-sunken">
          <div className={`${wrap} py-16 sm:py-20`}>
            <h2 id="how-title" className={`${h2} mb-10`}>
              How a question becomes a cited answer
            </h2>
            {example && <Flow key={example.question} example={example} />}
          </div>
        </section>

        <div className={`${wrap} grid gap-5 py-16 sm:py-24 lg:grid-cols-2`}>
          <Refusal />
          {example && <TakeItWithYou key={example.question} answer={example} />}
        </div>

        {answers.length > 0 && (
          <section aria-labelledby="who-title" className={`${wrap} pb-16 sm:pb-24`}>
            <h2 id="who-title" className={`${h2} mb-6`}>
              Start with a question from your desk
            </h2>
            <ul className="border-b border-line">
              {AUDIENCES.map((a) => {
                const saved = answers.find((x) => a.example.test(x.question));
                return (
                  saved && (
                    <li key={a.title} className="border-t border-line">
                      <button
                        type="button"
                        onClick={() => props.onOpenExample(saved.question)}
                        className="group grid w-full items-baseline gap-x-8 gap-y-1.5 py-6 text-left lg:grid-cols-[11rem_1fr_auto]"
                      >
                        <span className="text-[15px] text-muted">{a.title}</span>
                        <span className="max-w-[44ch] text-pretty text-xl leading-snug tracking-[-0.01em] text-ink transition-[color,translate] duration-300 ease-fluid group-hover:translate-x-1.5 group-hover:text-accent sm:text-2xl">
                          {saved.question}
                        </span>
                        <span className="text-[15px] font-medium text-accent">Read the answer</span>
                      </button>
                    </li>
                  )
                );
              })}
            </ul>
          </section>
        )}

        <section aria-labelledby="ask-title" className="border-t border-line bg-sunken">
          <div className={`${wrap} pb-12 pt-16 sm:pt-24`}>
            <div className="mx-auto max-w-[620px]">
              <h2
                id="ask-title"
                className="mb-6 text-balance text-center text-[clamp(1.9rem,3.6vw,2.75rem)] font-medium leading-[1.12] tracking-[-0.03em] text-ink"
              >
                What do you need to check?
              </h2>
              <AskBox id="closing-question" label="Type another company law question" ready={server === "ready"} onAsk={props.onAsk} />
            </div>
            <h3 className="sr-only">Before you rely on it</h3>
            <ul className="mt-16 grid gap-x-8 gap-y-6 text-sm leading-relaxed text-muted sm:mt-20 sm:grid-cols-2 lg:grid-cols-4">
              {LIMITS.map((l) => (
                <li key={l.title}>
                  <strong className="block font-semibold text-ink">{l.title}</strong> {l.text}
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>
      <footer className="border-t border-line text-sm text-dim">
        <p className={`${wrap} py-6`}>CompliCS. Every passage links to its official text on India Code.</p>
      </footer>
    </div>
  );
}

function AskBox({
  id,
  label,
  ready,
  onAsk,
  className = "",
}: {
  id: string;
  label: string;
  ready: boolean;
  onAsk: (q: string) => void;
  className?: string;
}) {
  const [text, setText] = useState("");
  function submit(e: FormEvent) {
    e.preventDefault();
    onAsk(text.trim());
  }
  return (
    <form
      onSubmit={submit}
      className={`${className} flex items-center gap-2 rounded-xl border border-line-strong bg-surface py-1.5 pl-4 pr-1.5 transition-[border-color,box-shadow] duration-300 focus-within:border-accent focus-within:shadow-[0_6px_20px_-12px_rgb(14_90_119/0.45)]`}
    >
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <input
        id={id}
        name="question"
        value={text}
        maxLength={MAX_CHARS}
        autoComplete="off"
        enterKeyHint="go"
        onChange={(e) => setText(e.target.value)}
        placeholder="Type your question…"
        className="h-10 w-full min-w-0 flex-1 bg-transparent text-base text-ink placeholder:text-dim focus:outline-none"
      />
      {/* While the server wakes, the question is carried over but not sent yet. */}
      <button
        type="submit"
        className="h-10 shrink-0 rounded-lg bg-accent-fill px-4 text-[15px] font-medium text-white transition-colors hover:bg-accent-fill-hover"
      >
        {ready ? "Ask" : "Continue"}
      </button>
    </form>
  );
}

/** The caption under the index: what each run of lines is, and how current its text is. */
function Coverage({ stats, law }: { stats: Stats | null; law: LawEntry[] }) {
  return (
    <div className="mt-8 border-t border-line pt-5 text-sm">
      <ul aria-label="What CompliCS covers" className="flex flex-wrap gap-x-10 gap-y-3">
        {(stats?.documents ?? []).map((d) => {
          const own = law.filter((e) => e.docId === d.doc_id);
          const unit = own[0]?.name.startsWith("Rule") ? "rules" : "sections";
          return (
            <li key={d.doc_id}>
              <span className="block font-medium text-ink">{d.short_title}</span>
              <span className="text-dim">
                {own.length > 0 && `${own.length.toLocaleString("en-IN")} ${unit}, `}text as of{" "}
                <span className="whitespace-nowrap">{formatDate(d.law_as_of)}</span>
              </span>
            </li>
          );
        })}
      </ul>
      {stats && (
        <p className="mt-4 text-pretty text-dim">
          Each line is a section or rule, and a taller line has more provisions under it. CompliCS can cite{" "}
          <span>{stats.citable_nodes.toLocaleString("en-IN")}</span> provisions in all.
        </p>
      )}
    </div>
  );
}

const panel = "flex min-w-0 flex-col rounded-2xl p-6 sm:p-9";

function Refusal() {
  return (
    <section aria-labelledby="no-title" className={`${panel} border border-line-strong bg-surface`}>
      <h2 id="no-title" className={h2}>
        It would rather say no than guess
      </h2>
      <p className="mt-2">Questions like these are beyond its scope.</p>
      <dl className="mt-6 text-[15px] leading-snug">
        {NOT_COVERED.map((n) => (
          <div key={n.kind} className="grid gap-x-5 gap-y-0.5 border-t border-line py-2.5 sm:grid-cols-[8.5rem_1fr]">
            <dt className="font-medium text-ink">{n.kind}</dt>
            <dd className="text-pretty text-muted">{n.question}</dd>
          </div>
        ))}
      </dl>
      <div className="flex flex-1 flex-col justify-end">
        <div className="border-t border-line pt-5">
          <h3 className="text-sm font-semibold text-ink">A typical reply</h3>
          <p className="mt-1.5 max-w-[52ch] text-[15px] leading-relaxed">{ABSTAIN.low_retrieval_score}</p>
        </div>
      </div>
    </section>
  );
}

function TakeItWithYou({ answer }: { answer: SavedAnswer }) {
  const [copyState, copy] = useCopy();
  const first = answer.sentences[0];
  const source = answer.sources.passages.find((p) => p.number === first?.citations[0]);
  // The opening sentences that rest on the one source the preview lists.
  const preview = answer.sentences
    .slice(0, 3)
    .filter((s) => s.citations.length === 1 && s.citations[0] === source?.number)
    .map((s) => plainSentence(s.text));
  return (
    <section aria-labelledby="copy-title" className={`${panel} bg-marker text-marker-ink`}>
      <h2 id="copy-title" className={`${h2} !text-marker-ink`}>
        Copy an answer and its sources come with it
      </h2>
      <p className="mt-2">Ready to paste into an email or a board note.</p>
      <div className="mt-8 flex flex-1 flex-col justify-end">
        <div className="rounded-xl bg-surface p-5 text-[15px] leading-relaxed text-body shadow-[0_18px_40px_-28px_rgb(10_50_70/0.6)] sm:p-6">
          <p className="font-medium text-ink">{answer.question}</p>
          <p className="mt-2 line-clamp-6 lg:line-clamp-[9]">
            {preview.map((t) => `${t.replace(/\.$/, "")} [${source?.number}].`).join(" ")}
          </p>
          {source && (
            // Redrawn on copy, to show what travels with the text.
            <p key={copyState} className="mt-4 text-sm leading-relaxed [overflow-wrap:anywhere]">
              <span className="marker">
                [{source.number}] {source.citation}
                {source.source_url && `: ${source.source_url}`}
              </span>
            </p>
          )}
        </div>
        <button
          type="button"
          onClick={() => copy(answerAsText(savedTurn("copy", answer)))}
          className={`${button} mt-5 self-start`}
        >
          {copyState === "copied" ? <Check aria-hidden="true" size={16} /> : <Copy aria-hidden="true" size={16} />}
          <span aria-live="polite">
            {copyState === "copied" ? "Copied" : copyState === "failed" ? COPY_FAILED : "Copy the full answer"}
          </span>
        </button>
      </div>
    </section>
  );
}
