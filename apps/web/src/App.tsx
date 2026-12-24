import { useEffect, useRef, useState } from "react";
import type { TurnState } from "./components/Answer.tsx";
import { Landing } from "./components/Landing.tsx";
import { Workspace } from "./components/Workspace.tsx";
import { ApiError, getJSON, getSavedExamples, streamQuery, type SavedAnswer, type Stats } from "./lib/api.ts";
import { matches } from "./lib/format.ts";
import { scrollBehavior, usePresence, withTransition } from "./lib/motion.ts";
import { savedTurn, showsSources } from "./lib/turn.ts";
import { getSessionId } from "./lib/session.ts";
import { useRoute } from "./lib/useRoute.ts";
import { useServer } from "./lib/useServer.ts";
import { useTheme } from "./lib/useTheme.ts";

/** The sources pane opens by itself only where it sits beside the chat. */
const PANE_BESIDE_CHAT = "(min-width: 1024px)";

export default function App() {
  const server = useServer();
  const [theme, toggleTheme] = useTheme();
  const [stats, setStats] = useState<Stats | null>(null);
  const [examples, setExamples] = useState<string[] | null>(null);
  const [turns, setTurns] = useState<TurnState[]>([]);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Map<string, SavedAnswer>>(new Map());
  const [activeId, setActiveId] = useState<string | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const sessionId = useRef(getSessionId());
  /** The landing page's place, kept for the way back. */
  const landingScroll = useRef(0);
  const [draft, setDraft] = useState("");
  const paneMounted = usePresence(sourcesOpen);
  /** Turns before this one were put away with "New question"; Undo brings them back. */
  const [firstShown, setFirstShown] = useState(0);
  const [undoTo, setUndoTo] = useState(0);
  const shownTurns = turns.slice(firstShown);

  const { route, openWorkspace, openLanding, showExample } = useRoute((next, apply) => {
    if (next.view === "landing") leaveWorkspace(apply);
    else enterWorkspace(apply);
  });
  const { view } = route;

  useEffect(() => {
    document.title =
      view === "workspace" ? "Workspace | CompliCS" : "CompliCS: cited answers on Indian company law";
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute("content", getComputedStyle(document.documentElement).getPropertyValue("--color-page").trim());
  }, [view, theme]);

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

  /** Put the new question at the top, so its answer is read from the start. */
  function scrollToTurn(id: string) {
    requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView?.({ behavior: scrollBehavior(), block: "start" }));
  }

  function addTurn(turn: TurnState) {
    setTurns((all) => [...all, turn]);
    setActiveId(turn.id);
    setSourcesOpen(showsSources(turn) && matches(PANE_BESIDE_CHAT));
    scrollToTurn(turn.id);
  }

  function askExample(question: string) {
    const answer = saved.get(question);
    if (answer) addTurn(savedTurn(`t${Date.now().toString(36)}`, answer));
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

  const ready = server === "ready";

  function enterWorkspace(change: () => void) {
    landingScroll.current = document.documentElement.scrollTop;
    withTransition(() => {
      change();
      document.documentElement.scrollTo?.({ top: 0, behavior: "instant" });
    });
  }

  function leaveWorkspace(change: () => void) {
    // Keep an unsent question for the next visit.
    const box = document.getElementById("question");
    const unsent = box instanceof HTMLTextAreaElement ? box.value : "";
    withTransition(() => {
      setDraft(unsent);
      change();
      requestAnimationFrame(() => {
        document.documentElement.scrollTo?.({ top: landingScroll.current, behavior: "instant" });
        document.getElementById("open-workspace")?.focus({ preventScroll: true });
      });
    });
  }

  function enter(then?: () => void) {
    enterWorkspace(() => {
      openWorkspace();
      then?.();
    });
  }

  if (view === "landing") {
    return (
      <Landing
        stats={stats}
        answers={[...saved.values()]}
        selected={route.example < saved.size ? route.example : 0}
        onSelect={showExample}
        server={server}
        theme={theme}
        onToggleTheme={() => withTransition(toggleTheme)}
        onEnter={() => enter()}
        onAsk={(q) =>
          enter(() => {
            // Until the server is awake the question waits in the box.
            if (ready && !busy && q.length >= 3) void ask(q);
            else setDraft(q);
          })
        }
        onOpenExample={(q) => enter(() => askExample(q))}
        onDraft={(q) => enter(() => setDraft(q))}
      />
    );
  }

  return (
    <Workspace
      server={server}
      theme={theme}
      onToggleTheme={() => withTransition(toggleTheme)}
      onBack={() => openLanding(leaveWorkspace)}
      stats={stats}
      examples={examples}
      turns={shownTurns}
      busy={busy}
      activeTurn={shownTurns.find((t) => t.id === activeId) ?? null}
      sourcesOpen={sourcesOpen}
      sourcesMounted={paneMounted}
      draft={draft}
      onAsk={(q) => void ask(q)}
      onAskExample={askExample}
      isExampleDisabled={(q) => busy || (!ready && !saved.has(q))}
      onNewQuestion={() => {
        if (shownTurns.length > 0) {
          setUndoTo(firstShown);
          setFirstShown(turns.length);
        }
        setSourcesOpen(false);
      }}
      putAway={shownTurns.length === 0 ? turns.length - undoTo : 0}
      onUndo={() => setFirstShown(undoTo)}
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
