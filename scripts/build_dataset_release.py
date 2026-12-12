"""Build the versioned ClauseCraft-MY source-gold dataset release.

The release converts only defensible ALeaseBERT source labels into the
ClauseCraft-MY annotation schema. It does not infer missing values and it does
not present automatically derived labels as human Malaysian legal review.

Raw/processed contract text remains outside Git. The committed release contains
IDs, source-derived annotations, label statistics and reproducibility metadata.
The test annotations are written to an ignored private file when requested.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common.constants import CLAUSE_LABELS, ENTITY_LABELS, REPO_ROOT
from src.extraction.normalizer import normalize_entity_value


ENTITY_MAP = {
    "e_1": ("LANDLORD", "landlord"),
    "e_2": ("TENANT", "tenant"),
    "e_3": ("PROPERTY", "neutral"),
    "e_6": ("EFFECTIVE_DATE", "neutral"),
    "e_8": ("END_DATE", "neutral"),
    "e_10": ("RENT_REVIEW", "neutral"),
    "e_25": ("START_DATE", "neutral"),
    "e_26": ("END_DATE", "neutral"),
}

# Direct topic mappings only. Several ALeaseBERT red-flag concepts do not have
# a semantically equivalent ClauseCraft-MY label and are deliberately omitted.
SOURCE_CLASS_TO_CLAUSE_LABELS = {
    "e_9": ("RENT",),
    "e_10": ("RENT",),
    "e_12": ("NOTICE",),
    "e_13": ("RENEWAL",),
}

RED_FLAG_TO_CLAUSE_LABELS = {
    "assignment_indeplaatsstelling_permitted": ("SUBLETTING",),
    "break_option": ("EARLY_TERMINATION",),
    "damage": ("DAMAGE",),
    "landlord_repairs": ("REPAIRS",),
    "reinstatement_clause": ("HANDOVER",),
    "right_of_first_refusal_to_lease": ("RENEWAL",),
    "services_charges": ("UTILITIES",),
    "sublease_permitted": ("SUBLETTING",),
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def stable_key(value: str, seed: int) -> str:
    return hashlib.sha256(f"{seed}:{value}".encode("utf-8")).hexdigest()


def assign_family_safe_splits(
    family_by_document: dict[str, str], seed: int = 42
) -> dict[str, str]:
    """Assign whole template families to approximately 70/15/15 splits."""
    groups: dict[str, list[str]] = defaultdict(list)
    for document_id, family in family_by_document.items():
        groups[family].append(document_id)

    total = len(family_by_document)
    targets = {
        "train": round(total * 0.70),
        "val": round(total * 0.15),
    }
    targets["test"] = total - targets["train"] - targets["val"]
    counts = {name: 0 for name in targets}
    assignments: dict[str, str] = {}

    ordered_groups = sorted(
        groups.items(),
        key=lambda item: (-len(item[1]), stable_key(item[0], seed)),
    )
    priority = {"train": 2, "val": 1, "test": 0}
    for family, document_ids in ordered_groups:
        split = max(
            targets,
            key=lambda name: (
                (targets[name] - counts[name]) / max(targets[name], 1),
                priority[name],
            ),
        )
        for document_id in document_ids:
            assignments[document_id] = split
        counts[split] += len(document_ids)
    return assignments


def containing_clause(doc: dict[str, Any], start: int, end: int) -> str | None:
    best: tuple[int, str] | None = None
    for clause in doc.get("clauses", []):
        overlap = max(0, min(end, clause["end_char"]) - max(start, clause["start_char"]))
        if overlap and (best is None or overlap > best[0]):
            best = (overlap, clause["clause_id"])
    return best[1] if best else None


def convert_annotation(
    doc: dict[str, Any],
    source_record: dict[str, Any],
    split: str,
    family: str,
    dataset_version: str,
    handbook_version: str,
) -> dict[str, Any]:
    entities: list[dict[str, Any]] = []
    clause_labels: dict[str, set[str]] = defaultdict(set)

    for index, source_ann in enumerate(source_record.get("annotations", []), 1):
        start = int(source_ann["start_char"])
        end = int(source_ann["end_char"])
        source_text = source_ann["text"]
        if doc["clean_text"][start:end] != source_text:
            raise ValueError(f"{doc['document_id']}: source span {start}:{end} does not match clean_text")

        entity_mapping = ENTITY_MAP.get(source_ann["class_id"])
        if entity_mapping:
            label, party = entity_mapping
            normalized, unit = normalize_entity_value(label, source_text)
            entities.append(
                {
                    "annotation_id": f"{doc['document_id']}-E{index:04d}",
                    "label": label,
                    "status": "present",
                    "source_text": source_text,
                    "normalized_value": normalized,
                    "unit_or_currency": unit,
                    "start_char": start,
                    "end_char": end,
                    "party": party,
                    "source_class_id": source_ann["class_id"],
                }
            )

        labels = SOURCE_CLASS_TO_CLAUSE_LABELS.get(source_ann["class_id"], ())
        if source_ann["class_id"] == "e_23":
            labels = RED_FLAG_TO_CLAUSE_LABELS.get(source_ann.get("red_flag_type"), ())
        if labels:
            clause_id = containing_clause(doc, start, end)
            if clause_id:
                clause_labels[clause_id].update(labels)

    present_labels = {entity["label"] for entity in entities}
    document_statuses = {
        label: "present" if label in present_labels else "not_annotated"
        for label in ENTITY_LABELS
    }
    return {
        "document_id": doc["document_id"],
        "dataset_version": dataset_version,
        "schema_version": "1.0",
        "handbook_version": handbook_version,
        "split": split,
        "template_family": family,
        "provenance": {
            "source_id": doc["source_id"],
            "processing_version": doc["processing_version"],
            "annotation_source": "source_import",
            "source_dataset": "ALeaseBERT",
            "source_licence": "CC BY-NC 4.0",
            "annotator_ids": ["ALeaseBERT-source"],
            "adjudication_status": "source_gold",
            "limitations": [
                "Mixed-jurisdiction commercial lease source, not Malaysian residential tenancy gold.",
                "Only directly equivalent ClauseCraft-MY labels were converted.",
                "Absent source labels mean not_annotated, not missing.",
            ],
        },
        "entities": entities,
        "clause_labels": {
            clause_id: sorted(labels)
            for clause_id, labels in sorted(clause_labels.items())
        },
        "relations": [],
        "document_statuses": document_statuses,
    }


def validate_record(
    validator: Draft202012Validator, doc: dict[str, Any], annotation: dict[str, Any]
) -> None:
    errors = sorted(validator.iter_errors(annotation), key=lambda error: list(error.path))
    if errors:
        message = "; ".join(f"{list(error.path)}: {error.message}" for error in errors[:5])
        raise ValueError(f"{annotation['document_id']}: annotation schema failure: {message}")
    clause_ids = {clause["clause_id"] for clause in doc.get("clauses", [])}
    unknown = set(annotation["clause_labels"]) - clause_ids
    if unknown:
        raise ValueError(f"{annotation['document_id']}: unknown clause IDs: {sorted(unknown)}")
    for entity in annotation["entities"]:
        if doc["clean_text"][entity["start_char"] : entity["end_char"]] != entity["source_text"]:
            raise ValueError(f"{annotation['document_id']}: entity offset mismatch")


def count_labels(rows: list[dict[str, Any]]) -> dict[str, Any]:
    entity_counts: Counter[str] = Counter()
    clause_counts: Counter[str] = Counter()
    for row in rows:
        entity_counts.update(entity["label"] for entity in row["entities"])
        clause_counts.update(label for labels in row["clause_labels"].values() for label in labels)
    return {
        "documents": len(rows),
        "entities": dict(sorted(entity_counts.items())),
        "clause_labels": dict(sorted(clause_counts.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=Path, default=REPO_ROOT / "data/processed/aleasebert_v1.0.jsonl")
    parser.add_argument("--source-annotations", type=Path, default=REPO_ROOT / "data/processed/aleasebert_source_annotations_v1.0.jsonl")
    parser.add_argument("--candidates", type=Path, default=REPO_ROOT / "data/manifests/annotation_candidates.csv")
    parser.add_argument("--schema", type=Path, default=REPO_ROOT / "schemas/annotation.schema.json")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data/releases/v1.0-source-gold")
    parser.add_argument("--dataset-version", default="v1.0-source-gold")
    parser.add_argument("--handbook-version", default="1.0")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--include-test-gold", action="store_true")
    args = parser.parse_args()

    docs = {doc["document_id"]: doc for doc in read_jsonl(args.documents)}
    source_annotations = {
        row["document_id"]: row for row in read_jsonl(args.source_annotations)
    }
    with args.candidates.open(newline="", encoding="utf-8-sig") as handle:
        candidates = list(csv.DictReader(handle))

    eligible = [
        row
        for row in candidates
        if row["recommendation"] == "ANNOTATE"
        and row["source_annotations"].lower() == "yes"
        and row["document_id"] in docs
        and row["document_id"] in source_annotations
    ]
    family_by_document = {
        row["document_id"]: row["template_family"] or f"DOC-{row['document_id']}"
        for row in eligible
    }
    split_by_document = assign_family_safe_splits(family_by_document, seed=args.seed)

    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    annotations: list[dict[str, Any]] = []
    for row in sorted(eligible, key=lambda item: item["document_id"]):
        document_id = row["document_id"]
        annotation = convert_annotation(
            docs[document_id],
            source_annotations[document_id],
            split_by_document[document_id],
            family_by_document[document_id],
            args.dataset_version,
            args.handbook_version,
        )
        validate_record(validator, docs[document_id], annotation)
        annotations.append(annotation)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    by_split = {
        split: [row for row in annotations if row["split"] == split]
        for split in ("train", "val", "test")
    }
    for split, rows in by_split.items():
        (args.out_dir / f"{split}_ids.txt").write_text(
            "".join(f"{row['document_id']}\n" for row in rows), encoding="utf-8"
        )
    write_jsonl(args.out_dir / "annotations_train.jsonl", by_split["train"])
    write_jsonl(args.out_dir / "annotations_val.jsonl", by_split["val"])
    write_jsonl(
        args.out_dir / "annotations_train_val.jsonl",
        by_split["train"] + by_split["val"],
    )
    if args.include_test_gold:
        write_jsonl(args.out_dir / "annotations_test.private.jsonl", by_split["test"])
        write_jsonl(args.out_dir / "annotations_all.private.jsonl", annotations)

    manifest_fields = [
        "document_id", "split", "template_family", "source_id",
        "processing_version", "entity_count", "labelled_clause_count",
    ]
    with (args.out_dir / "release_manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=manifest_fields)
        writer.writeheader()
        for annotation in annotations:
            doc = docs[annotation["document_id"]]
            writer.writerow(
                {
                    "document_id": annotation["document_id"],
                    "split": annotation["split"],
                    "template_family": annotation["template_family"],
                    "source_id": doc["source_id"],
                    "processing_version": doc["processing_version"],
                    "entity_count": len(annotation["entities"]),
                    "labelled_clause_count": len(annotation["clause_labels"]),
                }
            )

    manual_queue = [
        row for row in candidates
        if row["recommendation"] == "ANNOTATE" and row["source_annotations"].lower() != "yes"
    ]
    with (args.out_dir / "manual_annotation_queue.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = list(manual_queue[0]) if manual_queue else ["document_id"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(manual_queue)

    statistics = {
        "dataset_version": args.dataset_version,
        "seed": args.seed,
        "all": count_labels(annotations),
        "by_split": {split: count_labels(rows) for split, rows in by_split.items()},
        "manual_annotation_queue_documents": len(manual_queue),
    }
    (args.out_dir / "label_frequencies.json").write_text(
        json.dumps(statistics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    release = {
        "dataset_version": args.dataset_version,
        "processing_version": "v1.0",
        "annotation_schema_version": "1.0",
        "handbook_version": args.handbook_version,
        "split_version": "family-safe-v1.0-seed42",
        "documents": {split: len(rows) for split, rows in by_split.items()},
        "source": "ALeaseBERT source annotations",
        "source_licence": "CC BY-NC 4.0",
        "test_gold_committed": False,
        "limitations": [
            "Mixed-jurisdiction commercial leases; not a Malaysian residential gold corpus.",
            "Only direct source-label mappings are included.",
            "Relations, missing-status labels and party-specific findings require manual annotation.",
            f"{len(manual_queue)} eligible agreements remain queued for manual annotation.",
        ],
    }
    (args.out_dir / "release.json").write_text(
        json.dumps(release, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(f"Built {args.dataset_version}: {len(annotations)} source-gold documents")
    for split in ("train", "val", "test"):
        print(f"  {split}: {len(by_split[split])}")
    print(f"  manual annotation queue: {len(manual_queue)}")
    print(f"Wrote {args.out_dir}")


if __name__ == "__main__":
    main()
