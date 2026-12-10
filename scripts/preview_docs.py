"""Write the opening text of selected documents into one Markdown file for manual review.

Typical use: check the documents flagged as possible non-real-estate leases.
  python scripts/preview_docs.py data/processed/aleasebert_v0.2.jsonl --warning non-real-estate
  python scripts/preview_docs.py data/processed/aleasebert_v0.2.jsonl --ids ALB-LEASE-0008 ALB-LEASE-0009
  python scripts/preview_docs.py data/processed/aleasebert_v0.2.jsonl --ids-file data/manifests/review_batch2_ids.txt --chars 1500
Output: data/processed/preview_<input name>.md (git-ignored)
"""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--warning", help="select documents whose warnings contain this text")
    ap.add_argument("--ids", nargs="*", default=[], help="select these document IDs")
    ap.add_argument("--ids-file", help="text file with one document ID per line")
    ap.add_argument("--chars", type=int, default=800, help="how much opening text to show")
    args = ap.parse_args()

    if args.ids_file:
        args.ids += [l.strip() for l in open(args.ids_file, encoding="utf-8") if l.strip()]
    path = Path(args.jsonl)
    out = path.with_name(f"preview_{path.stem}.md")
    lines = [f"# Preview of {path.name}", "",
             "For each document, decide: real-estate lease (keep) or not (exclude).", ""]
    n = 0
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        warn = [w for w in r["processing_warnings"] if args.warning and args.warning in w]
        if not (warn or (args.ids and r["document_id"] in args.ids)):
            continue
        n += 1
        lines += [f"## {r['document_id']}", "", f"File: `{r['source_filename']}`", ""]
        lines += [f"Flag: {w}" for w in warn]
        lines += ["", "Decision: KEEP / EXCLUDE", "", "```text", r["clean_text"][:args.chars], "```", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{n} document(s) written to {out}")


if __name__ == "__main__":
    main()
