"""Render notes as Markdown, ready to paste into Notion, Google Docs or an email."""

from __future__ import annotations

from .notes import MeetingNotes

DRAFT_BANNER = "> DRAFT: review before sending."


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "_None._"


def _cell(value: str | None) -> str:
    return (value or "").replace("|", "\\|").replace("\n", " ")


def to_markdown(notes: MeetingNotes) -> str:
    parts = [f"# {notes.title}", "", "## Summary", "", _bullets(notes.summary), "",
             "## Decisions", "", _bullets(notes.decisions), "", "## Action items", ""]
    if notes.action_items:
        parts += ["| Owner | Task | Due | At |", "|---|---|---|---|"]
        parts += [f"| {_cell(a.owner)} | {_cell(a.task)} | {_cell(a.due)} | {_cell(a.timestamp)} |"
                  for a in notes.action_items]
    else:
        parts.append("_None._")
    parts += ["", "## Open questions", "", _bullets(notes.open_questions), "",
              "## Follow-up email", "", DRAFT_BANNER, "",
              f"Subject: {notes.follow_up_email.subject}", "", notes.follow_up_email.body, ""]
    return "\n".join(parts)
