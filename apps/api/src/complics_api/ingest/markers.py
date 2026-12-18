"""Enumeration markers used in Indian statutes: (1), (1A), (a), (aa), (i), (ia), (A)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

MarkerType = Literal["num", "alpha", "roman", "upper", "uroman"]

MARKER_RE = re.compile(r"^\(\s*([0-9]+[A-Z]{0,2}|[a-z]{1,5}|[A-Z]{1,2})\s*\)\]?\s*")
_ROMAN_RE = re.compile(r"^(x{0,3})(ix|iv|v?i{0,3})$")
_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10}


def roman_value(token: str) -> int | None:
    if not token or not _ROMAN_RE.match(token):
        return None
    total, prev = 0, 0
    for ch in reversed(token):
        val = _ROMAN_VALUES[ch]
        total = total - val if val < prev else total + val
        prev = max(prev, val)
    return total


@dataclass(frozen=True)
class Key:
    """A marker split into a sortable base and an insertion suffix: 1A -> (1, 'A')."""

    type: MarkerType
    token: str
    base: int
    suffix: str

    def is_next_after(self, prev: Key) -> bool:
        """True if self can directly follow prev in a numbered list (insertions allowed)."""
        if self.type != prev.type:
            return False
        if self.base == prev.base:
            return self.suffix > prev.suffix
        return self.base == prev.base + 1

    def gap_after(self, prev: Key) -> int:
        """How many base numbers are skipped between prev and self (0 = no gap)."""
        if self.type != prev.type or self.base <= prev.base:
            return 0
        return self.base - prev.base - 1

    @property
    def is_start(self) -> bool:
        return self.base == 1 and not self.suffix


def num_key(token: str) -> Key:
    m = re.match(r"^([0-9]+)([A-Z]*)$", token)
    if not m:
        msg = f"not a numeric marker: {token}"
        raise ValueError(msg)
    return Key("num", token, int(m.group(1)), m.group(2))


def alpha_key(token: str) -> Key:
    # (a), (aa), (ab), (b), (ba) ... the first letter is the base, the rest an insertion.
    return Key("alpha", token, ord(token[0]) - ord("a") + 1, token[1:])


def roman_key(token: str) -> Key | None:
    # (i), (ia), (ii), (iia) ... longest valid roman prefix, then an insertion suffix.
    for cut in range(len(token), 0, -1):
        value = roman_value(token[:cut])
        if value is not None and (cut == len(token) or token[cut:] in {"a", "b", "c", "d"}):
            return Key("roman", token, value, token[cut:])
    return None


def upper_key(token: str) -> Key:
    return Key("upper", token, ord(token[0]) - ord("A") + 1, token[1:])


def parse_marker(text: str) -> tuple[str, str] | None:
    """Return (token, rest of text) if the paragraph starts with a marker."""
    m = MARKER_RE.match(text)
    if not m:
        return None
    return m.group(1), text[m.end() :]


def candidate_keys(token: str) -> list[Key]:
    """All readings of a token. Lower-case tokens like (i) or (v) can be roman or alpha."""
    if token[0].isdigit():
        return [num_key(token)]
    if token.isupper():
        keys = []
        value = roman_value(token.lower())
        if value is not None:
            keys.append(Key("uroman", token, value, ""))
        keys.append(upper_key(token))
        # (I) is roman when it opens a list; (I) after (H) is a letter. Continuity
        # in the tree builder picks the right reading.
        return keys
    keys: list[Key] = []
    rk = roman_key(token)
    if rk is not None:
        keys.append(rk)
    if len(token) <= 3:
        keys.append(alpha_key(token))
    return keys
