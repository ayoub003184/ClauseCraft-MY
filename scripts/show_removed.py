"""Show what cleaning removed from documents, for spot checks.

For each document, lists the raw_text lines that no longer appear in clean_text (headers,
footers, page numbers), and every word split across lines with a hyphen, showing whether
clean_text has it with the hyphen removed ("payment") or kept ("non-exclusive").
A line that ends in a split word only counts as removed if the rest of the line is missing too.

Usage:
  python scripts/show_removed.py data/processed/cuad_pdf_v0.2.jsonl
  python scripts/show_removed.py data/processed/cuad_pdf_v0.2.jsonl --ids CUAD-PDF-0001 CUAD-PDF-0010
Writes data/processed/removed_<file stem>.md
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

SPACE_RE = re.compile(r"\s+")
HYPHEN_RE = re.compile(r"([a-z]{2,})-\n([a-z]{2,})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--ids", nargs="*")
    args = ap.parse_args()
    path = Path(args.jsonl)
    out = [f"# Removed by cleaning: {path.name}\n"]
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if args.ids and r["document_id"] not in args.ids:
                continue
            clean = SPACE_RE.sub(" ", r["clean_text"])
            removed = Counter()
            for raw_line in r["raw_text"].split("\n"):
                t = SPACE_RE.sub(" ", raw_line).strip()
                check = t.rsplit(" ", 1)[0] if t.endswith("-") and " " in t else t
                if t and check not in clean:
                    removed[t] += 1
            joins = []
            for a, b in HYPHEN_RE.findall(r["raw_text"]):
                if f"{a}-{b}" in clean:
                    joins.append(f"{a}-/{b} -> {a}-{b} (hyphen kept)")
                elif f"{a}{b}" in clean:
                    joins.append(f"{a}-/{b} -> {a}{b} (hyphen removed)")
                else:
                    joins.append(f"{a}-/{b} -> not found in clean_text (check)")
            out.append(f"## {r['document_id']}  ({r['source_filename']})\n")
            out.append("Removed lines (count, text):\n")
            out += [f"- {n} x `{t[:150]}`" for t, n in removed.most_common()] or ["- none"]
            out.append("\nWords split across lines with a hyphen:\n")
            out += [f"- {j}" for j in joins] or ["- none"]
            out.append("")
    target = path.parent / f"removed_{path.stem}.md"
    target.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
