"""Build apps/web/public/law-index.json: every section and rule in the corpus with its title
and the number of provisions under it, for the landing page's index of the law.

Reads the committed parse output only. Run from anywhere:
    python scripts/build_law_index.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PARSED = ROOT / "data" / "parsed"
OUT = ROOT / "apps" / "web" / "public" / "law-index.json"
DOCS = ("CA2013", "LLP2008", "DIR-R2014")


def main() -> None:
    docs: list[dict[str, Any]] = []
    for doc_id in DOCS:
        lines = (PARSED / f"{doc_id}.nodes.jsonl").read_text(encoding="utf-8").splitlines()
        nodes: list[dict[str, Any]] = [json.loads(line) for line in lines]
        size = Counter(str(n.get("section_id")) for n in nodes)
        entries = [
            # id, name, title, provisions (the section itself included)
            [n["id"], n["label"].split(", ")[-1], n["title"].rstrip("."), size[n["id"]]]
            for n in nodes
            if n["kind"] in ("section", "rule")
        ]
        docs.append({"doc_id": doc_id, "entries": entries})
    text = json.dumps({"docs": docs}, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text(text + "\n", encoding="utf-8", newline="\n")
    print({d["doc_id"]: len(d["entries"]) for d in docs}, f"{len(text) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
