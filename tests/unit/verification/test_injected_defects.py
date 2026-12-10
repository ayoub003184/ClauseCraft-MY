"""Unit & Injected-Defect Tests for Closed-Loop Verification (Member 2)."""

from __future__ import annotations

from src.common.schema_utils import validate_against_schema
from src.generation.hybrid_generator import HybridTenancyGenerator
from src.verification.verifier import ClosedLoopVerifier


def _base_term_sheet():
    return {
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


def test_clean_hybrid_generation_passes_closed_loop_verification():
    gen = HybridTenancyGenerator()
    result = gen.generate(_base_term_sheet(), contract_id="CTR-CLEAN-01")
    ver = result["verification"]
    assert validate_against_schema(ver, "verification.schema.json") == []
    assert ver["passed"] is True
    assert ver["approval_eligible"] is True
    assert ver["summary_metrics"]["value_match_rate"] == 1.0
    assert ver["summary_metrics"]["requested_term_inclusion_rate"] == 1.0
    assert ver["summary_metrics"]["approved_clause_traceability_rate"] == 1.0
    assert ver["summary_metrics"]["mandatory_failures_count"] == 0


def test_injected_defects_all_detected_and_block_approval():
    gen = HybridTenancyGenerator()
    ts = _base_term_sheet()
    clean = gen.generate(ts, contract_id="CTR-BASE-01")
    verifier = ClosedLoopVerifier(gen.extraction_pipeline, gen.library)

    # 1. Changed monthly rent amount
    d_rent = clean["draft_text"].replace("RM1,800.00", "RM2,300.00")
    r_rent = verifier.verify("CTR-DEF-RENT", ts, d_rent, clean["selected_clauses"])
    assert r_rent["approval_eligible"] is False
    assert any(m["field"] == "monthly_rent" for m in r_rent["mismatches"])

    # 2. Changed start date
    d_date = clean["draft_text"].replace("2027-01-01", "2027-05-01")
    r_date = verifier.verify("CTR-DEF-DATE", ts, d_date, clean["selected_clauses"])
    assert r_date["approval_eligible"] is False
    assert any(m["field"] == "start_date" for m in r_date["mismatches"])

    # 3. Changed notice period
    d_notice = clean["draft_text"].replace("60 days", "14 days")
    r_notice = verifier.verify("CTR-DEF-NOTICE", ts, d_notice, clean["selected_clauses"])
    assert r_notice["approval_eligible"] is False
    assert any(m["field"] == "notice_days" for m in r_notice["mismatches"])

    # 4. Changed party
    d_party = clean["draft_text"].replace("TENANT_1", "TENANT_WRONG")
    r_party = verifier.verify("CTR-DEF-PARTY", ts, d_party, clean["selected_clauses"])
    assert r_party["approval_eligible"] is False
    assert any(m["field"] == "tenant" for m in r_party["mismatches"])

    # 5. Missing required security deposit refund clause
    d_missing_dep = "\n".join(
        line for line in clean["draft_text"].splitlines() if "refund the security deposit" not in line.lower()
    )
    r_missing_dep = verifier.verify("CTR-DEF-DEP", ts, d_missing_dep, clean["selected_clauses"])
    assert r_missing_dep["approval_eligible"] is False
    assert "security_deposit_return_clause" in r_missing_dep["missing_terms"]

    # 6. Missing referenced Second Schedule
    d_no_sched = clean["draft_text"].split("SECOND SCHEDULE:")[0] + "\nSigned by LANDLORD_1 and TENANT_1."
    r_no_sched = verifier.verify("CTR-DEF-SCHED", ts, d_no_sched, clean["selected_clauses"])
    assert r_no_sched["approval_eligible"] is False
    assert len(r_no_sched["missing_schedules"]) >= 1

    # 7. Contradictory early-termination clause injected
    d_conflict = clean["draft_text"].replace(
        "6.1 Either party may terminate",
        "6.1 The Tenant shall not terminate this Agreement early during the fixed term.\n6.2 Either party may terminate",
    )
    if d_conflict == clean["draft_text"]:
        d_conflict = clean["draft_text"] + "\n99.1 The Tenant shall not terminate this Agreement early during the fixed term."
    r_conflict = verifier.verify("CTR-DEF-CONF", ts, d_conflict, clean["selected_clauses"])
    assert r_conflict["approval_eligible"] is False
    assert len(r_conflict["conflicting_clauses"]) >= 1

    # 8. Unresolved placeholder injected
    d_ph = clean["draft_text"] + "\n99.1 Bank account details: {UNFILLED_BANK_ACCOUNT}."
    r_ph = verifier.verify("CTR-DEF-PH", ts, d_ph, clean["selected_clauses"])
    assert r_ph["approval_eligible"] is False
    assert "{UNFILLED_BANK_ACCOUNT}" in r_ph["unresolved_placeholders"]

    # 9. Unapproved clause ID injected into provenance
    bad_clauses = list(clean["selected_clauses"]) + [{"clause_id": "TEN-DRAFT-UNAPPROVED-999", "version": "0.1"}]
    r_unapp = verifier.verify("CTR-DEF-UNAPP", ts, clean["draft_text"], bad_clauses)
    assert r_unapp["approval_eligible"] is False
    assert "TEN-DRAFT-UNAPPROVED-999@0.1" in r_unapp["unapproved_clauses"]

    # 10. Duplicated clause injected
    dup_clauses = list(clean["selected_clauses"]) + [clean["selected_clauses"][0]]
    r_dup = verifier.verify("CTR-DEF-DUP", ts, clean["draft_text"], dup_clauses)
    assert r_dup["approval_eligible"] is False
    assert len(r_dup["duplicate_clauses"]) >= 1
