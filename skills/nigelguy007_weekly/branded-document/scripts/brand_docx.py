#!/usr/bin/env python3
"""Apply The Disruptive AI Enabler branding to a Word file without changing its body text.

    python3 brand_docx.py IN.docx OUT.docx --logo LOGO.png [--label "Meeting minutes | 9 Dec 2026"]

Needs python-docx. Replaces the header and footer, and prints any text they held.
"""
import argparse
import os
import re
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

INK, BODY, COPPER, AMBER = "0A0A0C", "26262A", "A9673A", "D99A5C"
CREAM, CREAM_TEXT, RULE, GREY = "F5F0E6", "F2EFE8", "E3D9C8", "6B6B6B"
BODY_FONT, HEAD_FONT = "Inter Tight", "Bricolage Grotesque"
FOOTER = "The Disruptive AI Enabler™  ·  thedisruptiveaienabler.com"
AFTER_SHADING = ("noWrap", "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark", "cellIns", "cellDel",
                 "cellMerge", "tcPrChange")
AFTER_BORDER = ("shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct", "topLinePunct",
                "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
                "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection", "textAlignment",
                "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange")
# style name: (font, colour, size in points, bold); None leaves the setting alone
STYLES = {
    "Normal": (BODY_FONT, BODY, 10.5, None),
    "List Paragraph": (BODY_FONT, BODY, None, None),
    "Title": (HEAD_FONT, INK, 30, True),
    "Subtitle": (BODY_FONT, COPPER, 13, None),
    "Heading 1": (HEAD_FONT, COPPER, 16, True),
    "Heading 2": (HEAD_FONT, INK, 12, True),
    "Heading 3": (HEAD_FONT, INK, 11, True),
}


def element(tag, **attrs):
    el = OxmlElement(tag)
    for key, value in attrs.items():
        el.set(qn(f"w:{key}"), value)
    return el


def insert_before(parent, el, later):
    """Word treats a file as damaged if these children are out of order."""
    following = next((c for c in parent if c.tag in {qn(f"w:{name}") for name in later}), None)
    if following is None:
        parent.append(el)
    else:
        following.addprevious(el)


def set_fonts(rpr, font):
    for old in rpr.findall(qn("w:rFonts")):
        rpr.remove(old)
    fonts = element("w:rFonts", ascii=font, hAnsi=font, cs=font, eastAsia=font)
    rpr.insert(1 if len(rpr) and rpr[0].tag == qn("w:rStyle") else 0, fonts)


def set_default_font(d):
    """Text with no style of its own takes the document default, so that needs the brand font too."""
    root = d.styles.element
    path = ("w:docDefaults", "w:rPrDefault", "w:rPr")
    for depth, tag in enumerate(path):
        child = root.find(qn(tag))
        if child is None:
            child = element(tag)
            root.insert(0, child) if depth == 0 else root.append(child)
        root = child
    set_fonts(root, BODY_FONT)


def apply_styles(d):
    set_default_font(d)
    # d.styles["Heading 1"] fails on files not made by Word, so look styles up by the name they show
    styles = {s.name.lower(): s for s in d.styles if s.name}
    for name, (font, color, size, bold) in STYLES.items():
        s = styles.get(name.lower())
        if s is None:
            continue
        set_fonts(s.element.get_or_add_rPr(), font)
        s.font.color.rgb = RGBColor.from_string(color)
        if size:
            s.font.size = Pt(size)
        if bold is not None:
            s.font.bold = bold
    if "heading 1" in styles:
        ppr = styles["heading 1"].element.get_or_add_pPr()
        for old in ppr.findall(qn("w:pBdr")):
            ppr.remove(old)
        border = element("w:pBdr")
        border.append(element("w:bottom", val="single", sz="6", space="2", color=AMBER))
        insert_before(ppr, border, AFTER_BORDER)


def fill_of(cell):
    shd = cell._tc.get_or_add_tcPr().find(qn("w:shd"))
    fill = (shd.get(qn("w:fill")) or "") if shd is not None else ""
    return fill.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", fill) else None


def is_colored(fill):
    """True for a fill that may mean something, such as a red or green status cell."""
    if not fill or fill in {INK, CREAM}:
        return False
    parts = [int(fill[i:i + 2], 16) for i in (0, 2, 4)]
    return max(parts) - min(parts) > 16


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    for old in tcpr.findall(qn("w:shd")):
        tcpr.remove(old)
    if fill:
        insert_before(tcpr, element("w:shd", val="clear", color="auto", fill=fill), AFTER_SHADING)


def brand_table(table, notes):
    borders = table._tbl.tblPr.find(qn("w:tblBorders"))
    for b in borders if borders is not None else []:
        if b.get(qn("w:val")) == "single":
            b.set(qn("w:color"), RULE)
    callout = len(table.rows) == 1  # a box, not a data table: dark shading would hide its text
    for i, row in enumerate(table.rows):
        for cell in row.cells:
            old = fill_of(cell)
            if i > 0 and is_colored(old):
                notes.add(f"left alone, table cell colour set by hand: {old}")
                continue
            if is_colored(old):
                notes.add(f"replaced {'box' if callout else 'table heading'} colour: {old}")
            shade(cell, CREAM if callout else INK if i == 0 else CREAM if i % 2 == 0 else None)
            if i == 0 and not callout:
                for run in (r for p in cell.paragraphs for r in p.runs):
                    run.font.color.rgb = RGBColor.from_string(CREAM_TEXT)
                    set_fonts(run._r.get_or_add_rPr(), HEAD_FONT)


def contents(part):
    """Say what a header or footer holds, so nothing disappears without the user hearing of it."""
    if part.is_linked_to_previous:
        return ""
    root = part._element
    words = [t.text for t in root.iter(qn("w:t")) if t.text and t.text.strip()]
    words += [el.get("string") for el in root.iter() if el.get("string")]  # watermark text
    pictures = sum(1 for _ in root.iter(qn("w:drawing"), qn("w:pict")))
    return " / ".join(words + ([f"{pictures} picture(s) or shape(s)"] if pictures else []))


def cleared(part, width):
    part.is_linked_to_previous = False
    for child in list(part._element):
        part._element.remove(child)
    p = part.add_paragraph()
    p.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
    return p


def add_text(p, text, size, color):
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    return run


def add_page_number(p):
    for kind in ("begin", "text", "end"):
        run = add_text(p, "", 8, COPPER)
        if kind == "text":
            instr = element("w:instrText")
            instr.text = "PAGE"
            run._r.append(instr)
        else:
            run._r.append(element("w:fldChar", fldCharType=kind))


def header_footer_contents(d):
    kinds = ("header", "footer", "first_page_header", "first_page_footer", "even_page_header", "even_page_footer")
    for number, section in enumerate(d.sections, 1):
        for kind in kinds:
            if held := contents(getattr(section, kind)):
                yield f"replaced section {number} {kind.replace('_', ' ')}: {held}"


def brand_section(section, logo, label):
    section.different_first_page_header_footer = False
    section.header_distance = Inches(0.35)
    width = section.page_width - section.left_margin - section.right_margin
    header = cleared(section.header, width)
    header.add_run().add_picture(str(logo), width=Inches(1.55))
    header.paragraph_format.space_after = Pt(12)
    if label:
        add_text(header, f"\t{label}", 8.5, COPPER)
    footer = cleared(section.footer, width)
    add_text(footer, f"{FOOTER}\t", 8, GREY)
    add_page_number(footer)


def hand_set_colors(d):
    tags = (c.get(qn("w:val")) for c in d.element.body.iter(qn("w:color")) if c.getparent().tag == qn("w:rPr"))
    return sorted({c for c in tags if c and c not in {"auto", "000000", CREAM_TEXT}})


def body_text(d):
    return [t.text for t in d.element.body.iter(qn("w:t"))]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--logo", type=Path, required=True)
    ap.add_argument("--label", default="", help="short text at the right of the header")
    a = ap.parse_args()
    if a.source.resolve() == a.out.resolve() or a.out.exists() and a.source.exists() and os.path.samefile(a.source, a.out):
        sys.exit("error: OUT must be a different file from IN")
    for f in (a.source, a.logo):
        if not f.is_file():
            sys.exit(f"error: no such file: {f}")
    d = docx.Document(str(a.source))
    before = body_text(d)
    apply_styles(d)
    notes = set()
    for table in d.tables:
        brand_table(table, notes)
    replaced = list(header_footer_contents(d))
    d.settings.odd_and_even_pages_header_footer = False
    for section in d.sections:
        brand_section(section, a.logo, a.label)
    print("\n".join(replaced + sorted(notes)) or "no header or footer was replaced")
    if body_text(d) != before:
        sys.exit("error: body text changed, nothing saved")
    if colors := hand_set_colors(d):
        print(f"left alone, text colours set by hand: {', '.join(colors)}")
    d.save(str(a.out))
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
