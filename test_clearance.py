#!/usr/bin/env python3
"""Tomey General Company, LLC — Qwen Book Studio Clearance Gate Test Runner (500-1,000 words).

Runs the full local Qwen controller pipeline on a random topic (or --topic), enforcing:
  - 500 to 1,000 word floor (configurable via --min-words)
  - Sentence-by-sentence review & polish (if enabled in controller config)
  - Deterministic Anti-LLM Style Gate (zero em dashes, filler openers, bullets, signposting, meta-preamble)
  - Persisted SHA-256 clearance receipt in SQLite (reflected in /studio status badge)

Exits with code 0 ONLY when the Clearance Gate PASSES; exits 1 otherwise.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.qwen_controller import qwen_controller  # noqa: E402


async def _run(args: argparse.Namespace) -> int:
    print("=" * 72)
    print("TOMEY GENERAL COMPANY, LLC — QWEN BOOK STUDIO CLEARANCE GATE TEST")
    print("=" * 72)
    print(f"Model      : {args.model or qwen_controller.policy.default_model}")
    print(f"Word Floor : {args.min_words} words")
    print(f"Topic      : {args.topic or '(RANDOM TOPIC)'}")
    print("-" * 72)

    result = await qwen_controller.quick_test_write(
        topic=args.topic,
        min_words=args.min_words,
        model=args.model,
    )

    print(f"Chosen Topic : {result.get('topic')}")
    print(f"Word Count   : {result.get('word_count')} / {result.get('min_words')} floor")
    print(f"Attempts     : {result.get('attempts')}")
    sr = result.get("sentence_review")
    if sr:
        print(
            f"Sentence Rev : {sr.get('sentence_count')} sentences, "
            f"{sr.get('flagged_count')} flagged, {sr.get('rewritten_count')} rewritten"
        )
    print(f"Verdict      : {result.get('clearance_status', 'PASSED' if result.get('passed') else 'REJECTED')}")

    if result.get("passed"):
        print("-" * 72)
        if args.show_prose:
            print(result.get("prose", ""))
            print("-" * 72)
        print("CLEARANCE PASSED — SHA-256 receipt recorded in SQLite.")
        return 0

    print("-" * 72)
    print(f"CLEARANCE REJECTED: {result.get('error', 'Failed Anti-LLM Style Gate')}")
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the 500-1,000 word random-topic Clearance Gate Test against local Qwen."
    )
    parser.add_argument(
        "--min-words",
        type=int,
        default=500,
        help="Minimum word floor (500 to 1000 recommended; allowed 200..1200).",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=None,
        help="Optional topic override. Leave blank to pick a random topic.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Optional local Qwen model override (e.g., qwen3:8b).",
    )
    parser.add_argument(
        "--show-prose",
        action="store_true",
        help="Print the full accepted prose to stdout on pass.",
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
