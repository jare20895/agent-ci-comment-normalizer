from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .normalizer import NormalizeError, normalize_ci_log


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ci-comment-normalizer",
        description="Normalize noisy CI logs into compact Markdown or JSON summaries.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    summarize = subparsers.add_parser("summarize", help="Summarize one CI log file.")
    summarize.add_argument("input", type=Path, help="Path to a CI log file.")
    summarize.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format.",
    )
    summarize.add_argument("--output", type=Path, help="Optional output file.")
    summarize.add_argument(
        "--max-items",
        type=int,
        default=5,
        help="Maximum number of failure or warning lines to capture.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "summarize":
        parser.error(f"Unsupported command: {args.command}")

    try:
        text = args.input.read_text(encoding="utf-8")
        summary = normalize_ci_log(args.input, text, max_items=args.max_items)
    except FileNotFoundError:
        parser.exit(2, f"error: input file not found: {args.input}\n")
    except NormalizeError as exc:
        parser.exit(2, f"error: {exc}\n")

    rendered = summary.to_markdown() if args.format == "markdown" else summary.to_json() + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
