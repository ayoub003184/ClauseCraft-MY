"""Unit tests for Member 1: Tenant/Landlord playbooks, summarisation, safety guard, and evaluator."""

from __future__ import annotations

from src.common.constants import FIXTURES_DIR, PROHIBITED_LEGAL_CLAIMS
from src.common.schema_utils import validate_against_schema
from src.extraction.pipeline import ExtractionPipeline, load_jsonl
from src.review.evaluator import (
    evaluate_clause_classification,
    evaluate_entity_extraction,
    evaluate_review_findings,
)
from src.review.playbook_engine import PlaybookEngine
from src.review.summarizer import GenericSummaryBaseline, PartySpecificSummarizer


def test_tenant_vs_landlord_playbooks_and_evidence_contract():
    docs = load_jsonl(FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    pipeline = ExtractionPipeline()
    engine = PlaybookEngine()

    # High-risk tenant agreement (MY-SYN-0010): entry without notice, tenant structural repairs, broad indemnity, missing refund
    risky_doc = next(d for d in docs if d["document_id"] == "MY-SYN-0010")
    ext = pipeline.extract_document(risky_doc)
    t_findings = engine.review(risky_doc, ext, perspective="tenant", analysis_id="A-TEST-1")
    l_findings = engine.review(risky_doc, ext, perspective="landlord", analysis_id="A-TEST-1")

    for f in t_findings + l_findings:
        assert validate_against_schema(f, "finding.schema.json") == []
        # Safety: no prohibited legal advice claims
        blob = f"{f['finding']} {f['discussion_guidance']} {f['reason']}".lower()
        for banned in PROHIBITED_LEGAL_CLAIMS:
            assert banned not in blob
        # Evidence contract: missing -> evidence is None; present/conflicting -> evidence span matches clean_text
        if f["status"] == "not_found":
            assert f["evidence"] is None
        else:
            assert f["evidence"] is not None
            ev = f["evidence"]
            assert risky_doc["clean_text"][ev["start_char"] : ev["end_char"]] == ev["source_text"]

    t_red_topics = {f["topic"] for f in t_findings if f["category"] == "red"}
    assert {"ENTRY_WITHOUT_NOTICE", "TENANT_STRUCTURAL_REPAIRS", "BROAD_INDEMNITY"} <= t_red_topics
    t_grey_topics = {f["topic"] for f in t_findings if f["category"] == "grey"}
    assert "SECURITY_DEPOSIT_RETURN" in t_grey_topics

    # Landlord perspective should be distinct from tenant perspective
    l_green_topics = {f["topic"] for f in l_findings if f["category"] == "green"}
    assert "SECURITY_DEPOSIT" in l_green_topics
    l_grey_topics = {f["topic"] for f in l_findings if f["category"] == "grey"}
    assert {"UTILITY_DEPOSIT", "SUBLETTING_CONTROL"} <= l_grey_topics


def test_missing_schedule_and_conflicting_termination_detection():
    docs = load_jsonl(FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    pipeline = ExtractionPipeline()
    engine = PlaybookEngine()

    conflict_doc = next(d for d in docs if d["document_id"] == "MY-SYN-0005")
    ext = pipeline.extract_document(conflict_doc)
    findings = engine.review(conflict_doc, ext, perspective="tenant")
    red_topics = {f["topic"] for f in findings if f["category"] == "red"}
    assert "CONFLICTING_EARLY_TERMINATION" in red_topics
    assert "MISSING_REFERENCED_SCHEDULE" in red_topics


def test_generic_vs_party_specific_summarizer():
    docs = load_jsonl(FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    pipeline = ExtractionPipeline()
    engine = PlaybookEngine()

    sparse_doc = next(d for d in docs if d["document_id"] == "MY-SYN-0011")
    ext = pipeline.extract_document(sparse_doc)
    findings = engine.review(sparse_doc, ext, perspective="tenant")

    generic = GenericSummaryBaseline().summarize(sparse_doc)
    assert len(generic["summary_sentences"]) > 0

    structured = PartySpecificSummarizer().summarize(sparse_doc, ext, perspective="tenant", findings=findings)
    sections = structured["sections"]
    assert sections["rent"]["monthly_rent"]["value"] == "MYR 1,200.00"
    # Missing deposits and dispute resolution must explicitly say 'Not found'
    assert sections["deposits"]["security_deposit"]["value"] == "Not found"
    assert sections["dispute_resolution"]["summary"] == "Not found"


def test_evaluation_metrics_on_val_split():
    docs = load_jsonl(FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    anns = load_jsonl(FIXTURES_DIR / "team2" / "dev_annotations.jsonl")
    val_ids = {a["document_id"] for a in anns if a["split"] == "val"}
    val_docs = [d for d in docs if d["document_id"] in val_ids]
    val_anns = [a for a in anns if a["document_id"] in val_ids]

    pipeline = ExtractionPipeline()
    engine = PlaybookEngine()
    preds = [pipeline.extract_document(d) for d in val_docs]

    ent_metrics = evaluate_entity_extraction(val_docs, val_anns, preds)
    assert ent_metrics["exact_span"]["f1"] >= 0.85
    assert ent_metrics["value_normalization_accuracy"] >= 0.90
    assert ent_metrics["not_found_accuracy"] >= 0.90

    cls_metrics = evaluate_clause_classification(val_anns, preds)
    assert cls_metrics["micro"]["f1"] >= 0.85
    assert cls_metrics["macro_f1"] >= 0.80

    t_by_doc = {d["document_id"]: engine.review(d, p, "tenant") for d, p in zip(val_docs, preds)}
    l_by_doc = {d["document_id"]: engine.review(d, p, "landlord") for d, p in zip(val_docs, preds)}
    t_eval = evaluate_review_findings(val_anns, t_by_doc, "tenant")
    l_eval = evaluate_review_findings(val_anns, l_by_doc, "landlord")
    assert t_eval["f1"] >= 0.90
    assert l_eval["f1"] >= 0.90
    assert t_eval["false_reassurance_rate"] == 0.0
    assert l_eval["false_reassurance_rate"] == 0.0
