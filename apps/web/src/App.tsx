import { useEffect, useRef, useState } from "react";
import { Answer, type TurnState } from "./components/Answer.tsx";
import { AskForm } from "./components/AskForm.tsx";
import { Landing } from "./components/Landing.tsx";
import { ApiError, getJSON, getSavedExamples, streamQuery, type SavedAnswer, type Stats } from "./lib/api.ts";
import { getSessionId } from "./lib/session.ts";
import { useServer } from "./lib/useServer.ts";
import { useTheme } from "./lib/useTheme.ts";

export default function App() {
  const server = useServer();
  const [theme, toggleTheme] = useTheme();
  const [stats, setStats] = useState<Stats | null>(null);
  const [examples, setExamples] = useState<string[] | null>(null);
  const [turns, setTurns] = useState<TurnState[]>([]);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Map<string, SavedAnswer>>(new Map());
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

  function showSaved(answer: SavedAnswer) {
    const id = `t${Date.now().toString(36)}`;
    setTurns((all) => [
      ...all,
      { id, question: answer.question, sources: answer.sources, sentences: answer.sentences, done: answer.done, openPassage: null, saved: true },
    ]);
    requestAnimationFrame(() => bottom.current?.scrollIntoView?.({ behavior: "smooth" }));
  }

  function askExample(question: string) {
    const answer = saved.get(question);
    if (answer) showSaved(answer);
    else void ask(question);
  }

  async function ask(question: string) {
    const id = `t${Date.now().toString(36)}`;
    setTurns((all) => [...all, { id, question, sentences: [], openPassage: null }]);
    setBusy(true);
    requestAnimationFrame(() => bottom.current?.scrollIntoView?.({ behavior: "smooth" }));
    try {
      for await (const ev of streamQuery(question, sessionId.current)) {
        if (ev.kind === "sources") update(id, (t) => ({ ...t, sources: ev.data }));
        else if (ev.kind === "sentence")
          update(id, (t) => ({ ...t, sentences: [...t.sentences, ev.data] }));
        else update(id, (t) => ({ ...t, done: ev.data }));
      }
    } catch (err) {
      const message =
        err instanceof ApiError ? err.message : "Couldn't reach CompliCS. Check your connection and try again.";
      update(id, (t) => ({ ...t, error: message }));
    } finally {
      setBusy(false);
    }
  }

  const ready = server === "ready";
  return (
    <div className="min-h-screen bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <a href="#question" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:px-3 focus:py-2 focus:text-slate-900">
        Skip to the question box
      </a>
      <header className="border-b border-slate-200 dark:border-slate-800">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3">
          <h1 className="text-lg font-semibold tracking-tight">
            Compli<span className="text-indigo-600 dark:text-indigo-400">CS</span>
          </h1>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-indigo-500 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            {theme === "dark" ? "Light" : "Dark"} theme
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-3xl space-y-8 px-4 py-8">
        {server !== "ready" && (
          <p
            role="status"
            className={`rounded-lg border px-4 py-3 text-sm ${
              server === "down"
                ? "border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
                : "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
            }`}
          >
            {server === "checking" && "Connecting to the server…"}
            {server === "waking" &&
              "Waking the server. The free host sleeps when idle, so the first visit can take up to a minute."}
            {server === "down" && "The server isn't responding. Please try again later."}
          </p>
        )}

        {turns.length === 0 ? (
          <Landing
            stats={stats}
            examples={examples}
            onAsk={askExample}
            isDisabled={(q) => busy || (!ready && !saved.has(q))}
          />
        ) : (
          <div className="space-y-10">
            {turns.map((t) => (
              <Answer
                key={t.id}
                turn={t}
                onOpen={(turnId, n) => update(turnId, (x) => ({ ...x, openPassage: n }))}
              />
            ))}
          </div>
        )}
        <div ref={bottom} />

        <div className="sticky bottom-0 -mx-4 bg-white/95 px-4 pb-4 pt-2 backdrop-blur dark:bg-slate-950/95">
          <AskForm onAsk={(q) => void ask(q)} disabled={!ready || busy} />
        </div>
      </main>

      <footer className="border-t border-slate-200 dark:border-slate-800">
        <div className="mx-auto max-w-3xl space-y-1 px-4 py-4 text-xs text-slate-600 dark:text-slate-400">
          <p>
            <strong className="font-semibold text-slate-800 dark:text-slate-200">Not legal advice.</strong>{" "}
            CompliCS explains the text of the law and can be wrong or out of date; the Directors' Rules are
            the 2014 text without later amendments. Check the cited section, and consult a professional
            before acting.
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
