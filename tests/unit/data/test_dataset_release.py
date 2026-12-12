from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from scripts.build_dataset_release import (
    assign_family_safe_splits,
    convert_annotation,
    validate_record,
)


def _document() -> dict:
    text = "Lessor Alpha leases Unit 7 to Lessee Beta. Item 1 Rent is due monthly."
    return {
        "document_id": "ALB-LEASE-9999",
        "source_id": "SRC-ALB",
        "processing_version": "v1.0",
        "clean_text": text,
        "clauses": [
            {
                "clause_id": "C001",
                "clause_number": "Item 1",
                "heading": None,
                "parent_clause_id": None,
                "page_number": 1,
                "start_char": text.index("Item 1"),
                "end_char": len(text),
            }
        ],
    }


def test_family_safe_split_never_separates_a_template_family() -> None:
    families = {
        "DOC-0001": "FAM-A",
        "DOC-0002": "FAM-A",
        "DOC-0003": "FAM-B",
        "DOC-0004": "FAM-C",
        "DOC-0005": "FAM-D",
        "DOC-0006": "FAM-E",
    }
    first = assign_family_safe_splits(families, seed=42)
    second = assign_family_safe_splits(families, seed=42)
    assert first == second
    assert first["DOC-0001"] == first["DOC-0002"]


def test_source_conversion_preserves_offsets_and_validates_schema() -> None:
    doc = _document()
    lessor_start = doc["clean_text"].index("Alpha")
    rent_start = doc["clean_text"].index("Rent is due")
    source = {
        "document_id": doc["document_id"],
        "annotations": [
            {
                "class_id": "e_1",
                "red_flag_type": None,
                "start_char": lessor_start,
                "end_char": lessor_start + len("Alpha"),
                "text": "Alpha",
            },
            {
                "class_id": "e_9",
                "red_flag_type": None,
                "start_char": rent_start,
                "end_char": rent_start + len("Rent is due"),
                "text": "Rent is due",
            },
        ],
    }
    annotation = convert_annotation(
        doc,
        source,
        split="train",
        family="FAM-A",
        dataset_version="test-release",
        handbook_version="1.0",
    )
    schema_path = Path(__file__).resolve().parents[3] / "schemas" / "annotation.schema.json"
    validator = Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8")))
    validate_record(validator, doc, annotation)

    assert annotation["entities"][0]["label"] == "LANDLORD"
    assert annotation["clause_labels"] == {"C001": ["RENT"]}
    assert annotation["document_statuses"]["TENANT"] == "not_annotated"

