"""The shape of the notes, as Pydantic models, plus the JSON schema Claude must follow."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

UNASSIGNED = "Unassigned"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ActionItem(_Strict):
    owner: str = Field(description="Name of the person who committed to it, exactly as they appear, or 'Unassigned'.")
    task: str = Field(description="What will be done, starting with a verb.")
    due: str | None = Field(description="When it's due, as said in the meeting ('Friday', '14 Jan'), or null.")
    timestamp: str | None = Field(description="mm:ss where it was agreed, copied from the transcript, or null.")


class Email(_Strict):
    subject: str
    body: str = Field(description="Plain-text follow-up email to the attendees: thanks, decisions, action items.")


class MeetingNotes(_Strict):
    title: str = Field(description="A short title for the meeting (max 8 words).")
    summary: list[str] = Field(description="3-6 bullet points: what was discussed and why it matters.")
    decisions: list[str] = Field(description="Decisions actually made. Empty if none.")
    action_items: list[ActionItem]
    open_questions: list[str] = Field(description="Questions raised but not answered.")
    follow_up_email: Email


def notes_json_schema() -> dict[str, Any]:
    """MeetingNotes as a self-contained JSON schema for `output_config.format`.

    Structured outputs need every object closed (`additionalProperties: false`) with all
    properties required, so `$ref`s are inlined and optional fields stay required-but-nullable.
    """
    schema = MeetingNotes.model_json_schema()
    defs = schema.pop("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(defs[node["$ref"].split("/")[-1]])
            out = {k: resolve(v) for k, v in node.items() if k not in {"title", "default"}}
            if out.get("type") == "object":
                out["additionalProperties"] = False
                out["required"] = list(out.get("properties", {}))
            return out
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    return resolve(schema)


def tidy_owners(notes: MeetingNotes, speakers: list[str]) -> MeetingNotes:
    """Owners must be people who spoke. Fix case to match; anyone else becomes Unassigned.

    With no speaker labels (e.g. raw audio) there's nothing to check against, so owners are kept.
    """
    if not speakers:
        return notes
    by_lower = {s.lower(): s for s in speakers}
    items = []
    for item in notes.action_items:
        owner = by_lower.get(item.owner.strip().lower(), UNASSIGNED)
        items.append(item.model_copy(update={"owner": owner}))
    return notes.model_copy(update={"action_items": items})
