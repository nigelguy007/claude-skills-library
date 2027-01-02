"""The SessionStart auto-update keeps newskills2026 versions and refreshes plugins."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NEWSKILLS_INSTALLER = """#!/usr/bin/env bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
for src in "$here"/skills/*/; do
  target="$CLAUDE_SKILLS_DIR/$(basename "$src")"
  rm -rf "$target"; cp -R "$src" "$target"; touch "$target/.juliemango-newskills"
done
echo run >> "$HOME/newskills-runs"
"""

PLUGIN = "marketing-skills@marketingskills"
FAKE_CLAUDE = """#!/usr/bin/env bash
echo "$*" >> "$HOME/claude-calls"
exit "${FAKE_CLAUDE_EXIT:-0}"
"""


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd, check=True, capture_output=True,
    )


def write_skill(root, text):
    root.mkdir(parents=True, exist_ok=True)
    (root / "SKILL.md").write_text(f"---\nname: {root.name}\n---\n{text}\n")


class AutoupdateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.upstream = Path(tmp.name) / "upstream"
        self.dest = self.home / ".claude" / "skills"
        self.dest.mkdir(parents=True)
        self.env = {
            **os.environ, "HOME": str(self.home), "CLAUDE_SKILLS_DIR": str(self.dest),
            "PATH": f"{self.home / 'bin'}{os.pathsep}{os.environ['PATH']}",
        }
        fake_claude = self.home / "bin" / "claude"
        fake_claude.parent.mkdir()
        fake_claude.write_text(FAKE_CLAUDE)
        fake_claude.chmod(0o755)
        for name in ("SKILLS_AUTOUPDATE", "SKIP_NEWSKILLS"):
            self.env.pop(name, None)

        self.upstream.mkdir()
        shutil.copytree(REPO / "scripts", self.upstream / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(REPO / "install_global_skills.py", self.upstream)
        write_skill(self.upstream / "skills" / "acme_pack" / "shared", "library v1")
        git(self.upstream, "init", "-q", "-b", "main")
        git(self.upstream, "add", "-A")
        git(self.upstream, "commit", "-qm", "v1")
        self.library = self.home / "claude-skills-library"
        git(self.home, "clone", "-q", str(self.upstream), str(self.library))

        self.newskills = self.home / "newskills2026-src"
        write_skill(self.newskills / "skills" / "shared", "remade")
        (self.newskills / "install.sh").write_text(NEWSKILLS_INSTALLER)

    def install_library(self):
        subprocess.run(["python3", str(self.library / "install_global_skills.py")],
                       env=self.env, check=True, capture_output=True)

    def install_newskills(self):
        subprocess.run(["bash", str(self.newskills / "install.sh")],
                       env=self.env, check=True, capture_output=True)

    def publish_library_v2(self):
        write_skill(self.upstream / "skills" / "acme_pack" / "shared", "library v2")
        git(self.upstream, "commit", "-qam", "v2")

    def autoupdate(self, **env):
        return subprocess.run(
            ["bash", str(self.library / "scripts" / "autoupdate.sh"), "--now"],
            env={**self.env, **env}, check=True, capture_output=True, text=True,
        ).stdout

    def shared(self):
        return (self.dest / "shared" / "SKILL.md").read_text()

    def newskills_runs(self):
        log = self.home / "newskills-runs"
        return len(log.read_text().split()) if log.exists() else 0

    def install_plugin(self):
        record = self.home / ".claude" / "plugins" / "installed_plugins.json"
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({"plugins": {PLUGIN: [{"scope": "user"}]}}))

    def claude_calls(self):
        log = self.home / "claude-calls"
        return log.read_text().splitlines() if log.exists() else []

    def test_library_update_keeps_newskills_version(self):
        self.install_library()
        self.install_newskills()
        self.publish_library_v2()
        self.autoupdate()
        self.assertIn("remade", self.shared())

    def test_up_to_date_library_repairs_displaced_newskills(self):
        self.install_newskills()
        shutil.rmtree(self.dest / "shared")
        self.install_library()
        self.assertIn("library v1", self.shared())
        self.autoupdate()
        self.assertIn("remade", self.shared())

    def test_does_nothing_when_newskills_is_intact(self):
        self.install_library()
        self.install_newskills()
        self.autoupdate()
        self.assertEqual(self.newskills_runs(), 1)

    def test_opt_out_is_respected(self):
        self.install_library()
        self.publish_library_v2()
        self.autoupdate(SKIP_NEWSKILLS="1")
        self.assertIn("library v2", self.shared())

    def test_newskills_is_not_added_where_it_was_never_installed(self):
        shutil.rmtree(self.newskills)
        self.install_library()
        self.publish_library_v2()
        self.autoupdate()
        self.assertIn("library v2", self.shared())
        self.assertFalse(self.newskills.exists())

    def test_failed_newskills_install_does_not_fail_the_session(self):
        (self.newskills / "install.sh").write_text("exit 3\n")
        self.install_library()
        self.publish_library_v2()
        self.assertIn("newskills2026 install failed", self.autoupdate())

    def test_installed_plugin_is_updated_after_its_marketplace(self):
        self.install_plugin()
        self.autoupdate()
        self.assertEqual(self.claude_calls(), [
            "plugin marketplace update marketingskills",
            f"plugin update {PLUGIN}",
        ])

    def test_plugin_is_updated_even_when_the_library_has_local_edits(self):
        self.install_plugin()
        (self.library / "install_global_skills.py").write_text("# edited\n")
        self.assertIn("skipped: the checkout has local edits", self.autoupdate())
        self.assertEqual(len(self.claude_calls()), 2)

    def test_plugin_is_not_added_where_it_was_never_installed(self):
        self.autoupdate()
        self.assertEqual(self.claude_calls(), [])

    def test_failed_plugin_update_is_logged_and_does_not_stop_the_library_update(self):
        self.install_plugin()
        self.install_library()
        self.publish_library_v2()
        output = self.autoupdate(FAKE_CLAUDE_EXIT="1", SKIP_NEWSKILLS="1")
        self.assertIn(f"plugin update failed: {PLUGIN}", output)
        self.assertIn("library v2", self.shared())


if __name__ == "__main__":
    unittest.main()
