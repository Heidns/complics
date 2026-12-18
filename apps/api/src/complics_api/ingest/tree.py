"""Generic tree builder: a flat list of paragraphs -> a tree of citable nodes.

Every statute in the corpus uses the same nesting: sub-section (1), clause (a),
sub-clause (i), item (A), with provisos and Explanations hanging off a sub-section or
the section. The builder reads the enumeration marker at the start of each paragraph and
uses list continuity ((c) follows (b)) to decide where it belongs. Indentation, where the
source has it, only breaks ties.

Anything the builder cannot place cleanly is recorded as a warning; the parse report
counts them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from complics_api.ingest.markers import Key, candidate_keys, parse_marker
from complics_api.ingest.models import NodeKind

RANK: dict[str, float] = {
    "section": 0,
    "num": 1,
    "proviso": 1.5,
    "explanation": 1.5,
    "alpha": 2,
    "roman": 3,
    "upper": 4,
    "uroman": 5,
}
KIND_BY_TYPE: dict[str, NodeKind] = {
    "num": "subsection",
    "alpha": "clause",
    "roman": "subclause",
    "upper": "item",
    "uroman": "item",
}
PROVISO_RE = re.compile(r"^(?:\[)?Provided\b")
EXPLANATION_RE = re.compile(r"^(?:\[)?Explanation\b")


@dataclass
class Para:
    text: str
    indent: int = 0


@dataclass
class TreeNode:
    kind: NodeKind
    rank: float
    key: Key | None
    cite: str  # citation suffix relative to the section, e.g. "(2)(a)" or "(1):proviso2"
    indent: int
    texts: list[str] = field(default_factory=list[str])
    children: list[TreeNode] = field(default_factory=list["TreeNode"])
    parent: TreeNode | None = None

    def last_child_of(self, marker_type: str) -> TreeNode | None:
        for child in reversed(self.children):
            if child.key is not None and child.key.type == marker_type:
                return child
        return None

    def count_kind(self, kind: NodeKind) -> int:
        return sum(1 for c in self.children if c.kind == kind)


@dataclass
class BuildResult:
    root: TreeNode
    warnings: list[str]
    gaps: list[str]


def _cite_for(parent: TreeNode, key: Key) -> str:
    return f"{parent.cite}({key.token})"


def _ancestors(node: TreeNode | None) -> list[TreeNode]:
    out: list[TreeNode] = []
    while node is not None:
        out.append(node)
        node = node.parent
    return out


def _choose(
    stack: list[TreeNode], keys: list[Key], last_marker: TreeNode | None
) -> tuple[TreeNode, Key, bool]:
    """Pick (parent, reading of the marker, clean) for a marker paragraph."""
    # 1. Continuity: the marker continues a list that is still open, or one that a
    #    proviso or Explanation interrupted (so search the last marker's ancestors too).
    candidates = list(reversed(stack))
    for node in _ancestors(last_marker):
        if node not in candidates:
            candidates.append(node)
    for node in candidates:
        for key in keys:
            last = node.last_child_of(key.type)
            if last is not None and last.key is not None and key.is_next_after(last.key):
                return node, key, True
    # 2. A list starts: (1), (a), (i) or (A) opens under the deepest node that can hold it.
    starts = [k for k in keys if k.is_start]
    if starts:
        # (i) is roman when an alpha clause is open or the paragraph is indented deeper.
        key = starts[0]
        for node in reversed(stack):
            if RANK[key.type] > node.rank:
                return node, key, True
    # 3. Fallback: not a continuation and not a start. Prefer the reading whose type
    #    already has a list open (a gap in numbering); otherwise the first reading.
    for node in reversed(stack):
        for key in keys:
            if node.last_child_of(key.type) is not None:
                return node, key, False
    key = keys[0]
    for node in reversed(stack):
        if RANK[key.type] > node.rank:
            return node, key, False
    return stack[0], key, False


def build(paras: list[Para]) -> BuildResult:
    root = TreeNode(kind="section", rank=0, key=None, cite="", indent=-1)
    stack: list[TreeNode] = [root]
    warnings: list[str] = []
    gaps: list[str] = []
    last_marker: TreeNode | None = None

    for para in paras:
        text = para.text.strip()
        if not text:
            continue
        # A leading "[" or "1[" marks inserted text; it does not change the structure.
        bare = re.sub(r"^[\[\s.]+", "", text)
        marker = parse_marker(bare)

        if marker is not None:
            # A paragraph can open with two markers, "(4) (i) A company ...": each one
            # becomes a node, and the text goes to the innermost.
            placed: list[TreeNode] = []
            remaining = text
            while marker is not None:
                token, rest = marker
                keys = candidate_keys(token)
                if not keys:
                    warnings.append(f"unreadable marker ({token})")
                    break
                parent, key, clean = _choose(stack, keys, last_marker)
                last = parent.last_child_of(key.type)
                gap_logged = False
                if last is not None and last.key is not None:
                    if key.gap_after(last.key):
                        gaps.append(f"{parent.cite or 's'}: ({last.key.token}) -> ({key.token})")
                        gap_logged = True
                elif not key.is_start:
                    gaps.append(f"{parent.cite or 's'}: list starts at ({key.token})")
                    gap_logged = True
                if not clean and not gap_logged:
                    warnings.append(
                        f"unexpected marker ({token}) under '{parent.cite or 'section'}'"
                    )
                node = TreeNode(
                    kind=KIND_BY_TYPE[key.type],
                    rank=RANK[key.type],
                    key=key,
                    cite=_cite_for(parent, key),
                    indent=para.indent,
                    parent=parent,
                )
                parent.children.append(node)
                if parent not in stack:
                    stack[:] = list(reversed(_ancestors(parent)))
                while stack[-1] is not parent:
                    stack.pop()
                stack.append(node)
                last_marker = node
                placed.append(node)
                remaining = rest
                marker = parse_marker(re.sub(r"^[\[\s]+", "", rest)) if rest else None
            if placed:
                placed[-1].texts.append(text if len(placed) == 1 else remaining)
                if len(placed) > 1:
                    # Keep the outer markers visible in the text, e.g. "(4)".
                    for outer in placed[:-1]:
                        outer.texts.append(f"({outer.key.token})" if outer.key else "")
            else:
                stack[-1].texts.append(text)
            continue
        elif PROVISO_RE.match(text) or EXPLANATION_RE.match(text):
            kind: NodeKind = "proviso" if PROVISO_RE.match(text) else "explanation"
            parent = next(n for n in reversed(stack) if n.rank < RANK[kind])
            n_th = parent.count_kind(kind) + 1
            short = "proviso" if kind == "proviso" else "expl"
            node = TreeNode(
                kind=kind,
                rank=RANK[kind],
                key=None,
                cite=f"{parent.cite}:{short}{n_th}",
                indent=para.indent,
                texts=[text],
                parent=parent,
            )
        else:
            # Continuation text: attach to the deepest open node indented no deeper than
            # this paragraph, and close the lists below it. With no indentation at all
            # (indent 0), the text closes the last list: it belongs to that list's parent.
            target = stack[-1]
            if len(stack) > 1 and para.indent > 0:
                for candidate in reversed(stack):
                    if candidate.indent <= para.indent:
                        target = candidate
                        break
            elif len(stack) > 1 and last_marker is not None:
                target = last_marker.parent or stack[0]
                if target not in stack:
                    stack[:] = list(reversed(_ancestors(target)))
            target.texts.append(text)
            while stack[-1] is not target:
                stack.pop()
            continue

        parent.children.append(node)
        if parent not in stack:
            # Continuing a list that a proviso interrupted: reopen the parent's chain.
            stack[:] = list(reversed(_ancestors(parent)))
        while stack[-1] is not parent:
            stack.pop()
        stack.append(node)

    return BuildResult(root=root, warnings=warnings, gaps=gaps)


def walk(node: TreeNode) -> list[TreeNode]:
    """Pre-order traversal, excluding the root."""
    out: list[TreeNode] = []
    for child in node.children:
        out.append(child)
        out.extend(walk(child))
    return out
