"""Convert the ALeaseBERT dataset (tagtog export) into annotation-ready JSONL.

Input folder (data/raw/aleasebert/pool) contains, per contract:
  <id>-<name>.plain.html   the contract text, one <p id="s1pN"> per paragraph
  <id>-<name>.ann.json     optional source annotations (179 of 335 contracts)

Outputs (data/processed/ is git-ignored):
  aleasebert_<version>.jsonl                     one record per contract, matches schemas/document.schema.json
  aleasebert_source_annotations_<version>.jsonl  original ALeaseBERT labels, re-mapped to clean_text offsets
  data/manifests/documents.csv                   ALeaseBERT rows rewritten (other sources kept)

Cleaning is deliberately conservative: the contract wording is never changed.
  - HTML entities are decoded (&quot; -> ").
  - Inside a paragraph, runs of spaces/tabs/non-breaking spaces become one space; ends are trimmed.
  - Standalone page-number paragraphs such as "- 2 -" or "Page 3 of 9" are removed and logged.
  - Paragraphs are joined with a single newline.
Every source annotation is moved onto clean_text and checked; any mismatch becomes a warning.

Usage:
  python scripts/extract_aleasebert.py
  python scripts/extract_aleasebert.py --input data/raw/aleasebert/pool --version v0.1
"""
import argparse
import csv
import hashlib
import html
import json
import re
from pathlib import Path

from structure import detect_schedules, tidy_clauses

ROOT = Path(__file__).resolve().parent.parent
SOURCE_ID = "SRC-ALB"
ID_PREFIX = "ALB-LEASE-"

PARA_RE = re.compile(r'<p id="(s\d+p\d+)">(.*?)</p>', re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"[ \t   ]")
PAGE_NUMBER_RE = re.compile(r"^(-\s*\d{1,3}\s*-|Page\s+\d{1,3}(\s+of\s+\d{1,3})?)$", re.IGNORECASE)
# Top-level clause headings used when a contract has no source annotations.
CLAUSE_HEADING_RE = re.compile(
    r"^((Section|Article|Item|Clause)\s+(\d+[A-Z]?(?=\W|$)|\d+|[IVXLC]+\b)\.?|(\d{1,2})\.(?!\d))", re.IGNORECASE)
# Checked only in the opening part of the contract (title area), where the leased asset is named.
# Words such as "vehicle" appear in ordinary parking clauses, so the whole text is not searched.
NON_PROPERTY_HINTS = ["geothermal", "oil and gas", "oil, gas", "mineral", "mining", "aircraft", "vessel",
                      "charter", "equipment lease", "motor vehicle", "locomotive", "railcar"]
TITLE_AREA_CHARS = 1500
SHORT_DOC_WORDS = 300


def clean_paragraph(text):
    """Collapse spaces and trim; return cleaned text and a map from original index to cleaned index."""
    out, mapping, prev_space = [], [], True  # prev_space=True drops leading spaces
    for ch in text:
        mapping.append(len(out))
        if SPACE_RE.match(ch):
            if not prev_space:
                out.append(" ")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    if out and out[-1] == " ":
        out.pop()
    mapping.append(len(out))
    mapping = [min(m, len(out)) for m in mapping]
    return "".join(out), mapping


def norm_ws(s):
    return " ".join(SPACE_RE.sub(" ", s).split())


def read_paragraphs(html_text):
    paras = []
    for pid, inner in PARA_RE.findall(html_text):
        paras.append((pid, html.unescape(TAG_RE.sub("", inner))))
    return paras


def build_record(html_path, doc_id, version):
    raw_html = html_path.read_text(encoding="utf-8")
    paras = read_paragraphs(raw_html)
    warnings = []

    raw_text = "\n".join(t for _, t in paras)
    clean_parts, para_info, removed = [], {}, []
    cursor = 0
    for pid, text in paras:
        cleaned, mapping = clean_paragraph(text)
        if PAGE_NUMBER_RE.match(cleaned) or cleaned == "":
            removed.append((pid, cleaned))
            continue
        if clean_parts:
            cursor += 1  # newline separator
        para_info[pid] = {"start": cursor, "map": mapping, "text": cleaned}
        clean_parts.append(cleaned)
        cursor += len(cleaned)
    clean_text = "\n".join(clean_parts)

    paragraphs = [
        {"paragraph_id": pid, "page_number": None, "start_char": i["start"], "end_char": i["start"] + len(i["text"])}
        for pid, i in para_info.items()
    ]

    page_breaks = [pid for pid, t in removed if t]
    if page_breaks:
        warnings.append(f"removed {len(page_breaks)} standalone page-number paragraph(s): {', '.join(page_breaks)}")
    warnings.append("page boundaries not available in source HTML; whole document stored as page 1")

    title_area = clean_text[:TITLE_AREA_CHARS].lower()
    hits = [h for h in NON_PROPERTY_HINTS if re.search(rf"\b{re.escape(h)}s?\b", title_area)]  # whole words (plural allowed)
    if hits:
        warnings.append(f"possible non-real-estate lease (keywords in title area: {', '.join(hits)}); review before annotation")
    n_words = len(clean_text.split())
    if n_words < SHORT_DOC_WORDS:
        warnings.append(f"very short document ({n_words} words); may be an excerpt or amendment")

    # Source annotations, if present
    ann_path = html_path.with_name(html_path.name.replace(".plain.html", ".ann.json"))
    source_anns, clause_starts = [], []
    if ann_path.exists():
        ann = json.loads(ann_path.read_text(encoding="utf-8"))
        bad = 0
        for ent in ann.get("entities", []):
            info = para_info.get(ent["part"])
            for off in ent.get("offsets", []):
                if info is None:
                    bad += 1
                    continue
                s_local, e_local = off["start"], off["start"] + len(off["text"])
                if e_local > len(info["map"]) - 1:
                    bad += 1
                    continue
                s = info["start"] + info["map"][s_local]
                e = info["start"] + info["map"][e_local]
                if norm_ws(clean_text[s:e]) != norm_ws(off["text"]):
                    bad += 1
                    continue
                field = ent.get("fields", {}).get("f_24", {}).get("value")
                source_anns.append({"class_id": ent["classId"], "red_flag_type": field,
                                    "start_char": s, "end_char": e, "text": clean_text[s:e]})
                if ent["classId"] == "e_16":
                    clause_starts.append((info["start"], off["text"].strip()))
        if bad:
            warnings.append(f"{bad} source annotation span(s) could not be mapped to clean_text")
    else:
        warnings.append("no source annotations (contract is in the unannotated part of ALeaseBERT)")

    # Clauses: from source clause_number annotations, else from heading patterns
    if not clause_starts:
        for pid, info in para_info.items():
            m = CLAUSE_HEADING_RE.match(info["text"])
            if m:
                clause_starts.append((info["start"], (m.group(1) or "").strip()))
        if clause_starts:
            warnings.append("clauses detected by heading pattern, not by source annotation; check boundaries")
        else:
            warnings.append("no top-level clauses detected")
    # One clause per start position: two clause_number annotations in the same paragraph would
    # otherwise create a zero-length clause. The first number in that paragraph is kept.
    first_at = {}
    for start, number in clause_starts:
        first_at.setdefault(start, number)
    clause_starts = sorted(first_at.items())
    clauses = []
    for i, (start, number) in enumerate(clause_starts):
        end = clause_starts[i + 1][0] - 1 if i + 1 < len(clause_starts) else len(clean_text)
        clauses.append({"clause_id": f"C{i + 1:03d}", "clause_number": number or None, "heading": None,
                        "parent_clause_id": None, "page_number": None,
                        "start_char": start, "end_char": max(start, end)})
    infos = list(para_info.values())
    schedules, s_warn = detect_schedules([i["text"] for i in infos], [i["start"] for i in infos], len(clean_text))
    warnings.extend(s_warn)
    warnings.extend(tidy_clauses(clauses, schedules, len(clean_text)))

    record = {
        "document_id": doc_id,
        "source_id": SOURCE_ID,
        "source_filename": html_path.name,
        "language": "en",
        "jurisdiction": "unknown",
        "file_type": "html",
        "page_count": None,
        "ocr_used": False,
        "template_family": None,
        "duplicate_of": None,
        "raw_text": raw_text,
        "clean_text": clean_text,
        "pages": [{"page_number": 1, "start_char": 0, "end_char": len(clean_text)}],
        "paragraphs": paragraphs,
        "clauses": clauses,
        "tables": [],
        "schedules": schedules,
        "processing_warnings": warnings,
        "processing_version": version,
    }
    sha = hashlib.sha256(html_path.read_bytes()).hexdigest()  # checksum of the file itself
    return record, source_anns, sha, ann_path.exists()


def update_documents_csv(rows):
    path = ROOT / "data" / "manifests" / "documents.csv"
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        kept = [r for r in reader if r["source_id"] != SOURCE_ID]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(kept + rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(ROOT / "data" / "raw" / "aleasebert" / "pool"))
    ap.add_argument("--outdir", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--version", default="v0.2")
    ap.add_argument("--no-manifest", action="store_true", help="do not touch documents.csv (for tests)")
    args = ap.parse_args()

    # Case-insensitive name order, the same on Windows, macOS and Linux, so document IDs do not
    # depend on the operating system (Windows sorts paths case-insensitively, Linux does not).
    files = sorted(Path(args.input).glob("*.plain.html"), key=lambda p: (p.name.lower(), p.name))
    if not files:
        raise SystemExit(f"No .plain.html files found in {args.input}")
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    doc_path = outdir / f"aleasebert_{args.version}.jsonl"
    ann_path = outdir / f"aleasebert_source_annotations_{args.version}.jsonl"

    csv_rows, n_ann, n_warn_map = [], 0, 0
    with open(doc_path, "w", encoding="utf-8", newline="\n") as fd, open(ann_path, "w", encoding="utf-8", newline="\n") as fa:
        for i, path in enumerate(files, 1):
            doc_id = f"{ID_PREFIX}{i:04d}"
            record, anns, sha, has_ann = build_record(path, doc_id, args.version)
            fd.write(json.dumps(record, ensure_ascii=False) + "\n")
            if has_ann:
                n_ann += 1
                fa.write(json.dumps({"document_id": doc_id, "annotations": anns}, ensure_ascii=False) + "\n")
            if any("could not be mapped" in w for w in record["processing_warnings"]):
                n_warn_map += 1
            csv_rows.append({
                "document_id": doc_id, "source_id": SOURCE_ID, "source_filename": path.name,
                "file_type": "html", "checksum_sha256": sha, "page_count": "", "ocr_used": "false",
                "processing_status": "extracted", "duplicate_of": "", "template_family": "",
                "processing_version": args.version,
                "notes": "annotated" if has_ann else "unannotated",
            })
    if not args.no_manifest:
        update_documents_csv(csv_rows)

    print(f"Contracts processed:        {len(files)}")
    print(f"  with source annotations:  {n_ann}")
    print(f"  without annotations:      {len(files) - n_ann}")
    print(f"  with unmapped spans:      {n_warn_map}")
    print(f"Wrote {doc_path}")
    print(f"Wrote {ann_path}")
    if not args.no_manifest:
        print("Updated data/manifests/documents.csv")


if __name__ == "__main__":
    main()
