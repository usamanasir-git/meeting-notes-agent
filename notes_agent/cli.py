"""Command line: `notes-agent meeting.vtt -o notes.md --json notes.json`."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .render import to_markdown
from .summarizers import DEFAULT_MODEL, ClaudeSummarizer, HeuristicSummarizer, Summarizer, SummaryError, summarize
from .transcript import TranscriptError, load


def pick_summarizer(demo: bool, model: str) -> Summarizer:
    if demo:
        return HeuristicSummarizer()
    return ClaudeSummarizer(model=model)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="notes-agent", description="Meeting transcript in, notes out.")
    parser.add_argument("file", help="Transcript (.vtt, .srt, .txt) or audio with the [audio] extra")
    parser.add_argument("-o", "--output", help="Write Markdown notes here (default: print)")
    parser.add_argument("--json", dest="json_path", help="Also write the notes as JSON")
    parser.add_argument("--model", default=os.environ.get("CLAUDE_MODEL", DEFAULT_MODEL))
    parser.add_argument("--demo", action="store_true", help="Keyword rules instead of Claude (no API key needed)")
    args = parser.parse_args(argv)

    try:
        transcript = load(args.file)
        notes = summarize(transcript, pick_summarizer(args.demo, args.model))
    except (TranscriptError, SummaryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    markdown = to_markdown(notes)
    if args.output:
        Path(args.output).write_text(markdown, encoding="utf-8")
        print(f"Notes written to {args.output}", file=sys.stderr)
    else:
        print(markdown)
    if args.json_path:
        Path(args.json_path).write_text(notes.model_dump_json(indent=2), encoding="utf-8")
    return 0


def run() -> None:
    sys.exit(main())


if __name__ == "__main__":
    run()
