#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow"]
# ///
"""Merge a run into one self-contained HTML report.

    uv run build-report.py <run_dir> [--out-dir research] [--open]

Reads   <run_dir>/selection.json, <run_dir>/pattern.txt, and each
        <job_dir>/post.json plus its frame_*.jpg or slide_*.jpg
Writes  <out-dir>/IG-Competitor-Research_<run>.html

A pick whose post.json is missing or malformed still gets a card, and is listed
on stderr so its breakdown can be redone.
"""
import argparse
import base64
import io
import json
import subprocess
import sys
import webbrowser
from datetime import datetime
from html import escape
from pathlib import Path

from PIL import Image

MAX_WIDTH = 540
JPEG_QUALITY = 74
HOT_BREAKOUT = 2
REQUIRED = ("hook", "hook_type", "content_format", "breakdown", "why")
TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "report.html"


def load_breakdown(job):
    """Return (breakdown, problem); one of the two is None."""
    path = job / "post.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "post.json is missing"
    except (OSError, ValueError) as error:
        return None, f"post.json is malformed ({error})"
    if not isinstance(data, dict):
        return None, "post.json is not an object"
    absent = [k for k in REQUIRED if not isinstance(data.get(k), str) or not data[k].strip()]
    return (None, "post.json lacks " + ", ".join(absent)) if absent else (data, None)


def embed(path):
    """Downscale an image and return it as a data URI, or None if unreadable."""
    try:
        with Image.open(path) as image:
            small = image.convert("RGB")
            small.thumbnail((MAX_WIDTH, MAX_WIDTH * 4))
            buffer = io.BytesIO()
            small.save(buffer, "JPEG", quality=JPEG_QUALITY, optimize=True)
    except OSError as error:
        print(f"warning: skipped {path}: {error}", file=sys.stderr)
        return None
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def media_html(job, pick):
    files = sorted(job.glob("frame_*.jpg")) or sorted(job.glob("slide_*.jpg"))
    images = [uri for uri in map(embed, files) if uri]
    label = "Frame" if pick["format"] == "Reel" else "Slide"
    if not images:
        return '<div class="media empty">No media</div>'
    slides = "".join(
        f'<img src="{uri}" alt="{label} {i} of {len(images)}, @{escape(pick["handle"])}">' for i, uri in enumerate(images, 1))
    if len(images) == 1:
        return f'<div class="media"><div class="track">{slides}</div></div>'
    return (f'<div class="media"><div class="track" tabindex="0" aria-label="{label}s">{slides}</div>'
            f'<span class="count">1 / {len(images)}</span>'
            f'<button class="nav prev" aria-label="Previous {label.lower()}">&#8249;</button>'
            f'<button class="nav next" aria-label="Next {label.lower()}">&#8250;</button></div>')


def day(value):
    if not value:
        return "Date unknown"
    date = datetime.fromisoformat(value)
    return f"{date:%b} {date.day}, {date.year}"


def chips_html(pick):
    likes = "Likes hidden" if pick["likes"] is None else f"&#9829; {pick['likes']:,}"
    comments = "" if pick["comments"] is None else f'<span class="chip">&#128172; {pick["comments"]:,}</span>'
    score = ""
    if pick["breakout"] is not None:
        thin = pick["thin_baseline"]
        hot = " hot" if pick["breakout"] >= HOT_BREAKOUT and not thin else ""
        detail = f"{pick['likes']:,} likes against a median of {pick['median_likes']:,g} over {pick['baseline_posts']} post(s)"
        suffix = f" &middot; only {pick['baseline_posts']} post(s)" if thin else ""
        score = f'<span class="chip{hot}" title="{detail}">{pick["breakout"]:g}&times; breakout{suffix}</span>'
    return f'<div class="chips"><span class="chip like">{likes}</span>{score}{comments}<span class="chip">{day(pick["posted"])}</span></div>'


def text(value):
    return escape(str(value).strip())


def breakdown_html(pick, data, problem):
    if problem:
        return (f'<p class="problem">Breakdown unavailable: {text(problem)}</p>'
                f'<h3>Caption</h3><p>{text(pick["caption"]) or "None"}</p>')
    words = str(data.get("transcript") or "").strip()
    label = "Transcript" if pick["format"] == "Reel" else "Slide text"
    transcript = (f'<details><summary>{label}<button class="copy" type="button">Copy</button></summary>'
                  f'<p>{text(words)}</p></details>') if words else f'<p class="muted">{label}: none</p>'
    return (f'<h3>Hook &middot; {text(data["hook_type"])}</h3><p class="hook">{text(data["hook"])}</p>'
            f'<h3>Format</h3><p><span class="tag">{text(data["content_format"])}</span></p>'
            f'<h3>Breakdown</h3><p>{text(data["breakdown"])}</p>{transcript}'
            f'<div class="why"><h3>Why it likely worked</h3><p>{text(data["why"])}</p></div>')


def card_html(run_dir, pick):
    job = run_dir / pick["job_dir"]
    data, problem = load_breakdown(job)
    if problem:
        print(f"MISSING #{pick['rank']} @{pick['handle']}: {problem}", file=sys.stderr)
    handle = escape(pick["handle"])
    return (f'<article class="card" data-kind="{"reel" if pick["format"] == "Reel" else "still"}"><div class="rank">#{pick["rank"]}</div>'
            f'<div class="left">{media_html(job, pick)}'
            f'<a class="view" href="{escape(pick["url"])}" target="_blank" rel="noopener noreferrer">View on Instagram</a></div>'
            f'<div class="body"><h2>@{handle} <span class="kind">{escape(pick["format"])}</span></h2>'
            f'{chips_html(pick)}{breakdown_html(pick, data, problem)}</div></article>')


def build(run_dir):
    selection = json.loads((run_dir / "selection.json").read_text(encoding="utf-8"))
    pattern_file = run_dir / "pattern.txt"
    pattern = pattern_file.read_text(encoding="utf-8").strip() if pattern_file.exists() else ""
    picks = selection["picks"]
    order = "breakout" if selection["rank_by"] == "breakout" else "likes"
    facts = [f"{len(selection['handles'])} accounts", f"{selection['scraped']} posts scraped",
             f"{len(picks)} picks", f"ranked by {order}", "breakout = likes &divide; creator's own median"]
    values = {
        "{{FACTS}}": "".join(f"<span>{f}</span>" for f in facts) + f"<span>{text(run_dir.name)}</span>",
        "{{PATTERN}}": f'<section class="pattern"><h3>Pattern</h3><p>{text(pattern)}</p></section>' if pattern else "",
        "{{CARDS}}": "".join(card_html(run_dir, p) for p in picks),
    }
    # Fill the template piece by piece so text inside a card can never be read as a placeholder.
    page = TEMPLATE.read_text(encoding="utf-8")
    parts = []
    for marker in ("{{FACTS}}", "{{PATTERN}}", "{{CARDS}}"):
        before, page = page.split(marker, 1)
        parts += [before, values[marker]]
    return "".join([*parts, page])


def open_report(path):
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        webbrowser.open(path.resolve().as_uri())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the HTML report for one run.")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--out-dir", type=Path, default=Path("research"))
    parser.add_argument("--open", action="store_true", help="open the report in the browser")
    args = parser.parse_args(argv)
    run_dir = args.run_dir.resolve()
    if not (run_dir / "selection.json").exists():
        print(f"error: {run_dir} has no selection.json; run rank-and-select.py first", file=sys.stderr)
        return 1
    page = build(run_dir)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"IG-Competitor-Research_{run_dir.name}.html"
    out.write_text(page, encoding="utf-8", errors="replace")
    print(out)
    if args.open:
        open_report(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
