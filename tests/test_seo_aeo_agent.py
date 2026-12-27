"""Tests for the seo-aeo skill, its 23 bundled modules and the seo-aeo-agent.

    python3 -m unittest discover -s tests
"""
import csv
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "takiw3_hermes-seo-aeo-agent" / "seo-aeo"
PACK = SKILL / "pack"
MODULES = PACK / "skills" / "seo-aeo-core"
LEDGER = SKILL / "scripts" / "run_ledger.py"
AGENT = REPO / "agents" / "nigelguy007_search-studio" / "seo" / "seo-aeo-agent.md"

EXPECTED = {
    "onboarding-business-strategy", "site-audit", "technical-seo",
    "keyword-intent-mapping", "topical-architecture", "answer-citation-strategy",
    "content-briefs", "source-grounded-content", "content-refresh-cannibalization",
    "internal-linking", "structured-data", "local-business-seo",
    "ecommerce-product-seo", "international-seo", "ethical-digital-pr",
    "search-measurement", "ai-visibility-experiments", "migration-recovery",
    "conversion-impact", "editorial-scheduling", "crawler-access-policy",
    "draft-only-cron", "weekly-review-handoffs",
}


def run_ledger(*args):
    return subprocess.run(
        [sys.executable, str(LEDGER), *map(str, args)], capture_output=True, text=True
    )


class PackTest(unittest.TestCase):
    def test_all_23_modules_are_bundled(self):
        self.assertEqual(len(EXPECTED), 23)
        self.assertEqual({p.parent.name for p in MODULES.glob("*/SKILL.md")}, EXPECTED)

    def test_every_module_is_routed_exactly_once(self):
        rows = re.findall(r"^\| \d+ \| `([a-z-]+)` \|", (SKILL / "SKILL.md").read_text(), re.M)
        self.assertEqual(len(rows), 23)
        self.assertEqual(set(rows), EXPECTED)

    def test_pack_files_the_modules_mention_exist(self):
        for module in MODULES.glob("*/SKILL.md"):
            for ref in re.findall(r"`((?:references|templates)/[\w.-]+)`", module.read_text()):
                self.assertTrue((PACK / ref).is_file(), f"{module.parent.name}: {ref}")

    def test_licence_travels_with_the_pack(self):
        self.assertIn("TakiGPT AI Inc.", (PACK / "LICENSE").read_text())


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def install(self, script, env_name, source):
        dest = self.root / env_name
        code = (
            "import runpy, sys; sys.path.insert(0, {repo!r});"
            "import install_global_skills as g; g.fetch_external_sources = lambda: None;"
            "import install_global_agents as a;"
            "raise SystemExit({mod}.main(['--source', {src!r}]))"
        ).format(repo=str(REPO), mod=script, src=source)
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                env={**os.environ, env_name: str(dest)})
        self.assertEqual(result.returncode, 0, result.stderr)
        return dest

    def test_installs_as_one_skill_with_the_modules_inside(self):
        dest = self.install("g", "CLAUDE_SKILLS_DIR", "takiw3_hermes-seo-aeo-agent")
        self.assertEqual([p.name for p in dest.iterdir() if p.is_dir()], ["seo-aeo"])
        found = {p.parent.name for p in (dest / "seo-aeo/pack/skills/seo-aeo-core").glob("*/SKILL.md")}
        self.assertEqual(found, EXPECTED)

    def test_agent_installs_and_loads_the_skill(self):
        dest = self.install("a", "CLAUDE_AGENTS_DIR", "nigelguy007_search-studio")
        text = (dest / "seo-aeo-agent.md").read_text()
        self.assertRegex(text, r"(?m)^name: seo-aeo-agent$")
        self.assertRegex(text, r"(?m)^skills:\n  - seo-aeo$")


class LedgerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / "run"
        self.assertEqual(run_ledger("init", self.run_dir).returncode, 0)
        self.ledger = self.run_dir / "ledger.csv"

    def rows(self):
        with self.ledger.open(newline="") as f:
            return list(csv.DictReader(f))

    def save(self, rows):
        with self.ledger.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["order", "skill", "status", "artifact", "note"])
            writer.writeheader()
            writer.writerows(rows)

    def finished(self):
        (self.run_dir / "report.md").write_text("result")
        return [{**r, "status": "done", "artifact": "report.md"} for r in self.rows()]

    def assert_fails(self, rows, message):
        self.save(rows)
        result = run_ledger("check", self.run_dir)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(message, result.stdout)

    def test_init_lists_every_skill_as_pending(self):
        self.assertEqual({r["skill"] for r in self.rows()}, EXPECTED)
        self.assertEqual({r["status"] for r in self.rows()}, {"pending"})

    def test_init_refuses_to_overwrite_a_ledger(self):
        result = run_ledger("init", self.run_dir)
        self.assertEqual(result.returncode, 2)
        self.assertIn("already exists", result.stderr)

    def test_a_finished_run_passes(self):
        rows = self.finished()
        rows[3] = {**rows[3], "status": "not_applicable", "artifact": "", "note": "one language"}
        self.save(rows)
        result = run_ledger("check", self.run_dir)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("22 done", result.stdout)
        self.assertIn("1 not_applicable", result.stdout)
        self.assertNotIn("COMPLETE", result.stdout)

    def test_partial_needs_both_an_artifact_and_what_is_missing(self):
        rows = self.finished()
        partial = {**rows[0], "status": "partial", "note": "needs robots.txt"}
        self.save([partial, *rows[1:]])
        result = run_ledger("check", self.run_dir)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("1 partial", result.stdout)
        self.assert_fails([{**partial, "note": ""}, *rows[1:]], "no reason")
        self.assert_fails([{**partial, "artifact": ""}, *rows[1:]], "no artifact")

    def test_pending_skill_fails(self):
        rows = self.finished()
        self.assert_fails([{**rows[0], "status": "pending"}, *rows[1:]], "still pending")

    def test_missing_skill_fails(self):
        self.assert_fails(self.finished()[1:], "missing from the ledger")

    def test_duplicate_and_unknown_skills_fail(self):
        rows = self.finished()
        self.assert_fails([*rows, rows[0]], "listed more than once")
        self.assert_fails([*rows, {**rows[0], "skill": "made-up"}], "not one of the 23")

    def test_done_needs_a_real_artifact_inside_the_run_folder(self):
        rows = self.finished()
        for artifact, message in (
            ("", "no artifact"), ("nope.md", "missing or empty"), ("../outside.md", "outside the run folder"),
        ):
            with self.subTest(artifact=artifact):
                (self.run_dir.parent / "outside.md").write_text("x")
                self.assert_fails([{**rows[0], "artifact": artifact}, *rows[1:]], message)

    def test_blocked_and_not_applicable_need_a_reason(self):
        rows = self.finished()
        for status in ("blocked", "not_applicable"):
            with self.subTest(status=status):
                self.assert_fails([{**rows[0], "status": status, "note": " "}, *rows[1:]], "no reason")

    def test_unknown_status_fails(self):
        rows = self.finished()
        self.assert_fails([{**rows[0], "status": "skipped"}, *rows[1:]], "unknown status")

    def test_check_without_a_ledger_is_an_error(self):
        result = run_ledger("check", self.run_dir / "nowhere")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no ledger", result.stderr)


if __name__ == "__main__":
    unittest.main()
