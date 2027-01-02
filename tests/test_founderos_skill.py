"""Tests for the founderos skill's catalogue script, against a local stand-in repo.

    python3 -m unittest discover -s tests
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills/nigelguy007_founderos/founderos/scripts/founderos.sh"
ROOT = "services/canopy/library/skills"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class FounderosScriptTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name, "source")
        self.cache = Path(tmp.name, "cache")
        for path, text in {
            f"{ROOT}/sales/webinar/SKILL.md": "---\ndescription: Write a webinar\n---\nWEBINAR BODY\n",
            f"{ROOT}/sales/review/SKILL.md": "---\ndescription: Review a call\n---\nSALES REVIEW\n",
            f"{ROOT}/code/review/SKILL.md": "---\ndescription: Review code\n---\nCODE REVIEW\n",
            "desktop/backend-go/skills/tasks/SKILL.md": "---\ndescription: Tasks\n---\n",
            "optimal-engine/skills/engine/SKILL.md": "---\ndescription: Engine\n---\n",
            "web/big.txt": "not needed",
        }.items():
            target = self.source / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        git(self.source, "init", "-q")
        git(self.source, "config", "uploadpack.allowAnySHA1InWant", "true")
        git(self.source, "config", "uploadpack.allowFilter", "true")
        git(self.source, "add", "-A")
        git(self.source, "commit", "-qm", "x")
        self.commit = git(self.source, "rev-parse", "HEAD")

    def run_script(self, *args, repo=None):
        env = {**os.environ, "FOUNDEROS_REPO": repo or self.source.as_uri(),
               "FOUNDEROS_COMMIT": self.commit, "FOUNDEROS_CACHE": str(self.cache)}
        return subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True)

    def test_list_filters_by_name_or_description(self):
        self.assertEqual(len(self.run_script("list").stdout.splitlines()), 5)
        self.assertEqual(self.run_script("list", "WEBINAR").stdout, "sales/webinar - Write a webinar\n")

    def test_show_prints_one_skill(self):
        self.assertIn("WEBINAR BODY", self.run_script("show", "webinar").stdout)
        self.assertIn("CODE REVIEW", self.run_script("show", "code/review").stdout)

    def test_ambiguous_and_unknown_names_fail_with_help(self):
        ambiguous = self.run_script("show", "review")
        self.assertEqual(ambiguous.returncode, 1)
        self.assertIn("sales/review", ambiguous.stderr)
        self.assertEqual(self.run_script("show", "nope").returncode, 1)

    def test_only_skill_folders_are_downloaded_and_then_reused(self):
        folder = Path(self.run_script("path").stdout.strip())
        self.assertFalse((folder / "web").exists())
        offline = self.run_script("show", "webinar", repo="file:///missing")
        self.assertIn("WEBINAR BODY", offline.stdout)

    def test_failed_download_leaves_nothing_behind(self):
        result = self.run_script("list", repo="file:///missing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("could not download", result.stderr)
        self.assertEqual(list(self.cache.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
