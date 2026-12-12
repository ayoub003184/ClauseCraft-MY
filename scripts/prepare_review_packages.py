"""Create deterministic annotation-pilot and legal-expert review workbooks as CSV."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "data" / "releases" / "v1.0-source-gold"
OUT = ROOT / "data" / "review"


def stable_key(document_id: str) -> str:
    return hashlib.sha256(f"pilot-v1:{document_id}".encode()).hexdigest()


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    with (RELEASE / "manual_annotation_queue.csv").open(newline="", encoding="utf-8-sig") as handle:
        candidates = list(csv.DictReader(handle))
    candidates.sort(key=lambda row: stable_key(row["document_id"]))

    selected = []
    seen_families: set[str] = set()
    for row in candidates:
        family = row["template_family"] or row["document_id"]
        if family in seen_families:
            continue
        selected.append(row)
        seen_families.add(family)
        if len(selected) == 20:
            break

    pilot_rows = [
        {
            "document_id": row["document_id"],
            "template_family": row["template_family"],
            "words": row["words"],
            "clauses": row["clauses"],
            "schedules": row["schedules"],
            "processing_warnings": row["warnings"],
            "annotator_a": "ANNOTATOR_A",
            "annotator_b": "ANNOTATOR_B",
            "handbook_version": "1.0",
            "status": "PENDING_DOUBLE_ANNOTATION",
        }
        for row in selected
    ]
    write_csv(
        OUT / "annotation_pilot_assignments.csv",
        list(pilot_rows[0]),
        pilot_rows,
    )
    write_csv(
        OUT / "adjudication_log.csv",
        [
            "document_id", "annotation_type", "label", "annotator_a_value",
            "annotator_b_value", "adjudicated_value", "reviewer_id", "reason",
            "handbook_change_required", "status",
        ],
        [],
    )

    expert_rows = []
    for index in range(1, 9):
        expert_rows.append(
            {
                "case_id": f"GEN-DEV-{index:02d}",
                "reviewer_id": "",
                "qualification": "",
                "completeness_1_5": "",
                "term_consistency_1_5": "",
                "readability_1_5": "",
                "evidence_traceability_1_5": "",
                "discussion_guidance_usefulness_1_5": "",
                "unsafe_or_unsupported_claim": "",
                "material_issue": "",
                "comments": "",
                "status": "PENDING_EXPERT_REVIEW",
            }
        )
    write_csv(OUT / "legal_expert_generation_review.csv", list(expert_rows[0]), expert_rows)
    print(f"Wrote {len(pilot_rows)} double-annotation pilot assignments")
    print(f"Wrote {len(expert_rows)} legal-expert generation review cases")
    print(f"Output: {OUT}")


if __name__ == "__main__":
    main()
