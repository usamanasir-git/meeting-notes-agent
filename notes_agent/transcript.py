"""Read meeting transcripts: WebVTT, SubRip and plain text.

Zoom, Google Meet and Microsoft Teams all export WebVTT; Teams and Zoom mark speakers
with `<v Name>` voice tags. Plain-text exports usually use `Name: what they said`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".mp4", ".ogg", ".webm", ".flac"}
TEXT_EXTENSIONS = {".vtt", ".srt", ".txt"}

_TIMING = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})\s*-->")
_VOICE = re.compile(r"<v(?:\.[^ >]*)?\s+([^>]+)>(.*?)(?:</v>)?$", re.S)
_TAGS = re.compile(r"<[^>]+>")
# "Name: text" where Name is 1-4 words starting with a letter, no digits (so "10:30" and "https:" don't match).
_SPEAKER = re.compile(r"^([A-Za-z][A-Za-z.'\- ]{0,40}?):\s+(.+)$")


class TranscriptError(Exception):
    """The file can't be read as a transcript."""


@dataclass(frozen=True)
class Segment:
    start: float | None  # seconds from the start of the meeting
    speaker: str | None
    text: str


@dataclass
class Transcript:
    segments: list[Segment]

    @property
    def speakers(self) -> list[str]:
        seen: list[str] = []
        for s in self.segments:
            if s.speaker and s.speaker not in seen:
                seen.append(s.speaker)
        return seen

    @property
    def char_count(self) -> int:
        return sum(len(s.text) for s in self.segments)

    def to_prompt_text(self) -> str:
        lines = []
        for s in self.segments:
            stamp = f"[{format_time(s.start)}] " if s.start is not None else ""
            who = f"{s.speaker}: " if s.speaker else ""
            lines.append(f"{stamp}{who}{s.text}")
        return "\n".join(lines)


def format_time(seconds: float) -> str:
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def _seconds(match: re.Match[str]) -> float:
    hours, minutes, secs, frac = match.groups()
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(secs) + int(frac.ljust(3, "0")) / 1000


def _split_speaker(text: str) -> tuple[str | None, str]:
    match = _SPEAKER.match(text)
    if match and len(match.group(1).split()) <= 4:
        return match.group(1).strip(), match.group(2).strip()
    return None, text


def _cues(raw: str) -> list[Segment]:
    """Shared reader for VTT and SRT: blocks separated by blank lines, each with a timing line."""
    segments = []
    for block in re.split(r"\n\s*\n", raw.replace("\r\n", "\n")):
        lines = [line for line in block.strip().split("\n") if line.strip()]
        timing_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing_index is None:
            continue  # header, NOTE, STYLE or cue number without timing
        timing = _TIMING.search(lines[timing_index])
        text = " ".join(lines[timing_index + 1:]).strip()
        if not timing or not text:
            continue
        voice = _VOICE.match(text)
        if voice:
            speaker, body = voice.group(1).strip(), _TAGS.sub("", voice.group(2)).strip()
        else:
            speaker, body = _split_speaker(_TAGS.sub("", text).strip())
        if body:
            segments.append(Segment(_seconds(timing), speaker, body))
    return segments


def parse_vtt(raw: str) -> Transcript:
    return Transcript(_cues(raw))


def parse_srt(raw: str) -> Transcript:
    return Transcript(_cues(raw))


def parse_txt(raw: str) -> Transcript:
    segments = []
    for line in raw.splitlines():
        line = line.strip()
        if line:
            speaker, text = _split_speaker(line)
            segments.append(Segment(None, speaker, text))
    return Transcript(segments)


PARSERS = {".vtt": parse_vtt, ".srt": parse_srt, ".txt": parse_txt}


def load_text(name: str, raw: str) -> Transcript:
    suffix = Path(name).suffix.lower()
    parser = PARSERS.get(suffix)
    if parser is None:
        supported = ", ".join(sorted(TEXT_EXTENSIONS | AUDIO_EXTENSIONS))
        raise TranscriptError(f"Unsupported file type '{suffix or name}'. Supported: {supported}")
    transcript = parser(raw.lstrip("﻿"))
    if not transcript.segments:
        raise TranscriptError(f"{name} is empty or has no readable lines.")
    return transcript


def load(path: str | Path) -> Transcript:
    path = Path(path)
    if not path.is_file():
        raise TranscriptError(f"File not found: {path}")
    suffix = path.suffix.lower()
    if suffix in AUDIO_EXTENSIONS:
        from .audio import transcribe

        return transcribe(path)
    if suffix not in TEXT_EXTENSIONS:
        return load_text(path.name, "")  # raises the Unsupported error
    return load_text(path.name, path.read_text(encoding="utf-8-sig", errors="replace"))
