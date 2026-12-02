"""Tests for scripts/build_skills_index.py.

Each test builds a small library in a temp folder (skills on disk, a SKILLS.md
and an external_sources.json) and runs the real builder against it.

    python3 -m unittest discover -s tests
"""
import contextlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional
from unittest import mock

REPO = Path(__file__).resolve().parent.parent

INDEX_TEMPLATE = """# Installed Claude Skills

This repository has **{total} Claude skills** installed under the `skills/` directory, collected from {repos} source repositories plus {packs} uploaded skill packs.

## Summary by source repository

| # | Source repo | Skills installed |
|---|-------------|------------------|
{summary}

### Source repositories with no installable skills

| Source repo | Note |
|-------------|------|
| [someone/a-list](https://github.com/someone/a-list) | README only. |

## All installed skills ({total})

| Skill | Source repo | Description | Trigger |
|-------|-------------|-------------|---------|
{rows}
"""


def _load_builder():
    path = REPO / "scripts" / "build_skills_index.py"
    spec = importlib.util.spec_from_file_location("build_skills_index", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = _load_builder()


def row(name: str, label: str, description: str = "Does a thing.", trigger: str = "Use when asked.") -> str:
    return "| `%s` | %s | %s | %s |" % (name, label, description, trigger)


class Library:
    """A throwaway copy of the library layout the builder works on."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.skills = root / "skills"
        self.index = root / "SKILLS.md"
        self.external = root / "external_sources.json"
        self.skills.mkdir()

    def add_skill(self, source: str, name: str, description: str = "Does a thing. Use when asked.") -> None:
        folder = self.skills / source / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("---\nname: %s\ndescription: %s\n---\n\n# %s\n" % (name, description, name))

    def list_external(self, *repos: str) -> None:
        self.external.write_text(json.dumps([{"repo": r, "path": "skills", "why": "licence"} for r in repos]))

    def write_index(self, summary: List[str], rows: List[str], repos: int = 0, packs: int = 0) -> None:
        self.index.write_text(INDEX_TEMPLATE.format(
            total=len(rows), repos=repos, packs=packs, summary="\n".join(summary), rows="\n".join(rows)))

    def build(self) -> str:
        with mock.patch.object(builder, "INDEX", self.index), \
                mock.patch.object(builder.g, "SRC_ROOT", self.skills), \
                mock.patch.object(builder.g, "EXTERNAL_SOURCES", self.external), \
                contextlib.redirect_stdout(io.StringIO()):
            builder.main()
        return self.index.read_text()


def summary_rows(text: str) -> List[str]:
    head = text.split("## All installed skills", 1)[0]
    return [line for line in head.splitlines() if line.startswith("| ") and line.split(" | ")[0][2:].isdigit()]


def skill_rows(text: str) -> List[str]:
    table = text.split("## All installed skills", 1)[1]
    return [line for line in table.splitlines() if line.startswith("| `")]


class BuildSkillsIndex(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.lib = Library(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def one_vendored_one_external(self, fetched: Optional[Dict[str, str]] = None) -> None:
        """acme/tools is committed; vendor/extern is listed as an external source."""
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.list_external("vendor/extern")
        for name, description in (fetched or {}).items():
            self.lib.add_skill("vendor_extern", name, description)
        self.lib.write_index(
            ["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |",
             "| 2 | [vendor/extern](https://github.com/vendor/extern) | 2 |"],
            [row("alpha", "acme/tools"), row("ext-one", "vendor/extern"), row("ext-two", "vendor/extern")],
            repos=2)

    def test_keeps_the_rows_of_an_external_source_that_is_not_fetched(self) -> None:
        # Arrange: the external source is in the index but not on disk.
        self.one_vendored_one_external()

        # Act
        text = self.lib.build()

        # Assert
        self.assertEqual(skill_rows(text), [
            row("alpha", "acme/tools"), row("ext-one", "vendor/extern"), row("ext-two", "vendor/extern")])
        self.assertIn("| 2 | [vendor/extern](https://github.com/vendor/extern) | 2 |", summary_rows(text))
        self.assertIn("**3 Claude skills**", text)
        self.assertIn("## All installed skills (3)", text)
        self.assertIn("from 2 source repositories plus 0 uploaded skill packs", text)

    def test_rebuilds_an_external_source_from_disk_once_it_is_fetched(self) -> None:
        # Arrange: fetched, and upstream no longer ships ext-two.
        self.one_vendored_one_external(fetched={"ext-one": "Does a thing."})

        text = self.lib.build()

        self.assertEqual(skill_rows(text), [row("alpha", "acme/tools"), row("ext-one", "vendor/extern")])
        self.assertIn("| 2 | [vendor/extern](https://github.com/vendor/extern) | 1 |", summary_rows(text))
        self.assertIn("**2 Claude skills**", text)

    def test_index_is_the_same_whether_or_not_the_external_source_is_fetched(self) -> None:
        self.one_vendored_one_external()
        unfetched = self.lib.build()
        self.lib.add_skill("vendor_extern", "ext-one")
        self.lib.add_skill("vendor_extern", "ext-two")

        fetched = self.lib.build()

        self.assertEqual(fetched, unfetched)

    def test_an_external_source_that_was_never_indexed_adds_nothing(self) -> None:
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.list_external("vendor/extern")
        self.lib.write_index(["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |"],
                             [row("alpha", "acme/tools")], repos=1)

        text = self.lib.build()

        self.assertEqual(skill_rows(text), [row("alpha", "acme/tools")])
        self.assertEqual(len(summary_rows(text)), 1)

    def test_keeps_a_hand_written_summary_link(self) -> None:
        # Arrange: me/kit lives only in this repo, so its link points at the folder.
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.add_skill("me_kit", "helper")
        self.lib.add_skill("zeta_pack", "omega")
        local_link = "| 2 | [me/kit](skills/me_kit/) | 1 |"
        self.lib.write_index(
            ["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |", local_link,
             "| 3 | [zeta/pack](https://github.com/zeta/pack) | 1 |"],
            [row("alpha", "acme/tools"), row("helper", "me/kit"), row("omega", "zeta/pack")], repos=3)

        text = self.lib.build()

        self.assertEqual(summary_rows(text)[1], local_link)
        self.assertNotIn("https://github.com/me/kit", text)
        self.assertIn("from 3 source repositories plus 0 uploaded skill packs", text)

    def test_keeps_an_uploaded_pack_cell_and_counts_it_as_a_pack(self) -> None:
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.add_skill("uploads_my-pack", "packed")
        pack = "| 2 | My pack (uploaded zip) (`skills/uploads_my-pack`) | 1 |"
        self.lib.write_index(["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |", pack],
                             [row("alpha", "acme/tools"), row("packed", "My pack (uploaded zip)")], repos=1, packs=1)

        text = self.lib.build()

        self.assertEqual(summary_rows(text)[1], pack)
        self.assertEqual(skill_rows(text)[1], row("packed", "My pack (uploaded zip)"))
        self.assertIn("from 1 source repositories plus 1 uploaded skill packs", text)

    def test_adds_a_new_source_with_a_generated_link_and_rows(self) -> None:
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.add_skill("new_pack", "fresh", "Makes fresh things. Use when the user wants something fresh.")
        self.lib.write_index(["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |"],
                             [row("alpha", "acme/tools")], repos=1)

        text = self.lib.build()

        self.assertEqual(summary_rows(text), [
            "| 1 | [acme/tools](https://github.com/acme/tools) | 1 |",
            "| 2 | [new/pack](https://github.com/new/pack) | 1 |"])
        self.assertEqual(skill_rows(text)[1], row(
            "fresh", "new/pack", "Makes fresh things. Use when the user wants something fresh.",
            "Use when the user wants something fresh."))
        self.assertIn("**2 Claude skills**", text)

    def test_drops_a_vendored_skill_that_is_gone_and_a_source_left_empty(self) -> None:
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.write_index(
            ["| 1 | [acme/tools](https://github.com/acme/tools) | 2 |",
             "| 2 | [gone/away](https://github.com/gone/away) | 1 |"],
            [row("alpha", "acme/tools"), row("beta", "acme/tools"), row("lost", "gone/away")], repos=2)

        text = self.lib.build()

        self.assertEqual(skill_rows(text), [row("alpha", "acme/tools")])
        self.assertEqual(summary_rows(text), ["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |"])

    def test_keeps_hand_edited_row_text(self) -> None:
        self.lib.add_skill("acme_tools", "alpha", "The description on disk. Use when on disk.")
        edited = row("alpha", "acme/tools", "A description someone rewrote by hand.", "Only on Tuesdays.")
        self.lib.write_index(["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |"], [edited], repos=1)

        text = self.lib.build()

        self.assertEqual(skill_rows(text), [edited])

    def test_rows_are_ordered_by_source_folder(self) -> None:
        # Arrange: zeta's row was appended by hand above acme's, and the external block sits last.
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.add_skill("zeta_pack", "omega")
        self.lib.list_external("mid/extern")
        self.lib.write_index(
            ["| 1 | [zeta/pack](https://github.com/zeta/pack) | 1 |",
             "| 2 | [acme/tools](https://github.com/acme/tools) | 1 |",
             "| 3 | [mid/extern](https://github.com/mid/extern) | 2 |"],
            [row("omega", "zeta/pack"), row("alpha", "acme/tools"),
             row("m-two", "mid/extern"), row("m-one", "mid/extern")], repos=3)

        text = self.lib.build()

        self.assertEqual(skill_rows(text), [
            row("alpha", "acme/tools"), row("m-two", "mid/extern"), row("m-one", "mid/extern"),
            row("omega", "zeta/pack")])
        self.assertEqual(summary_rows(text)[0], "| 1 | [zeta/pack](https://github.com/zeta/pack) | 1 |")

    def test_leaves_the_other_tables_in_the_head_alone(self) -> None:
        self.one_vendored_one_external()

        text = self.lib.build()

        self.assertIn("| [someone/a-list](https://github.com/someone/a-list) | README only. |", text)
        self.assertIn("### Source repositories with no installable skills", text)

    def test_a_second_run_changes_nothing(self) -> None:
        self.one_vendored_one_external()
        self.lib.add_skill("new_pack", "fresh")
        first = self.lib.build()

        second = self.lib.build()

        self.assertEqual(second, first)

    def test_a_missing_external_sources_file_means_no_external_sources(self) -> None:
        self.lib.add_skill("acme_tools", "alpha")
        self.lib.write_index(["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |"],
                             [row("alpha", "acme/tools")], repos=1)

        text = self.lib.build()

        self.assertEqual(skill_rows(text), [row("alpha", "acme/tools")])

    def test_a_link_to_a_skills_folder_names_its_source_whatever_the_label_says(self) -> None:
        self.lib.add_skill("my_kit", "helper")
        cell = "| 1 | [My Kit](skills/my_kit/) | 1 |"
        self.lib.write_index([cell], [row("helper", "My Kit")], repos=1)

        text = self.lib.build()

        self.assertEqual(summary_rows(text), [cell])
        self.assertEqual(skill_rows(text), [row("helper", "My Kit")])

    def test_a_malformed_external_sources_file_is_refused_by_name(self) -> None:
        self.one_vendored_one_external()
        before = self.lib.index.read_text()
        for content in ("{not json", '{"repo": "a/b"}', '[{"path": "skills"}]', '["a/b"]', "null", '[{"repo": 5}]'):
            with self.subTest(content=content):
                self.lib.external.write_text(content)

                with self.assertRaises(SystemExit) as refused:
                    self.lib.build()

                self.assertIn("external_sources.json", str(refused.exception))
                self.assertEqual(self.lib.index.read_text(), before)

    def test_an_empty_skills_folder_is_refused_and_the_index_left_alone(self) -> None:
        self.lib.write_index(["| 1 | [acme/tools](https://github.com/acme/tools) | 1 |"],
                             [row("alpha", "acme/tools")], repos=1)
        before = self.lib.index.read_text()

        with self.assertRaises(SystemExit) as refused:
            self.lib.build()

        self.assertIn("no skills found", str(refused.exception))
        self.assertEqual(self.lib.index.read_text(), before)

    def test_an_index_without_the_skill_table_is_refused_and_left_alone(self) -> None:
        self.lib.add_skill("acme_tools", "alpha")
        broken = "# Installed Claude Skills\n\nNothing else here.\n"
        self.lib.index.write_text(broken)

        with self.assertRaises(SystemExit) as refused:
            self.lib.build()

        self.assertIn("## All installed skills", str(refused.exception))
        self.assertEqual(self.lib.index.read_text(), broken)


if __name__ == "__main__":
    unittest.main()
