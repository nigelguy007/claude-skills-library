#!/usr/bin/env python3
"""Rebuild the per-source counts and the skill table in SKILLS.md from skills/ on disk.

Existing rows are kept verbatim when the skill still exists, so hand-edited
descriptions survive; new skills get rows generated from their SKILL.md
front-matter, and rows for skills no longer on disk are dropped.

Two things are kept as written instead of being rebuilt from disk:

  * The rows and the count of a source listed in external_sources.json, while
    that source is not on disk. Those sources are gitignored and only appear
    once the installer has fetched them, so a fresh checkout never has them.
  * A cell that is already in the summary table, so a hand-written link (to a
    source that lives only in this repo, say) survives.

    python3 scripts/build_skills_index.py
"""
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import install_global_skills as g  # noqa: E402

INDEX = REPO / "SKILLS.md"
# Source dirs whose name isn't "<owner>_<repo>" of their upstream.
ALIASES = {"affaan-m_ecc": "affaan-m/everything-claude-code"}
ROW_RE = re.compile(r"^\| `([^`]+)` \| ([^|]+?) \|")
SUMMARY_RE = re.compile(r"^\| \d+ \| (.+) \| \d+ \|$")
LINK_CELL_RE = re.compile(r"^\[([^\]]+)\]\(([^)]*)\)$")
FOLDER_LINK_RE = re.compile(r"^skills/([^/]+)/?$")
PACK_CELL_RE = re.compile(r"^(.+?) \(`skills/([^`]+)`\)$")
TABLE_MARKER = "## All installed skills"
TABLE_HEADER = "\n\n| Skill | Source repo | Description | Trigger |\n|-------|-------------|-------------|---------|\n"
DEFAULT_TRIGGER = "Model-invoked automatically when a request matches the skill's description."

# (skill name, source label, the whole line) for one row of the skill table.
TableRow = Tuple[str, str, str]


class BuildError(Exception):
    """The index cannot be rebuilt from these inputs; nothing has been written."""


class Source(NamedTuple):
    label: str  # the name shown in the "Source repo" column
    cell: Optional[str]  # its summary cell as written in the index; None for a new source


class Row(NamedTuple):
    key: Tuple[str, ...]  # sort key: the skill's path under skills/
    source: str  # the source dir, e.g. "acme_tools"
    line: str


def clip(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def front_matter(skill_dir: Path) -> Tuple[str, str]:
    text = (skill_dir / "SKILL.md").read_text(errors="ignore")
    fm = text.split("---", 2)[1] if text.startswith("---") else ""
    m = re.search(r"^name:\s*['\"]?([^'\"\n]+)", fm, re.M)
    name = m.group(1).strip() if m else skill_dir.name
    m = re.search(r"^description:\s*(?:[>|][-+]?)?\s*\n?((?:.*\n?)*?)(?=^[\w-]+:|\Z)", fm, re.M)
    desc = " ".join(m.group(1).split()).strip("'\"") if m else ""
    return name, desc


def parse_cell(cell: str) -> Optional[Tuple[str, str]]:
    """(source dir, label) for a summary cell: a link, or a named pack with its folder."""
    link = LINK_CELL_RE.match(cell)
    if link:
        label = link.group(1)
        folder = FOLDER_LINK_RE.match(link.group(2))
        if folder:
            # A link to the source's own folder says which source it is, whatever the label.
            return folder.group(1), label
        return next((k for k, v in ALIASES.items() if v == label), label.replace("/", "_", 1)), label
    pack = PACK_CELL_RE.match(cell)
    return (pack.group(2), pack.group(1)) if pack else None


def read_summary(head: str) -> Dict[str, Source]:
    """Every source in the summary table, in table order, with its cell as written."""
    sources: Dict[str, Source] = OrderedDict()
    for line in head.splitlines():
        m = SUMMARY_RE.match(line)
        parsed = parse_cell(m.group(1)) if m else None
        if m and parsed:
            sources[parsed[0]] = Source(label=parsed[1], cell=m.group(1))
    return sources


def read_rows(table: str) -> List[TableRow]:
    """Every row of the skill table, in order."""
    rows = []
    for line in table.splitlines():
        m = ROW_RE.match(line)
        if m:
            rows.append((m.group(1), m.group(2).strip(), line))
    return rows


def skill_dirs(src_root: Path) -> List[Path]:
    top = g.find_top_level_skills(src_root)
    return sorted(set(top) | set(g.find_router_children(src_root, top)))


def with_new_sources(known: Dict[str, Source], on_disk: List[str]) -> Dict[str, Source]:
    """`known`, then every source dir on disk it does not list yet, named after its dir."""
    sources: Dict[str, Source] = OrderedDict(known)
    for src in on_disk:
        if src not in sources:
            # Its dir is "<owner>_<repo>" (or listed in ALIASES).
            sources[src] = Source(label=ALIASES.get(src, src.replace("_", "/", 1)), cell=None)
    return sources


def new_row(name: str, label: str, desc: str) -> str:
    tm = re.search(r"((?:Use|Triggers?) (?:when|whenever|this|on|for)[^.]*\.)", desc)
    trig = clip(tm.group(1), 160) if tm else DEFAULT_TRIGGER
    return f"| `{name}` | {label} | {clip(desc, 240).replace('|', '/')} | {trig.replace('|', '/')} |"


def rows_on_disk(dirs: List[Path], src_root: Path, sources: Dict[str, Source],
                 table_rows: List[TableRow]) -> List[Row]:
    """One row per skill on disk: the row already in the index if there is one, else a new one."""
    existing: Dict[Tuple[str, str], str] = {}
    for name, label, line in table_rows:
        existing.setdefault((name, label), line)
    rows = []
    for d in dirs:
        parts = d.relative_to(src_root).parts
        label = sources[parts[0]].label
        name, desc = front_matter(d)
        line = existing.get((name, label))
        rows.append(Row(parts, parts[0], line if line is not None else new_row(name, label, desc)))
    return rows


def external_sources() -> List[str]:
    """Source dirs of the repos in external_sources.json (fetched at install time, gitignored)."""
    path = g.EXTERNAL_SOURCES
    if not path.exists():
        return []
    try:
        return [entry["repo"].replace("/", "_") for entry in json.loads(path.read_text())]
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        raise BuildError(f"{path}: expected a JSON list of objects with a \"repo\" string "
                         f"({type(e).__name__}: {e})") from e


def rows_kept_as_written(unfetched: List[str], sources: Dict[str, Source],
                         table_rows: List[TableRow]) -> List[Row]:
    """The index's own rows for external sources that are not on disk here, in their order."""
    rows: List[Row] = []
    for src in unfetched:
        if src not in sources:
            continue
        lines = [line for _, label, line in table_rows if label == sources[src].label]
        rows += [Row((src, "%06d" % i), src, line) for i, line in enumerate(lines)]
    return rows


def summary_cell(src: str, source: Source) -> str:
    if source.cell is not None:
        return source.cell
    if "/" in source.label and " " not in source.label:
        return f"[{source.label}](https://github.com/{source.label})"
    return f"{source.label} (`skills/{src}`)"


def rewrite_head(head: str, summary: List[Tuple[str, int]], total: int) -> str:
    """`head` with the totals updated and the summary table replaced by `summary`."""
    n_repos = sum(1 for cell, _ in summary if cell.startswith("["))
    head = re.sub(r"\*\*\d+ Claude skills\*\*", f"**{total} Claude skills**", head)
    head = re.sub(r"from \d+ source repositories plus \d+ uploaded skill packs",
                  f"from {n_repos} source repositories plus {len(summary) - n_repos} uploaded skill packs", head)
    out: List[str] = []
    written = False
    for line in head.split("\n"):
        if not re.match(r"^\| \d+ \|", line):
            out.append(line)
        elif not written:
            written = True
            out += [f"| {i} | {cell} | {n} |" for i, (cell, n) in enumerate(summary, 1)]
    return "\n".join(out)


def build(text: str, src_root: Path) -> Tuple[str, List[Tuple[str, int]], Dict[str, int]]:
    """Rebuild the index text.

    Returns the new text, the summary as [(cell, skill count)], and the number
    of rows kept as written for each external source that is not on disk.
    """
    if TABLE_MARKER not in text:
        raise BuildError(f"the index has no '{TABLE_MARKER}' section")
    head, table = text.split(TABLE_MARKER, 1)
    dirs = skill_dirs(src_root)
    if not dirs:
        # Rebuilding from nothing would empty the index.
        raise BuildError(f"no skills found under {src_root}")
    on_disk = [d.relative_to(src_root).parts[0] for d in dirs]
    sources = with_new_sources(read_summary(head), on_disk)
    table_rows = read_rows(table)

    unfetched = [src for src in external_sources() if src not in set(on_disk)]
    kept = rows_kept_as_written(unfetched, sources, table_rows)
    rows = sorted(rows_on_disk(dirs, src_root, sources, table_rows) + kept, key=lambda r: r.key)

    per_source = Counter(r.source for r in rows)
    summary = [(summary_cell(src, s), per_source[src]) for src, s in sources.items() if per_source[src]]
    body = "\n".join(r.line for r in rows)
    new_text = f"{rewrite_head(head, summary, len(rows))}{TABLE_MARKER} ({len(rows)}){TABLE_HEADER}{body}\n"
    return new_text, summary, dict(Counter(r.source for r in kept))


def main() -> None:
    try:
        text, summary, kept = build(INDEX.read_text(), g.SRC_ROOT)
    except BuildError as e:
        raise SystemExit(f"error: {e}")
    INDEX.write_text(text)
    print(f"{sum(n for _, n in summary)} skills from {len(summary)} sources")
    for src, n in sorted(kept.items()):
        print(f"kept {n} rows as written for {src}: an external source not fetched in this checkout")


if __name__ == "__main__":
    main()
