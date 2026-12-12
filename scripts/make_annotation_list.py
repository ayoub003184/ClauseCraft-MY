"""Build the list of documents recommended for annotation, for Member 2.

Combines:
  data/manifests/documents.csv        every processed document, duplicate_of and template_family
  data/manifests/document_review.csv  manual KEEP / EXCLUDE decisions
  processed JSONL file(s)             word, clause and schedule counts and warnings

Each document gets one recommendation:
  ANNOTATE        lease agreement, not excluded, not a near duplicate
  SKIP_DUPLICATE  near duplicate of another kept document; annotate the original only
  CHECK           needs a quick human decision (very short, or duplicate of an excluded document)
  EXCLUDED        excluded in document_review.csv, or a source with no leases (CUAD)
Nothing is deleted: the decision stays with Member 2, and every row keeps its reason.

Output: data/manifests/annotation_candidates.csv (plus a summary printed to the screen)

Usage:
  python scripts/make_annotation_list.py data/processed/aleasebert_v0.2.jsonl data/processed/cuad_pdf_v0.2.jsonl
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NON_LEASE_SOURCES = {"SRC-CUAD": "source contains no lease agreements; used only to test PDF extraction"}
SHORT_DOC_WORDS = 300
FIELDS = ["document_id", "source_id", "recommendation", "reason", "review_decision", "source_annotations",
          "template_family", "kept_family_size", "duplicate_of", "words", "clauses", "schedules",
          "ocr_used", "warnings"]
SHOWN_WARNINGS = ("possible non-real-estate", "very short", "no top-level clauses", "low OCR", "OCR words",
                  "file was damaged", "source annotation span")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", nargs="+", help="processed JSONL files")
    ap.add_argument("--manifests", default=str(ROOT / "data" / "manifests"))
    ap.add_argument("--out", default=None, help="default: <manifests>/annotation_candidates.csv")
    args = ap.parse_args()
    manifests = Path(args.manifests)

    stats = {}
    for path in args.jsonl:
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                stats[r["document_id"]] = {
                    "words": len(r["clean_text"].split()), "clauses": len(r["clauses"]),
                    "schedules": len(r["schedules"]), "ocr_used": str(r["ocr_used"]).lower(),
                    "warnings": "; ".join(w for w in r["processing_warnings"] if w.startswith(SHOWN_WARNINGS))}
    docs = read_csv(manifests / "documents.csv")
    review = {r["document_id"]: r for r in read_csv(manifests / "document_review.csv")}
    excluded = {d for d, r in review.items() if r["decision"] == "EXCLUDE"}

    rows = []
    for d in docs:
        doc_id = d["document_id"]
        rev = review.get(doc_id, {})
        st = stats.get(doc_id)
        row = {"document_id": doc_id, "source_id": d["source_id"], "review_decision": rev.get("decision", ""),
               "source_annotations": "yes" if d["notes"] == "annotated" else ("no" if d["source_id"] == "SRC-ALB" else ""),
               "template_family": d["template_family"], "duplicate_of": d["duplicate_of"],
               "words": st["words"] if st else "", "clauses": st["clauses"] if st else "",
               "schedules": st["schedules"] if st else "", "ocr_used": st["ocr_used"] if st else d["ocr_used"],
               "warnings": st["warnings"] if st else ""}
        if d["processing_status"] == "failed":
            rec, reason = "EXCLUDED", f"extraction failed: {d['notes']}"
        elif d["source_id"] in NON_LEASE_SOURCES:
            rec, reason = "EXCLUDED", NON_LEASE_SOURCES[d["source_id"]]
        elif doc_id in excluded:
            rec, reason = "EXCLUDED", f"review: {rev['category']} - {rev['reason']}"
        elif d["duplicate_of"] and d["duplicate_of"] in excluded:
            rec, reason = "CHECK", f"near duplicate of excluded {d['duplicate_of']}; probably exclude as well"
        elif d["duplicate_of"]:
            rec, reason = "SKIP_DUPLICATE", f"near duplicate of {d['duplicate_of']}; annotate the original only"
        elif st and st["words"] < SHORT_DOC_WORDS and rev.get("decision") != "KEEP":
            rec, reason = "CHECK", f"very short ({st['words']} words); may be an excerpt or amendment"
        elif st is None:
            rec, reason = "CHECK", "no processed record found in the given JSONL files"
        else:
            rec, reason = "ANNOTATE", "kept after review" if rev.get("decision") == "KEEP" else "lease agreement; not flagged"
        row.update(recommendation=rec, reason=reason)
        rows.append(row)

    family_size = Counter(r["template_family"] for r in rows if r["recommendation"] == "ANNOTATE")
    for r in rows:
        r["kept_family_size"] = family_size.get(r["template_family"], 0) if r["recommendation"] == "ANNOTATE" else ""

    out = Path(args.out) if args.out else manifests / "annotation_candidates.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    by_rec = Counter((r["source_id"], r["recommendation"]) for r in rows)
    print("Recommendation counts:")
    for (src, rec), n in sorted(by_rec.items()):
        print(f"  {src:10s} {rec:15s} {n}")
    ann = [r for r in rows if r["recommendation"] == "ANNOTATE"]
    if ann:
        print(f"\nANNOTATE: {len(ann)} documents in {len(family_size)} template families "
              f"(largest family {max(family_size.values())}); "
              f"{sum(r['source_annotations'] == 'yes' for r in ann)} have ALeaseBERT source annotations")
        print(f"  with OCR: {sum(r['ocr_used'] == 'true' for r in ann)}; "
              f"with schedules: {sum(1 for r in ann if r['schedules'])}; "
              f"no clauses detected: {sum(1 for r in ann if r['clauses'] == 0)}")
    unreviewed_flags = [r["document_id"] for r in ann
                        if "possible non-real-estate" in r["warnings"] and not r["review_decision"]]
    if unreviewed_flags:
        print(f"\nWARNING: {len(unreviewed_flags)} ANNOTATE document(s) still carry a non-real-estate flag "
              f"without a review decision: {', '.join(unreviewed_flags)}")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
