# YouTube Agents

A team of Claude agents that takes a YouTube video from "what should I make?" to a finished, licensed, upload-ready video file. A **Team Leader** (the Producer) plans the work and directs eight specialists, checks their output against quality gates, and hands you a folder with the video, thumbnail, title, description and a copyright report.

First channel: **Before You Click**, calm scam-awareness and cybersecurity explainers.

```
                         Team Leader (Producer)
                 plans, delegates, checks quality gates
   ┌──────────────┬──────────────┼───────────────┬───────────────┐
 Research         │          Production          │            Publish
 Niche Scout      │          Scriptwriter        │       Copyright Guard
 Demand Forecaster│          Media Producer      │       SEO & Thumbnail
 Market Analyst   │                              │       Growth Analyst
```

| Agent | Does | Uses |
|---|---|---|
| Team Leader | Writes the brief, runs each phase, enforces quality gates, writes `status.md` | Claude Agent SDK subagents |
| Niche Scout | Finds and scores topics with real demand and room for a small channel | YouTube Data API, Google Trends, scoring model |
| Demand Forecaster | 6-month demand forecast, seasonality, best publish window | Google Trends + Holt trend/seasonal model |
| Market Analyst | Competitor videos and channels, gaps, angle, monetization | YouTube Data API |
| Scriptwriter | Fact-checked narration with `[visual cues]` and sources | Web search and fetch |
| Media Producer | Narration, licensed footage, music, captions, render | ElevenLabs, Pexels, Pixabay, your music library, FFmpeg |
| Copyright Guard | Blocks any asset that is not owned, generated or licensed; writes credits | License ledger and audit |
| SEO & Thumbnail | Title, alternatives, description with chapters and credits, tags, thumbnail | Pillow |
| Growth Analyst | Reviews published videos and recommends the next ones | YouTube Data API |

### Output quality

- 1920x1080, 30 fps, H.264 (CRF 18), AAC 192 kbps, `+faststart`
- Loudness normalised to **-14 LUFS**, true peak -1 dB (two-pass `loudnorm`)
- Music bed ducked automatically under the voice (sidechain compression)
- Captions: `captions.srt` for upload, and burned in (2 lines, 42 characters max)
- Stock video scaled and cropped to fill the frame; photos get a slow Ken Burns zoom; title and checklist cards generated in the channel's colours

### Copyright rules (enforced in code)

- Never downloads from YouTube, TikTok, Instagram, Facebook, X, Vimeo pages, Twitch or streaming services.
- Every file in the render has a line in `licenses.jsonl` (source, license, author, URL).
- Accepted licenses only: owned, generated, Pexels, Pixabay, YouTube Audio Library, CC0, CC BY.
- The audit fails the video if any used asset has no record. Credits that a license needs are added to the description.
- Nothing is uploaded automatically. You watch the video and upload it in YouTube Studio.

## Setup

You need Python 3.10+, [FFmpeg](https://ffmpeg.org/download.html) on your PATH, and the keys below.

```bash
git clone https://github.com/bon997/youtube-agents.git
cd youtube-agents
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
copy .env.example .env      # macOS/Linux: cp .env.example .env
ytagents doctor
```

Fill in `.env` (it is gitignored; never commit keys, this repo is public):

| Key | Where to get it | Unlocks |
|---|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com | All agents |
| `YOUTUBE_API_KEY` | Google Cloud console, enable "YouTube Data API v3", create an API key | Research and growth |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | elevenlabs.io (a paid plan gives commercial rights). Pick a stock voice now; swap in your voice clone's id later | Narration |
| `PEXELS_API_KEY` | pexels.com/api | Stock video and photos |
| `PIXABAY_API_KEY` | pixabay.com/api/docs | More stock video and photos |

Music: download tracks from the YouTube Audio Library or Pixabay Music into `assets/music/` and list each in `assets/music/library.yaml` with its license.

## Use it

Check the pipeline works before adding any keys (renders a silent preview with text cards):

```bash
ytagents scenes sample --script channels/before-you-click/scripts/sample.md
ytagents preview sample
# -> workspace/sample/render/final.mp4
```

Let the team find your next video:

```bash
ytagents research "AI voice cloning scams" --budget 5
```

Produce a video from a script you already approved:

```bash
ytagents make "AI voice cloning scams" --script path/to/video-01.md --budget 10
```

Full pipeline from a topic, or a growth review of a live channel:

```bash
ytagents make "QR code scams" --budget 15
ytagents growth --channel-id UCxxxxxxxx
```

`--budget` stops the run if it would cost more than that many US dollars of Claude usage.

Each video gets a folder in `workspace/<name>/`:

```
brief.md, status.md          the Leader's plan and final report
research/                    niche report, forecast, market analysis, decision, sources
script.md, scenes.json       narration and the scene plan
audio/, assets/              narration clips, downloaded licensed media
licenses.jsonl               the license ledger
render/final.mp4             the video, plus captions.srt and manifest.json
publish/                     metadata.json, description.txt, thumbnail.png, copyright report
```

Direct commands that do not need Claude: `ytagents render <project> [--quick]`, `ytagents audit <project>`.

## Script format

```markdown
# Video title
## Section heading
[Visual cue: what is on screen for the paragraphs below. Never read aloud.]
One narration paragraph is one scene.
```

## How it is built

- `ytagents/leader.py`: the Team Leader, a Claude Agent SDK `query()` with the specialists as subagents (`AgentDefinition`). Runs in `dontAsk` mode with an explicit tool allowlist: no shell, no file access outside the project folder.
- `ytagents/agents.py`: each specialist's tools and model. Prompts live in `ytagents/prompts/*.md`; edit them to change behaviour.
- `ytagents/agent_tools.py`: the tools agents can call, as an in-process MCP server.
- `ytagents/tools/`: plain Python you can use and test without Claude (YouTube, Trends, forecast, scoring, TTS, stock, copyright, captions, graphics, render).

Run the tests with `pytest`.

## Roadmap

- YouTube Analytics (OAuth) for retention, CTR and revenue in the growth review
- Optional upload to YouTube as a private draft after human approval
- Voice clone switch (only the voice id changes)
- Shorts: vertical cut-downs from the long video
