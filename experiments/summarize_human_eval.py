"""Summarize anonymised human evaluation ratings without inventing missing scores.

Usage: python experiments/summarize_human_eval.py experiments/human_eval_rubric.json
The input should contain independently completed evaluator_records. Empty records
produce an explicit not-evaluated status.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any


CSV_SCORE_COLUMNS = {
    "completeness_1_5": "expert_completeness",
    "term_consistency_1_5": "expert_term_consistency",
    "readability_1_5": "expert_readability",
    "evidence_traceability_1_5": "expert_evidence_traceability",
    "discussion_guidance_usefulness_1_5": "expert_guidance_usefulness",
}


def load_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        records = []
        for row in rows:
            scores = {}
            for column, criterion in CSV_SCORE_COLUMNS.items():
                value = (row.get(column) or "").strip()
                if value:
                    try:
                        scores[criterion] = int(value)
                    except ValueError as exc:
                        raise ValueError(f"{column} must contain an integer from 1 to 5.") from exc
            if scores:
                reviewer = (row.get("reviewer_id") or "").strip()
                case_id = (row.get("case_id") or "").strip()
                if not reviewer or not case_id:
                    raise ValueError("A rated CSV row must include reviewer_id and case_id.")
                records.append({
                    "evaluator_id": reviewer,
                    "task": "generation",
                    "case_id": case_id,
                    "system": "clausecraft_my_hybrid",
                    "criterion_scores": scores,
                })
        return records
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload.get("evaluator_records", [])


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for row in records:
        task, system = row.get("task"), row.get("system")
        scores = row.get("criterion_scores", {})
        if task not in {"generation", "review"} or not isinstance(scores, dict):
            raise ValueError("Each record needs task=generation/review and criterion_scores.")
        for criterion, score in scores.items():
            if not isinstance(score, int) or isinstance(score, bool) or score < 1 or score > 5:
                raise ValueError(f"Score for {criterion} must be an integer from 1 to 5.")
            groups[(task, str(system), str(criterion))].append(score)

    if not records:
        return {"status": "not_evaluated", "reason": "No human evaluator records supplied.", "ratings": []}

    rows = []
    for (task, system, criterion), scores in sorted(groups.items()):
        rows.append({
            "task": task,
            "system": system,
            "criterion": criterion,
            "n_ratings": len(scores),
            "mean": round(statistics.mean(scores), 3),
            "standard_deviation": round(statistics.stdev(scores), 3) if len(scores) > 1 else None,
            "score_counts": {str(value): scores.count(value) for value in range(1, 6)},
        })
    return {"status": "summarized", "evaluator_count": len({r.get("evaluator_id") for r in records}), "ratings": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = summarize(load_records(args.input))
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
