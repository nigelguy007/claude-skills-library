#!/usr/bin/env python3
"""Find or replace a term across Word, PowerPoint, Excel, PDF and text files.

    python3 sweep.py find TERM PATH [PATH ...]        exit 0 clean, 1 found, 2 something was not checked
    python3 sweep.py replace OLD NEW IN OUT           Word, PowerPoint, Excel; writes OUT, never IN

Whole words, any letter case. Covers headers, footers, notes, comments, tracked changes, links,
alt text, sheet names, embedded Office files, properties and file names. Text inside pictures
can't be read, so pages that hold pictures are listed. Needs lxml, and pymupdf for PDFs.
"""
import argparse
import codecs
import html
import io
import os
import re
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path
from typing import NamedTuple

OFFICE = {".docx", ".pptx", ".xlsx", ".docm", ".pptm", ".xlsm"}
MARKUP = {".html", ".htm", ".xml", ".svg"}
TEXT = MARKUP | {".md", ".txt", ".csv", ".json"}
GROUPS = {"p", "si", "is", "comment"}  # elements whose text reads as one piece
BREAKS = {"tab": " ", "br": " ", "cr": " ", "noBreakHyphen": "-"}
ATTRIBUTES = {"name", "descr", "title", "Target", "tooltip", "display", "instr", "alt", "string"}
PICTURE = re.compile(r"(^|/)media/.+\.(png|jpe?g|gif|emf|wmf|svg|tiff?)$", re.I)
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


class Result(NamedTuple):
    hits: list      # (where, text)
    pictures: list  # places to look at by eye
    unread: list    # parts that could not be read


def pattern(term):
    words = r"\s+".join(map(re.escape, term.split()))
    return re.compile(rf"(?<![^\W_]){words}(?![^\W_])", re.I)


def plain(text):
    """Undo ligatures, odd spaces and invisible hyphens, which hide matches."""
    return unicodedata.normalize("NFKC", text).replace("\u00ad", "").replace("\u200b", "")


def search(rx, where, text):
    text = plain(text)
    return [(where, " ".join(text[max(0, m.start() - 50):m.end() + 50].split())) for m in rx.finditer(text)]


def local(el):
    return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""


def parse(data):
    from lxml import etree
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))


def pieces(root):
    """Yield (kind, parts). Parts are (element, text) read together; a tab or break has element None."""
    grouped = {}
    for el in root.iter():
        tag = local(el)
        if not tag:
            continue
        group = next((a for a in el.iterancestors() if local(a) in GROUPS), None)
        if group is None:
            if el.text and el.text.strip():
                yield "loose", [(el, el.text)]
        elif tag in BREAKS and local(el.getparent()) not in {"tabs", "tabLst"}:
            grouped.setdefault((group, "t"), []).append((None, BREAKS[tag]))
        elif tag in {"t", "delText"} and el.text:
            grouped.setdefault((group, tag), []).append((el, el.text))
        elif tag in {"instrText", "delInstrText"} and el.text:
            yield "loose", [(el, el.text)]
    for parts in grouped.values():
        yield "text", parts


def find_office(source, rx, prefix=""):
    hits, pictures, unread = [], [], []
    with zipfile.ZipFile(source) as z:
        for name in z.namelist():
            where, kind = prefix + name, Path(name).suffix.lower()
            if PICTURE.search(name):
                pictures.append(where)
            elif "/embeddings/" in name and kind in OFFICE:
                inner = find_office(io.BytesIO(z.read(name)), rx, where + " > ")
                hits, pictures, unread = hits + inner.hits, pictures + inner.pictures, unread + inner.unread
            elif "/embeddings/" in name and not name.endswith("/") or name.endswith("vbaProject.bin"):
                unread.append(where)
            elif kind in {".xml", ".rels", ".vml"}:
                root = parse(z.read(name))
                for _, parts in pieces(root):
                    hits += search(rx, where, "".join(t for _, t in parts))
                for el in root.iter():
                    for key, value in el.attrib.items():
                        if key.rsplit("}", 1)[-1] in ATTRIBUTES:
                            hits += search(rx, f"{where} ({local(el)} {key.rsplit('}', 1)[-1]})", value)
    return Result(hits, pictures, unread)


def find_pdf(path, rx):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    hits, pictures, unread = [], [], []
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise ValueError("password protected")
        for number, page in enumerate(doc, 1):
            where, text = f"page {number}", page.get_text()
            found, joined = search(rx, where, text), search(rx, where + ", split over two lines", re.sub(r"-\n", "", text))
            hits += found if len(found) >= len(joined) else joined
            for note in page.annots() or []:
                hits += search(rx, where + " note", " ".join(filter(None, (note.info.get("content"), note.info.get("title")))))
            for field in page.widgets() or []:
                hits += search(rx, where + " form field", f"{field.field_name} {field.field_value}")
            for link in page.get_links():
                hits += search(rx, where + " link", link.get("uri") or "")
            if page.get_images() or not text.strip():
                pictures.append(where)
        for _, title, number in doc.get_toc():
            hits += search(rx, f"bookmark to page {number}", title)
        for key, value in (doc.metadata or {}).items():
            hits += search(rx, f"properties: {key}", value or "")
        if doc.embfile_count():
            unread.append("files attached inside the PDF")
        if doc.is_repaired:
            unread.append("the PDF is damaged, so parts of it may be missing")
    return Result(hits, pictures, unread)


def find_text(path, rx):
    data = path.read_bytes()
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    text = data.decode("utf-16" if utf16 else "utf-8-sig")
    hits = search(rx, "text", html.unescape(text) if path.suffix.lower() in MARKUP else text)
    if path.suffix.lower() in MARKUP:
        shown = search(rx, "text", html.unescape(re.sub(r"<[^>]+>", "", text)))
        hits = shown if len(shown) > len(hits) else hits
    return Result(hits, [], [])


def files_in(paths):
    """Yield (file, name to check, reason it can't be read or None)."""
    for p in map(Path, paths):
        if not p.exists():
            sys.exit(f"error: no such path: {p}")
        if not p.is_dir():
            yield p, p.name, None
            continue
        for f in sorted(p.rglob("*")):
            name = f.relative_to(p)
            if any(part.startswith(".") for part in name.parts):
                continue  # .git, .DS_Store and the like are not documents; the summary says so
            if f.is_symlink() and f.is_dir():
                yield f, str(name), "it is a link to another folder"
            elif f.is_file():
                yield f, str(name), None


def read(path, rx):
    kind = path.suffix.lower()
    if kind in OFFICE:
        return find_office(path, rx)
    if kind == ".pdf":
        return find_pdf(path, rx)
    if kind in TEXT:
        return find_text(path, rx)
    raise ValueError(f"{kind or 'this'} file type isn't supported")


def cmd_find(a):
    rx, found, checked, skipped = pattern(plain(a.term)), 0, 0, 0
    for f, name, problem in files_in(a.paths):
        result = Result([], [], [])
        try:
            if problem:
                raise ValueError(problem)
            result = read(f, rx)
            checked += 1
        except Exception as e:  # one bad file must not hide the rest, and must be reported
            result.unread.append(str(e))
        hits = search(rx, "file or folder name", name) + result.hits
        found += len(hits)
        skipped += bool(result.unread)
        for part in result.unread:
            print(f"NOT CHECKED {f}: {part}")
        print(f"{len(hits):4} {f}")
        for (where, text), times in Counter(hits).items():
            print(f"       {where}: {text[:140]}{f'  (x{times})' if times > 1 else ''}")
        if result.pictures:
            more = " ..." if len(result.pictures) > 12 else ""
            print(f"       look by eye, holds pictures: {', '.join(result.pictures[:12])}{more}")
    print(f"total: {found} found, {checked} files read, {skipped} not fully checked (hidden files are ignored)")
    return 1 if found else 2 if skipped or not checked else 0


def replace_in(parts, rx, new):
    text, texts = "".join(t for _, t in parts), [t for _, t in parts]
    matches = list(rx.finditer(text))
    for m in reversed(matches):
        pos, put = 0, new
        for i, (el, original) in enumerate(parts):
            lo, hi = max(m.start() - pos, 0), min(m.end() - pos, len(original))
            if lo < hi and el is not None:
                texts[i], put = texts[i][:lo] + put + texts[i][hi:], ""
            pos += len(original)
    for (el, original), changed in zip(parts, texts):
        if el is not None and changed != original:
            el.text = changed
            if local(el) in {"t", "delText"}:
                el.set(XML_SPACE, "preserve")
    return len(matches)


def cmd_replace(a):
    from lxml import etree
    src, out = Path(a.source), Path(a.out)
    if src.resolve() == out.resolve() or out.exists() and os.path.samefile(src, out):
        sys.exit("error: OUT must be a different file from IN")
    if src.suffix.lower() not in OFFICE:
        sys.exit("error: replace works on Word, PowerPoint and Excel files; edit a PDF's source file instead")
    rx, total = pattern(a.old), 0
    handle, temp = tempfile.mkstemp(dir=out.parent, suffix=out.suffix)
    os.close(handle)
    try:
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename.endswith(".xml"):
                    root = parse(data)
                    # Only words people read. Numbers, formulas, sheet names and links could break if edited.
                    count = sum(replace_in(parts, rx, a.new) for kind, parts in pieces(root)
                                if kind == "text" or item.filename.startswith("docProps/"))
                    if count:
                        total += count
                        data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
                zout.writestr(item, data)
        os.chmod(temp, 0o644)
        os.replace(temp, out)
    finally:
        Path(temp).unlink(missing_ok=True)
    print(f"replaced {total} in {out}\nchecking the new file for anything left:")
    return cmd_find(argparse.Namespace(term=a.old, paths=[out]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(required=True)
    f = sub.add_parser("find")
    f.add_argument("term")
    f.add_argument("paths", nargs="+")
    f.set_defaults(run=cmd_find)
    r = sub.add_parser("replace")
    for name in ("old", "new", "source", "out"):
        r.add_argument(name)
    r.set_defaults(run=cmd_replace)
    a = ap.parse_args()
    if not (getattr(a, "term", None) or getattr(a, "old", "")).strip():
        sys.exit("error: the term is empty")
    sys.exit(a.run(a))


if __name__ == "__main__":
    main()
