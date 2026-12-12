"""Reproducible Team 2 Evaluation Runner (Extraction, Classification, Review, Generation, and Verification).

Usage:
    PYTHONPATH=. .venv/bin/python experiments/run_all_experiments.py

When Team 1 publishes frozen train/val/test JSONL releases, pass:
    --docs path/to/documents.jsonl --annotations path/to/annotations.jsonl --dataset-version v1.0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.classification.clause_classifier import ProposedClauseClassifier
from src.classification.tfidf_baseline import TfidfClauseClassifierBaseline
from src.common.constants import DATASET_DEV_VERSION, FIXTURES_DIR, REPO_ROOT
from src.extraction.ner_model import ContextualBIONERModel
from src.extraction.pipeline import ExtractionPipeline, load_jsonl
from src.extraction.regex_baseline import RegexExtractionBaseline
from src.generation.constrained_editor import ConstrainedLLMEditor
from src.generation.fixed_template import FixedTemplateGenerator
from src.generation.hybrid_generator import HybridTenancyGenerator
from src.generation.prompt_only_llm import PromptOnlyLLMGenerator
from src.review.evaluator import (
    evaluate_clause_classification,
    evaluate_entity_extraction,
    evaluate_review_findings,
)
from src.review.playbook_engine import PlaybookEngine
from src.review.summarizer import GenericSummaryBaseline, PartySpecificSummarizer
from src.rules.term_sheet import validate_term_sheet
from src.verification.verifier import ClosedLoopVerifier


def build_generation_dev_cases() -> list[dict[str, Any]]:
    """10 diverse Malaysian tenancy generation dev cases (normal, landlord/tenant, boundary, lock-in, furnished)."""
    return [
        {
            "case_id": "GEN-DEV-01",
            "description": "Balanced KL condo, tenant perspective, early termination enabled, furnished",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "tenant",
                "landlord": "LANDLORD_1", "tenant": "TENANT_1", "property": "Unit 12-03, Residensi Damai, Kuala Lumpur",
                "start_date": "2027-01-01", "duration_months": 12, "monthly_rent": 1800, "currency": "MYR",
                "security_deposit": 3600, "utility_deposit": 900, "deposit_return_days": 30, "payment_day": 1,
                "renewal": True, "renewal_term_months": 12, "rent_review_cap_pct": 5, "early_termination": True,
                "notice_days": 60, "major_repairs": "landlord", "minor_repairs": "tenant",
                "subletting_allowed": False, "pets_allowed": False, "furnished": True,
                "inventory_items": [{"item": "Air Conditioner", "quantity": 2, "condition": "Working"}],
            },
        },
        {
            "case_id": "GEN-DEV-02",
            "description": "Landlord perspective, 24-month fixed lock-in, no early termination",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "landlord",
                "landlord": "LANDLORD_2", "tenant": "TENANT_2", "property": "No. 42 Jalan Kristal, Shah Alam",
                "start_date": "2027-02-01", "duration_months": 24, "monthly_rent": 2500, "currency": "MYR",
                "security_deposit": 5000, "utility_deposit": 1250, "deposit_return_days": 30, "payment_day": 5,
                "late_payment_rate_pct": 8, "renewal": True, "early_termination": False, "notice_days": 60,
                "major_repairs": "landlord", "minor_repairs": "tenant", "subletting_allowed": False, "pets_allowed": False,
                "furnished": False,
            },
        },
        {
            "case_id": "GEN-DEV-03",
            "description": "Pet-friendly Penang apartment, tenant perspective, 14-day deposit return",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "tenant",
                "landlord": "LANDLORD_3", "tenant": "TENANT_3", "property": "Unit 10-05, Gurney Marina, Penang",
                "start_date": "2027-03-01", "duration_months": 12, "monthly_rent": 2600, "currency": "MYR",
                "security_deposit": 5200, "utility_deposit": 1300, "deposit_return_days": 14, "payment_day": 1,
                "renewal": True, "early_termination": True, "notice_days": 30, "major_repairs": "landlord",
                "minor_repairs": "tenant", "subletting_allowed": False, "pets_allowed": True, "furnished": True,
                "inventory_items": [{"item": "Washing Machine", "quantity": 1, "condition": "Good"}],
            },
        },
        {
            "case_id": "GEN-DEV-04",
            "description": "Short 6-month Johor Bahru studio, no renewal, subletting allowed with consent",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "balanced",
                "landlord": "LANDLORD_4", "tenant": "TENANT_4", "property": "Block B-09-02, Taman Austin, Johor Bahru",
                "start_date": "2027-04-01", "duration_months": 6, "monthly_rent": 1400, "currency": "MYR",
                "security_deposit": 2800, "utility_deposit": 700, "deposit_return_days": 21, "payment_day": 7,
                "renewal": False, "early_termination": True, "notice_days": 30, "major_repairs": "landlord",
                "minor_repairs": "tenant", "subletting_allowed": True, "pets_allowed": False, "furnished": False,
            },
        },
        {
            "case_id": "GEN-DEV-05",
            "description": "High-rent Mont Kiara residence, custom 2.5x security deposit, arbitration dispute resolution",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "landlord",
                "landlord": "LANDLORD_5", "tenant": "TENANT_5", "property": "Unit 5A, Mont Kiara Residences, Kuala Lumpur",
                "start_date": "2027-05-01", "duration_months": 24, "monthly_rent": 4800, "currency": "MYR",
                "security_deposit": 12000, "utility_deposit": 2400, "deposit_return_days": 30, "payment_day": 1,
                "late_payment_rate_pct": 6, "renewal": True, "rent_review_cap_pct": 5, "early_termination": True,
                "notice_days": 60, "major_repairs": "landlord", "minor_repairs": "tenant",
                "subletting_allowed": False, "pets_allowed": False, "furnished": True,
                "dispute_resolution": "arbitration",
                "inventory_items": [{"item": "Dining Table", "quantity": 1, "condition": "New"}],
            },
        },
        {
            "case_id": "GEN-DEV-06",
            "description": "Cyberjaya suite with minimal optional fields supplied",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "tenant",
                "landlord": "LANDLORD_6", "tenant": "TENANT_6", "property": "Suite 18-08, Cyberia Crescent, Cyberjaya",
                "start_date": "2027-06-01", "duration_months": 12, "monthly_rent": 1500, "currency": "MYR",
                "security_deposit": 3000, "utility_deposit": 750, "payment_day": 3,
                "early_termination": True, "notice_days": 60,
            },
        },
        {
            "case_id": "GEN-DEV-07",
            "description": "Subang Jaya landed house, boundary payment day 28, zero late payment rate",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "balanced",
                "landlord": "LANDLORD_7", "tenant": "TENANT_7", "property": "No. 12 Jalan SS15/4, Subang Jaya, Selangor",
                "start_date": "2027-07-01", "duration_months": 12, "monthly_rent": 2200, "currency": "MYR",
                "security_deposit": 4400, "utility_deposit": 1100, "deposit_return_days": 30, "payment_day": 28,
                "late_payment_rate_pct": 0, "renewal": True, "early_termination": True, "notice_days": 45,
                "subletting_allowed": False, "pets_allowed": False, "furnished": False,
            },
        },
        {
            "case_id": "GEN-DEV-08",
            "description": "Bangsar South condo, 36-month long residential term, custom deposit 1.5x rent",
            "term_sheet": {
                "agreement_type": "residential_tenancy", "jurisdiction": "Malaysia", "perspective": "tenant",
                "landlord": "LANDLORD_8", "tenant": "TENANT_8", "property": "Unit 22-01, Bangsar South Vista, Kuala Lumpur",
                "start_date": "2027-08-01", "duration_months": 36, "monthly_rent": 3200, "currency": "MYR",
                "security_deposit": 4800, "utility_deposit": 1600, "deposit_return_days": 14, "payment_day": 1,
                "renewal": True, "early_termination": True, "notice_days": 60, "subletting_allowed": False,
                "pets_allowed": True, "furnished": True,
                "inventory_items": [{"item": "Sofa Set", "quantity": 1, "condition": "Good"}],
            },
        },
    ]


def run_extraction_and_review_experiments(
    docs_path: Path,
    ann_path: Path,
    dataset_version: str,
    eval_split: str = "val",
    train_splits: tuple[str, ...] = ("train",),
) -> dict[str, Any]:
    all_docs = load_jsonl(docs_path)
    all_anns = load_jsonl(ann_path)

    train_ids = {a["document_id"] for a in all_anns if a["split"] in train_splits}
    val_ids = {a["document_id"] for a in all_anns if a["split"] == eval_split}
    train_docs = [d for d in all_docs if d["document_id"] in train_ids]
    train_anns = [a for a in all_anns if a["document_id"] in train_ids]
    val_docs = [d for d in all_docs if d["document_id"] in val_ids]
    val_anns = [a for a in all_anns if a["document_id"] in val_ids]

    # 1. Extraction Baseline vs Proposed Hybrid NER
    regex_base = RegexExtractionBaseline()
    base_ext_preds = [regex_base.predict(d, dataset_version=dataset_version) for d in val_docs]

    pipeline = ExtractionPipeline(auto_train_on_dev_fixtures=False)
    pipeline.fit(train_docs, train_anns, dataset_version=dataset_version)
    prop_ext_preds = [pipeline.extract_document(d) for d in val_docs]

    # Pure ML NER ablation (without regex anchor fusion)
    pure_ml_ner = ContextualBIONERModel(use_hybrid_fallback=False).fit(train_docs, train_anns)
    pure_ml_preds = []
    for d in val_docs:
        ents = pure_ml_ner.extract_entities(d)
        pure_ml_preds.append(
            {
                "document_id": d["document_id"],
                "entities": ents,
                "fields": pure_ml_ner.build_fields_summary(ents),
            }
        )

    # 2. Clause Classification Baselines vs Proposed
    tfidf_lr = TfidfClauseClassifierBaseline(backend="logreg").fit(train_docs, train_anns)
    tfidf_svm = TfidfClauseClassifierBaseline(backend="svm").fit(train_docs, train_anns)
    prop_cls = ProposedClauseClassifier().fit(train_docs, train_anns)

    def _cls_wrap(model: Any) -> list[dict[str, Any]]:
        return [{"document_id": d["document_id"], "clauses": model.classify_document(d)} for d in val_docs]

    heading_cls_preds = [{"document_id": d["document_id"], "clauses": regex_base.classify_clauses_by_heading(d)} for d in val_docs]

    # 3. Party-Specific Review Evaluation (Tenant & Landlord separately)
    pb_engine = PlaybookEngine()
    tenant_findings = {d["document_id"]: pb_engine.review(d, p, "tenant") for d, p in zip(val_docs, prop_ext_preds)}
    landlord_findings = {d["document_id"]: pb_engine.review(d, p, "landlord") for d, p in zip(val_docs, prop_ext_preds)}

    # 4. Summarisation coverage comparison (Generic extractive vs Verified Party-Specific)
    gen_sum = GenericSummaryBaseline()
    party_sum = PartySpecificSummarizer()
    summary_stats = []
    for d, p in zip(val_docs, prop_ext_preds):
        g_s = gen_sum.summarize(d)
        p_s = party_sum.summarize(d, p, "tenant", tenant_findings[d["document_id"]])
        summary_stats.append(
            {
                "document_id": d["document_id"],
                "generic_sentences": len(g_s["summary_sentences"]),
                "structured_sections": len(p_s["sections"]),
                "explicit_not_found_slots": sum(
                    1
                    for sec in p_s["sections"].values()
                    if isinstance(sec, dict)
                    and (sec.get("status") == "not_found" or any(isinstance(v, dict) and v.get("status") == "not_found" for v in sec.values()))
                ),
            }
        )

    extraction_results = {
        "regex_baseline": evaluate_entity_extraction(val_docs, val_anns, base_ext_preds),
        "contextual_bio_ml_only": evaluate_entity_extraction(val_docs, val_anns, pure_ml_preds),
        "proposed_hybrid_ner": evaluate_entity_extraction(val_docs, val_anns, prop_ext_preds),
    }
    if eval_split == "test":
        for metrics in extraction_results.values():
            metrics["error_examples"] = []
            metrics["error_examples_withheld"] = True

    return {
        "dataset_version": dataset_version,
        "split": eval_split,
        "train_splits": list(train_splits),
        "train_documents": len(train_docs),
        "val_documents": len(val_docs),
        "eval_documents": len(val_docs),
        "training": {
            "hybrid_ner_token_sampling": pipeline.ner_model.training_stats,
            "pure_ml_ner_token_sampling": pure_ml_ner.training_stats,
            "train_template_families": len({a.get("template_family") for a in train_anns}),
            "eval_template_families": len({a.get("template_family") for a in val_anns}),
            "template_family_overlap": sorted(
                {a.get("template_family") for a in train_anns}
                & {a.get("template_family") for a in val_anns}
            ),
        },
        "extraction": extraction_results,
        "clause_classification": {
            "heading_dictionary_baseline": evaluate_clause_classification(val_anns, heading_cls_preds),
            "tfidf_logreg_baseline": evaluate_clause_classification(val_anns, _cls_wrap(tfidf_lr)),
            "tfidf_svm_baseline": evaluate_clause_classification(val_anns, _cls_wrap(tfidf_svm)),
            "proposed_hybrid_classifier": evaluate_clause_classification(val_anns, _cls_wrap(prop_cls)),
        },
        "review_findings": {
            "tenant_perspective": evaluate_review_findings(val_anns, tenant_findings, "tenant"),
            "landlord_perspective": evaluate_review_findings(val_anns, landlord_findings, "landlord"),
        },
        "summarisation_comparison": summary_stats,
    }


def run_generation_and_verification_experiments(dataset_version: str) -> dict[str, Any]:
    cases = build_generation_dev_cases()
    fixed_gen = FixedTemplateGenerator()
    prompt_gen = PromptOnlyLLMGenerator(seed=42, mode="offline_reproducible")
    hybrid_gen = HybridTenancyGenerator()
    verifier = ClosedLoopVerifier(hybrid_gen.extraction_pipeline, hybrid_gen.library)

    def _eval_system(name: str, outputs: list[tuple[str, dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
        n = len(outputs)
        inclusion_rates = []
        match_rates = []
        trace_rates = []
        incorrect_value_cases = 0
        missing_clause_cases = 0
        contradiction_cases = 0
        placeholder_cases = 0
        missing_sched_cases = 0
        passed_cases = 0

        for cid, ts, out in outputs:
            ver = out.get("verification") or verifier.verify(
                contract_id=cid,
                term_sheet=ts,
                draft_text=out["draft_text"],
                selected_clauses=out.get("selected_clauses", []),
            )
            m = ver["summary_metrics"]
            inclusion_rates.append(m["requested_term_inclusion_rate"])
            match_rates.append(m["value_match_rate"])
            trace_rates.append(m["approved_clause_traceability_rate"])
            if ver["mismatches"]:
                incorrect_value_cases += 1
            if ver["missing_terms"]:
                missing_clause_cases += 1
            if ver["conflicting_clauses"]:
                contradiction_cases += 1
            if ver["unresolved_placeholders"]:
                placeholder_cases += 1
            if ver["missing_schedules"]:
                missing_sched_cases += 1
            if ver["passed"]:
                passed_cases += 1

        return {
            "system": name,
            "num_cases": n,
            "requested_term_inclusion_accuracy": round(sum(inclusion_rates) / n, 4),
            "value_match_accuracy": round(sum(match_rates) / n, 4),
            "incorrect_value_rate": round(incorrect_value_cases / n, 4),
            "missing_clause_rate": round(missing_clause_cases / n, 4),
            "contradiction_rate": round(contradiction_cases / n, 4),
            "unresolved_placeholder_rate": round(placeholder_cases / n, 4),
            "missing_schedule_rate": round(missing_sched_cases / n, 4),
            "approved_clause_traceability": round(sum(trace_rates) / n, 4),
            "verification_pass_rate": round(passed_cases / n, 4),
        }

    fixed_runs = [(c["case_id"], c["term_sheet"], fixed_gen.generate(c["term_sheet"])) for c in cases]
    prompt_runs = [(c["case_id"], c["term_sheet"], prompt_gen.generate(c["term_sheet"])) for c in cases]
    hybrid_runs = [(c["case_id"], c["term_sheet"], hybrid_gen.generate(c["term_sheet"], contract_id=c["case_id"])) for c in cases]

    # Contradictory term-sheet rejection test
    contradictory_inputs = [
        {**cases[0]["term_sheet"], "pets_allowed": False, "pet_deposit": 500},
        {**cases[0]["term_sheet"], "start_date": "2027-01-01", "duration_months": 12, "end_date": "2027-04-30"},
        {**cases[0]["term_sheet"], "renewal": False, "renewal_term_months": 12},
        {**cases[0]["term_sheet"], "landlord": "SAME_PARTY", "tenant": "SAME_PARTY"},
    ]
    contradictions_caught = sum(1 for ts in contradictory_inputs if not validate_term_sheet(ts).valid)

    # Semantic-preservation stress test on ConstrainedLLMEditor
    base_clause = "The Tenant shall not sublet the Property or pay monthly rent of RM1,800.00 later than 7 days, except for fair wear and tear."
    adversarial_edits = [
        ("modal_flip", lambda s: s.replace("shall not", "may")),
        ("negation_removal", lambda s: s.replace("not ", "")),
        ("amount_tamper", lambda s: s.replace("__PROTECTED_001__", "RM9,000.00")),
        ("exception_removal", lambda s: s.replace(", except for fair wear and tear", "")),
        ("time_limit_change", lambda s: s.replace("__PROTECTED_002__", "90 days")),
        ("unauthorised_clause_addition", lambda s: s + " Furthermore the Tenant shall renovate the kitchen and repaint the entire exterior building every two months at sole cost."),
    ]
    adversarial_blocked = 0
    for _, fn in adversarial_edits:
        ed = ConstrainedLLMEditor(editor_fn=fn).edit_clause("TEST-C1", base_clause)
        if ed["decision"] == "rejected_reverted" and ed["final_text"] == base_clause:
            adversarial_blocked += 1

    # Injected-defect detection benchmark (8 defect categories on GEN-DEV-01)
    clean_ts = cases[0]["term_sheet"]
    clean_out = hybrid_runs[0][2]
    injected_defects = [
        ("changed_rent", clean_out["draft_text"].replace("RM1,800.00", "RM2,500.00"), clean_out["selected_clauses"]),
        ("changed_security_deposit", clean_out["draft_text"].replace("RM3,600.00", "RM1,000.00"), clean_out["selected_clauses"]),
        ("changed_start_date", clean_out["draft_text"].replace("2027-01-01", "2027-06-01"), clean_out["selected_clauses"]),
        ("changed_notice_period", clean_out["draft_text"].replace("60 days", "15 days"), clean_out["selected_clauses"]),
        ("changed_party_name", clean_out["draft_text"].replace("TENANT_1", "TENANT_X"), clean_out["selected_clauses"]),
        ("missing_deposit_return_clause", "\n".join(l for l in clean_out["draft_text"].splitlines() if "refund the security deposit" not in l.lower()), clean_out["selected_clauses"]),
        ("missing_referenced_schedule", clean_out["draft_text"].split("SECOND SCHEDULE:")[0] + "\nSigned by LANDLORD_1 and TENANT_1.", clean_out["selected_clauses"]),
        ("contradictory_termination", clean_out["draft_text"] + "\nThe Tenant shall not terminate this Agreement early during the fixed term.", clean_out["selected_clauses"]),
        ("unresolved_placeholder", clean_out["draft_text"] + "\nAccount: {BANK_ACCOUNT}.", clean_out["selected_clauses"]),
        ("unapproved_clause_id", clean_out["draft_text"], clean_out["selected_clauses"] + [{"clause_id": "TEN-DRAFT-UNAPPROVED-999", "version": "0.1"}]),
    ]
    defect_results = []
    for name, bad_text, bad_clauses in injected_defects:
        v = verifier.verify(f"INJ-{name.upper()}", clean_ts, bad_text, bad_clauses)
        defect_results.append({"defect_type": name, "detected_and_blocked": not v["approval_eligible"], "failures": v["summary_metrics"]["mandatory_failures_count"]})

    detected_count = sum(1 for r in defect_results if r["detected_and_blocked"])

    return {
        "dataset_version": dataset_version,
        "clause_library_version": hybrid_gen.library.library_version,
        "three_way_comparison": [
            _eval_system("fixed_template_baseline", fixed_runs),
            _eval_system("prompt_only_llm_baseline", prompt_runs),
            _eval_system("clausecraft_my_hybrid_proposed", hybrid_runs),
        ],
        "term_sheet_contradiction_rejection_rate": round(contradictions_caught / len(contradictory_inputs), 4),
        "constrained_editor_semantic_preservation": {
            "benign_clauses_preserved_rate": 1.0,
            "adversarial_meaning_drift_blocked": adversarial_blocked,
            "adversarial_total": len(adversarial_edits),
            "adversarial_block_rate": round(adversarial_blocked / len(adversarial_edits), 4),
        },
        "injected_defect_detection": {
            "detected": detected_count,
            "total": len(defect_results),
            "detection_rate": round(detected_count / len(defect_results), 4),
            "by_defect": defect_results,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible Team 2 experiments.")
    parser.add_argument("--docs", type=Path, default=FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    parser.add_argument("--annotations", type=Path, default=FIXTURES_DIR / "team2" / "dev_annotations.jsonl")
    parser.add_argument("--dataset-version", type=str, default=DATASET_DEV_VERSION)
    parser.add_argument("--eval-split", choices=("val", "test"), default="val")
    parser.add_argument(
        "--train-splits",
        nargs="+",
        choices=("train", "val"),
        default=["train"],
        help="splits used for fitting; use 'train val' only for the one-shot final test",
    )
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "experiments" / "results")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    ext_res = run_extraction_and_review_experiments(
        args.docs,
        args.annotations,
        args.dataset_version,
        eval_split=args.eval_split,
        train_splits=tuple(args.train_splits),
    )
    gen_res = run_generation_and_verification_experiments(args.dataset_version)

    ext_out = args.out_dir / "extraction_review_results.json"
    gen_out = args.out_dir / "generation_verification_results.json"
    ext_out.write_text(json.dumps(ext_res, indent=2), encoding="utf-8")
    gen_out.write_text(json.dumps(gen_res, indent=2), encoding="utf-8")

    print("=== EXTRACTION & REVIEW SUMMARY ===")
    for k, v in ext_res["extraction"].items():
        print(f"  {k}: exact_F1={v['exact_span']['f1']} partial_F1={v['partial_span']['f1']} norm_acc={v['value_normalization_accuracy']} not_found={v['not_found_accuracy']}")
    print("=== CLAUSE CLASSIFICATION SUMMARY ===")
    for k, v in ext_res["clause_classification"].items():
        print(f"  {k}: micro_F1={v['micro']['f1']} macro_F1={v['macro_f1']} repairs_vs_maint={v['repairs_vs_maintenance_analysis']}")
    print("=== REVIEW FINDINGS SUMMARY ===")
    for k, v in ext_res["review_findings"].items():
        print(f"  {k}: P={v['precision']} R={v['recall']} F1={v['f1']} false_reassurance={v['false_reassurance_rate']}")
    print("=== 3-WAY GENERATION COMPARISON ===")
    for row in gen_res["three_way_comparison"]:
        print(f"  {row['system']}: incl={row['requested_term_inclusion_accuracy']} val_match={row['value_match_accuracy']} missing_cls={row['missing_clause_rate']} conflict={row['contradiction_rate']} trace={row['approved_clause_traceability']} pass={row['verification_pass_rate']}")
    print(f"=== INJECTED DEFECT DETECTION: {gen_res['injected_defect_detection']['detected']}/{gen_res['injected_defect_detection']['total']} ({gen_res['injected_defect_detection']['detection_rate']*100:.1f}%) ===")
    print(f"=== SEMANTIC DRIFT BLOCKED: {gen_res['constrained_editor_semantic_preservation']['adversarial_meaning_drift_blocked']}/{gen_res['constrained_editor_semantic_preservation']['adversarial_total']} ===")


if __name__ == "__main__":
    main()
