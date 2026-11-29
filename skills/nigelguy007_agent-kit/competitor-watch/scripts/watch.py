#!/usr/bin/env python3
"""Snapshot public competitor pages and report what changed since the last run.

Standard library only. Respects robots.txt, waits between requests to the same
site, and ignores cosmetic changes such as copyright years and cookie banners.
Pages that need JavaScript can be captured another way and imported as text.

    python3 watch.py run --config competitors.json --state competitor-watch
    python3 watch.py import --state competitor-watch --name Acme --url https://acme.example/pricing --file page.md
"""
import argparse
import datetime as dt
import difflib
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path

USER_AGENT = "competitor-watch/1.0 (+public page change monitor)"
TIMEOUT_SECONDS = 20
SAME_HOST_DELAY_SECONDS = 3
MAX_BYTES = 3_000_000
THIN_PAGE_CHARS = 400
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe"}
BLOCK_TAGS = {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section",
              "article", "header", "footer", "nav", "main", "aside", "ul", "ol", "table", "dt", "dd", "button", "a"}
COSMETIC_PATTERNS = [
    r"(©|\(c\)|copyright)\s*\d{4}", r"all rights reserved", r"\bcookies?\b", r"last updated",
    r"^\W*\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\W*$", r"^\W*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w* \d{1,2},? \d{4}\W*$",
]
COSMETIC_RE = re.compile("|".join(COSMETIC_PATTERNS), re.I)


class ConfigError(Exception):
    """The competitors config is missing or invalid."""


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_lines(html):
    parser = _TextParser()
    parser.feed(html)
    return text_to_lines("".join(parser.parts))


def text_to_lines(text):
    lines = (" ".join(line.split()) for line in text.splitlines())
    return [line for line in lines if line]


def is_cosmetic(line):
    return bool(COSMETIC_RE.search(line))


def diff_lines(previous, current):
    prev_set, cur_set = set(previous), set(current)
    added = [l for l in dict.fromkeys(current) if l not in prev_set]
    removed = [l for l in dict.fromkeys(previous) if l not in cur_set]
    cosmetic = [l for l in added + removed if is_cosmetic(l)]
    added = [l for l in added if not is_cosmetic(l)]
    removed = [l for l in removed if not is_cosmetic(l)]
    context = list(difflib.unified_diff(previous, current, lineterm="", n=1))
    return {"added": added, "removed": removed, "cosmetic_ignored": len(cosmetic),
            "unified_diff": context[:400] if (added or removed) else []}


def _slug(text, limit=60):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit] or "x"


def page_dir(state, name, url):
    parts = urllib.parse.urlsplit(url)
    digest = hashlib.sha1(url.encode()).hexdigest()[:8]
    root = Path(state).resolve()
    path = (root / _slug(name) / f"{_slug(parts.netloc + parts.path)}-{digest}").resolve()
    if root not in path.parents:
        raise ValueError(f"unsafe snapshot path for {url}")
    return path


def record(state, name, url, lines, stamp):
    folder = page_dir(state, name, url)
    folder.mkdir(parents=True, exist_ok=True)
    previous = sorted(p for p in folder.glob("*.txt") if p.name != "url.txt" and p.stem != stamp)
    (folder / f"{stamp}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / "url.txt").write_text(url + "\n")
    base = {"competitor": name, "url": url, "current": stamp}
    if not previous:
        return dict(base, status="first_snapshot", previous=None, added=[], removed=[], cosmetic_ignored=0)
    last = previous[-1]
    d = diff_lines(text_to_lines(last.read_text(encoding="utf-8")), lines)
    status = "changed" if d["added"] or d["removed"] else "no_change"
    return dict(base, status=status, previous=last.stem, **d)


class RobotsUnavailable(Exception):
    """robots.txt could not be read, so whether the page may be fetched is unknown."""


def robots_allows(url):
    """Follow robots.txt the way major crawlers do: fetch it with our own user agent;
    a missing or forbidden file (4xx) means no rules; a server error, rate limit or
    network failure means we can't tell, so the caller must not fetch."""
    parts = urllib.parse.urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    request = urllib.request.Request(robots_url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            text = response.read(500_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if 400 <= exc.code < 500 and exc.code != 429:
            return True
        raise RobotsUnavailable(f"HTTP {exc.code}") from exc
    except (OSError, ValueError) as exc:
        raise RobotsUnavailable(str(exc)) from exc
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(text.splitlines())
    return parser.can_fetch(USER_AGENT, url)


def fetch_lines(url):
    try:
        allowed = robots_allows(url)
    except RobotsUnavailable as exc:
        return {"error": f"robots.txt could not be checked ({exc}); try again later"}
    if not allowed:
        return {"error": "blocked by robots.txt"}
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,text/plain"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_BYTES + 1)
            charset = response.headers.get_content_charset() or "utf-8"
            kind = response.headers.get_content_type()
    except (OSError, ValueError) as exc:
        return {"error": f"fetch failed: {exc}"}
    if len(body) > MAX_BYTES:
        return {"error": "page too large"}
    text = body.decode(charset, errors="replace")
    lines = html_to_lines(text) if "html" in kind else text_to_lines(text)
    if not lines:
        return {"error": "no text found: the page probably needs JavaScript, import it with a browser capture"}
    if sum(len(l) for l in lines) < THIN_PAGE_CHARS:
        return {"lines": lines, "warning": "very little text: if the page is built with JavaScript, import a browser capture instead"}
    return {"lines": lines}


def load_config(path):
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    competitors = data.get("competitors") if isinstance(data, dict) else None
    if not competitors:
        raise ConfigError('config needs {"competitors": [{"name": ..., "pages": [...]}]}')
    for c in competitors:
        if not c.get("name") or not c.get("pages"):
            raise ConfigError(f"each competitor needs a name and at least one page: {c}")
        for url in c["pages"]:
            if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
                raise ConfigError(f"only http(s) pages are allowed: {url}")
    return competitors


def now_stamp():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")


def run(config_path, state, stamp=None):
    stamp = stamp or now_stamp()
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    results, last_hit = [], {}
    for competitor in load_config(config_path):
        for url in competitor["pages"]:
            host = urllib.parse.urlsplit(url).netloc
            if host in last_hit:
                wait = SAME_HOST_DELAY_SECONDS - (time.monotonic() - last_hit[host])
                if wait > 0:
                    time.sleep(wait)
            fetched = fetch_lines(url)
            last_hit[host] = time.monotonic()
            if "error" in fetched:
                results.append({"competitor": competitor["name"], "url": url, "status": "error",
                                "error": fetched["error"], "current": stamp})
                continue
            result = record(state, competitor["name"], url, fetched["lines"], stamp)
            if "warning" in fetched:
                result["warning"] = fetched["warning"]
            results.append(result)
    summary = {s: sum(1 for r in results if r["status"] == s) for s in ("changed", "no_change", "first_snapshot", "error")}
    out = {"run": stamp, "summary": summary, "pages": results}
    (state / f"changes-{stamp}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="fetch every configured page and compare with its last snapshot")
    r.add_argument("--config", required=True)
    r.add_argument("--state", default="competitor-watch")
    i = sub.add_parser("import", help="record a page captured another way (e.g. a JavaScript-rendered page)")
    i.add_argument("--state", default="competitor-watch")
    i.add_argument("--name", required=True)
    i.add_argument("--url", required=True)
    i.add_argument("--file", required=True, help="text or markdown of the page")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "run":
            out = run(args.config, args.state)
        else:
            lines = text_to_lines(Path(args.file).read_text(encoding="utf-8"))
            out = record(args.state, args.name, args.url, lines, now_stamp())
    except (ConfigError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
