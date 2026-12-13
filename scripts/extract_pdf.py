"""Extract searchable PDFs into annotation-ready JSONL (same schema as ALeaseBERT output).

What it does, per PDF:
  - Opens the file; records corrupted or password-protected files in the failure list.
  - Reads text blocks page by page (PyMuPDF), keeping page boundaries.
  - Flags pages with no text layer as scanned. With --ocr, scanned pages are read with
    Tesseract (300 dpi); the mean word confidence is logged and low-confidence pages are flagged.
  - Removes repeated headers/footers (same text at the top/bottom of >= 50% of pages)
    and standalone page numbers at the top/bottom of a page; every removal is logged.
    A lone number ("7") counts as a page number only if such numbers appear on at least half
    of the pages, or follow the page count on at least 3 pages; otherwise it may be a clause
    number set as its own block, and it is kept.
  - Clauses are found by heading pattern. Numbered sections inside schedules/exhibits are not
    top-level clauses and are removed from `clauses` (see scripts/structure.py: tidy_clauses).
  - Joins the lines of a block into one paragraph. A word split across lines with a hyphen is
    joined; the hyphen is dropped only when the joined word appears elsewhere in the same
    document ("pay-/ment" -> "payment"), otherwise it is kept ("non-/exclusive" -> "non-exclusive").
    Both cases are counted in the warnings.
  - Never changes any other character of the contract text.

Usage:
  python scripts/extract_pdf.py --input data/raw/cuad/CUAD_v1/full_contract_pdf --source-id SRC-CUAD --prefix CUAD-PDF- --limit 10
  python scripts/extract_pdf.py --input tests/fixtures/pdf --source-id SRC-MYSYN --prefix FIX-PDF- --outdir tests/output
  python scripts/extract_pdf.py --input tests/fixtures/pdf --source-id SRC-TEST --prefix FIX-PDF- --outdir tests/output --no-manifest --ocr
Requires: pip install pymupdf; for --ocr also pip install pytesseract and the Tesseract program
(Windows: C:\\Program Files\\Tesseract-OCR, found automatically; or set TESSERACT_CMD).
"""
import argparse
import csv
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath

import pymupdf

try:
    from .structure import detect_schedules, tidy_clauses
except ImportError:  # Direct CLI invocation
    from structure import detect_schedules, tidy_clauses

pymupdf.TOOLS.mupdf_display_errors(False)  # report problems as warnings instead of console noise
ROOT = Path(__file__).resolve().parent.parent
SPACE_RE = re.compile(r"[ \t   ]+")
PAGE_NUMBER_RE = re.compile(r"^(-\s*\d{1,3}\s*-|Page\s+\d{1,3}(\s+of\s+\d{1,3})?|\d{1,3}|[A-Z]-\d{1,3})$", re.IGNORECASE)
HYPHEN_RE = re.compile(r"([a-z]{2,})-\n([a-z]{2,})")
# Warnings that make a file "extracted_with_problems" and put it in the failure report
PROBLEM_WARNINGS = ("file was damaged", "no extractable text", "no text found", "low OCR confidence",
                    "OCR words with digits", "scanned page(s) without text layer")


def repair_hyphens(text, doc_lower):
    """Join a word split across lines with a hyphen. The hyphen is dropped only when the joined
    word appears elsewhere in the same document and the hyphenated form does not ("pay-/ment"
    -> "payment"). Otherwise it is a compound ("non-/exclusive", "twenty-/five") and the hyphen
    is kept ("non-exclusive"). Returns (text, hyphens removed, hyphens kept)."""
    removed = kept = 0

    def fix(m):
        nonlocal removed, kept
        a, b = m.group(1), m.group(2)
        joined = re.search(rf"\b{a}{b}\b", doc_lower)
        hyphenated = re.search(rf"\b{a}-{b}\b", doc_lower)
        if joined and not hyphenated:
            removed += 1
            return a + b
        kept += 1
        return a + "-" + b
    return HYPHEN_RE.sub(fix, text), removed, kept
CLAUSE_HEADING_RE = re.compile(
    r"^((Section|Article|Item|Clause)\s+(\d+[A-Z]?(?=\W|$)|\d+|[IVXLC]+\b)\.?|(\d{1,2})\.(?!\d))", re.IGNORECASE)
MIN_TEXT_CHARS = 20  # a page with less text than this but with images is treated as scanned
EDGE_BLOCKS = 2      # how many blocks at the top and bottom of a page count as header/footer zone
OCR_DPI = 300
OCR_LANG = "eng"
LOW_OCR_CONFIDENCE = 80  # mean word confidence (0-100) below this is flagged for manual checking
LOW_NUMBER_CONFIDENCE = 85  # an OCR word with a digit (amount, date, clause no.) below this is listed
WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
LOCAL_TESSDATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local")) / "ClauseCraft-MY" / "tessdata"


class _PytesseractBackend:
    def __init__(self, module):
        self.module = module

    def image_to_data(self, image, lang):
        return self.module.image_to_data(
            image, lang=lang, output_type=self.module.Output.DICT
        )


class _TesserocrBackend:
    """Small adapter exposing tesserocr's TSV output as pytesseract-style columns."""

    def __init__(self, module, tessdata):
        self.module = module
        self.tessdata = str(tessdata)

    def image_to_data(self, image, lang):
        keys = ("level", "page_num", "block_num", "par_num", "line_num", "word_num",
                "left", "top", "width", "height", "conf", "text")
        data = {key: [] for key in keys}
        with self.module.PyTessBaseAPI(path=self.tessdata, lang=lang) as api:
            api.SetImage(image)
            tsv = api.GetTSVText(0)
        for line in tsv.splitlines()[1:]:
            fields = line.split("\t", 11)
            if len(fields) < 12:
                fields.extend([""] * (12 - len(fields)))
            for key, value in zip(keys, fields):
                data[key].append(value)
        return data


def setup_ocr():
    """Load a Tesseract backend, preferring the system program then portable tesserocr."""
    try:
        import pytesseract
    except ImportError:
        pytesseract = None
    if pytesseract is not None:
        cmd = os.environ.get("TESSERACT_CMD")
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        elif WINDOWS_TESSERACT.exists():
            pytesseract.pytesseract.tesseract_cmd = str(WINDOWS_TESSERACT)
        try:
            version = pytesseract.get_tesseract_version()
            return _PytesseractBackend(pytesseract), str(version)
        except Exception:
            pass

    try:
        import tesserocr
    except ImportError:
        tesserocr = None
    tessdata = Path(os.environ.get("TESSDATA_PREFIX", LOCAL_TESSDATA))
    if tesserocr is not None and (tessdata / f"{OCR_LANG}.traineddata").exists():
        return _TesserocrBackend(tesserocr, tessdata), tesserocr.tesseract_version().splitlines()[0]

    raise SystemExit(
        "Tesseract OCR is unavailable. Install the Tesseract program or run "
        "scripts/setup_ocr.py after installing requirements-data.txt."
    )


def ocr_page(page, ocr_backend):
    """OCR one page. Returns (blocks of text, mean word confidence or None, doubtful number words).
    Words are grouped by Tesseract's block and line numbers so the output has the same
    shape as PyMuPDF text blocks (one string per block, lines joined by newlines)."""
    from PIL import Image
    pix = page.get_pixmap(dpi=OCR_DPI)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    data = ocr_backend.image_to_data(img, lang=OCR_LANG)
    lines, confs, doubtful = defaultdict(list), [], []
    for i, word in enumerate(data["text"]):
        conf = float(data["conf"][i])
        if conf < 0 or not word.strip():
            continue
        lines[(data["block_num"][i], data["par_num"][i], data["line_num"][i])].append(word)
        confs.append(conf)
        if conf < LOW_NUMBER_CONFIDENCE and any(ch.isdigit() for ch in word):
            doubtful.append(f"{word} ({conf:.0f})")
    blocks = defaultdict(list)
    for (block, par, _line), words in sorted(lines.items()):
        blocks[(block, par)].append(" ".join(words))
    texts = ["\n".join(ls) for _key, ls in sorted(blocks.items())]
    return texts, (sum(confs) / len(confs) if confs else None), doubtful


def norm(s):
    return SPACE_RE.sub(" ", s).strip()


def signature(s):
    """Header/footer signature: digits removed, so 'Page 3' and 'Page 4' match."""
    return re.sub(r"\d+", "#", norm(s).lower())


def read_pages(doc, ocr=None):
    pages = []
    for page in doc:
        blocks = [b for b in page.get_text("blocks", sort=True) if b[6] == 0]  # text blocks only
        texts = [b[4].strip("\n") for b in blocks if b[4].strip()]
        has_images = bool(page.get_images())
        scanned = sum(len(t) for t in texts) < MIN_TEXT_CHARS and has_images
        info = {"texts": texts, "has_images": has_images, "rotation": page.rotation,
                "scanned": scanned, "ocr_conf": None, "ocr": False, "doubtful": []}
        if scanned and ocr is not None:
            info["texts"], info["ocr_conf"], info["doubtful"] = ocr_page(page, ocr)
            info["ocr"] = True
        pages.append(info)
    return pages


def find_repeated_edges(pages):
    counts = Counter()
    for p in pages:
        edge = p["texts"][:EDGE_BLOCKS] + p["texts"][-EDGE_BLOCKS:]
        counts.update({signature(t) for t in edge})
    n = len([p for p in pages if p["texts"]])
    if n < 3:
        return set()
    return {sig for sig, c in counts.items() if c >= max(3, 0.5 * n) and len(sig) < 120}


def find_files(folder, suffix):
    """All files with this extension in any letter case (".pdf" and ".PDF"): Windows matches
    case-insensitively, Linux and macOS do not, and CUAD has both."""
    return [p for p in Path(folder).rglob("*") if p.is_file() and p.suffix.lower() == suffix]


def sort_key(path, folder):
    """Order files the same way on every operating system: the relative path written with
    Windows separators and lower-cased (the order used when the v0.2 IDs were assigned)."""
    return str(PureWindowsPath(path.relative_to(folder))).lower()


BARE_NUMBER_RE = re.compile(r"^\d{1,3}$")


def bare_page_numbers_used(pages):
    """Decide which lone numbers ("7") at the top or bottom of a page are page numbers.
    Returns True (all of them), or a set of (page, number) pairs, or an empty set (none).
    - True when lone numbers appear on at least half of the pages (and at least 2).
    - Otherwise, numbers that follow the page count (number - page = the same offset on at
      least 3 pages, e.g. pages 2-14 numbered 2-14 before unnumbered exhibits).
    Any other lone number may be a clause number set as its own block and is kept."""
    n = len([p for p in pages if p["texts"]])
    found = []
    for pno, p in enumerate(pages, 1):
        for t in p["texts"][:EDGE_BLOCKS] + p["texts"][-EDGE_BLOCKS:]:
            if BARE_NUMBER_RE.match(norm(t)):
                found.append((pno, int(norm(t))))
    if len({pno for pno, _ in found}) >= max(2, 0.5 * n):
        return True
    offsets = Counter(num - pno for pno, num in set(found))
    if offsets:
        offset, count = offsets.most_common(1)[0]
        if count >= 3:
            return {(pno, num) for pno, num in found if num - pno == offset}
    return set()


def is_page_number(text, bare_numbers_ok, pno):
    if not PAGE_NUMBER_RE.match(text):
        return False
    if not BARE_NUMBER_RE.match(text):
        return True
    return bare_numbers_ok is True or (pno, int(text)) in bare_numbers_ok


def build_record(pdf_path, doc_id, source_id, version, ocr=None):
    warnings = []
    data = pdf_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        return None, sha, f"cannot open: {exc}"
    if doc.needs_pass:
        return None, sha, "password-protected"

    if doc.is_repaired:
        warnings.append("file was damaged and repaired by the PDF reader; text may be incomplete")
    pages = read_pages(doc, ocr)
    empty_pages = [i for i, p in enumerate(pages, 1) if not p["texts"] and not p["has_images"]]
    if empty_pages:
        warnings.append(f"empty page(s) with no text or image: {empty_pages}")
    repeated = find_repeated_edges(pages)
    bare_numbers_ok = bare_page_numbers_used(pages)
    raw_text = "\n".join("\n".join(p["texts"]) for p in pages)

    clean_parts, paragraphs, page_spans = [], [], []
    cursor, removed_edges, removed_numbers, hyphen_fixes, hyphen_kept = 0, 0, 0, 0, 0
    doc_lower = raw_text.lower()
    scanned_pages, rotated_pages = [], []
    para_no = 0
    for pno, p in enumerate(pages, 1):
        if p["rotation"]:
            rotated_pages.append(pno)
        if p["scanned"]:
            scanned_pages.append(pno)
        page_start = None
        last = len(p["texts"]) - 1
        for i, text in enumerate(p["texts"]):
            at_edge = i < EDGE_BLOCKS or i > last - EDGE_BLOCKS
            if at_edge and signature(text) in repeated:
                removed_edges += 1
                continue
            if at_edge and is_page_number(norm(text), bare_numbers_ok, pno):
                removed_numbers += 1
                continue
            fixed, n, k = repair_hyphens(text, doc_lower)
            hyphen_fixes += n
            hyphen_kept += k
            cleaned = norm(fixed.replace("\n", " "))
            if not cleaned:
                continue
            if clean_parts:
                cursor += 1
            para_no += 1
            paragraphs.append({"paragraph_id": f"P{para_no:04d}", "page_number": pno,
                               "start_char": cursor, "end_char": cursor + len(cleaned)})
            if page_start is None:
                page_start = cursor
            clean_parts.append(cleaned)
            cursor += len(cleaned)
        if page_start is not None:
            page_spans.append({"page_number": pno, "start_char": page_start, "end_char": cursor})
    clean_text = "\n".join(clean_parts)

    if removed_edges:
        warnings.append(f"removed {removed_edges} repeated header/footer block(s)")
    if removed_numbers:
        warnings.append(f"removed {removed_numbers} standalone page-number block(s)")
    if hyphen_fixes:
        warnings.append(f"repaired {hyphen_fixes} line-break hyphenation(s) (hyphen removed; joined word found elsewhere in the document)")
    if hyphen_kept:
        warnings.append(f"joined {hyphen_kept} compound word(s) split at a line-break hyphen; hyphen kept (e.g. non-exclusive)")
    if rotated_pages:
        warnings.append(f"rotated page(s): {rotated_pages}")
    ocr_pages = [i for i, p in enumerate(pages, 1) if p["ocr"]]
    if scanned_pages and not ocr_pages:
        warnings.append(f"scanned page(s) without text layer, OCR not applied: {scanned_pages}")
    if ocr_pages:
        confs = {i: pages[i - 1]["ocr_conf"] for i in ocr_pages}
        shown = ", ".join(f"p{i}={c:.0f}" if c is not None else f"p{i}=none" for i, c in confs.items())
        warnings.append(f"OCR applied to page(s) {ocr_pages} (Tesseract, {OCR_DPI} dpi); mean word confidence: {shown}; "
                        "check amounts, dates and names against the page image")
        low = [i for i, c in confs.items() if c is None or c < LOW_OCR_CONFIDENCE]
        if low:
            warnings.append(f"low OCR confidence (< {LOW_OCR_CONFIDENCE}) on page(s) {low}; manual check required")
        doubtful = [f"p{i}: {w}" for i in ocr_pages for w in pages[i - 1]["doubtful"]]
        if doubtful and not low:
            shown_words = "; ".join(doubtful[:10]) + (f"; ... {len(doubtful) - 10} more" if len(doubtful) > 10 else "")
            warnings.append(f"OCR words with digits below confidence {LOW_NUMBER_CONFIDENCE} (check against image): {shown_words}")
    if not clean_text:
        warnings.append("no extractable text; document needs OCR" if not ocr_pages else "no text found even after OCR")

    clauses, starts = [], []
    for para, text in zip(paragraphs, clean_parts):
        m = CLAUSE_HEADING_RE.match(text)
        if m:
            starts.append((para["start_char"], m.group(1).strip(), para["page_number"]))
    for i, (start, number, pno) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else len(clean_text)
        clauses.append({"clause_id": f"C{i + 1:03d}", "clause_number": number, "heading": None,
                        "parent_clause_id": None, "page_number": pno,
                        "start_char": start, "end_char": max(start, end)})
    warnings.append("clauses detected by heading pattern; check boundaries" if clauses else "no top-level clauses detected")
    schedules, s_warn = detect_schedules(clean_parts, [p["start_char"] for p in paragraphs], len(clean_text))
    warnings.extend(s_warn)
    warnings.extend(tidy_clauses(clauses, schedules, len(clean_text)))

    all_scanned = len(scanned_pages) == len(pages) and pages
    record = {
        "document_id": doc_id, "source_id": source_id, "source_filename": pdf_path.name,
        "language": "en", "jurisdiction": "unknown",
        "file_type": "pdf_scanned" if all_scanned else "pdf",
        "page_count": len(pages), "ocr_used": bool(ocr_pages),
        "template_family": None, "duplicate_of": None,
        "raw_text": raw_text, "clean_text": clean_text,
        "pages": page_spans or [{"page_number": 1, "start_char": 0, "end_char": 0}],
        "paragraphs": paragraphs, "clauses": clauses, "tables": [], "schedules": schedules,
        "processing_warnings": warnings, "processing_version": version,
    }
    return record, sha, None


def pick_files(folder, limit):
    """Return (all_files, picked). IDs come from the position in all_files, so a document keeps
    the same document_id whether 10 or all PDFs are processed. The sample takes one PDF per
    sub-folder in turn until the limit is reached."""
    files = sorted(find_files(folder, ".pdf"), key=lambda p: sort_key(p, folder))
    if not limit:
        return files, files
    groups = defaultdict(list)
    for f in files:
        groups[f.parent].append(f)
    picked, round_no = [], 0
    while len(picked) < limit and any(len(g) > round_no for g in groups.values()):
        for key in sorted(groups, key=lambda k: str(PureWindowsPath(k)).lower()):
            if round_no < len(groups[key]) and len(picked) < limit:
                picked.append(groups[key][round_no])
        round_no += 1
    return files, picked


def update_documents_csv(source_id, rows, prefix):
    """Replace this run's rows (same source_id and document_id prefix); keep everything else,
    so a source with both PDF and DOCX files keeps the rows of the other format."""
    path = ROOT / "data" / "manifests" / "documents.csv"
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        kept = [r for r in reader if not (r["source_id"] == source_id and r["document_id"].startswith(prefix))]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(kept + rows)


def write_failure_report(out_path, rows):
    """Save failed and problem files next to the JSONL, e.g. cuad_pdf_v0.2_failures.csv."""
    problems = [r for r in rows if r["processing_status"] != "extracted"]
    path = out_path.with_name(out_path.stem + "_failures.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["document_id", "source_filename", "processing_status", "notes"])
        writer.writeheader()
        writer.writerows({k: r[k] for k in writer.fieldnames} for r in problems)
    return path, len(problems)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--source-id", required=True)
    ap.add_argument("--prefix", required=True, help="document_id prefix, e.g. CUAD-PDF-")
    ap.add_argument("--limit", type=int, default=0, help="0 = all files")
    ap.add_argument("--outdir", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--version", default="v0.2")
    ap.add_argument("--no-manifest", action="store_true", help="do not touch documents.csv (for tests)")
    ap.add_argument("--ocr", action="store_true", help="run Tesseract OCR on scanned pages")
    args = ap.parse_args()
    ocr = None
    if args.ocr:
        ocr, version = setup_ocr()
        print(f"OCR on: Tesseract {version}")

    all_files, files = pick_files(Path(args.input), args.limit)
    position = {f: i for i, f in enumerate(all_files, 1)}
    if not files:
        raise SystemExit(f"No PDF files found in {args.input}")
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    name = args.source_id.lower().replace("src-", "")
    out_path = outdir / f"{name}_pdf_{args.version}.jsonl"

    rows, failures, n_ok = [], [], 0
    with open(out_path, "w", encoding="utf-8", newline="\n") as out:
        for path in files:
            doc_id = f"{args.prefix}{position[path]:04d}"
            record, sha, error = build_record(path, doc_id, args.source_id, args.version, ocr)
            status = "failed" if error else "extracted"
            if record and any(w.startswith(PROBLEM_WARNINGS) for w in record["processing_warnings"]):
                status = "extracted_with_problems"
            if error:
                failures.append((doc_id, path.name, error))
            else:
                n_ok += 1
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            rows.append({"document_id": doc_id, "source_id": args.source_id, "source_filename": path.name,
                         "file_type": record["file_type"] if record else "pdf", "checksum_sha256": sha,
                         "page_count": record["page_count"] if record else "",
                         "ocr_used": str(record["ocr_used"]).lower() if record else "false",
                         "processing_status": status, "duplicate_of": "", "template_family": "",
                         "processing_version": args.version,
                         "notes": error or "; ".join(w for w in record["processing_warnings"]
                                                     if w.startswith(PROBLEM_WARNINGS))})
            print(f"{'OK  ' if not error else 'FAIL'} {doc_id} {path.name[:70]}" + (f"  ({error})" if error else ""))
    if not args.no_manifest:
        update_documents_csv(args.source_id, rows, args.prefix)
    report, n_problems = write_failure_report(out_path, rows)
    print(f"\n{n_ok}/{len(files)} PDFs extracted, {len(failures)} failed, {n_problems} failed or with problems")
    print(f"Wrote {report}")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
