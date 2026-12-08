from notes_agent.notes import ActionItem, Email, MeetingNotes, notes_json_schema, tidy_owners
from notes_agent.render import DRAFT_BANNER, to_markdown


def sample(**overrides):
    data = dict(
        title="Launch review",
        summary=["Pricing page needs an update before launch."],
        decisions=["Launch on 14 January."],
        action_items=[ActionItem(owner="Tom Reid", task="Update the pricing page", due="Friday", timestamp="01:05")],
        open_questions=["Do we need a press release?"],
        follow_up_email=Email(subject="Launch review: next steps", body="Hi all,\n\nThanks for today."),
    )
    data.update(overrides)
    return MeetingNotes(**data)


def test_schema_is_strict_for_structured_outputs():
    schema = notes_json_schema()

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)
    assert "follow_up_email" in schema["properties"]


def test_owners_not_in_the_meeting_become_unassigned():
    notes = sample(action_items=[
        ActionItem(owner="Tom Reid", task="a", due=None, timestamp=None),
        ActionItem(owner="tom reid", task="b", due=None, timestamp=None),
        ActionItem(owner="Elon", task="c", due=None, timestamp=None),
        ActionItem(owner="", task="d", due=None, timestamp=None),
    ])
    fixed = tidy_owners(notes, ["Sara Khan", "Tom Reid"])
    assert [a.owner for a in fixed.action_items] == ["Tom Reid", "Tom Reid", "Unassigned", "Unassigned"]


def test_owners_are_kept_when_transcript_has_no_speakers():
    notes = sample()
    assert tidy_owners(notes, []).action_items[0].owner == "Tom Reid"


def test_markdown_has_every_section_and_the_draft_banner():
    md = to_markdown(sample())
    for heading in ["# Launch review", "## Summary", "## Decisions", "## Action items",
                    "## Open questions", "## Follow-up email"]:
        assert heading in md
    assert "| Tom Reid | Update the pricing page | Friday | 01:05 |" in md
    assert DRAFT_BANNER in md and "Subject: Launch review: next steps" in md


def test_markdown_handles_empty_sections():
    md = to_markdown(sample(decisions=[], action_items=[], open_questions=[]))
    assert md.count("_None._") == 3


def test_markdown_escapes_table_pipes():
    md = to_markdown(sample(action_items=[ActionItem(owner="Tom", task="Fix a|b", due=None, timestamp=None)]))
    assert "Fix a\\|b" in md
