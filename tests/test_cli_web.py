import json

from fastapi.testclient import TestClient

from notes_agent.cli import main
from notes_agent.summarizers import HeuristicSummarizer
from notes_agent.web import MAX_UPLOAD_BYTES, create_app

VTT = "WEBVTT\n\n00:00:03.000 --> 00:00:04.000\n<v Tom>I'll send the contract tomorrow.\n"


def test_cli_writes_markdown_and_json(tmp_path, capsys):
    src = tmp_path / "call.vtt"
    src.write_text(VTT, encoding="utf-8")
    out, js = tmp_path / "notes.md", tmp_path / "notes.json"
    code = main([str(src), "-o", str(out), "--json", str(js), "--demo"])
    assert code == 0
    assert "## Action items" in out.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["action_items"][0]["owner"] == "Tom"


def test_cli_prints_to_stdout_without_output_path(tmp_path, capsys):
    src = tmp_path / "call.vtt"
    src.write_text(VTT, encoding="utf-8")
    assert main([str(src), "--demo"]) == 0
    assert "## Action items" in capsys.readouterr().out


def test_cli_reports_missing_and_bad_files(tmp_path, capsys):
    assert main([str(tmp_path / "missing.vtt"), "--demo"]) == 2
    assert "not found" in capsys.readouterr().err
    bad = tmp_path / "x.pdf"
    bad.write_bytes(b"%PDF")
    assert main([str(bad), "--demo"]) == 2
    assert "Unsupported" in capsys.readouterr().err


def client():
    return TestClient(create_app(HeuristicSummarizer()))


def test_web_page_and_health():
    c = client()
    assert c.get("/healthz").json() == {"ok": True}
    assert 'type="file"' in c.get("/").text


def test_web_upload_returns_notes_and_markdown():
    r = client().post("/api/notes", files={"file": ("call.vtt", VTT, "text/vtt")})
    assert r.status_code == 200
    body = r.json()
    assert body["notes"]["action_items"][0]["owner"] == "Tom"
    assert "## Follow-up email" in body["markdown"]


def test_web_rejects_bad_uploads():
    c = client()
    assert c.post("/api/notes", files={"file": ("x.pdf", b"%PDF", "application/pdf")}).status_code == 400
    big = b"a" * (MAX_UPLOAD_BYTES + 1)
    assert c.post("/api/notes", files={"file": ("x.txt", big, "text/plain")}).status_code == 413
