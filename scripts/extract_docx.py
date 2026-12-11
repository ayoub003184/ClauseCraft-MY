"""Extract Word (.docx) agreements into annotation-ready JSONL (same schema as the other extractors).

What it does, per file:
  - Reads the document body in order: paragraphs and tables (headers, footers and comments
    are separate parts of a .docx and are not part of the body, so they are left out).
  - Automatic Word numbering ("1.", "1.1", "(a)") is not stored in the paragraph text. It is
    rebuilt from the document's numbering definitions and written in front of the paragraph,
    so clause numbers appear in clean_text as the reader sees them. Every rebuilt number is
    counted in a warning; bullets are not written.
  - Paragraph kind: "heading" for Title/Heading styles, "list_item" for numbered or bulleted
    paragraphs, otherwise "body".
  - Tables: each row becomes one line, cells joined by " | "; merged cells are written once.
    The rows are also stored in the "tables" field with their position in clean_text.
  - Inside a paragraph, runs of spaces/tabs become one space and the ends are trimmed.
    No other character of the contract text is changed.
  - Clauses: top-level headings ("1.", "Clause 2", "Article III"); schedules/appendices/exhibits
    by heading (see scripts/structure.py).
  - A .docx has no fixed pages, so page_count is null and pages is empty.

Usage:
  python scripts/extract_docx.py --input tests/fixtures/docx --source-id SRC-TEST --prefix FIX-DOCX- --outdir tests/output --no-manifest
Requires: pip install python-docx
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from extract_pdf import CLAUSE_HEADING_RE, find_files, sort_key, update_documents_csv, write_failure_report
from structure import detect_schedules, tidy_clauses

ROOT = Path(__file__).resolve().parent.parent
SPACE_RE = re.compile(r"[ \t    ]+")
ROMAN = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
         (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]


def norm(s):
    return SPACE_RE.sub(" ", s).strip()


def to_roman(n):
    out = ""
    for value, letters in ROMAN:
        while n >= value:
            out += letters
            n -= value
    return out


def to_letters(n):
    out = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(97 + r) + out
    return out


def format_number(n, fmt):
    if fmt == "lowerLetter":
        return to_letters(n)
    if fmt == "upperLetter":
        return to_letters(n).upper()
    if fmt == "lowerRoman":
        return to_roman(n)
    if fmt == "upperRoman":
        return to_roman(n).upper()
    return str(n)  # decimal and anything unusual


class Numbering:
    """Rebuilds Word's automatic list numbers from word/numbering.xml.
    Lists that share an abstract numbering definition continue one count (as Word does),
    unless the list restarts with w:lvlOverride/w:startOverride, which gives it its own count.
    Level definitions inside w:lvlOverride replace the abstract ones for that list."""

    @staticmethod
    def read_level(lvl):
        fmt = lvl.find(qn("w:numFmt"))
        text = lvl.find(qn("w:lvlText"))
        start = lvl.find(qn("w:start"))
        return (fmt.get(qn("w:val")) if fmt is not None else "decimal",
                text.get(qn("w:val")) if text is not None else "",
                int(start.get(qn("w:val"))) if start is not None else 1)

    def __init__(self, document):
        self.levels = {}   # numId -> {ilvl: (fmt, lvlText, start)}
        self.counter_key = {}  # numId -> key of the count it uses
        self.counters = {}
        try:
            root = document.part.numbering_part.element
        except (KeyError, NotImplementedError, AttributeError):
            return
        abstract = {}
        for an in root.findall(qn("w:abstractNum")):
            levels = {int(lvl.get(qn("w:ilvl"))): self.read_level(lvl) for lvl in an.findall(qn("w:lvl"))}
            abstract[an.get(qn("w:abstractNumId"))] = levels
        for num in root.findall(qn("w:num")):
            ref = num.find(qn("w:abstractNumId"))
            if ref is None:
                continue
            num_id, abs_id = num.get(qn("w:numId")), ref.get(qn("w:val"))
            levels = dict(abstract.get(abs_id, {}))
            restarted = False
            for ov in num.findall(qn("w:lvlOverride")):
                ilvl = int(ov.get(qn("w:ilvl")))
                lvl = ov.find(qn("w:lvl"))
                if lvl is not None:
                    levels[ilvl] = self.read_level(lvl)
                    restarted = True
                so = ov.find(qn("w:startOverride"))
                if so is not None:
                    fmt, text, _start = levels.get(ilvl, ("decimal", f"%{ilvl + 1}.", 1))
                    levels[ilvl] = (fmt, text, int(so.get(qn("w:val"))))
                    restarted = True
            self.levels[num_id] = levels
            self.counter_key[num_id] = f"num{num_id}" if restarted else f"abs{abs_id}"

    def label(self, paragraph):
        """Return (label or None, is_list_item)."""
        ppr = paragraph._p.pPr
        num_pr = ppr.numPr if ppr is not None else None
        if num_pr is None and paragraph.style is not None:
            style_ppr = paragraph.style.element.pPr
            num_pr = style_ppr.numPr if style_ppr is not None else None
        if num_pr is None or num_pr.numId is None:
            return None, False
        num_id = str(num_pr.numId.val)
        ilvl = int(num_pr.ilvl.val) if num_pr.ilvl is not None else 0
        levels = self.levels.get(num_id)
        if not levels or num_id == "0":
            return None, False
        counts = self.counters.setdefault(self.counter_key.get(num_id, num_id), {})
        fmt, text, start = levels.get(ilvl, ("decimal", f"%{ilvl + 1}.", 1))
        counts[ilvl] = counts.get(ilvl, start - 1) + 1
        for deeper in [k for k in counts if k > ilvl]:
            del counts[deeper]
        if fmt in ("bullet", "none"):
            return None, True

        def repl(m):
            lvl = int(m.group(1)) - 1
            lfmt, _t, lstart = levels.get(lvl, ("decimal", "", 1))
            return format_number(counts.get(lvl, lstart), lfmt)
        return re.sub(r"%(\d)", repl, text), True


def iter_body(document, stats):
    """Yield ("p", Paragraph) and ("t", Table) in document order. Content controls (w:sdt,
    common in Word templates) are opened so the paragraphs and tables inside them are kept."""
    def walk(parent):
        for child in parent.iterchildren():
            if child.tag == qn("w:p"):
                yield "p", Paragraph(child, document)
            elif child.tag == qn("w:tbl"):
                yield "t", Table(child, document)
            elif child.tag == qn("w:sdt"):
                stats["content_controls"] += 1
                content = child.find(qn("w:sdtContent"))
                if content is not None:
                    yield from walk(content)
    yield from walk(document.element.body)


def table_rows(table):
    rows, merged = [], False
    for row in table.rows:
        cells, seen = [], set()
        for cell in row.cells:
            if id(cell._tc) in seen:
                merged = True
                continue
            seen.add(id(cell._tc))
            cells.append(norm(" ".join(p.text for p in cell.paragraphs)))
        rows.append(cells)
    return rows, merged


def build_record(path, doc_id, source_id, version):
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if not zipfile.is_zipfile(path):
        return None, sha, "not a valid .docx (zip) file"
    try:
        document = docx.Document(str(path))
    except Exception as exc:
        return None, sha, f"cannot open: {exc}"
    numbering = Numbering(document)
    warnings = []
    raw_parts, clean_parts, paragraphs, tables = [], [], [], []
    cursor, rebuilt, merged_tables, para_no = 0, 0, 0, 0

    def add(text):
        nonlocal cursor
        if clean_parts:
            cursor += 1
        start = cursor
        clean_parts.append(text)
        cursor += len(text)
        return start, cursor

    stats = {"content_controls": 0}
    for kind, item in iter_body(document, stats):
        if kind == "p":
            label, is_list = numbering.label(item)
            raw = (label + " " if label else "") + item.text
            raw_parts.append(raw)
            text = norm(raw)
            if not norm(item.text):
                continue
            if label:
                rebuilt += 1
            style = (item.style.name if item.style is not None else "") or ""
            para_kind = "heading" if style.startswith(("Heading", "Title")) else ("list_item" if is_list else "body")
            start, end = add(text)
            para_no += 1
            paragraphs.append({"paragraph_id": f"P{para_no:04d}", "page_number": None, "kind": para_kind,
                               "start_char": start, "end_char": end})
        else:
            rows, merged = table_rows(item)
            merged_tables += merged
            lines = [" | ".join(cells) for cells in rows if any(cells)]
            raw_parts.extend(" | ".join(cells) for cells in rows)
            if not lines:
                continue
            t_start = None
            for line in lines:
                start, end = add(line)
                t_start = start if t_start is None else t_start
            tables.append({"table_id": f"T{len(tables) + 1:02d}", "page_number": None,
                           "rows": [r for r in rows if any(r)], "start_char": t_start, "end_char": cursor})
    clean_text = "\n".join(clean_parts)
    raw_text = "\n".join(raw_parts)

    if rebuilt:
        warnings.append(f"rebuilt {rebuilt} automatic Word list number(s) and wrote them before the paragraph text")
    if tables:
        warnings.append(f"{len(tables)} table(s) written as rows with cells joined by ' | '")
    if stats["content_controls"]:
        warnings.append(f"read the content of {stats['content_controls']} Word content control(s)")
    if merged_tables:
        warnings.append(f"{merged_tables} table(s) contain merged cells; each merged cell written once")

    para_texts = [clean_text[p["start_char"]:p["end_char"]] for p in paragraphs]
    starts = [(p["start_char"], CLAUSE_HEADING_RE.match(t).group(1).strip())
              for p, t in zip(paragraphs, para_texts) if CLAUSE_HEADING_RE.match(t)]
    clauses = []
    for i, (start, number) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else len(clean_text)
        clauses.append({"clause_id": f"C{i + 1:03d}", "clause_number": number, "heading": None,
                        "parent_clause_id": None, "page_number": None,
                        "start_char": start, "end_char": max(start, end)})
    warnings.append("clauses detected by heading pattern; check boundaries" if clauses else "no top-level clauses detected")
    schedules, s_warn = detect_schedules(para_texts, [p["start_char"] for p in paragraphs], len(clean_text))
    warnings.extend(s_warn)
    warnings.extend(tidy_clauses(clauses, schedules, len(clean_text)))
    if not clean_text:
        warnings.append("no text found in document body")

    record = {
        "document_id": doc_id, "source_id": source_id, "source_filename": path.name,
        "language": "en", "jurisdiction": "unknown", "file_type": "docx",
        "page_count": None, "ocr_used": False, "template_family": None, "duplicate_of": None,
        "raw_text": raw_text, "clean_text": clean_text, "pages": [],
        "paragraphs": paragraphs, "clauses": clauses, "tables": tables, "schedules": schedules,
        "processing_warnings": warnings, "processing_version": version,
    }
    return record, sha, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--source-id", required=True)
    ap.add_argument("--prefix", required=True, help="document_id prefix, e.g. MY-TPL-")
    ap.add_argument("--outdir", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--version", default="v0.2")
    ap.add_argument("--no-manifest", action="store_true", help="do not touch documents.csv (for tests)")
    args = ap.parse_args()

    folder = Path(args.input)
    files = sorted(find_files(folder, ".docx"), key=lambda p: sort_key(p, folder))
    files = [f for f in files if not f.name.startswith("~$")]  # Word lock files
    if not files:
        raise SystemExit(f"No .docx files found in {args.input}")
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    out_path = outdir / f"{args.source_id.lower().replace('src-', '')}_docx_{args.version}.jsonl"

    rows, n_ok = [], 0
    with open(out_path, "w", encoding="utf-8", newline="\n") as out:
        for i, path in enumerate(files, 1):
            doc_id = f"{args.prefix}{i:04d}"
            record, sha, error = build_record(path, doc_id, args.source_id, args.version)
            if record:
                n_ok += 1
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            status = "failed" if error else ("extracted_with_problems" if not record["clean_text"] else "extracted")
            rows.append({"document_id": doc_id, "source_id": args.source_id, "source_filename": path.name,
                         "file_type": "docx", "checksum_sha256": sha, "page_count": "", "ocr_used": "false",
                         "processing_status": status, "duplicate_of": "", "template_family": "",
                         "processing_version": args.version, "notes": error or ""})
            print(f"{'OK  ' if not error else 'FAIL'} {doc_id} {path.name[:70]}" + (f"  ({error})" if error else ""))
    if not args.no_manifest:
        update_documents_csv(args.source_id, rows, args.prefix)
    report, n_problems = write_failure_report(out_path, rows)
    print(f"\n{n_ok}/{len(files)} DOCX files extracted, {len(files) - n_ok} failed")
    print(f"Wrote {report}")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
