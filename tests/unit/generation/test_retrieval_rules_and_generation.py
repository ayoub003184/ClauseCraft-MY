"""Unit tests for Member 2: Term-sheet validation, approved clause library, retrieval, rules, and constrained editing."""

from __future__ import annotations

from src.generation.constrained_editor import ConstrainedLLMEditor
from src.generation.fixed_template import FixedTemplateGenerator
from src.generation.prompt_only_llm import PromptOnlyLLMGenerator
from src.retrieval.clause_library import ApprovedClauseLibrary
from src.retrieval.retriever import SemanticClauseRetriever
from src.rules.rule_engine import ContractRuleEngine
from src.rules.term_sheet import validate_term_sheet


def _sample_term_sheet(**overrides):
    base = {
        "agreement_type": "residential_tenancy",
        "jurisdiction": "Malaysia",
        "perspective": "tenant",
        "landlord": "LANDLORD_1",
        "tenant": "TENANT_1",
        "property": "Unit 12-03, Residensi Damai, Kuala Lumpur",
        "start_date": "2027-01-01",
        "duration_months": 12,
        "monthly_rent": 1800,
        "currency": "MYR",
        "security_deposit": 3600,
        "utility_deposit": 900,
        "deposit_return_days": 30,
        "payment_day": 1,
        "renewal": True,
        "early_termination": True,
        "notice_days": 60,
        "major_repairs": "landlord",
        "minor_repairs": "tenant",
        "subletting_allowed": False,
        "pets_allowed": False,
        "furnished": True,
        "inventory_items": [{"item": "Air Conditioner", "quantity": 2, "condition": "Working"}],
    }
    base.update(overrides)
    return base


def test_term_sheet_validation_followups_and_contradictions():
    # Valid complete term sheet
    ok = validate_term_sheet(_sample_term_sheet())
    assert ok.valid is True
    assert ok.normalized_term_sheet["end_date"] == "2027-12-31"

    # Missing required & optional fields trigger targeted follow-up questions
    partial = _sample_term_sheet()
    del partial["monthly_rent"]
    partial["early_termination"] = None
    res_missing = validate_term_sheet(partial)
    assert res_missing.valid is False
    assert "monthly_rent" in res_missing.missing_required
    q_fields = {q["field"] for q in res_missing.follow_up_questions}
    assert {"monthly_rent", "early_termination"} <= q_fields

    # Contradictory user choices rejected BEFORE generation
    bad_pets = validate_term_sheet(_sample_term_sheet(pets_allowed=False, pet_deposit=500))
    assert bad_pets.valid is False
    assert any(c["code"] == "PETS_PROHIBITED_WITH_PET_DEPOSIT" for c in bad_pets.contradictions)

    bad_dates = validate_term_sheet(_sample_term_sheet(start_date="2027-01-01", duration_months=12, end_date="2027-06-30"))
    assert bad_dates.valid is False
    assert any(c["code"] == "DURATION_END_DATE_MISMATCH" for c in bad_dates.contradictions)

    bad_renewal = validate_term_sheet(_sample_term_sheet(renewal=False, renewal_term_months=12))
    assert bad_renewal.valid is False
    assert any(c["code"] == "RENEWAL_DISABLED_WITH_RENEWAL_TERM" for c in bad_renewal.contradictions)


def test_clause_library_and_semantic_retriever_guards():
    lib = ApprovedClauseLibrary()
    retriever = SemanticClauseRetriever(lib)

    # Strictly blocks unapproved 'draft' clause and wrong-jurisdiction 'United States' clause
    for query in [
        "evict tenant immediately without notice early termination",
        "governing law state of california united states",
        "how to refund security deposit with receipts after handover",
        "unusual request: air conditioner chemical wash servicing minor upkeep",
    ]:
        res = retriever.retrieve(query=query, jurisdiction="Malaysia", agreement_type="residential_tenancy", top_k=5)
        for cand in res["candidates"]:
            assert cand["approval_status"] == "approved"
            assert cand["clause_id"] != "TEN-DRAFT-UNAPPROVED-999"
            assert cand["clause_id"] != "US-LEASE-WRONGJUR-999"

    # Tenant perspective retrieves tenant-oriented deposit return position + balanced alternative
    dep_ret = retriever.retrieve(
        query="refund security deposit with receipts after handover",
        topic="SECURITY_DEPOSIT_RETURN",
        perspective="tenant",
        top_k=3,
    )
    assert dep_ret["selected"]["clause_id"] == "TEN-DEPRET-002"
    assert len(dep_ret["alternatives"]) >= 1
    assert dep_ret["alternatives"][0]["clause_id"] == "TEN-DEPRET-001"


def test_rule_engine_dependencies_numbering_and_audit():
    engine = ContractRuleEngine()
    assembled = engine.assemble(_sample_term_sheet())
    topics = [c["topic"] for c in assembled["selected_clauses"]]
    # Dependencies automatically applied
    assert "SECURITY_DEPOSIT" in topics
    assert "SECURITY_DEPOSIT_RETURN" in topics
    assert "EARLY_TERMINATION" in topics
    assert "NO_EARLY_TERMINATION" not in topics
    assert "NOTICE" in topics
    assert "INVENTORY" in topics
    assert "First Schedule" in assembled["attached_schedules"]
    assert "Second Schedule" in assembled["attached_schedules"]
    assert assembled["conflicts"] == []
    assert assembled["unresolved_placeholders"] == []
    assert assembled["missing_schedules"] == []
    assert len(assembled["triggered_rules"]) >= 15


def test_constrained_llm_editor_accepts_grammar_and_rejects_meaning_changes():
    # Safe grammar/terminology polish is accepted with visible redline
    safe_editor = ConstrainedLLMEditor()
    ok = safe_editor.edit_clause(
        clause_id="TEN-SUBLET-001",
        approved_text="The Tenant shall not sublet the Property or any part thereof without prior written consent.",
    )
    assert ok["decision"] == "accepted"
    assert ok["semantic_check"]["preserved"] is True
    assert ok["redline"]["has_changes"] is True
    assert "of the Property" in ok["final_text"]

    # Adversarial edit 1: modal change ("shall not" -> "may") MUST be rejected and reverted
    modal_attacker = ConstrainedLLMEditor(editor_fn=lambda s: s.replace("shall not", "may"))
    res_modal = modal_attacker.edit_clause(
        clause_id="TEN-SUBLET-001",
        approved_text="The Tenant shall not sublet the Property without consent.",
    )
    assert res_modal["decision"] == "rejected_reverted"
    assert res_modal["escalated_for_human_review"] is True
    assert res_modal["final_text"] == res_modal["original_text"]
    violation_types = {v["type"] for v in res_modal["semantic_check"]["violations"]}
    assert "MODAL_VERB_CHANGE" in violation_types
    assert "NEGATION_CHANGE" in violation_types

    # Adversarial edit 2: dropping protected monetary value MUST be rejected and reverted
    money_attacker = ConstrainedLLMEditor(editor_fn=lambda s: s.replace("__PROTECTED_001__", "RM9,999.00"))
    res_money = money_attacker.edit_clause(
        clause_id="TEN-RENT-001",
        approved_text="The Tenant shall pay a monthly rental of RM1,800.00 on the 1st day of each month.",
    )
    assert res_money["decision"] == "rejected_reverted"
    assert res_money["final_text"] == res_money["original_text"]

    # Adversarial edit 3: removing exception ("fair wear and tear") MUST be rejected
    exc_attacker = ConstrainedLLMEditor(editor_fn=lambda s: s.replace(", excluding fair wear and tear", ""))
    res_exc = exc_attacker.edit_clause(
        clause_id="TEN-DAMAGE-001",
        approved_text="The Tenant shall compensate the Landlord for damage, excluding fair wear and tear.",
    )
    assert res_exc["decision"] == "rejected_reverted"
    assert any(v["type"] == "EXCEPTION_CHANGE" for v in res_exc["semantic_check"]["violations"])


def test_generation_baselines_reproducibility():
    ts = _sample_term_sheet()
    fixed = FixedTemplateGenerator().generate(ts)
    assert "RM1,800.00" in fixed["draft_text"]
    assert fixed["selected_clauses"] == []

    p1 = PromptOnlyLLMGenerator(seed=42).generate(ts)
    p2 = PromptOnlyLLMGenerator(seed=42).generate(ts)
    assert p1["draft_text"] == p2["draft_text"]
    assert p1["prompt"]["prompt_version"] == "prompt-only-v1.0"
