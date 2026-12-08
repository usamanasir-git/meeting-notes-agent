import json
from types import SimpleNamespace as NS

import pytest

from notes_agent.notes import MeetingNotes
from notes_agent.summarizers import (
    MAX_TRANSCRIPT_CHARS,
    ClaudeSummarizer,
    HeuristicSummarizer,
    SummaryError,
    summarize,
)
from notes_agent.transcript import Segment, Transcript, parse_vtt

GOOD = {
    "title": "Launch review",
    "summary": ["Pricing needs work."],
    "decisions": ["Launch on 14 January."],
    "action_items": [{"owner": "Ghost", "task": "Update pricing", "due": "Friday", "timestamp": "01:05"}],
    "open_questions": [],
    "follow_up_email": {"subject": "Next steps", "body": "Hi all"},
}


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.message


class FakeMessages:
    def __init__(self, message):
        self.message = message
        self.kwargs = None

    def stream(self, **kwargs):
        self.kwargs = kwargs
        return FakeStream(self.message)


def claude_with(message):
    messages = FakeMessages(message)
    return ClaudeSummarizer(client=NS(beta=NS(messages=messages))), messages


def reply(text, stop="end_turn"):
    return NS(stop_reason=stop, content=[NS(type="text", text=text)])


TRANSCRIPT = parse_vtt("WEBVTT\n\n00:01:05.000 --> 00:01:08.000\n<v Tom>I'll update pricing by Friday.\n")


def test_claude_request_shape():
    summarizer, messages = claude_with(reply(json.dumps(GOOD)))
    summarizer.summarize(TRANSCRIPT)
    kw = messages.kwargs
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_config"]["effort"] == "medium"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"] and kw["fallbacks"] == "default"
    assert kw["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "[01:05] Tom: I'll update pricing" in kw["messages"][0]["content"]


def test_claude_output_is_validated_and_owners_tidied():
    summarizer, _ = claude_with(reply(json.dumps(GOOD)))
    notes = summarizer.summarize(TRANSCRIPT)
    assert isinstance(notes, MeetingNotes)
    assert notes.action_items[0].owner == "Unassigned"  # "Ghost" never spoke


@pytest.mark.parametrize("message,match", [
    (NS(stop_reason="refusal", content=[]), "declined"),
    (reply('{"title": "x"', stop="max_tokens"), "too long"),
    (reply("not json"), "invalid"),
])
def test_claude_failures_raise_summary_errors(message, match):
    summarizer, _ = claude_with(message)
    with pytest.raises(SummaryError, match=match):
        summarizer.summarize(TRANSCRIPT)


def test_oversized_transcripts_are_refused_not_truncated():
    huge = Transcript([Segment(None, "A", "x" * (MAX_TRANSCRIPT_CHARS + 1))])
    summarizer, messages = claude_with(reply(json.dumps(GOOD)))
    with pytest.raises(SummaryError, match="too long"):
        summarize(huge, summarizer)
    assert messages.kwargs is None  # never sent


def test_heuristic_summarizer_finds_commitments_and_decisions():
    t = parse_vtt(
        "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\n<v Sara>We decided to launch on the 14th.\n\n"
        "00:00:03.000 --> 00:00:04.000\n<v Tom>I'll update the pricing page by Friday.\n\n"
        "00:00:05.000 --> 00:00:06.000\n<v Sara>Should we do a press release?\n"
    )
    notes = HeuristicSummarizer().summarize(t)
    assert notes.decisions == ["We decided to launch on the 14th."]
    item = notes.action_items[0]
    assert item.owner == "Tom" and "pricing page" in item.task and item.timestamp == "00:03"
    assert notes.open_questions == ["Should we do a press release?"]
    assert "Demo mode" in notes.summary[-1]
