"""Tests for the nigelguy007_weekly skills and their scripts.

    python3 -m unittest tests.test_weekly_skills
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PACK = REPO / "skills" / "nigelguy007_weekly"
BRAND = PACK / "branded-document" / "scripts" / "brand_docx.py"
SWEEP = PACK / "document-sweep" / "scripts" / "sweep.py"
INTAKE = PACK / "skill-intake" / "scripts" / "intake.py"
SKILLS = {"branded-document", "document-sweep", "outreach-draft", "decision-sweep", "skill-intake"}
MAX_LINES = 90

try:
    import docx
    from lxml import etree  # noqa: F401
    from PIL import Image
    HAVE_DOCX = True
except ImportError:
    HAVE_DOCX = False


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)


class SkillFilesTest(unittest.TestCase):
    def test_each_skill_is_short_described_and_has_a_changelog(self):
        self.assertEqual({p.parent.name for p in PACK.glob("*/SKILL.md")}, SKILLS)
        for name in SKILLS:
            text = (PACK / name / "SKILL.md").read_text()
            with self.subTest(name):
                self.assertRegex(text, rf"(?m)^name: {name}$")
                self.assertIn("Not for", re.search(r"(?m)^description: (.*)$", text)[1])
                self.assertLessEqual(len(text.splitlines()), MAX_LINES)
                self.assertEqual(text.count("**Good"), 2)
                self.assertEqual(text.count("**Bad"), 1)
                self.assertTrue((PACK / name / "CHANGELOG.md").is_file())

    def test_no_private_details_in_this_public_repo(self):
        private = re.compile(r"\bIBAN\b.*\d{4}|\+44|[\w.]+@(?!example\.com)[\w-]+\.\w+", re.I)
        # Names that must never appear live outside the repo: WEEKLY_PRIVATE_TERMS="Name One,Name Two"
        terms = [t.strip().lower() for t in os.environ.get("WEEKLY_PRIVATE_TERMS", "").split(",") if t.strip()]
        for f in PACK.rglob("*"):
            if f.is_file() and f.suffix in {".md", ".py", ".sh"}:
                with self.subTest(str(f)):
                    text = f.read_text()
                    self.assertIsNone(private.search(text))
                    self.assertFalse([t for t in terms if t in text.lower()])


@unittest.skipUnless(HAVE_DOCX, "needs python-docx, lxml and Pillow")
class TempDirCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def make_docx(self, name="in.docx", split=False):
        d = docx.Document()
        d.add_heading("Actions", 1)
        p = d.add_paragraph()
        if split:
            p.add_run("Needs AC").bold = True
            p.add_run("ME approval first")
        else:
            p.add_run("Needs ACME approval first")
        t = d.add_table(rows=2, cols=2)
        t.cell(0, 0).text, t.cell(1, 0).text = "Owner", "Sam"
        d.sections[0].footer.paragraphs[0].text = "ACME reference 12"
        path = self.dir / name
        d.save(path)
        return path


class ScriptTest(TempDirCase):
    def test_brand_adds_logo_label_and_fonts_and_keeps_the_text(self):
        src, out, logo = self.make_docx(), self.dir / "out.docx", self.dir / "logo.png"
        Image.new("RGB", (300, 110), "black").save(logo)
        r = run(BRAND, src, out, "--logo", logo, "--label", "Minutes | 9 Dec")
        self.assertEqual(r.returncode, 0, r.stderr)
        a, b = docx.Document(src), docx.Document(out)
        self.assertEqual([p.text for p in a.paragraphs], [p.text for p in b.paragraphs])
        self.assertIn("Minutes | 9 Dec", b.sections[0].header.paragraphs[0].text)
        self.assertTrue(b.sections[0].header.part.related_parts)
        self.assertIn('Inter Tight', b.styles["Normal"].element.xml)
        self.assertIn('w:fill="0A0A0C"', b.tables[0].cell(0, 0)._tc.xml)
        self.assertIn("ACME reference 12", r.stdout)  # says what footer text it replaced

    def test_brand_handles_heading_styles_not_made_by_word(self):
        src, out, logo = self.make_docx(), self.dir / "out.docx", self.dir / "logo.png"
        Image.new("RGB", (300, 110)).save(logo)
        d = docx.Document(src)
        next(s for s in d.styles if s.name == "Heading 1").element.find(docx.oxml.ns.qn("w:name")).set(
            docx.oxml.ns.qn("w:val"), "Heading 1")
        d.save(src)
        r = run(BRAND, src, out, "--logo", logo)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_brand_keeps_callout_boxes_light_and_sets_the_default_font(self):
        src, out, logo = self.make_docx(), self.dir / "out.docx", self.dir / "logo.png"
        Image.new("RGB", (300, 110)).save(logo)
        d = docx.Document(src)
        d.add_table(rows=1, cols=1).cell(0, 0).text = "Run this command"
        d.save(src)
        self.assertEqual(run(BRAND, src, out, "--logo", logo).returncode, 0)
        b = docx.Document(out)
        self.assertNotIn("0A0A0C", b.tables[1]._tbl.xml)
        defaults = b.styles.element.find(docx.oxml.ns.qn("w:docDefaults"))
        self.assertIn("Inter Tight", etree.tostring(defaults).decode())

    def test_brand_refuses_to_overwrite_the_source(self):
        src = self.make_docx()
        logo = self.dir / "logo.png"
        Image.new("RGB", (30, 11)).save(logo)
        self.assertNotEqual(run(BRAND, src, src, "--logo", logo).returncode, 0)

    def test_find_sees_split_runs_footers_and_file_names(self):
        self.make_docx("ACME plan.docx", split=True)
        r = run(SWEEP, "find", "ACME", self.dir)
        self.assertEqual(r.returncode, 1, r.stderr)
        for part in ("file or folder name", "document.xml", "footer"):
            self.assertIn(part, r.stdout)

    def test_find_matches_whole_words_only(self):
        (self.dir / "a.md").write_text("pacmen acmeville")
        self.assertEqual(run(SWEEP, "find", "acme", self.dir).returncode, 0)

    def test_replace_handles_split_runs_and_leaves_the_source_alone(self):
        src, out = self.make_docx(split=True), self.dir / "new.docx"
        before = src.read_bytes()
        r = run(SWEEP, "replace", "ACME", "Legal", src, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(src.read_bytes(), before)
        d = docx.Document(out)
        self.assertEqual(d.paragraphs[1].text, "Needs Legal approval first")
        self.assertEqual(d.sections[0].footer.paragraphs[0].text, "Legal reference 12")

    def test_find_skips_hidden_folders(self):
        (self.dir / ".git").mkdir()
        (self.dir / ".git" / "HEAD").write_text("ACME")
        (self.dir / "clean.md").write_text("nothing here")
        r = run(SWEEP, "find", "ACME", self.dir)
        self.assertEqual((r.returncode, "HEAD" in r.stdout), (0, False))

    def test_find_reports_files_it_could_not_read(self):
        (self.dir / "broken.docx").write_bytes(b"not a zip")
        r = run(SWEEP, "find", "ACME", self.dir)
        self.assertEqual(r.returncode, 2)
        self.assertIn("NOT CHECKED", r.stdout)


class ReviewFindingsTest(TempDirCase):
    """Each case once reported clean, or damaged a file."""

    def found(self, path, term="ACME"):
        r = run(SWEEP, "find", term, path)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        return r.stdout

    def test_tabs_tracked_changes_odd_spaces_and_links(self):
        d = docx.Document()
        d.add_paragraph().add_run("Owner\tACME\napproval")
        d.save(self.dir / "tab.docx")
        self.found(self.dir / "tab.docx")
        d = docx.Document()
        p = d.add_paragraph()
        gone, new = p.add_run("ACME"), p.add_run("Legal")
        gone._r[-1].tag = docx.oxml.ns.qn("w:delText")
        self.assertEqual(new.text, "Legal")
        d.save(self.dir / "tracked.docx")
        self.found(self.dir / "tracked.docx")
        (self.dir / "nbsp.html").write_text("Review\u00a0Board and\nReview\nBoard, R&amp;D, <b>AC</b>ME")
        for term in ("Review Board", "R&D", "ACME"):
            self.found(self.dir / "nbsp.html", term)
        (self.dir / "excel.csv").write_text("a\tACME", encoding="utf-16")
        self.found(self.dir / "excel.csv")

    def test_underscored_names_and_folder_names(self):
        (self.dir / "ACME").mkdir()
        (self.dir / "ACME" / "a.md").write_text("x")
        (self.dir / "Final_ACME_v2.md").write_text("x")
        self.assertEqual(self.found(self.dir).count("file or folder name"), 2)

    def test_nothing_read_is_not_clean(self):
        self.assertEqual(run(SWEEP, "find", "ACME", self.dir).returncode, 2)
        (self.dir / "latin.csv").write_bytes(b"caf\xe9")
        self.assertEqual(run(SWEEP, "find", "ACME", self.dir).returncode, 2)

    def test_excel_sheet_names_are_found_and_formulas_survive_replace(self):
        import openpyxl
        wb = openpyxl.Workbook()
        wb.active.title = "2025"
        wb.active["A1"], wb.active["A2"] = "Plan 2025", 2025
        wb.create_sheet("Sum")["A1"] = "='2025'!A2+1"
        src, out = self.dir / "in.xlsx", self.dir / "out.xlsx"
        wb.save(src)
        r = run(SWEEP, "replace", "2025", "2026", src, out)
        self.assertEqual(r.returncode, 1)  # it says what is left for a person
        self.assertIn("sheet name", r.stdout)
        new = openpyxl.load_workbook(out)
        self.assertEqual(new["2025"]["A1"].value, "Plan 2026")
        self.assertEqual((new["2025"]["A2"].value, new["Sum"]["A1"].value), (2025, "='2025'!A2+1"))

    def test_embedded_files_are_searched_or_reported(self):
        import zipfile
        src, out = self.make_docx(), self.dir / "outer.docx"
        inner = src.read_bytes()
        clean = docx.Document()
        clean.save(out)
        with zipfile.ZipFile(out, "a") as z:
            z.writestr("word/embeddings/a.docx", inner)
            z.writestr("word/embeddings/b.bin", b"?")
        self.assertIn("NOT CHECKED", self.found(out))

    def test_pdf_notes_bookmarks_and_damage(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("needs pymupdf")
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "hello")
        page.add_text_annot((90, 90), "ask ACME")
        doc.set_toc([[1, "ACME plan", 1]])
        doc.save(self.dir / "a.pdf")
        out = self.found(self.dir / "a.pdf")
        self.assertIn("note", out)
        self.assertIn("bookmark", out)
        data = (self.dir / "a.pdf").read_bytes()
        (self.dir / "cut.pdf").write_bytes(data[:int(len(data) * .8)])
        self.assertIn("NOT CHECKED", run(SWEEP, "find", "zebra", self.dir / "cut.pdf").stdout)

    def test_replace_never_touches_a_linked_source_or_leaves_half_a_file(self):
        import zipfile
        src = self.make_docx()
        twin = self.dir / "twin.docx"
        os.link(src, twin)
        before = src.read_bytes()
        self.assertNotEqual(run(SWEEP, "replace", "ACME", "x", src, twin).returncode, 0)
        self.assertEqual(src.read_bytes(), before)
        with zipfile.ZipFile(src, "a") as z:
            z.writestr("word/bad.xml", "<broken")
        self.assertNotEqual(run(SWEEP, "replace", "ACME", "x", src, self.dir / "o.docx").returncode, 0)
        self.assertFalse((self.dir / "o.docx").exists())

    def test_brand_keeps_status_colours_order_and_reports_hidden_headers(self):
        from docx.enum.table import WD_ALIGN_VERTICAL
        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls, qn
        src, out, logo = self.make_docx(), self.dir / "out.docx", self.dir / "logo.png"
        Image.new("RGB", (300, 110)).save(logo)
        d = docx.Document(src)
        cell = d.tables[0].cell(1, 1)
        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:fill="FF0000"/>'))
        d.tables[0].cell(0, 0).vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        d.sections[0].different_first_page_header_footer = True
        d.sections[0].first_page_header.paragraphs[0].text = "STRICTLY CONFIDENTIAL"
        d.save(src)
        r = run(BRAND, src, out, "--logo", logo)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("STRICTLY CONFIDENTIAL", r.stdout)
        table = docx.Document(out).tables[0]
        self.assertIn('w:fill="FF0000"', table.cell(1, 1)._tc.xml)
        tags = [c.tag for c in table.cell(0, 0)._tc.tcPr]
        self.assertLess(tags.index(qn("w:shd")), tags.index(qn("w:vAlign")))


class IntakeTest(unittest.TestCase):
    def test_flags_same_name_and_similar_purpose(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            def skill(where, name, desc):
                d = root / where / name
                d.mkdir(parents=True)
                (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {desc}\n---\n")
            skill("have", "meeting-minutes", "Write meeting minutes with decisions and action items")
            skill("have", "invoice", "Create a customer invoice")
            skill("new", "minutes-pro", "Writes minutes for a meeting with action items and decisions")
            skill("new", "invoice", "Something else")
            r = run(INTAKE, root / "new", "--installed", root / "have")
            self.assertEqual(r.returncode, 0, r.stderr)
            row = {l.split("|")[1].strip(): l for l in r.stdout.splitlines() if l.startswith("| ")}
            self.assertIn("SAME NAME", row["invoice"])
            self.assertIn("meeting-minutes", row["minutes-pro"])


if __name__ == "__main__":
    unittest.main()
