"""Extract searchable PDFs into annotation-ready JSONL (same schema as ALeaseBERT output).

What it does, per PDF:
  - Opens the file; records corrupted or password-protected files in the failure list.
  - Reads text blocks page by page (PyMuPDF), keeping page boundaries.
  - Flags pages with no text layer as scanned (OCR is not applied in this script).
  - Removes repeated headers/footers (same text at the top/bottom of >= 50% of pages)
    and standalone page numbers at the top/bottom of a page; every removal is logged.
  - Joins the lines of a block into one paragraph; repairs a line-break hyphen only when
    a lowercase word is split across lines ("pay-\\nment" -> "payment"), and logs the count.
  - Never changes any other character of the contract text.

Usage:
  python scripts/extract_pdf.py --input data/raw/cuad/CUAD_v1/full_contract_pdf --source-id SRC-CUAD --prefix CUAD-PDF- --limit 10
  python scripts/extract_pdf.py --input tests/fixtures/pdf --source-id SRC-MYSYN --prefix FIX-PDF- --outdir tests/output
Requires: pip install pymupdf
"""
import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)  # report problems as warnings instead of console noise
ROOT = Path(__file__).resolve().parent.parent
SPACE_RE = re.compile(r"[ \t   ]+")
PAGE_NUMBER_RE = re.compile(r"^(-\s*\d{1,3}\s*-|Page\s+\d{1,3}(\s+of\s+\d{1,3})?|\d{1,3}|[A-Z]-\d{1,3})$", re.IGNORECASE)
HYPHEN_RE = re.compile(r"([a-z]{2,})-\n([a-z]{2,})")
CLAUSE_HEADING_RE = re.compile(
    r"^((Section|Article|Item|Clause)\s+(\d+[A-Z]?(?=\W|$)|\d+|[IVXLC]+\b)\.?|(\d{1,2})\.(?!\d))", re.IGNORECASE)
MIN_TEXT_CHARS = 20  # a page with less text than this but with images is treated as scanned
EDGE_BLOCKS = 2      # how many blocks at the top and bottom of a page count as header/footer zone


def norm(s):
    return SPACE_RE.sub(" ", s).strip()


def signature(s):
    """Header/footer signature: digits removed, so 'Page 3' and 'Page 4' match."""
    return re.sub(r"\d+", "#", norm(s).lower())


def read_pages(doc):
    pages = []
    for page in doc:
        blocks = [b for b in page.get_text("blocks", sort=True) if b[6] == 0]  # text blocks only
        texts = [b[4].strip("\n") for b in blocks if b[4].strip()]
        pages.append({"texts": texts, "has_images": bool(page.get_images()), "rotation": page.rotation})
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


def build_record(pdf_path, doc_id, source_id, version):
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
    pages = read_pages(doc)
    empty_pages = [i for i, p in enumerate(pages, 1) if not p["texts"] and not p["has_images"]]
    if empty_pages:
        warnings.append(f"empty page(s) with no text or image: {empty_pages}")
    repeated = find_repeated_edges(pages)
    raw_text = "\n".join("\n".join(p["texts"]) for p in pages)

    clean_parts, paragraphs, page_spans = [], [], []
    cursor, removed_edges, removed_numbers, hyphen_fixes = 0, 0, 0, 0
    scanned_pages, rotated_pages = [], []
    para_no = 0
    for pno, p in enumerate(pages, 1):
        if p["rotation"]:
            rotated_pages.append(pno)
        if sum(len(t) for t in p["texts"]) < MIN_TEXT_CHARS and p["has_images"]:
            scanned_pages.append(pno)
        page_start = None
        last = len(p["texts"]) - 1
        for i, text in enumerate(p["texts"]):
            at_edge = i < EDGE_BLOCKS or i > last - EDGE_BLOCKS
            if at_edge and signature(text) in repeated:
                removed_edges += 1
                continue
            if at_edge and PAGE_NUMBER_RE.match(norm(text)):
                removed_numbers += 1
                continue
            fixed, n = HYPHEN_RE.subn(r"\1\2", text)
            hyphen_fixes += n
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
        warnings.append(f"repaired {hyphen_fixes} line-break hyphenation(s)")
    if rotated_pages:
        warnings.append(f"rotated page(s): {rotated_pages}")
    if scanned_pages:
        warnings.append(f"scanned page(s) without text layer, OCR not applied: {scanned_pages}")
    if not clean_text:
        warnings.append("no extractable text; document needs OCR")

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

    all_scanned = len(scanned_pages) == len(pages) and pages
    record = {
        "document_id": doc_id, "source_id": source_id, "source_filename": pdf_path.name,
        "language": "en", "jurisdiction": "unknown",
        "file_type": "pdf_scanned" if all_scanned else "pdf",
        "page_count": len(pages), "ocr_used": False,
        "template_family": None, "duplicate_of": None,
        "raw_text": raw_text, "clean_text": clean_text,
        "pages": page_spans or [{"page_number": 1, "start_char": 0, "end_char": 0}],
        "paragraphs": paragraphs, "clauses": clauses, "tables": [], "schedules": [],
        "processing_warnings": warnings, "processing_version": version,
    }
    return record, sha, None


def pick_files(folder, limit):
    """Return (all_files, picked). IDs come from the position in all_files, so a document keeps
    the same document_id whether 10 or all PDFs are processed. The sample takes one PDF per
    sub-folder in turn until the limit is reached."""
    files = sorted(Path(folder).rglob("*.pdf"), key=lambda p: str(p.relative_to(folder)).lower())
    if not limit:
        return files, files
    groups = defaultdict(list)
    for f in files:
        groups[f.parent].append(f)
    picked, round_no = [], 0
    while len(picked) < limit and any(len(g) > round_no for g in groups.values()):
        for key in sorted(groups, key=lambda k: str(k).lower()):
            if round_no < len(groups[key]) and len(picked) < limit:
                picked.append(groups[key][round_no])
        round_no += 1
    return files, picked


def update_documents_csv(source_id, rows):
    path = ROOT / "data" / "manifests" / "documents.csv"
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        kept = [r for r in reader if r["source_id"] != source_id]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(kept + rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--source-id", required=True)
    ap.add_argument("--prefix", required=True, help="document_id prefix, e.g. CUAD-PDF-")
    ap.add_argument("--limit", type=int, default=0, help="0 = all files")
    ap.add_argument("--outdir", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--version", default="v0.2")
    ap.add_argument("--no-manifest", action="store_true", help="do not touch documents.csv (for tests)")
    args = ap.parse_args()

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
            record, sha, error = build_record(path, doc_id, args.source_id, args.version)
            status = "failed" if error else "extracted"
            if record and any(w.startswith(("file was damaged", "no extractable text")) for w in record["processing_warnings"]):
                status = "extracted_with_problems"
            if error:
                failures.append((doc_id, path.name, error))
            else:
                n_ok += 1
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            rows.append({"document_id": doc_id, "source_id": args.source_id, "source_filename": path.name,
                         "file_type": record["file_type"] if record else "pdf", "checksum_sha256": sha,
                         "page_count": record["page_count"] if record else "", "ocr_used": "false",
                         "processing_status": status, "duplicate_of": "", "template_family": "",
                         "processing_version": args.version, "notes": error or ""})
            print(f"{'OK  ' if not error else 'FAIL'} {doc_id} {path.name[:70]}" + (f"  ({error})" if error else ""))
    if not args.no_manifest:
        update_documents_csv(args.source_id, rows)
    print(f"\n{n_ok}/{len(files)} PDFs extracted, {len(failures)} failed")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
