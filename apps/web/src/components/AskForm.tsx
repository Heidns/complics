import { useState, type FormEvent, type KeyboardEvent } from "react";

export const MAX_CHARS = 1000;

interface Props {
  onAsk: (q: string) => void;
  disabled: boolean;
}

export function AskForm({ onAsk, disabled }: Props) {
  const [text, setText] = useState("");
  const trimmed = text.trim();
  const tooLong = text.length > MAX_CHARS;
  const canSend = !disabled && trimmed.length >= 3 && !tooLong;

  function submit(e?: FormEvent) {
    e?.preventDefault();
    if (!canSend) return;
    onAsk(trimmed);
    setText("");
  }

  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <div className="flex items-end gap-2 rounded-xl border border-slate-300 bg-white p-2 shadow-sm focus-within:border-indigo-500 dark:border-slate-600 dark:bg-slate-900">
        <textarea
          id="question"
          rows={2}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKey}
          placeholder="e.g. Who cannot be appointed as a director?"
          aria-describedby="question-help"
          className="max-h-48 min-h-12 flex-1 resize-y bg-transparent px-2 py-1 text-slate-900 placeholder:text-slate-500 focus:outline-none dark:text-slate-100 dark:placeholder:text-slate-400"
        />
        <button
          type="submit"
          disabled={!canSend}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-500 disabled:cursor-not-allowed disabled:bg-slate-400 dark:disabled:bg-slate-600"
        >
          Ask
        </button>
      </div>
      <p id="question-help" className={`text-right text-xs ${tooLong ? "text-red-700 dark:text-red-300" : "text-slate-600 dark:text-slate-400"}`}>
        {text.length.toLocaleString("en-IN")} / {MAX_CHARS.toLocaleString("en-IN")} characters
      </p>
    </form>
  );
}
