"""Turn a transcript into MeetingNotes: Claude for real use, a heuristic for keyless demos."""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

from pydantic import ValidationError

from .notes import UNASSIGNED, ActionItem, Email, MeetingNotes, notes_json_schema, tidy_owners
from .transcript import Transcript, format_time

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# ~150k tokens of English. Larger meetings fail loudly instead of being silently cut.
MAX_TRANSCRIPT_CHARS = 600_000

SYSTEM_PROMPT = """You turn meeting transcripts into notes for busy people.

Rules:
- Use only what was said. Never invent decisions, owners, dates or numbers.
- A decision is something the group agreed. Ideas and suggestions are not decisions.
- An action item needs a clear commitment ("I'll...", "Tom will...", "can you... / yes"). The owner is \
the person who committed, spelled exactly as in the transcript; use "Unassigned" if nobody did. Keep the \
due date in the words used ("Friday", "end of month"), or null. Copy the [mm:ss] timestamp where it was \
agreed, without brackets, or null if the transcript has none.
- Open questions are questions raised and left unanswered.
- The follow-up email is a short, friendly plain-text draft to the attendees: thank them, list decisions \
and action items with owners, and mention open questions. No sign-off name; the sender adds it.
- Write in the language of the meeting."""


class SummaryError(Exception):
    """The notes couldn't be produced."""


class Summarizer(Protocol):
    def summarize(self, transcript: Transcript) -> MeetingNotes: ...


def summarize(transcript: Transcript, summarizer: Summarizer) -> MeetingNotes:
    if transcript.char_count > MAX_TRANSCRIPT_CHARS:
        raise SummaryError(
            f"Transcript is too long ({transcript.char_count:,} characters; limit {MAX_TRANSCRIPT_CHARS:,}). "
            "Split the meeting into parts and summarise each."
        )
    return summarizer.summarize(transcript)


class ClaudeSummarizer:
    def __init__(self, client: Any = None, model: str = DEFAULT_MODEL, effort: str = "medium"):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self.client = client
        self.model = model
        self.effort = effort

    def summarize(self, transcript: Transcript) -> MeetingNotes:
        speakers = ", ".join(transcript.speakers) or "not labelled"
        user = f"Speakers: {speakers}\n\n<transcript>\n{transcript.to_prompt_text()}\n</transcript>"
        # Streaming: long transcripts and long outputs would otherwise risk HTTP timeouts.
        with self.client.beta.messages.stream(
            model=self.model,
            max_tokens=16000,
            system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": notes_json_schema()},
            },
            betas=[FALLBACK_BETA],
            fallbacks="default",
        ) as stream:
            message = stream.get_final_message()

        if message.stop_reason == "refusal":
            raise SummaryError("The model declined to summarise this transcript.")
        if message.stop_reason == "max_tokens":
            raise SummaryError("The notes were too long to finish. Try a shorter transcript.")
        text = next((b.text for b in message.content if b.type == "text"), "")
        try:
            notes = MeetingNotes.model_validate(json.loads(text))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise SummaryError(f"The model returned invalid notes: {exc}") from exc
        return tidy_owners(notes, transcript.speakers)


_COMMIT = re.compile(r"\b(i'll|i will|we'll|we will|i can|let me|action:|todo:)\b", re.I)
_DECIDE = re.compile(r"\b(decided|agreed|we'll go with|let's go with|final decision)\b", re.I)
_DUE = re.compile(r"\b(today|tomorrow|tonight|by \w+day|on \w+day|next week|end of (?:the )?(?:week|month))\b", re.I)


class HeuristicSummarizer:
    """Keyword rules, no model. Good enough to try the tool; set ANTHROPIC_API_KEY for real notes."""

    def summarize(self, transcript: Transcript) -> MeetingNotes:
        decisions, actions, questions = [], [], []
        for seg in transcript.segments:
            stamp = format_time(seg.start) if seg.start is not None else None
            if _DECIDE.search(seg.text):
                decisions.append(seg.text)
            elif _COMMIT.search(seg.text):
                due = _DUE.search(seg.text)
                actions.append(ActionItem(owner=seg.speaker or UNASSIGNED, task=seg.text,
                                          due=due.group(0) if due else None, timestamp=stamp))
            elif seg.text.rstrip().endswith("?"):
                questions.append(seg.text)
        people = ", ".join(transcript.speakers) or "the team"
        summary = [f"Meeting with {people}: {len(transcript.segments)} lines of transcript.",
                   "Demo mode: these notes come from keyword rules. Set ANTHROPIC_API_KEY for real summaries."]
        body = "Hi all,\n\nThanks for today. Action items:\n" + (
            "\n".join(f"- {a.owner}: {a.task}" for a in actions) or "- none recorded")
        return MeetingNotes(title="Meeting notes", summary=summary, decisions=decisions, action_items=actions,
                            open_questions=questions, follow_up_email=Email(subject="Follow-up from today",
                                                                            body=body))
