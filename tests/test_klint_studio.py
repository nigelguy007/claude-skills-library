"""Tests for the klint-studio agents and the /klint orchestrator skill.

    python3 -m unittest discover -s tests
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SOURCE = "nigelguy007_klint-studio"
PACK = REPO / "agents" / SOURCE
AGENTS = {p.stem: p.read_text() for p in (PACK / "marketing").glob("*.md")}
SPECIALISTS = {n: t for n, t in AGENTS.items() if n != "klint-orchestrator"}
SKILL = (REPO / "skills" / SOURCE / "klint" / "SKILL.md").read_text()
README = (PACK / "README.md").read_text()
ALLOWED_TOOLS = {
    "Read", "Write", "Edit", "Glob", "Grep", "Bash", "WebSearch", "WebFetch",
    "mcp__Klint__*", "mcp__klint__*",
    "mcp__Google_Drive__search_files", "mcp__Google_Drive__read_file_content",
}


def field(text, key):
    front = text.split("---\n")[1]
    return re.search(rf"^{key}: (.+)$", front, re.M).group(1)


class AgentFilesTest(unittest.TestCase):
    def test_one_specialist_per_document(self):
        titles = re.findall(r'document titled "(.+?)" in the user', "\n".join(SPECIALISTS.values()))
        self.assertEqual(len(SPECIALISTS), 22)
        self.assertEqual(len(set(titles)), 22)

    def test_name_matches_file_and_description_is_plain_yaml(self):
        for name, text in AGENTS.items():
            with self.subTest(name):
                self.assertEqual(field(text, "name"), name)
                description = field(text, "description")
                self.assertNotIn(": ", description)
                self.assertNotIn(" #", description)
                self.assertLess(len(description), 500)

    def test_specialists_cannot_reach_sending_or_posting_tools(self):
        for name, text in SPECIALISTS.items():
            with self.subTest(name):
                self.assertLessEqual(set(field(text, "tools").split(", ")), ALLOWED_TOOLS)

    def test_every_specialist_carries_the_house_rules(self):
        rules = {re.sub(r"klint-studio/klint-[a-z-]+/", "", t[t.index("## House rules"):])
                 for t in SPECIALISTS.values()}
        self.assertEqual(len(rules), 1)
        self.assertIn("Never publish, post, send, spend", rules.pop())

    def test_agents_named_in_handoffs_exist(self):
        for name, text in {**AGENTS, "skill": SKILL, "readme": README}.items():
            with self.subTest(name):
                named = set(re.findall(r"`(klint-[a-z-]+)`", text))
                self.assertLessEqual(named, set(AGENTS))


class OrchestratorTest(unittest.TestCase):
    def test_every_specialist_is_routed_exactly_once(self):
        table = SKILL.split("## 2. Route")[1].split("**When two seem to fit**")[0]
        routed = re.findall(r"\| `(klint-[a-z-]+)` \|", table)
        self.assertEqual(sorted(routed), sorted(SPECIALISTS))

    def test_readme_maps_every_specialist(self):
        mapped = re.findall(r"^\| .+ \| `(klint-[a-z-]+)` \|$", README, re.M)
        self.assertEqual(sorted(mapped), sorted(SPECIALISTS))

    def test_orchestrator_can_dispatch_and_preloads_the_skill(self):
        text = AGENTS["klint-orchestrator"]
        self.assertIn("Agent", field(text, "tools").split(", "))
        self.assertIn("skills:\n  - klint\n", text)


class SearchConsoleRegexTest(unittest.TestCase):
    def test_pattern_matches_eight_words_or_more(self):
        text = AGENTS["klint-search-console"]
        pattern = re.search(r"Eight or more words: `(.+?)`", text).group(1)
        self.assertIsNone(re.search(pattern, "one two three four five six seven"))
        self.assertIsNotNone(re.search(pattern, "one two three four five six seven eight"))


class InstallTest(unittest.TestCase):
    def test_installs_all_agents(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(REPO / "install_global_agents.py"), "--source", SOURCE],
                           check=True, capture_output=True, env={**os.environ, "CLAUDE_AGENTS_DIR": tmp})
            self.assertEqual({p.stem for p in Path(tmp).glob("*.md")}, set(AGENTS))


if __name__ == "__main__":
    unittest.main()
