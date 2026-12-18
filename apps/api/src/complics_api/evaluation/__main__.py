"""uv run python -m complics_api.evaluation retrieval|gate|baseline [--embedder SPEC] [--offline]"""

from __future__ import annotations

import argparse

from complics_api.evaluation.run import gate, run_retrieval, save_baseline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="complics_api.evaluation")
    parser.add_argument(
        "command", choices=["retrieval", "gate", "baseline", "tune-gates", "answers"]
    )
    parser.add_argument("--embedder", default=None)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--judge", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "retrieval":
        run_retrieval(args.embedder, args.offline)
        return 0
    if args.command == "answers":
        from complics_api.evaluation.answers import run

        run(args.fresh, args.judge)
        return 0
    if args.command == "tune-gates":
        from complics_api.evaluation.gates import tune

        print(tune(args.embedder or "ollama:nomic-embed-text"))
        return 0
    if args.command == "gate":
        return gate(args.embedder)
    if not args.embedder:
        parser.error("baseline needs --embedder (the name in results/, e.g. gemini:...@768)")
    save_baseline(args.embedder)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
