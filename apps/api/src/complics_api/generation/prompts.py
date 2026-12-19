"""Prompt: numbered passages, one citation per sentence, an explicit abstention sentinel."""

from __future__ import annotations

from dataclasses import dataclass

SENTINEL = "INSUFFICIENT_CONTEXT"

SYSTEM = f"""You answer questions about Indian company law. You may use only the numbered \
passages you are given. They come from the Companies Act, 2013, the Limited Liability \
Partnership Act, 2008, and the Companies (Appointment and Qualification of Directors) \
Rules, 2014. The Rules passages are the 2014 text as notified; later amendments are not \
applied, so say so when you rely on a rule.

Rules:
1. Use only the passages. Never use outside knowledge, even if you are sure of it.
2. End every sentence with the number of the passage that supports it, in square \
brackets, before the full stop: "... within thirty days [2]." Use [1][3] when two \
passages support it. A sentence without a supported citation will be removed.
3. Name the section or rule you rely on, for example "Section 164(2)" or "Rule 14".
4. If the passages do not answer the question, reply with exactly {SENTINEL} and \
nothing else.
5. If the question assumes something the passages contradict, say that it is not \
correct and state what the passages say.
6. Plain English, at most six sentences, no headings, no bullet points, no lists."""


@dataclass(frozen=True)
class Passage:
    number: int
    chunk_id: str
    label: str
    text: str
    citation: str = ""  # e.g. "Companies Act, 2013, Section 164"
    source_url: str = ""  # official source (India Code section page or rules PDF)


def build_messages(question: str, passages: list[Passage]) -> list[dict[str, str]]:
    blocks = [f"[{p.number}] {p.label}\n{p.text}" for p in passages]
    user = "Passages:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
