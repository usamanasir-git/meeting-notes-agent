# meeting-notes-agent

Turn a meeting into the notes people actually read: a **summary**, the **decisions**, **action items with
owners and due dates**, **open questions** and a **drafted follow-up email**.

Feed it the transcript your meeting tool already exports (Zoom, Google Meet, Microsoft Teams), or an audio
file that it transcribes locally. Use it from the command line or a one-page web app. Built on Claude.

```text
$ notes-agent examples/website-launch.vtt -o notes.md
Notes written to notes.md
```

## What you get

```markdown
# Website launch plan

## Decisions
- Show starting prices on the pricing page.
- Launch on Tuesday the 19th.

## Action items
| Owner         | Task                                            | Due       | At    |
|---------------|-------------------------------------------------|-----------|-------|
| Daniel Okafor | Switch the contact form to the sales inbox + CRM | Wednesday | 00:21 |
| Maria Lopez   | Update the pricing copy and send for review     | tomorrow  | 00:45 |
| Maria Lopez   | Do a mobile check of the site                   | Monday    | 01:28 |

## Open questions
- Do we need a launch email to existing clients, or just a LinkedIn post?

## Follow-up email
> DRAFT: review before sending.
```

The example above shows the format, written by hand from the sample meeting in `examples/`. Your own
results come from Claude and will be worded differently.

## How it works

```mermaid
flowchart LR
    vtt[".vtt / .srt / .txt<br/>from Zoom, Meet, Teams"] --> parse[Parse speakers + timestamps]
    audio[".mp3 / .wav / .m4a"] -->|optional, local| whisper[faster-whisper] --> parse
    parse --> claude[Claude<br/>JSON-schema output]
    claude --> validate[Validate with Pydantic<br/>owners must be real speakers]
    validate --> md[notes.md]
    validate --> json[notes.json]
    validate --> email[Email draft<br/>for a human to send]
```

- **Speakers and timestamps are kept.** It reads the `<v Name>` tags in WebVTT and `Name: text` lines in
  plain text, so every action item can point back to the moment it was agreed.
- **Structured output, then validation.** Claude fills a strict JSON schema
  ([`notes_agent/notes.py`](notes_agent/notes.py)), and Pydantic checks the result.
- **Action items can only go to people who were in the meeting.** An owner who never spoke becomes
  "Unassigned", so the notes never hand a task to someone who wasn't there.
- **Nothing is sent.** The follow-up email is a draft, marked "DRAFT: review before sending" in every
  output.
- **No silent truncation.** A transcript over the size limit fails with a clear message instead of being
  cut short.
- **Claude settings** ([`notes_agent/summarizers.py`](notes_agent/summarizers.py)): `claude-opus-5-5`
  at `effort: "medium"`, streamed so long meetings don't time out, a cached system prompt, and
  server-side refusal fallbacks.

## Quick start

**Python 3.11+:**

```bash
git clone https://github.com/usamanasir-git/meeting-notes-agent
cd meeting-notes-agent
pip install -e .
export ANTHROPIC_API_KEY=...        # or: ant auth login, then set LLM_MODE=claude for the web app
notes-agent examples/website-launch.vtt -o notes.md --json notes.json
```

No API key yet? Add `--demo` to try the flow with simple keyword rules instead of Claude.

**Web app, Docker:**

```bash
docker compose up --build
# open http://localhost:8000 and upload a transcript
```

**Audio files**, transcribed locally so the audio never leaves your machine:

```bash
pip install -e ".[audio]"
notes-agent standup.m4a -o notes.md
```

## Where to find your transcript

Most meeting tools can save a transcript once transcription is turned on for the meeting. Download it as
`.vtt` (WebVTT) if you can, because that keeps speaker names and timestamps. A `.txt` file with
`Name: text` lines works too. Your meeting tool's help pages show where the download button is.

## Tests

```bash
pip install -e ".[dev]"
pytest -q      # no network: the model is simulated
ruff check .
```

## License

MIT.

---

**Want an agent like this built into your team's workflow** (CRM updates, Slack summaries, ticket
creation)? I build AI automations and backends for agencies and SaaS teams:
[usamanasir.com](https://usamanasir.com)
