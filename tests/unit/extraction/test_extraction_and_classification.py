"""Unit tests for Member 1: normalizers, regex baseline, NER, clause classification, and relations."""

from __future__ import annotations

from src.classification.clause_classifier import ProposedClauseClassifier
from src.classification.tfidf_baseline import TfidfClauseClassifierBaseline
from src.common.constants import FIXTURES_DIR
from src.common.schema_utils import validate_against_schema
from src.extraction.ner_model import ContextualBIONERModel, LegalBertNERModel
from src.extraction.normalizer import (
    normalize_amount,
    normalize_date,
    normalize_duration,
    normalize_payment_day,
    normalize_percentage,
)
from src.extraction.pipeline import ExtractionPipeline, load_jsonl
from src.extraction.regex_baseline import RegexExtractionBaseline
from src.relations.obligation_extractor import PartyObligationExtractor


def _load_splits():
    docs = load_jsonl(FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    anns = load_jsonl(FIXTURES_DIR / "team2" / "dev_annotations.jsonl")
    train_ids = {a["document_id"] for a in anns if a["split"] == "train"}
    val_ids = {a["document_id"] for a in anns if a["split"] == "val"}
    return (
        [d for d in docs if d["document_id"] in train_ids],
        [a for a in anns if a["document_id"] in train_ids],
        [d for d in docs if d["document_id"] in val_ids],
        [a for a in anns if a["document_id"] in val_ids],
    )


def test_value_normalizers():
    assert normalize_amount("RM1,800.00") == (1800.0, "MYR")
    assert normalize_amount("MYR 3,600") == (3600.0, "MYR")
    assert normalize_amount("Ringgit Malaysia Two Thousand Five Hundred Only") == (2500.0, "MYR")
    assert normalize_date("2026-02-01") == "2026-02-01"
    assert normalize_date("10 March 2026") == "2026-03-10"
    assert normalize_date("15/06/2026") == "2026-06-15"
    assert normalize_percentage("5% per annum") == (5.0, "%")
    assert normalize_duration("24 months") == (24, "months")
    assert normalize_duration("2 years") == (24, "months")
    assert normalize_duration("60 days") == (60, "days")
    assert normalize_payment_day("1st day of each month") == (1, "day_of_month")


def test_regex_baseline_schema_and_not_found():
    _, _, val_docs, _ = _load_splits()
    baseline = RegexExtractionBaseline()
    for doc in val_docs:
        out = baseline.predict(doc)
        assert validate_against_schema(out, "extraction_output.schema.json") == []
        # Exact span fidelity against frozen clean_text
        for ent in out["entities"]:
            assert doc["clean_text"][ent["start_char"] : ent["end_char"]] == ent["source_text"]

    # Sparse doc MY-SYN-0011 has no security deposit -> must return 'Not found'
    sparse = next(d for d in val_docs if d["document_id"] == "MY-SYN-0011")
    out_sparse = baseline.predict(sparse)
    assert out_sparse["fields"]["SECURITY_DEPOSIT"]["status"] == "not_found"
    assert out_sparse["fields"]["SECURITY_DEPOSIT"]["value"] == "Not found"
    assert out_sparse["fields"]["SECURITY_DEPOSIT"]["evidence"] is None


def test_contextual_bio_ner_and_legalbert_config():
    train_docs, train_anns, val_docs, _ = _load_splits()
    ner = ContextualBIONERModel().fit(train_docs, train_anns)
    ents = ner.extract_entities(val_docs[0])
    labels_found = {e["label"] for e in ents}
    assert {"LANDLORD", "TENANT", "MONTHLY_RENT", "SECURITY_DEPOSIT", "START_DATE", "END_DATE"} <= labels_found
    for ent in ents:
        assert val_docs[0]["clean_text"][ent["start_char"] : ent["end_char"]] == ent["source_text"]
        assert 0.0 <= ent["confidence"] <= 1.0

    cfg = LegalBertNERModel().get_training_config()
    assert cfg["pretrained_checkpoint"] == "nlpaueb/legal-bert-base-uncased"
    assert cfg["num_labels"] == 1 + 2 * 18


def test_clause_classifiers_baseline_vs_proposed_and_multilabel():
    train_docs, train_anns, val_docs, _ = _load_splits()
    base_lr = TfidfClauseClassifierBaseline(backend="logreg").fit(train_docs, train_anns)
    base_svm = TfidfClauseClassifierBaseline(backend="svm").fit(train_docs, train_anns)
    prop = ProposedClauseClassifier().fit(train_docs, train_anns)

    doc0 = val_docs[0]  # MY-SYN-0009
    res_lr = base_lr.classify_document(doc0)
    res_svm = base_svm.classify_document(doc0)
    res_prop = prop.classify_document(doc0)
    assert len(res_lr) == len(res_svm) == len(res_prop)

    # Check multi-label & REPAIRS vs MAINTENANCE disambiguation on MY-SYN-0009
    by_id = {c["clause_id"]: c for c in res_prop}
    assert "REPAIRS" in by_id["C4.1"]["labels"]
    assert "MAINTENANCE" not in by_id["C4.1"]["labels"]
    assert "MAINTENANCE" in by_id["C4.2"]["labels"]
    assert "UTILITIES" in by_id["C4.2"]["labels"]
    assert {"INSPECTION", "ENTRY_RIGHTS", "NOTICE"} <= set(by_id["C5.3"]["labels"])


def test_party_obligation_and_condition_extraction():
    _, _, val_docs, _ = _load_splits()
    extractor = PartyObligationExtractor()
    doc = val_docs[0]  # MY-SYN-0009
    rels = extractor.extract_relations(doc)
    assert len(rels) >= 8
    types_seen = {r["relation_type"] for r in rels}
    assert {"OBLIGATION", "PROHIBITION", "PERMISSION"} <= types_seen
    parties_seen = {r["party"] for r in rels}
    assert {"tenant", "landlord", "both"} <= parties_seen
    # Check condition/exception detection (e.g. "subject to deductions..." / "beyond fair wear and tear")
    conditional_rels = [r for r in rels if r["has_condition_or_exception"]]
    assert len(conditional_rels) >= 4
    for r in rels:
        assert doc["clean_text"][r["start_char"] : r["end_char"]] == r["action_text"]


def test_unified_extraction_pipeline():
    pipeline = ExtractionPipeline()
    _, _, val_docs, _ = _load_splits()
    out = pipeline.extract_document(val_docs[0])
    assert validate_against_schema(out, "extraction_output.schema.json") == []
    assert out["fields"]["MONTHLY_RENT"]["value"] == 3200.0
    assert out["fields"]["SECURITY_DEPOSIT"]["value"] == 6400.0
    assert len(out["relations"]) > 0
