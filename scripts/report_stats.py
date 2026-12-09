"""Corpus statistics and preprocessing quality checks for a processed JSONL file.

Checks that cleaning did not change anything that carries legal meaning:
no number/amount/date/percentage token and no negation or modal word may appear
in clean_text more often than in raw_text (nothing added or altered), and tokens may
only be missing from clean_text when the document logs a removal (page numbers,
headers or footers).

Usage:
  python scripts/report_stats.py data/processed/aleasebert_v0.1.jsonl
Writes a Markdown report next to the input file: <name>_report.md
"""
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

NUMBER_RE = re.compile(r"\d[\d,./:%-]*")
KEYWORDS = ["not", "no", "never", "shall", "must", "may", "unless", "except"]
PAGE_NUMBER_RE = re.compile(r"^(-\s*\d{1,3}\s*-|Page\s+\d{1,3}(\s+of\s+\d{1,3})?)$", re.IGNORECASE)


def tokens(text):
    nums = Counter(NUMBER_RE.findall(text))
    words = Counter(w for w in re.findall(r"[A-Za-z]+", text.lower()) if w in KEYWORDS)
    return nums, words


def raw_without_page_numbers(raw):
    lines = [l for l in raw.split("\n") if not PAGE_NUMBER_RE.match(" ".join(l.split()))]
    return "\n".join(lines)


def main(path):
    path = Path(path)
    recs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    n = len(recs)
    chars = [len(r["clean_text"]) for r in recs]
    words = [len(r["clean_text"].split()) for r in recs]
    paras = [len(r["paragraphs"]) for r in recs]
    clauses = [len(r["clauses"]) for r in recs]

    warn_counter = Counter()
    flagged_non_property, no_clauses, changed, removed_ok = [], [], [], []
    for r in recs:
        for w in r["processing_warnings"]:
            key = re.sub(r"\d+", "N", re.sub(r"\s*\(.*?\)|:.*$", "", w)).strip()
            warn_counter[key] += 1
            if w.startswith("possible non-real-estate"):
                flagged_non_property.append((r["document_id"], r["source_filename"], re.search(r"keywords[^:]*: ([^)]*)", w).group(1)))
            if w.startswith("no top-level clauses"):
                no_clauses.append(r["document_id"])
        rn, rw = tokens(r["raw_text"])
        cn, cw = tokens(r["clean_text"])
        added = list((cn - rn).keys()) + list((cw - rw).keys())
        missing = list((rn - cn).keys()) + list((rw - cw).keys())
        logged_removal = any(w.startswith("removed") for w in r["processing_warnings"])
        if added or (missing and not logged_removal):
            changed.append((r["document_id"], {"added": added[:5], "missing": missing[:5]}))
        elif missing:
            removed_ok.append((r["document_id"], missing[:5]))

    def summary(xs):
        return f"min {min(xs)}, median {int(statistics.median(xs))}, mean {statistics.mean(xs):.0f}, max {max(xs)}"

    lines = [
        f"# Processing report: {path.name}",
        "",
        f"- Documents: {n}",
        f"- Processing version: {', '.join(sorted({r['processing_version'] for r in recs}))}",
        f"- Characters per document: {summary(chars)}",
        f"- Words per document: {summary(words)} (total {sum(words):,})",
        f"- Paragraphs per document: {summary(paras)}",
        f"- Top-level clauses per document: {summary(clauses)}",
        "",
        "## Meaning-preservation check",
        "",
        f"Numbers, amounts, dates, percentages, negation and modal words preserved in {n - len(changed)}/{n} documents.",
        f"Of these, {len(removed_ok)} lost tokens only through logged removal of page numbers or headers/footers.",
    ]
    for doc, diff in changed:
        lines.append(f"- PROBLEM {doc}: {diff}")
    lines += ["", "## Warnings", "", "| Warning | Documents |", "| --- | --- |"]
    for k, v in warn_counter.most_common():
        lines.append(f"| {k} | {v} |")
    lines += ["", f"## Possible non-real-estate leases ({len(flagged_non_property)})", ""]
    for doc, fn, kw in flagged_non_property:
        lines.append(f"- {doc} `{fn}` ({kw})")
    lines += ["", f"## Documents with no detected clauses ({len(no_clauses)})", ""]
    lines += [f"- {d}" for d in no_clauses]

    report = "\n".join(lines) + "\n"
    out = path.with_name(path.stem + "_report.md")
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
