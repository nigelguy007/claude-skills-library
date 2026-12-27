#!/usr/bin/env python3
"""Track a full run of the 23 SEO and AEO modules, and prove none was missed.

    python3 run_ledger.py init <run-folder>    write ledger.csv, every module pending
    python3 run_ledger.py check <run-folder>   exit 1 until every module is settled

A module is settled when its row says one of:
  done            and ``artifact`` names a non-empty file in the run folder
                  (separate several with ";")
  partial         useful work was saved in ``artifact``, and ``note`` says which
                  input is missing to finish it
  blocked         nothing useful could be made, and ``note`` says what is missing
  not_applicable  and ``note`` says why it does not apply to this business

The check proves the work was recorded. It does not judge its quality.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List

# Run order: each module comes after the ones whose output it uses.
MODULES = (
    "onboarding-business-strategy",
    "site-audit",
    "technical-seo",
    "crawler-access-policy",
    "search-measurement",
    "keyword-intent-mapping",
    "topical-architecture",
    "answer-citation-strategy",
    "local-business-seo",
    "ecommerce-product-seo",
    "international-seo",
    "migration-recovery",
    "content-refresh-cannibalization",
    "content-briefs",
    "source-grounded-content",
    "internal-linking",
    "structured-data",
    "conversion-impact",
    "ethical-digital-pr",
    "ai-visibility-experiments",
    "editorial-scheduling",
    "draft-only-cron",
    "weekly-review-handoffs",
)
FIELDS = ("order", "skill", "status", "artifact", "note")
NEEDS_ARTIFACT = ("done", "partial")
NEEDS_REASON = ("partial", "blocked", "not_applicable")
LEDGER_NAME = "ledger.csv"


def init(run_dir: Path) -> int:
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / LEDGER_NAME
    try:
        with path.open("x", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerows((n, m, "pending", "", "") for n, m in enumerate(MODULES, 1))
    except FileExistsError:
        print(f"error: {path} already exists; use a new run folder", file=sys.stderr)
        return 2
    print(f"{path}: {len(MODULES)} modules pending")
    return 0


def artifact_problems(run_dir: Path, artifact: str) -> List[str]:
    names = [n.strip() for n in artifact.split(";") if n.strip()]
    if not names:
        return ["no artifact is named"]
    root = run_dir.resolve()
    problems = []
    for name in names:
        target = (root / name).resolve()
        if root not in target.parents:
            problems.append(f"artifact {name} is outside the run folder")
        elif not target.is_file() or target.stat().st_size == 0:
            problems.append(f"artifact {name} is missing or empty")
    return problems


def row_problems(run_dir: Path, row: Dict[str, str]) -> List[str]:
    status = (row.get("status") or "").strip()
    if status == "pending":
        return ["still pending"]
    if status not in NEEDS_ARTIFACT + NEEDS_REASON:
        return [f"unknown status {status!r}"]
    problems = []
    if status in NEEDS_ARTIFACT:
        problems += artifact_problems(run_dir, row.get("artifact") or "")
    if status in NEEDS_REASON and not (row.get("note") or "").strip():
        problems.append(f"{status}, but no reason is given")
    return problems


def check(run_dir: Path) -> int:
    path = run_dir / LEDGER_NAME
    if not path.is_file():
        print(f"error: no ledger at {path}; run init first", file=sys.stderr)
        return 2
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    counts = Counter((r.get("skill") or "").strip() for r in rows)
    problems = [f"{m}: missing from the ledger" for m in MODULES if m not in counts]
    problems += [f"{s or '(blank)'}: not one of the 23 modules" for s in counts if s not in MODULES]
    problems += [f"{s}: listed more than once" for s, n in counts.items() if n > 1]
    problems += [f"{r.get('skill')}: {p}" for r in rows for p in row_problems(run_dir, r)]

    if problems:
        print(f"NOT SETTLED: {len(problems)} problem(s)")
        print("\n".join(f"  - {p}" for p in problems))
        return 1
    totals = Counter(r["status"].strip() for r in rows)
    print("ALL 23 SETTLED: " + ", ".join(f"{n} {s}" for s, n in sorted(totals.items())))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=("init", "check"))
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    return {"init": init, "check": check}[args.command](args.run_dir)


if __name__ == "__main__":
    raise SystemExit(main())
