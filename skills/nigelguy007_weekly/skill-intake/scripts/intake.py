#!/usr/bin/env python3
"""Compare the skills in a cloned repo with the ones already installed.

    python3 intake.py CLONED_REPO [--installed ~/.claude/skills]

Prints one row per new skill with its three closest installed skills. Scores compare description
wording only (0 to 1), so read both skills before deciding. Standard library only.
"""
import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path

STOP = set("a an and are as at be by for from in into is it its of on or that the this to use used user "
           "uses using when with your you asks says skill skills".split())


def read_skill(path):
    head = path.read_text(encoding="utf-8", errors="ignore").split("---", 2)
    front = head[1] if len(head) > 2 else ""
    name = re.search(r"^name:\s*['\"]?([^'\"\n]+)", front, re.M)
    desc = re.search(r"^description:(.*?)(?=^[\w-]+:|\Z)", front, re.M | re.S)
    return (name[1].strip() if name else path.parent.name), " ".join(desc[1].split()) if desc else ""


def words(text):
    stems = (re.sub(r"(ings?|ed|es|s)$", "", w) for w in re.findall(r"[a-z][a-z0-9]{2,}", text.lower()) if w not in STOP)
    return Counter(w for w in stems if w)


def vector(counts, rarity):
    v = {w: n * rarity.get(w, 0) for w, n in counts.items()}
    size = math.sqrt(sum(x * x for x in v.values())) or 1
    return {w: x / size for w, x in v.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("repo", type=Path)
    ap.add_argument("--installed", type=Path, default=Path.home() / ".claude" / "skills")
    a = ap.parse_args()
    for d in (a.repo, a.installed):
        if not d.is_dir():
            sys.exit(f"error: no such folder: {d}")
    have = [read_skill(p) for p in sorted(a.installed.glob("*/SKILL.md"))]
    new = [read_skill(p) for p in sorted(a.repo.rglob("SKILL.md"))]
    if not new:
        sys.exit("error: no SKILL.md files in that repo")
    counts = [words(f"{n.replace('-', ' ')} {d}") for n, d in have + new]
    seen = Counter(w for c in counts for w in c)
    rarity = {w: math.log(1 + len(counts) / k) for w, k in seen.items()}
    vectors = [vector(c, rarity) for c in counts]
    installed = list(zip((n for n, _ in have), vectors))
    print(f"{len(new)} new skill(s) against {len(have)} installed\n")
    print("| New skill | Name clash | Closest installed (score) |\n|---|---|---|")
    for (name, _), v in zip(new, vectors[len(have):]):
        ranked = sorted(((sum(x * o.get(w, 0) for w, x in v.items()), n) for n, o in installed), reverse=True)[:3]
        clash = "SAME NAME" if any(n == name for n, _ in installed) else "no"
        print(f"| {name} | {clash} | {', '.join(f'{n} ({s:.2f})' for s, n in ranked)} |")


if __name__ == "__main__":
    main()
