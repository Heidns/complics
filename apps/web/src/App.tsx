import { useEffect, useRef, useState } from "react";
import type { TurnState } from "./components/Answer.tsx";
import { Landing } from "./components/Landing.tsx";
import { Workspace } from "./components/Workspace.tsx";
import { ApiError, getJSON, getSavedExamples, streamQuery, type SavedAnswer, type Stats } from "./lib/api.ts";
import { matches } from "./lib/format.ts";
import { showsSources } from "./lib/turn.ts";
import { getSessionId } from "./lib/session.ts";
import { useServer } from "./lib/useServer.ts";
import { useTheme } from "./lib/useTheme.ts";

/** The sources pane opens by itself only where it sits beside the chat. */
const PANE_BESIDE_CHAT = "(min-width: 1024px)";

export default function App() {
  const server = useServer();
  const [theme, toggleTheme] = useTheme();
  const [view, setView] = useState<"landing" | "workspace">("landing");
  const [stats, setStats] = useState<Stats | null>(null);
  const [examples, setExamples] = useState<string[] | null>(null);
  const [turns, setTurns] = useState<TurnState[]>([]);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Map<string, SavedAnswer>>(new Map());
  const [activeId, setActiveId] = useState<string | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const sessionId = useRef(getSessionId());
  const bottom = useRef<HTMLDivElement>(null);

  // Saved examples and stats come from a static file, so the landing page and the
  // example answers work while the API is still waking up.
  useEffect(() => {
    const ctrl = new AbortController();
    void getSavedExamples(ctrl.signal).then((data) => {
      if (!data) return;
      setSaved(new Map(data.answers.map((a) => [a.question, a])));
      setStats((s) => s ?? data.stats);
      setExamples((e) => e ?? data.answers.map((a) => a.question));
    });
    return () => ctrl.abort();
  }, []);

  useEffect(() => {
    if (server !== "ready") return;
    const ctrl = new AbortController();
    getJSON<Stats>("/stats", ctrl.signal).then(setStats, () => undefined);
    getJSON<{ questions: string[] }>("/examples", ctrl.signal).then(
      (r) => setExamples(r.questions),
      () => setExamples((e) => e ?? []),
    );
    return () => ctrl.abort();
  }, [server]);

  function update(id: string, change: (t: TurnState) => TurnState) {
    setTurns((all) => all.map((t) => (t.id === id ? change(t) : t)));
  }

  function scrollDown() {
    requestAnimationFrame(() => bottom.current?.scrollIntoView?.({ behavior: "smooth" }));
  }

  function addTurn(turn: TurnState) {
    setTurns((all) => [...all, turn]);
    setActiveId(turn.id);
    setSourcesOpen(showsSources(turn) && matches(PANE_BESIDE_CHAT));
    scrollDown();
  }

  function showSaved(answer: SavedAnswer) {
    addTurn({
      id: `t${Date.now().toString(36)}`,
      question: answer.question,
      sources: answer.sources,
      sentences: answer.sentences,
      done: answer.done,
      openPassage: null,
      saved: true,
    });
  }

  function askExample(question: string) {
    const answer = saved.get(question);
    if (answer) showSaved(answer);
    else void ask(question);
  }

  async function ask(question: string) {
    const id = `t${Date.now().toString(36)}`;
    addTurn({ id, question, sentences: [], openPassage: null });
    setBusy(true);
    let paneOpened = false;
    try {
      for await (const ev of streamQuery(question, sessionId.current)) {
        if (ev.kind === "sources") update(id, (t) => ({ ...t, sources: ev.data }));
        else if (ev.kind === "sentence") {
          update(id, (t) => ({ ...t, sentences: [...t.sentences, ev.data] }));
          // Open the pane with the first verified sentence, not with the passages:
          // until then the answer may still be withheld.
          if (!paneOpened && matches(PANE_BESIDE_CHAT)) {
            paneOpened = true;
            setSourcesOpen(true);
          }
        } else update(id, (t) => ({ ...t, done: ev.data }));
      }
    } catch (err) {
      const message =
        err instanceof ApiError ? err.message : "Couldn't reach CompliCS. Check your connection and try again.";
      update(id, (t) => ({ ...t, error: message }));
    } finally {
      setBusy(false);
    }
  }

  /** Open passage n of a turn in the sources pane (or close it if it is already open). */
  function togglePassage(turnId: string, n: number, keepOpen = false) {
    update(turnId, (t) => ({ ...t, openPassage: t.openPassage === n && !keepOpen ? null : n }));
  }

  if (view === "landing") {
    return (
      <Landing
        stats={stats}
        preview={saved.values().next().value ?? null}
        server={server}
        theme={theme}
        onToggleTheme={toggleTheme}
        onEnter={() => {
          setView("workspace");
          document.documentElement.scrollTop = 0;
        }}
      />
    );
  }

  const ready = server === "ready";
  return (
    <Workspace
      server={server}
      theme={theme}
      onToggleTheme={toggleTheme}
      onBack={() => setView("landing")}
      stats={stats}
      examples={examples}
      turns={turns}
      busy={busy}
      activeTurn={turns.find((t) => t.id === activeId) ?? null}
      sourcesOpen={sourcesOpen}
      bottom={bottom}
      onAsk={(q) => void ask(q)}
      onAskExample={askExample}
      isExampleDisabled={(q) => busy || (!ready && !saved.has(q))}
      onNewQuestion={() => {
        setTurns([]);
        setActiveId(null);
        setSourcesOpen(false);
      }}
      onCite={(turnId, n) => {
        const reopen = !sourcesOpen || activeId !== turnId;
        setActiveId(turnId);
        setSourcesOpen(true);
        togglePassage(turnId, n, reopen);
      }}
      onShowSources={(turnId) => {
        setActiveId(turnId);
        setSourcesOpen(true);
      }}
      onTogglePassage={(turnId, n) => togglePassage(turnId, n)}
      onCloseSources={() => setSourcesOpen(false)}
    />
  );
}
