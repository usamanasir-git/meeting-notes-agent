"""Optional local transcription with faster-whisper: `pip install "meeting-notes-agent[audio]"`.

Audio never leaves your machine. Speaker names aren't detected; segments have timestamps only.
"""

from __future__ import annotations

import os
from pathlib import Path

from .transcript import Segment, Transcript, TranscriptError


def transcribe(path: Path) -> Transcript:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptError(
            'Audio needs the optional extra: pip install "meeting-notes-agent[audio]". '
            "Or upload the transcript your meeting tool exports (.vtt, .srt or .txt)."
        ) from exc
    model = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="auto", compute_type="int8")
    pieces, _info = model.transcribe(str(path), vad_filter=True)
    segments = [Segment(p.start, None, p.text.strip()) for p in pieces if p.text.strip()]
    if not segments:
        raise TranscriptError("No speech found in the recording.")
    return Transcript(segments)
