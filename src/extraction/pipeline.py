"""Unified Member 1 Extraction Pipeline connecting NER, Clause Classification, and Relation Extraction."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.classification.clause_classifier import ProposedClauseClassifier
from src.common.constants import DATASET_DEV_VERSION, FIXTURES_DIR
from src.common.document_builder import text_to_document_record
from src.common.schema_utils import assert_valid_schema
from src.extraction.ner_model import ContextualBIONERModel
from src.relations.obligation_extractor import PartyObligationExtractor


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


class ExtractionPipeline:
    """End-to-end Member 1 understanding pipeline producing schema-validated extraction records."""

    model_name = "clausecraft_my_extraction_pipeline"
    model_version = "1.0.0"

    def __init__(
        self,
        ner_model: ContextualBIONERModel | None = None,
        clause_classifier: ProposedClauseClassifier | None = None,
        relation_extractor: PartyObligationExtractor | None = None,
        dataset_version: str = DATASET_DEV_VERSION,
        auto_train_on_dev_fixtures: bool = True,
    ) -> None:
        self.dataset_version = dataset_version
        self.ner_model = ner_model or ContextualBIONERModel()
        self.clause_classifier = clause_classifier or ProposedClauseClassifier()
        self.relation_extractor = relation_extractor or PartyObligationExtractor()

        if auto_train_on_dev_fixtures and (
            not self.ner_model.is_fitted or not self.clause_classifier.is_fitted
        ):
            self.fit_from_dev_fixtures()

    def fit(
        self,
        docs: list[dict[str, Any]],
        annotations: list[dict[str, Any]],
        dataset_version: str | None = None,
    ) -> "ExtractionPipeline":
        """Train NER and clause-classification models on the supplied split (e.g. Team 1 train)."""
        if dataset_version:
            self.dataset_version = dataset_version
        self.ner_model.fit(docs, annotations)
        self.clause_classifier.fit(docs, annotations)
        return self

    def fit_from_dev_fixtures(self, split: str = "train") -> "ExtractionPipeline":
        """Train on the Team 2 synthetic dev train split (never touching val/hidden test)."""
        docs_path = FIXTURES_DIR / "team2" / "dev_documents.jsonl"
        ann_path = FIXTURES_DIR / "team2" / "dev_annotations.jsonl"
        if not docs_path.exists() or not ann_path.exists():
            return self
        all_docs = load_jsonl(docs_path)
        all_anns = load_jsonl(ann_path)
        allowed_ids = {a["document_id"] for a in all_anns if a.get("split") == split}
        train_docs = [d for d in all_docs if d["document_id"] in allowed_ids]
        train_anns = [a for a in all_anns if a["document_id"] in allowed_ids]
        return self.fit(train_docs, train_anns, dataset_version=DATASET_DEV_VERSION)

    def extract_document(self, doc: dict[str, Any], validate: bool = True) -> dict[str, Any]:
        """Run NER, normalization, clause classification, and relation extraction on a document record."""
        entities = self.ner_model.extract_entities(doc)
        fields = self.ner_model.build_fields_summary(entities)
        clauses = self.clause_classifier.classify_document(doc)
        relations = self.relation_extractor.extract_relations(doc)

        output = {
            "document_id": doc["document_id"],
            "model_name": self.model_name,
            "model_version": self.model_version,
            "dataset_version": self.dataset_version,
            "entities": entities,
            "fields": fields,
            "clauses": clauses,
            "relations": relations,
        }
        if validate:
            assert_valid_schema(output, "extraction_output.schema.json")
        return output

    def extract_text(
        self,
        text: str,
        document_id: str = "MY-UPL-0001",
        source_filename: str = "uploaded.txt",
        validate: bool = True,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Segment raw text into a document record and run full extraction."""
        doc = text_to_document_record(
            text=text,
            document_id=document_id,
            source_id="SRC-UPLOAD",
            source_filename=source_filename,
        )
        extraction = self.extract_document(doc, validate=validate)
        return doc, extraction
