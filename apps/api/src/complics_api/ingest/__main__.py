"""Ingestion CLI.

uv run --group ingest python -m complics_api.ingest fetch    # download sources (network)
uv run --group ingest python -m complics_api.ingest parse    # raw -> data/parsed + report
uv run python -m complics_api.ingest index                   # data/parsed -> index.sqlite
uv run --group ingest python -m complics_api.ingest check    # re-parse, diff vs baseline
"""

from __future__ import annotations

import argparse
import json
import sys

from complics_api.ingest.paths import BASELINE


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="complics_api.ingest")
    parser.add_argument("command", choices=["fetch", "parse", "index", "check", "all"])
    args = parser.parse_args(argv)

    if args.command in {"fetch", "all"}:
        from complics_api.ingest import fetch

        fetch.run()
    if args.command in {"parse", "all"}:
        from complics_api.ingest import pipeline

        report = pipeline.parse_all()
        pipeline.write_report(report)
        print(
            json.dumps({"totals": report["totals"], "exit_checks": report["exit_checks"]}, indent=2)
        )
    if args.command in {"index", "all"}:
        from complics_api.ingest.index import build_index

        path = build_index()
        print(f"index: {path} ({path.stat().st_size:,} bytes)")
    if args.command == "check":
        from complics_api.ingest import pipeline

        before = json.loads(BASELINE.read_text(encoding="utf-8"))
        after = pipeline.parse_all()
        if after != before:
            print("parse output differs from data/parse_baseline.json", file=sys.stderr)
            for key in ("totals", "exit_checks"):
                print(f"{key}: {before.get(key)} -> {after.get(key)}", file=sys.stderr)
            return 1
        print("parse output matches baseline")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
