import { ArrowLeft, PanelLeft, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Stats } from "../lib/api.ts";
import { formatDate, matches } from "../lib/format.ts";
import { scrollBehavior, useMedia, usePresence } from "../lib/motion.ts";
import { showsSources } from "../lib/turn.ts";
import type { ServerState } from "../lib/useServer.ts";
import type { Theme } from "../lib/useTheme.ts";
import { Answer, type TurnState } from "./Answer.tsx";
import { AskForm } from "./AskForm.tsx";
import { Logo, ServerBanner, ThemeToggle } from "./Brand.tsx";
import { NavLink } from "./NavLink.tsx";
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
  /** Still true while the pane slides shut. */
  sourcesMounted: boolean;
  /** Question carried over from the landing page, not sent yet. */
  draft: string;
  onAsk: (q: string) => void;
  onAskExample: (q: string) => void;
  isExampleDisabled: (q: string) => boolean;
  onNewQuestion: () => void;
  /** How many questions "New question" just put away; 0 when there is nothing to undo. */
  putAway: number;
  onUndo: () => void;
  onCite: (turnId: string, n: number) => void;
  onShowSources: (turnId: string) => void;
  onTogglePassage: (turnId: string, n: number) => void;
  onCloseSources: () => void;
}

const SIDEBAR_BESIDE_CHAT = "(min-width: 768px)";
const SOURCES_BESIDE_CHAT = "(min-width: 1024px)";
/** A mouse or trackpad: focusing the box won't pop up a keyboard over the page. */
const HAS_POINTER = "(pointer: fine)";

export function Workspace(props: Props) {
  const { server, stats, examples, turns, activeTurn, sourcesOpen, onCloseSources } = props;
  const [sidebarOpen, setSidebarOpen] = useState(() => matches(SIDEBAR_BESIDE_CHAT));
  const sidebarMounted = usePresence(sidebarOpen);
  const question = useRef<HTMLDivElement>(null);
  const chat = useRef<HTMLElement>(null);
  const sourcesOverlay = !useMedia(SOURCES_BESIDE_CHAT);
  const sidebarOverlay = !useMedia(SIDEBAR_BESIDE_CHAT);
  const sourcesCover =
    sourcesOverlay && sourcesOpen && activeTurn !== null && showsSources(activeTurn);

  function focusQuestion() {
    if (matches(HAS_POINTER)) question.current?.querySelector("textarea")?.focus();
    else chat.current?.focus({ preventScroll: true });
  }

  // Put the cursor in the question box when the workspace opens.
  useEffect(() => {
    focusQuestion();
  }, []);

  // Escape closes the sources first, then a sidebar that covers the chat.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key !== "Escape") return;
      if (sourcesOpen) onCloseSources();
      else if (!matches(SIDEBAR_BESIDE_CHAT)) setSidebarOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sourcesOpen, onCloseSources]);

  function closeOverlaySidebar() {
    if (!matches(SIDEBAR_BESIDE_CHAT)) setSidebarOpen(false);
  }

  return (
    <div className="flex h-dvh flex-col overflow-clip bg-page text-body">
      <a
        href="#question"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to the question box
      </a>

      <header inert={sourcesCover} className="flex h-14 shrink-0 items-center gap-1.5 border-b border-line px-3">
        <button
          type="button"
          onClick={() => setSidebarOpen((o) => !o)}
          aria-label={sidebarOpen ? "Hide the sidebar" : "Show the sidebar"}
          aria-expanded={sidebarOpen}
          aria-controls={sidebarMounted ? "sidebar" : undefined}
          className="flex size-9 items-center justify-center rounded-lg text-muted transition-colors hover:bg-line hover:text-ink"
        >
          <PanelLeft aria-hidden="true" size={17} />
        </button>
        <h1>
          <Logo />
          <span className="sr-only"> workspace</span>
        </h1>
        <div className="ml-auto flex items-center gap-1">
          <ThemeToggle theme={props.theme} onToggle={props.onToggleTheme} />
          <NavLink
            href="/"
            onNavigate={props.onBack}
            className="flex h-9 items-center gap-1.5 rounded-lg px-3 text-sm font-medium text-muted transition-colors hover:bg-line hover:text-ink"
          >
            <ArrowLeft aria-hidden="true" size={15} /> Home
          </NavLink>
        </div>
      </header>

      <div className="relative flex min-h-0 flex-1 overflow-clip">
        {sidebarOpen && (
          <div
            aria-hidden="true"
            onClick={() => setSidebarOpen(false)}
            className="absolute inset-0 z-20 bg-black/40 md:hidden"
          />
        )}
        {sidebarMounted && (
          <nav
            id="sidebar"
            aria-label="Workspace"
            inert={!sidebarOpen || sourcesCover}
            data-closing={sidebarOpen ? undefined : ""}
            className="pane absolute inset-y-0 left-0 z-30 shrink-0 bg-sunken [--pane:15rem] md:static"
          >
            <div className="flex h-full w-(--pane) flex-col gap-6 overflow-y-auto overscroll-contain px-3 pb-4 pt-3">
              <button
                type="button"
                onClick={() => {
                  props.onNewQuestion();
                  closeOverlaySidebar();
                  focusQuestion();
                }}
                className="flex w-full shrink-0 items-center gap-2 rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm font-medium text-ink transition-colors hover:border-accent hover:text-accent"
              >
                <Plus aria-hidden="true" size={15} /> New question
              </button>

              {turns.length > 0 && (
                <div>
                  <h2 className="px-2 text-[13px] font-medium text-dim">Asked so far</h2>
                  <ol className="mt-1.5">
                    {turns.map((t) => (
                      <li key={t.id}>
                        <a
                          href={`#${t.id}`}
                          onClick={(e) => {
                            e.preventDefault();
                            closeOverlaySidebar();
                            document.getElementById(t.id)?.scrollIntoView?.({ behavior: scrollBehavior(), block: "start" });
                          }}
                          className="block rounded-lg px-2 py-1.5 text-[13px] leading-snug text-muted transition-colors hover:bg-line hover:text-ink"
                        >
                          <span className="line-clamp-2 [overflow-wrap:anywhere]">{t.question}</span>
                        </a>
                      </li>
                    ))}
                  </ol>
                </div>
              )}

              <div className="px-2">
                <h2 className="text-[13px] font-medium text-dim">What it covers</h2>
                <ul className="mt-2 space-y-2">
                  {(stats?.documents ?? []).map((d) => (
                    <li key={d.doc_id}>
                      <span className="block text-sm leading-snug text-ink">{d.short_title}</span>
                      <span className="text-xs text-dim">Text as of {formatDate(d.law_as_of)}</span>
                    </li>
                  ))}
                  {!stats &&
                    [0, 1, 2].map((i) => (
                      <li key={i} aria-hidden="true" className="h-10 animate-pulse rounded-lg bg-line" />
                    ))}
                </ul>
              </div>

              <div className="mt-auto space-y-3 px-2 text-xs leading-relaxed text-dim">
                <p>
                  Search combines exact references, BM25 and Gemini embeddings. A cross-encoder ranks the passages, and
                  each sentence's citation is checked.
                </p>
                <p>
                  <strong className="font-semibold text-muted">Not legal advice.</strong> Questions are sent to Groq and
                  Google Gemini; don't include personal or confidential details.
                </p>
              </div>
            </div>
          </nav>
        )}

        <main
          ref={chat}
          tabIndex={-1}
          inert={sourcesCover || (sidebarOverlay && sidebarOpen)}
          className="flex min-h-0 min-w-0 flex-1 flex-col overflow-clip outline-none"
        >
          <div className="flex-1 overflow-y-auto overscroll-contain px-5 pb-8 pt-4 sm:px-8">
            {turns.length === 0 ? (
              <div className="mx-auto max-w-[680px] pt-[clamp(1rem,12vh,8rem)]">
                <h2 className="text-xl font-semibold tracking-tight text-ink">
                  Ask a company law question
                </h2>
                <p className="mt-1 text-[15px] leading-relaxed text-muted">
                  Type your own below, or start with one of these.
                </p>
                {props.putAway > 0 && (
                  <p role="status" className="mt-3 text-sm text-muted">
                    Cleared {props.putAway} {props.putAway === 1 ? "question" : "questions"}.{" "}
                    <button
                      type="button"
                      onClick={() => {
                        props.onUndo();
                        focusQuestion();
                      }}
                      className="rounded font-semibold text-accent underline underline-offset-4 hover:no-underline"
                    >
                      Undo
                    </button>
                  </p>
                )}
                {examples === null && (
                  <div aria-hidden="true" className="mt-5 space-y-2">
                    {Array.from({ length: 6 }, (_, i) => (
                      <div key={i} className="h-9 animate-pulse rounded-lg bg-line" />
                    ))}
                  </div>
                )}
                {examples !== null && examples.length > 0 && (
                  <>
                    <h3 className="sr-only">Try an example</h3>
                    <ul className="-mx-3 mt-4">
                      {examples.map((q) => (
                        <li key={q}>
                          <button
                            type="button"
                            disabled={props.isExampleDisabled(q)}
                            onClick={() => props.onAskExample(q)}
                            className="w-full rounded-lg px-3 py-2.5 text-left text-[15px] leading-snug text-body transition-colors hover:bg-sunken hover:text-accent disabled:cursor-not-allowed disabled:text-dim"
                          >
                            {q}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            ) : (
              <div className="space-y-12 pt-3">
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
          </div>

          <div ref={question} className="shrink-0 px-4 pb-3 pt-2 sm:px-8">
            {server !== "ready" && (
              <div className="mx-auto mb-2.5 max-w-[680px] px-1">
                <ServerBanner server={server} />
              </div>
            )}
            <AskForm onAsk={props.onAsk} disabled={server !== "ready" || props.busy} initial={props.draft} />
          </div>
        </main>

        {props.sourcesMounted && activeTurn && showsSources(activeTurn) && (
          <SourcesPane
            turn={activeTurn}
            closing={!sourcesOpen}
            overlay={sourcesOverlay}
            onToggle={(n) => props.onTogglePassage(activeTurn.id, n)}
            onClose={onCloseSources}
          />
        )}
      </div>
    </div>
  );
}
