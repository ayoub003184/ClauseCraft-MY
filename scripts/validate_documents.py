"""Validate annotation-ready JSONL records for ClauseCraft-MY.

Checks:
  1. Every record matches schemas/document.schema.json.
  2. Every start_char/end_char lies inside clean_text and start <= end.
  3. document_id values are unique.
  4. Every source_id exists in data/manifests/public_sources.csv.

Usage:
  python scripts/validate_documents.py tests/fixtures/mock_document.jsonl
"""
import csv
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "document.schema.json"
SOURCES_PATH = ROOT / "data" / "manifests" / "public_sources.csv"
SPAN_FIELDS = ["pages", "paragraphs", "clauses", "tables", "schedules"]


def load_source_ids():
    with open(SOURCES_PATH, newline="", encoding="utf-8") as f:
        return {row["source_id"] for row in csv.DictReader(f)}


def check_offsets(record):
    errors = []
    n = len(record["clean_text"])
    for field in SPAN_FIELDS:
        for i, item in enumerate(record[field]):
            s, e = item["start_char"], item["end_char"]
            if not (0 <= s <= e <= n):
                errors.append(f"{field}[{i}] offsets ({s}, {e}) outside clean_text length {n}")
    return errors


def main(path):
    validator = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
    source_ids = load_source_ids()
    seen, n_bad, n_total = set(), 0, 0

    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            n_total += 1
            record = json.loads(line)
            doc = record.get("document_id", f"<line {line_no}>")
            errors = [f"schema: {e.message}" for e in validator.iter_errors(record)]
            if not errors:
                errors += check_offsets(record)
                if record["source_id"] not in source_ids:
                    errors.append(f"unknown source_id {record['source_id']}")
                if doc in seen:
                    errors.append("duplicate document_id")
            seen.add(doc)
            if errors:
                n_bad += 1
                print(f"FAIL {doc}")
                for e in errors:
                    print(f"   - {e}")
            else:
                print(f"OK   {doc}")

    print(f"\n{n_total - n_bad}/{n_total} records valid")
    return 1 if n_bad else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
