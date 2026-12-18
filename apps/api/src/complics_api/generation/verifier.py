"""Gate 3: split the stream into sentences and check each one's citations.

A sentence is sent only when it ends and carries at least one [n] that points at a
passage the model was given. Markers that point nowhere are removed. A sentence with
no valid marker is held back and counted. Nothing unverified is ever sent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from complics_api.generation.prompts import SENTINEL

MARKER_RE = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")
# A sentence ends at . ! or ? (optionally followed by markers or a closing quote or
# bracket), then whitespace. Abbreviations common in statutes do not end sentences.
END_RE = re.compile(r"[.!?](?:[\"')\]]|\s*\[\d{1,2}(?:\s*,\s*\d{1,2})*\])*(?=\s)")
ABBREVIATIONS = re.compile(
    r"(?:\b(?:s|ss|sub-s|r|No|Nos|Rs|cl|viz|i\.e|e\.g|etc|Sch|Art|para|w\.e\.f|Ltd|Pvt|Co))$",
    re.IGNORECASE,
)


@dataclass
class Sentence:
    text: str
    citations: list[int]


@dataclass
class SentenceVerifier:
    n_passages: int
    buffer: str = ""
    sent: list[Sentence] = field(default_factory=list[Sentence])
    held: list[str] = field(default_factory=list[str])
    removed_markers: int = 0
    abstained: bool = False

    def feed(self, piece: str) -> list[Sentence]:
        """Add streamed text; return the sentences that are now complete and verified."""
        self.buffer += piece
        if self._looks_like_sentinel():
            return []
        out: list[Sentence] = []
        while True:
            cut = self._next_end()
            if cut is None:
                break
            raw, self.buffer = self.buffer[:cut], self.buffer[cut:].lstrip()
            checked = self._check(raw)
            if checked:
                out.append(checked)
        return out

    def finish(self) -> list[Sentence]:
        rest, self.buffer = self.buffer.strip(), ""
        if rest.startswith(SENTINEL) or (not self.sent and SENTINEL in rest):
            self.abstained = True
            return []
        checked = self._check(rest) if rest else None
        return [checked] if checked else []

    @property
    def total(self) -> int:
        return len(self.sent) + len(self.held)

    def _looks_like_sentinel(self) -> bool:
        head = self.buffer.lstrip()
        return not self.sent and not self.held and SENTINEL.startswith(head[: len(SENTINEL)])

    def _next_end(self) -> int | None:
        for m in END_RE.finditer(self.buffer):
            if m.group(0)[0] == ".":
                before = self.buffer[: m.start()]
                nxt = self.buffer[m.end() :].lstrip()[:1]
                if ABBREVIATIONS.search(before):
                    continue  # "s. 164", "Rs. 10", "i.e. the"
                if nxt and (nxt.islower() or nxt.isdigit()):
                    continue  # not followed by a new sentence
            return m.end()
        return None

    def _check(self, raw: str) -> Sentence | None:
        valid: list[int] = []

        def keep(m: re.Match[str]) -> str:
            nums = [int(x) for x in re.split(r"\s*,\s*", m.group(1))]
            good = [n for n in nums if 1 <= n <= self.n_passages]
            self.removed_markers += len(nums) - len(good)
            valid.extend(good)
            return "".join(f"[{n}]" for n in good)

        text = re.sub(r"\s+(?=[.!?]$)", "", MARKER_RE.sub(keep, raw).strip())
        text = re.sub(r"\s{2,}", " ", text)
        if not valid:
            self.held.append(raw.strip())
            return None
        sentence = Sentence(text, list(dict.fromkeys(valid)))
        self.sent.append(sentence)
        return sentence
