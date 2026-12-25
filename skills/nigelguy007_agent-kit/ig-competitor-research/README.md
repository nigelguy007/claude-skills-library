# ig-competitor-research

Give it Instagram accounts. It scrapes their last week of posts, picks each
account's top 3, breaks every pick down and builds one HTML report.

    /ig-competitor-research run ig research on these accounts:
    https://www.instagram.com/YOUR_FIRST_COMPETITOR
    https://www.instagram.com/YOUR_SECOND_COMPETITOR

Written from scratch after a public demo reel of a skill with the same name. The
workflow and file names follow what the reel shows on screen. None of its
original code is included.

## Set up

1. Install the tools. macOS:

       brew install uv ffmpeg yt-dlp

   Linux: install `ffmpeg` from your package manager, then
   `curl -LsSf https://astral.sh/uv/install.sh | sh` and `uv tool install yt-dlp`.
   `ffprobe` comes with ffmpeg. The Python packages install themselves on first run.

2. Connect Apify in Claude's connector settings, or use a Composio connection.
   The scrape is the only paid step.

3. Optional: copy `templates/competitor-list.md` into your project as
   `competitor-list.md` so you don't have to paste accounts every time.

The first reel also downloads the Whisper model (about 500 MB). Transcription
runs on your machine and is free.

## Files

| File | Job |
|---|---|
| `SKILL.md` | The workflow Claude follows |
| `scripts/rank-and-select.py` | Rank, score breakouts, make a folder per pick |
| `scripts/reel-breakdown.sh` | Download a reel, take 5 frames, transcribe |
| `scripts/transcribe.py` | Local Whisper transcription |
| `scripts/fetch-images.sh` | Download carousel slides or an image |
| `scripts/build-report.py` | Build the self-contained HTML report |

Settings: `WHISPER_MODEL` (default `small`; try `small.en` for English only, or
`base` on a slow machine).

## Tests

    python3 tests/test_rank_and_select.py
    python3 tests/test_media_scripts.py
    uv run --with pillow python tests/test_build_report.py

No network or Apify account needed. The media tests need `ffmpeg`.
