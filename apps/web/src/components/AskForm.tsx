import { ArrowUp } from "lucide-react";
import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

export const MAX_CHARS = 1000;
const MIN_HEIGHT = 40;
const MAX_HEIGHT = 180;
/** The counter appears only when the limit is getting close. */
const COUNT_FROM = 800;

interface Props {
  onAsk: (q: string) => void;
  disabled: boolean;
  /** Text to start with, carried over from the landing page. */
  initial?: string;
}

export function AskForm({ onAsk, disabled, initial = "" }: Props) {
  const [text, setText] = useState(initial);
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
    // Enter that confirms a word in an input method (Hindi, Tamil…) must not send.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto max-w-[680px]">
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <div className="vt-ask flex items-end gap-2 rounded-xl border border-line-strong bg-surface py-1 pl-3.5 pr-1 transition-[border-color,box-shadow] duration-300 focus-within:border-accent focus-within:shadow-[0_6px_20px_-12px_rgb(14_90_119/0.45)]">
        <textarea
          id="question"
          name="question"
          autoComplete="off"
          enterKeyHint="send"
          ref={box}
          rows={1}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKey}
          placeholder="Ask about company law…"
          aria-describedby="question-help"
          className="block h-10 min-h-10 w-full min-w-0 flex-1 resize-none overflow-y-hidden bg-transparent py-2 text-base leading-6 sm:text-[15px] text-ink placeholder:text-dim focus:outline-none"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Ask"
          className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-accent-fill text-white transition duration-300 ease-fluid hover:bg-accent-fill-hover active:scale-95 disabled:cursor-not-allowed disabled:bg-sunken disabled:text-dim"
        >
          <ArrowUp aria-hidden="true" size={17} />
        </button>
      </div>
      <div id="question-help" className="mt-2 flex flex-wrap justify-between gap-x-4 px-1 text-xs leading-snug text-dim">
        <p>Each question is answered on its own. For a follow-up, name the Act and section.</p>
        {text.length >= COUNT_FROM && (
          <p className={`tabular-nums ${tooLong ? "text-danger" : ""}`}>
            {text.length.toLocaleString("en-IN")} / {MAX_CHARS.toLocaleString("en-IN")} characters
          </p>
        )}
      </div>
    </form>
  );
}
