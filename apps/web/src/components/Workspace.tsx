import {
  AlertCircle,
  ArrowLeft,
  BookOpen,
  CircleDot,
  Clock,
  FileText,
  Menu,
  Plus,
  Scale,
  Shield,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState, type RefObject } from "react";
import type { Stats } from "../lib/api.ts";
import { formatDate, matches } from "../lib/format.ts";
import { showsSources } from "../lib/turn.ts";
import type { ServerState } from "../lib/useServer.ts";
import type { Theme } from "../lib/useTheme.ts";
import { Answer, type TurnState } from "./Answer.tsx";
import { AskForm } from "./AskForm.tsx";
import { Logo, ServerBanner, ThemeToggle } from "./Brand.tsx";
import { SourcesPane } from "./SourcesPane.tsx";

interface Props {
  server: ServerState;
  theme: Theme;
  onToggleTheme: () => void;
  onBack: () => void;
  stats: Stats | null;
  examples: string[] | null; // null while loading
  turns: TurnState[];
  busy: boolean;
  /** Turn whose passages the sources pane shows. */
  activeTurn: TurnState | null;
  sourcesOpen: boolean;
  bottom: RefObject<HTMLDivElement | null>;
  onAsk: (q: string) => void;
  onAskExample: (q: string) => void;
  isExampleDisabled: (q: string) => boolean;
  onNewQuestion: () => void;
  onCite: (turnId: string, n: number) => void;
  onShowSources: (turnId: string) => void;
  onTogglePassage: (turnId: string, n: number) => void;
  onCloseSources: () => void;
}

const DOC_DOTS = ["bg-emerald-500", "bg-sky-500", "bg-violet-500"];
const EXAMPLE_ICONS: LucideIcon[] = [Users, Clock, FileText, Shield, BookOpen, AlertCircle];

const PIPELINE: [string, string][] = [
  ["Search", "Exact + BM25 + Gemini"],
  ["Rerank", "Cross-encoder"],
  ["Answer", "Groq → Gemini"],
  ["Check", "Per-sentence citations"],
];

const SERVER_PILL: Record<ServerState, { text: string; tone: string }> = {
  checking: { text: "CONNECTING", tone: "border-line-strong bg-sunken text-dim" },
  waking: { text: "WAKING UP", tone: "border-warn/30 bg-warn/5 text-warn" },
  ready: { text: "CITED ANSWERS ONLY", tone: "border-accent/20 bg-accent/10 text-accent" },
  down: { text: "OFFLINE", tone: "border-danger/30 bg-danger/5 text-danger" },
};

export function Workspace({ bottom, ...props }: Props) {
  const { server, stats, examples, turns, activeTurn } = props;
  const [sidebarOpen, setSidebarOpen] = useState(() => matches("(min-width: 768px)"));
  const question = useRef<HTMLDivElement>(null);
  const pill = SERVER_PILL[server];

  // Put the cursor in the question box when the workspace opens.
  useEffect(() => {
    question.current?.querySelector("textarea")?.focus();
  }, []);

  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-page text-body transition-colors duration-300">
      <a
        href="#question"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-[200] focus:rounded focus:bg-surface focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to the question box
      </a>

      {/* Top bar */}
      <header className="flex h-[52px] shrink-0 items-center gap-3 border-b border-line bg-page/95 px-4">
        <button
          type="button"
          onClick={() => setSidebarOpen((o) => !o)}
          aria-label={sidebarOpen ? "Hide the sidebar" : "Show the sidebar"}
          aria-expanded={sidebarOpen}
          aria-controls="sidebar"
          className="rounded p-1 text-dim hover:text-body focus-visible:outline-2 focus-visible:outline-accent"
        >
          <Menu aria-hidden="true" size={16} />
        </button>
        <h1>
          <Logo size="sm" />
          <span className="sr-only"> workspace</span>
        </h1>
        <span aria-hidden="true" className="hidden h-5 w-px bg-line-strong sm:block" />
        <span className="hidden text-xs text-dim sm:inline">Company law workspace</span>
        <div className="ml-auto flex items-center gap-2">
          <span
            className={`hidden items-center gap-1.5 rounded-md border px-2.5 py-[3px] text-[10px] font-semibold tracking-wide md:flex ${pill.tone}`}
          >
            <CircleDot aria-hidden="true" size={9} /> {pill.text}
          </span>
          <ThemeToggle theme={props.theme} onToggle={props.onToggleTheme} />
          <button
            type="button"
            onClick={props.onBack}
            className="flex items-center gap-1 rounded-md border border-line-strong px-3 py-1 text-xs text-dim hover:text-body focus-visible:outline-2 focus-visible:outline-accent"
          >
            <ArrowLeft aria-hidden="true" size={12} /> Home
          </button>
        </div>
      </header>

      <div className="relative flex flex-1 overflow-hidden">
        {/* Sidebar */}
        {sidebarOpen && (
          <nav
            id="sidebar"
            aria-label="Workspace"
            className="absolute inset-y-0 left-0 z-30 flex w-60 shrink-0 flex-col overflow-y-auto border-r border-line bg-sunken shadow-xl md:static md:shadow-none"
          >
            <div className="p-3.5">
              <button
                type="button"
                onClick={props.onNewQuestion}
                className="flex w-full items-center gap-2 rounded-lg border border-accent/25 bg-accent/10 px-3.5 py-2 text-[13px] font-semibold text-accent transition hover:bg-accent/15 focus-visible:outline-2 focus-visible:outline-accent"
              >
                <Plus aria-hidden="true" size={14} /> New question
              </button>
            </div>

            <div className="px-3.5 pb-2.5">
              <h2 className="mb-2.5 text-[10px] font-semibold tracking-[0.08em] text-dim">WHAT IT COVERS</h2>
              <ul className="space-y-1.5">
                {(stats?.documents ?? []).map((d, i) => (
                  <li key={d.doc_id} className="rounded-lg border border-line bg-surface px-3 py-2.5">
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-body">{d.short_title}</span>
                      <span aria-hidden="true" className={`size-[7px] shrink-0 rounded-full ${DOC_DOTS[i % DOC_DOTS.length]}`} />
                    </div>
                    <p className="text-[10px] text-dim">Text as of {formatDate(d.law_as_of)}</p>
                  </li>
                ))}
                {!stats &&
                  [0, 1, 2].map((i) => (
                    <li key={i} aria-hidden="true" className="h-[52px] animate-pulse rounded-lg bg-line" />
                  ))}
              </ul>
              {stats && (
                <p className="mt-2 text-[10px] text-dim">
                  {stats.citable_nodes.toLocaleString("en-IN")} citable provisions ·{" "}
                  {stats.chunks.toLocaleString("en-IN")} passages
                </p>
              )}
            </div>

            <div className="mt-auto px-3.5 pb-4">
              <h2 className="mb-2 text-[10px] font-semibold tracking-[0.08em] text-dim">HOW ANSWERS ARE MADE</h2>
              <dl className="rounded-lg border border-line bg-surface/60 px-3 py-2.5 text-[11px] leading-[1.8]">
                {PIPELINE.map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-2">
                    <dt className="text-dim">{k}</dt>
                    <dd className="text-right text-muted">{v}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-[10px] leading-relaxed text-dim">
                <strong className="font-semibold text-muted">Not legal advice.</strong> Questions are sent to Groq
                and Google Gemini; don't include personal or confidential details.
              </p>
            </div>
          </nav>
        )}

        {/* Chat */}
        <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
          <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
            {server !== "ready" && (
              <div className="mx-auto mb-6 max-w-[760px]">
                <ServerBanner server={server} />
              </div>
            )}

            {turns.length === 0 ? (
              <div className="mx-auto mt-6 max-w-[620px] sm:mt-10">
                <div className="mb-10 text-center">
                  <span
                    aria-hidden="true"
                    className="brand-gradient mx-auto mb-4 flex size-[52px] items-center justify-center rounded-[14px]"
                  >
                    <Scale size={24} color="#fff" />
                  </span>
                  <h2 className="mb-2 font-serif text-[22px] tracking-tight text-ink-2">Ask a company law question</h2>
                  <p className="text-[13px] leading-relaxed text-dim">
                    Every sentence cites the section it comes from. Pick an example or type your own below.
                  </p>
                </div>
                {examples === null && (
                  <div aria-hidden="true" className="grid gap-2.5 sm:grid-cols-2">
                    {Array.from({ length: 6 }, (_, i) => (
                      <div key={i} className="h-[4.5rem] animate-pulse rounded-[10px] bg-line" />
                    ))}
                  </div>
                )}
                {examples !== null && examples.length > 0 && (
                  <>
                    <h3 className="sr-only">Try an example</h3>
                    <ul className="grid gap-2.5 sm:grid-cols-2">
                      {examples.map((q, i) => {
                        const Icon = EXAMPLE_ICONS[i % EXAMPLE_ICONS.length] ?? FileText;
                        return (
                          <li key={q}>
                            <button
                              type="button"
                              disabled={props.isExampleDisabled(q)}
                              onClick={() => props.onAskExample(q)}
                              className="flex h-full w-full items-start gap-2.5 rounded-[10px] border border-line bg-surface px-4 py-3.5 text-left text-[12.5px] leading-normal text-body transition hover:border-accent/35 hover:bg-accent/5 focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-60"
                            >
                              <Icon aria-hidden="true" size={13} className="mt-0.5 shrink-0 text-accent" />
                              {q}
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  </>
                )}
              </div>
            ) : (
              <div className="space-y-8">
                {turns.map((t) => (
                  <Answer
                    key={t.id}
                    turn={t}
                    onCite={(n) => props.onCite(t.id, n)}
                    onShowSources={() => props.onShowSources(t.id)}
                  />
                ))}
              </div>
            )}
            <div ref={bottom} />
          </div>

          <div ref={question} className="shrink-0 border-t border-line bg-page/90 px-4 py-4 sm:px-8">
            <AskForm onAsk={props.onAsk} disabled={server !== "ready" || props.busy} />
          </div>
        </main>

        {/* Sources */}
        {props.sourcesOpen && activeTurn && showsSources(activeTurn) && (
          <SourcesPane
            turn={activeTurn}
            onToggle={(n) => props.onTogglePassage(activeTurn.id, n)}
            onClose={props.onCloseSources}
          />
        )}
      </div>
    </div>
  );
}
