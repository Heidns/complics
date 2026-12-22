import { CornerDownLeft, SendHorizontal, Shield } from "lucide-react";
import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

export const MAX_CHARS = 1000;
const MIN_HEIGHT = 44;
const MAX_HEIGHT = 180;

interface Props {
  onAsk: (q: string) => void;
  disabled: boolean;
}

export function AskForm({ onAsk, disabled }: Props) {
  const [text, setText] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  const trimmed = text.trim();
  const tooLong = text.length > MAX_CHARS;
  const canSend = !disabled && trimmed.length >= 3 && !tooLong;

  // Grow with the text, from one line up to about five.
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(Math.max(el.scrollHeight, MIN_HEIGHT), MAX_HEIGHT)}px`;
    el.style.overflowY = el.scrollHeight > MAX_HEIGHT ? "auto" : "hidden";
  }, [text]);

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
    <form onSubmit={submit} className="mx-auto flex max-w-[760px] flex-col gap-2">
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <div className="flex items-end gap-2.5 rounded-xl border border-line-strong bg-surface px-3.5 py-3 transition-colors focus-within:border-accent">
        <textarea
          id="question"
          ref={box}
          rows={1}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKey}
          placeholder="Ask about the Companies Act, the LLP Act or the Directors' Rules…"
          aria-describedby="question-help"
          className="block h-11 min-h-11 w-full flex-1 resize-none overflow-y-hidden bg-transparent text-sm leading-[22px] text-body placeholder:text-dim focus:outline-none"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Ask"
          className="flex size-[34px] shrink-0 items-center justify-center rounded-lg bg-accent-fill text-white transition-colors hover:bg-accent-fill-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:bg-slate-400/15 disabled:text-dim"
        >
          <SendHorizontal aria-hidden="true" size={15} />
        </button>
      </div>
      <div id="question-help" className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[11px] text-dim">
        <p className="flex items-center gap-1.5">
          <Shield aria-hidden="true" size={10} className="text-accent" />
          Each question is answered on its own. For a follow-up, name the Act and section.
        </p>
        <p className="flex items-center gap-3">
          <span className={tooLong ? "text-danger" : undefined}>
            {text.length.toLocaleString("en-IN")} / {MAX_CHARS.toLocaleString("en-IN")} characters
          </span>
          <span className="hidden items-center gap-1 sm:flex" aria-hidden="true">
            <CornerDownLeft size={10} /> Enter to send
          </span>
        </p>
      </div>
    </form>
  );
}
