#!/usr/bin/env python3
"""Rank a scraped Instagram dataset and set up one job folder per pick.

    python3 rank-and-select.py <dataset.json> <run_dir> [options]

<dataset.json>  output of the Apify Instagram post scraper: a bare list, or any
                of the wrappers a connector puts around it.
<run_dir>       e.g. /tmp/ig-research/2026-06-05_165301

Writes:
    <run_dir>/selection.json                      every pick, in rank order
    <run_dir>/<rank>_<handle>/videourl.txt        reels
    <run_dir>/<rank>_<handle>/imageurls.txt       carousels and images

Each handle's posts are ranked by likes (comments break ties, hidden likes go
last). The top N per handle are pooled and ranked again.

    breakout = likes / that creator's median likes in this dataset

Standard library only.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

HANDLE_RE = re.compile(r"[a-z0-9_.]{1,30}")
SHORTCODE_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
CDN_DOMAINS = (".cdninstagram.com", ".fbcdn.net")
FORMATS = {"Video": "Reel", "Sidecar": "Carousel", "Image": "Image"}
MIN_BASELINE_POSTS = 4
WRAPPER_KEYS = ("items", "data", "results", "response", "result", "content", "structuredContent")


class DatasetError(Exception):
    """The dataset file is not something this script can rank."""


def looks_like_posts(value):
    return isinstance(value, list) and any(isinstance(x, dict) and "shortCode" in x for x in value)


def find_posts(value):
    """Return the first list of posts nested in value, or None."""
    if looks_like_posts(value):
        return value
    if isinstance(value, str):
        try:
            return find_posts(json.loads(value))
        except ValueError:
            return None
    if isinstance(value, list):
        children = value
    elif isinstance(value, dict):
        children = [value[k] for k in (*WRAPPER_KEYS, "text") if k in value]
    else:
        return None
    return next((found for found in map(find_posts, children) if found is not None), None)


def unwrap(raw):
    if raw == []:
        return []
    posts = find_posts(raw)
    if posts is None:
        raise DatasetError("no Instagram posts found in the dataset (expected items with a shortCode)")
    return posts


def cdn_url(value):
    """Return value only when it is an https URL on Instagram's CDN."""
    if not isinstance(value, str) or re.search(r"[\s\"\\\x00-\x1f]", value):
        return None
    parts = urlsplit(value)
    trusted = parts.scheme == "https" and (parts.hostname or "").endswith(CDN_DOMAINS)
    return value if trusted else None


def slide_urls(item):
    children = [c.get("displayUrl") for c in item.get("childPosts") or [] if isinstance(c, dict)]
    slides = [u for u in map(cdn_url, item.get("images") or children) if u]
    cover = cdn_url(item.get("displayUrl"))
    return slides or ([cover] if cover else [])


def count(value):
    """Apify reports hidden counts as -1."""
    return value if isinstance(value, int) and value >= 0 else None


def parse_time(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def normalise(item):
    """Turn one scraped row into a post, or None when it isn't usable."""
    if not isinstance(item, dict):
        return None
    handle = str(item.get("ownerUsername") or "").lower()
    code = str(item.get("shortCode") or "")
    if not HANDLE_RE.fullmatch(handle) or not SHORTCODE_RE.fullmatch(code) or not handle.strip("."):
        return None
    kind = FORMATS.get(item.get("type"), "Image")
    images = slide_urls(item)
    posted = parse_time(item.get("timestamp"))
    return {
        "handle": handle,
        "shortcode": code,
        "url": f"https://www.instagram.com/{'reel' if kind == 'Reel' else 'p'}/{code}/",
        "format": kind,
        "likes": count(item.get("likesCount")),
        "comments": count(item.get("commentsCount")),
        "posted": posted.isoformat() if posted else None,
        "caption": str(item.get("caption") or "").encode("utf-8", "replace").decode("utf-8"),
        "video_url": cdn_url(item.get("videoUrl")),
        "image_urls": images,
        "slides_complete": kind != "Carousel" or len(images) > 1,
    }


def known(value):
    return -1 if value is None else value


def by_likes(post):
    return (known(post["likes"]), known(post["comments"]))


def by_breakout(post):
    return (known(post["breakout"]), *by_likes(post))


def with_breakout(posts):
    """Add the creator's baseline and breakout score to each of their posts."""
    likes = [p["likes"] for p in posts if p["likes"] is not None]
    base = median(likes) if likes else None
    return [{
        **p,
        "median_likes": base,
        "baseline_posts": len(likes),
        "thin_baseline": len(likes) < MIN_BASELINE_POSTS,
        "breakout": round(p["likes"] / base, 1) if base and p["likes"] is not None else None,
    } for p in posts]


def in_window(post, cutoff):
    return cutoff is None or (post["posted"] is not None and datetime.fromisoformat(post["posted"]) >= cutoff)


def select(items, per_handle=3, expect=(), days=None, rank_by="likes", now=None):
    wanted = [h.strip().lstrip("@").lower() for h in expect if h.strip()]
    posts = list({p["shortcode"]: p for p in map(normalise, items) if p}.values())
    kept = [p for p in posts if not wanted or p["handle"] in wanted]
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=days) if days else None
    key = by_breakout if rank_by == "breakout" else by_likes

    pool = []
    for handle in dict.fromkeys(p["handle"] for p in kept):
        scored = with_breakout([p for p in kept if p["handle"] == handle])
        recent = [p for p in scored if in_window(p, cutoff)]
        pool.extend(sorted(recent, key=key, reverse=True)[:per_handle])

    ranked = sorted(pool, key=key, reverse=True)
    picks = [{"rank": i, "job_dir": f"{i}_{p['handle']}", **p} for i, p in enumerate(ranked, 1)]
    present = {p["handle"] for p in picks}
    return {
        "scraped": len(posts),
        "handles": list(dict.fromkeys(p["handle"] for p in kept)),
        "per_handle": per_handle,
        "rank_by": rank_by,
        "picks": picks,
        "strays": [{"handle": p["handle"], "url": p["url"]} for p in posts if p not in kept],
        "missing": [h for h in wanted if h not in present],
    }


def write_run(result, run_dir):
    run_dir.mkdir(parents=True, exist_ok=True)
    for pick in result["picks"]:
        job = run_dir / pick["job_dir"]
        job.mkdir(exist_ok=True)
        if pick["video_url"]:
            (job / "videourl.txt").write_text(pick["video_url"] + "\n", encoding="utf-8")
        (job / "imageurls.txt").write_text("".join(u + "\n" for u in pick["image_urls"]), encoding="utf-8")
    path = run_dir / "selection.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def table_line(pick):
    likes = "hidden" if pick["likes"] is None else f"{pick['likes']:,}"
    score = "n/a" if pick["breakout"] is None else f"{pick['breakout']:g}x"
    thin = "*" if pick["thin_baseline"] else " "
    caption = " ".join(pick["caption"].split())[:50]
    comments = "?" if pick["comments"] is None else f"{pick['comments']:,}"
    return (f"  #{pick['rank']:<3}@{pick['handle']:<22}{pick['format']:<9}{likes:>10} likes "
            f"{score:>7}{thin} brk {comments:>7} cmts  {(pick['posted'] or '?')[:10]}  {caption}")


def print_summary(result):
    print(f"[rank] {result['scraped']} posts scraped across {len(result['handles'])} handle(s) "
          f"-> {len(result['picks'])} picks (top {result['per_handle']}/handle)")
    print("\n".join(map(table_line, result["picks"])))
    if any(p["thin_baseline"] for p in result["picks"]):
        print(f"  * fewer than {MIN_BASELINE_POSTS} posts behind this creator's median: treat the score as noise")
    if result["strays"]:
        print(f"[rank] dropped {len(result['strays'])} post(s) owned by other accounts (collabs): "
              + ", ".join(sorted({s["handle"] for s in result["strays"]})))
    if result["missing"]:
        print("[rank] no posts for: " + ", ".join(result["missing"]))


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description="Rank scraped Instagram posts and prepare job folders.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--per-handle", type=positive, default=3)
    parser.add_argument("--expect", default="", help="comma-separated handles you asked for; others are dropped")
    parser.add_argument("--expect-count", type=positive, help="fail unless the dataset holds this many posts")
    parser.add_argument("--days", type=positive, help="only pick posts this recent; older ones still set the median")
    parser.add_argument("--rank-by", choices=("likes", "breakout"), default="likes")
    args = parser.parse_args(argv)

    try:
        items = unwrap(json.loads(args.dataset.read_text(encoding="utf-8")))
    except (OSError, ValueError, DatasetError) as error:
        print(f"error: {args.dataset}: {error}", file=sys.stderr)
        return 1
    if args.expect_count and len(items) != args.expect_count:
        print(f"error: expected {args.expect_count} posts, the dataset has {len(items)}: it may be truncated",
              file=sys.stderr)
        return 1
    result = select(items, args.per_handle, args.expect.split(","), args.days, args.rank_by)
    if not result["picks"]:
        print("error: no usable posts to rank", file=sys.stderr)
        return 1
    path = write_run(result, args.run_dir)
    print_summary(result)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
