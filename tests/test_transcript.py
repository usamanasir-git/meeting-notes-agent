import pytest

from notes_agent.transcript import Segment, Transcript, TranscriptError, load, parse_srt, parse_txt, parse_vtt

VTT = """WEBVTT

00:00:01.000 --> 00:00:04.500
<v Sara Khan>Morning all. Let's review the launch.</v>

00:01:05.250 --> 00:01:09.000
<v Tom Reid>I'll update the pricing page by Friday.

NOTE this is a comment

00:02:10.000 --> 00:02:12.000
No speaker on this one.
"""

SRT = """1
00:00:01,000 --> 00:00:03,000
Sara: Kick-off time.

2
00:00:04,000 --> 00:00:07,500
Tom: I'll send the
contract tomorrow.
"""


def test_vtt_keeps_speakers_and_times():
    t = parse_vtt(VTT)
    assert t.segments[0] == Segment(1.0, "Sara Khan", "Morning all. Let's review the launch.")
    assert t.segments[1] == Segment(65.25, "Tom Reid", "I'll update the pricing page by Friday.")
    assert t.segments[2].speaker is None and "No speaker" in t.segments[2].text
    assert len(t.segments) == 3  # NOTE blocks are skipped


def test_srt_reads_speaker_prefixes_and_joins_lines():
    t = parse_srt(SRT)
    assert t.segments[1] == Segment(4.0, "Tom", "I'll send the contract tomorrow.")


def test_txt_with_and_without_speakers():
    t = parse_txt("Sara: Hello there.\nTom: Hi!\n\nJust a note without a speaker.\n")
    assert [s.speaker for s in t.segments] == ["Sara", "Tom", None]
    assert all(s.start is None for s in t.segments)


def test_txt_does_not_mistake_times_or_urls_for_speakers():
    t = parse_txt("Meeting at 10:30 went fine.\nSee https://example.com for details.\n")
    assert [s.speaker for s in t.segments] == [None, None]


def test_speakers_are_listed_in_order_of_appearance():
    assert parse_vtt(VTT).speakers == ["Sara Khan", "Tom Reid"]


def test_prompt_text_has_timestamps_and_speakers():
    text = parse_vtt(VTT).to_prompt_text()
    assert "[00:01] Sara Khan: Morning all." in text
    assert "[01:05] Tom Reid: I'll update" in text


def test_load_picks_parser_by_extension(tmp_path):
    p = tmp_path / "m.vtt"
    p.write_text(VTT, encoding="utf-8")
    assert load(p).speakers == ["Sara Khan", "Tom Reid"]
    q = tmp_path / "m.srt"
    q.write_text(SRT, encoding="utf-8-sig")  # BOM, as Windows tools often write
    assert load(q).segments[0].speaker == "Sara"


def test_unsupported_or_empty_files_raise_clear_errors(tmp_path):
    bad = tmp_path / "m.pdf"
    bad.write_bytes(b"%PDF")
    with pytest.raises(TranscriptError, match="Unsupported"):
        load(bad)
    empty = tmp_path / "e.txt"
    empty.write_text("  \n", encoding="utf-8")
    with pytest.raises(TranscriptError, match="empty"):
        load(empty)


def test_transcript_length_is_measured_in_characters():
    t = Transcript([Segment(None, "A", "x" * 10)])
    assert t.char_count == 10
