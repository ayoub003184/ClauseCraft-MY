"""End-to-end tests for the extraction scripts. Plain Python, no test framework needed.

Covers: searchable PDF cleaning, scanned PDF with OCR, poor-quality OCR, rotated, damaged and
password-protected PDFs; DOCX numbering, headings, tables, merged cells, schedules and a broken
file; offset correctness for every paragraph, clause, table and schedule; schema validation;
and identical output when the same input is processed twice.

Usage (from the repository root):
  python tests/make_pdf_fixtures.py
  python tests/make_docx_fixtures.py
  python tests/run_tests.py
OCR tests are skipped (and reported) if Tesseract is not installed.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
PY = sys.executable
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  -- {detail}" if detail and not ok else ""))


def run(args):
    return subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True)


def load(path):
    return {r["source_filename"]: r for r in map(json.loads, Path(path).read_text(encoding="utf-8").splitlines())}


def have_tesseract():
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from extract_pdf import setup_ocr
        setup_ocr()
        return True
    except (SystemExit, Exception):
        return False


def extract_pdf(outdir, ocr):
    args = ["scripts/extract_pdf.py", "--input", str(FIX / "pdf"), "--source-id", "SRC-TEST",
            "--prefix", "FIX-PDF-", "--outdir", str(outdir), "--no-manifest"]
    res = run(args + (["--ocr"] if ocr else []))
    return res, Path(outdir) / "test_pdf_v0.2.jsonl"


def extract_alb(outdir):
    res = run(["scripts/extract_aleasebert.py", "--input", str(FIX / "aleasebert"), "--outdir", str(outdir),
               "--no-manifest"])
    return res, Path(outdir) / "aleasebert_v0.2.jsonl"


def extract_docx(outdir):
    res = run(["scripts/extract_docx.py", "--input", str(FIX / "docx"), "--source-id", "SRC-TEST",
               "--prefix", "FIX-DOCX-", "--outdir", str(outdir), "--no-manifest"])
    return res, Path(outdir) / "test_docx_v0.2.jsonl"


def offsets_ok(record):
    """Every span must point at the text it claims to cover."""
    text, problems = record["clean_text"], []
    for p in record["paragraphs"]:
        s = text[p["start_char"]:p["end_char"]]
        if not s or s != s.strip() or "\n" in s:
            problems.append(f"paragraph {p['paragraph_id']}")
    for c in record["clauses"]:
        if not text[c["start_char"]:].startswith(c["clause_number"] or ""):
            problems.append(f"clause {c['clause_id']}")
    for s in record["schedules"]:
        if not text[s["start_char"]:].startswith(s["title"]):
            problems.append(f"schedule {s['schedule_id']}")
    for t in record["tables"]:
        first = " | ".join(t["rows"][0])
        if not text[t["start_char"]:].startswith(first):
            problems.append(f"table {t['table_id']}")
    return problems


def main():
    for folder in ("pdf", "docx", "aleasebert"):
        if not (FIX / folder).exists():
            sys.exit(f"Missing {FIX / folder}; run tests/make_{folder}_fixtures.py first")
    ocr = have_tesseract()
    tmp = Path(tempfile.mkdtemp(prefix="clausecraft_tests_"))

    # ---- PDF ----
    res, pdf_out = extract_pdf(tmp / "a", ocr)
    check("PDF extractor runs", res.returncode == 0, res.stderr[-300:])
    pdf = load(pdf_out)
    s = pdf["01_searchable.pdf"]
    check("PDF: repeated header removed", "SYNTHETIC TENANCY AGREEMENT - TEST FIXTURE" not in s["clean_text"])
    check("PDF: header kept in raw_text", "SYNTHETIC TENANCY AGREEMENT - TEST FIXTURE" in s["raw_text"])
    check("PDF: line-break hyphen repaired", "Late payment" in s["clean_text"])
    check("PDF: hyphen kept in compound split across lines", "a non-exclusive right" in s["clean_text"])
    check("PDF: amounts, rate and negation kept",
          all(x in s["clean_text"] for x in ["RM1,800.00", "RM3,600.00", "RM900.00", "8%", "shall not", "not less than"]))
    check("PDF: rotated page flagged", any("rotated" in w for w in pdf["03_rotated.pdf"]["processing_warnings"]))
    check("PDF: damaged file flagged", any("damaged" in w for w in pdf["04_corrupted.pdf"]["processing_warnings"]))
    check("PDF: password-protected file not extracted", "05_password.pdf" not in pdf and "password-protected" in res.stdout)
    lone = pdf["07_lone_number.pdf"]["clean_text"]
    check("PDF: lone clause number at page top kept (not a page number)", "\n5\n" in lone)
    if not ocr:
        failures_csv = (tmp / "a" / "test_pdf_v0.2_failures.csv").read_text(encoding="utf-8")
        check("PDF: partly/fully scanned file without OCR is in the failure report", "02_scanned.pdf" in failures_csv)
    if ocr:
        good, poor = pdf["02_scanned.pdf"], pdf["06_poor_scan.pdf"]
        check("OCR: scanned page read", good["ocr_used"] and "security deposit" in good["clean_text"])
        check("OCR: file_type is pdf_scanned", good["file_type"] == "pdf_scanned")
        check("OCR: poor scan flagged as low confidence",
              any(w.startswith("low OCR confidence") for w in poor["processing_warnings"]))
    else:
        print("SKIP  OCR tests (Tesseract not found)")
        check("no-OCR: scanned page flagged",
              any("OCR not applied" in w for w in pdf["02_scanned.pdf"]["processing_warnings"]))

    # ---- DOCX ----
    res, docx_out = extract_docx(tmp / "a")
    check("DOCX extractor runs", res.returncode == 0, res.stderr[-300:])
    d = load(docx_out)
    t = d["01_tenancy.docx"]
    text = t["clean_text"]
    check("DOCX: automatic numbering rebuilt (1. / 1.1 / (a))",
          all(x in text for x in ["\n1. RENT", "\n1.1 The Tenant", "\n2.1 The Tenant shall pay:", "\n(a) a security", "\n(b) a utility"]))
    check("DOCX: top-level clauses only", [c["clause_number"] for c in t["clauses"]] == ["1.", "2.", "3."],
          str([c["clause_number"] for c in t["clauses"]]))
    check("DOCX: heading kind set", any(p["kind"] == "heading" for p in t["paragraphs"]))
    check("DOCX: table rows stored", len(t["tables"]) == 1 and t["tables"][0]["rows"][1] == ["Premises", "UNIT_1, ADDRESS_1"])
    check("DOCX: merged cell written once", text.count("utility deposit RM900.00") == 1)
    check("DOCX: schedules found, contents list ignored", [s["title"] for s in t["schedules"]] == ["SCHEDULE 1", "SCHEDULE 2"],
          str([s["title"] for s in t["schedules"]]))
    check("DOCX: last clause ends before first schedule", t["clauses"][-1]["end_char"] < t["schedules"][0]["start_char"])
    check("DOCX: broken file reported", "not a valid .docx" in res.stdout)
    check("DOCX: text inside a content control kept", "no smoking is allowed" in text)
    check("DOCX: numbered line inside a schedule is not a top-level clause",
          any(w.startswith("removed 1 numbered section") for w in t["processing_warnings"]))
    numbered = d["03_numbering.docx"]["clean_text"].split("\n")
    check("DOCX: shared list continues, restarted list starts at 1",
          numbered == ["1. List A first", "2. List A second", "3. List B continues", "1. List C restarts"], str(numbered))

    # ---- ALeaseBERT (synthetic tagtog-style fixtures) ----
    res, alb_out = extract_alb(tmp / "a")
    check("ALB extractor runs", res.returncode == 0, res.stderr[-300:])
    alb = load(alb_out)
    t1, t2 = alb["T1-lease_test_annotated.plain.html"], alb["T2-lease_test_plain.plain.html"]
    check("ALB: source annotations all mapped", "with unmapped spans:      0" in res.stdout)
    check("ALB: no zero-length clauses", all(c["end_char"] > c["start_char"] for r in alb.values() for c in r["clauses"]))
    check("ALB: two clause numbers in one paragraph give one clause", [c["clause_number"] for c in t1["clauses"]] == ["1.", "3.", "4."],
          str([c["clause_number"] for c in t1["clauses"]]))
    check("ALB: exhibit sections removed from top-level clauses", [c["clause_number"] for c in t2["clauses"]] == ["1.", "3.", "4."],
          str([c["clause_number"] for c in t2["clauses"]]))
    check("ALB: no clause starts inside a schedule",
          all(c["start_char"] < r["schedules"][0]["start_char"] for r in alb.values() for c in r["clauses"]))
    check("ALB: page-number paragraph removed", "- 2 -" not in t1["clean_text"] and "- 2 -" in t1["raw_text"])
    sys.path.insert(0, str(ROOT / "scripts"))
    import hashlib
    from extract_aleasebert import build_record as alb_build
    path = FIX / "aleasebert" / "T2-lease_test_plain.plain.html"
    _rec, _anns, sha, _has = alb_build(path, "X-TEST-0001", "v0.2")
    check("ALB: checksum is the SHA-256 of the file bytes", sha == hashlib.sha256(path.read_bytes()).hexdigest())

    # ---- structure rules ----
    from structure import is_schedule_heading, tidy_clauses
    cases = {"SCHEDULE 1": True, "THE FIRST SCHEDULE": True, "Exhibit A - Floor Plan": True, "JADUAL PERTAMA": True,
             "EXHIBIT 10.1": False, "as set out in Schedule 1 hereto": False, "Schedule 1 .......... 23": False,
             "Schedule 2 Rent 14": False, "Schedules": False}
    wrong = [k for k, v in cases.items() if is_schedule_heading(k) != v]
    check("structure: schedule heading rules", not wrong, str(wrong))
    front = [{"clause_id": "C001", "start_char": 50, "end_char": 90}, {"clause_id": "C002", "start_char": 100, "end_char": 200}]
    tidy_clauses(front, [{"start_char": 10, "end_char": 40}], 1000)
    check("structure: schedule at the front does not remove body clauses", len(front) == 2)

    # ---- download script (offline: checksum and safe unzip) ----
    import zipfile
    import download_data
    zdir = tmp / "zip"
    zdir.mkdir()
    good = zdir / "good.zip"
    with zipfile.ZipFile(good, "w") as z:
        z.writestr("pool/a.plain.html", "x")
        z.writestr("__MACOSX/pool/._a", "junk")
    n = download_data.safe_extract(good, zdir / "out")
    check("download: unzip skips __MACOSX", n == 1 and not (zdir / "out" / "__MACOSX").exists())
    evil = zdir / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("../escape.txt", "x")
    try:
        download_data.safe_extract(evil, zdir / "out2")
        blocked = False
    except SystemExit:
        blocked = True
    check("download: unzip refuses paths outside the target", blocked)
    check("download: SHA-256 matches hashlib", download_data.sha256(good) == hashlib.sha256(good.read_bytes()).hexdigest().upper())

    # ---- offsets and schema ----
    for name, path in (("PDF", pdf_out), ("DOCX", docx_out), ("ALB", alb_out)):
        bad = {r["document_id"]: offsets_ok(r) for r in load(path).values()}
        bad = {k: v for k, v in bad.items() if v}
        check(f"{name}: all offsets point at the right text", not bad, str(bad))
        v = run(["scripts/validate_documents.py", str(path)])
        check(f"{name}: schema validation", v.returncode == 0, v.stdout[-300:])

    # ---- determinism ----
    _, pdf_b = extract_pdf(tmp / "b", ocr)
    _, docx_b = extract_docx(tmp / "b")
    _, alb_b = extract_alb(tmp / "b")
    check("PDF: same output on rerun", pdf_out.read_bytes() == pdf_b.read_bytes())
    check("DOCX: same output on rerun", docx_out.read_bytes() == docx_b.read_bytes())
    check("ALB: same output on rerun", alb_out.read_bytes() == alb_b.read_bytes())

    failed = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} tests passed" + ("" if ocr else " (OCR tests skipped)"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
