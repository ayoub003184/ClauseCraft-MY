"""End-to-end regression tests ensuring reproducibility, safety boundaries, and zero silent regressions."""

from __future__ import annotations

from src.common.constants import PROHIBITED_LEGAL_CLAIMS
from src.generation.hybrid_generator import HybridTenancyGenerator


def test_deterministic_generation_and_safety_boundaries():
    ts = {
        "agreement_type": "residential_tenancy",
        "jurisdiction": "Malaysia",
        "perspective": "landlord",
        "effective_date": "2026-12-10",
        "landlord": "LANDLORD_REG_1",
        "tenant": "TENANT_REG_1",
        "property": "No. 18 Jalan Telawi, Bangsar, Kuala Lumpur",
        "start_date": "2027-02-01",
        "duration_months": 24,
        "monthly_rent": 3500,
        "currency": "MYR",
        "security_deposit": 7000,
        "utility_deposit": 1750,
        "deposit_return_days": 30,
        "payment_day": 5,
        "late_payment_rate_pct": 8,
        "renewal": True,
        "renewal_term_months": 12,
        "rent_review_cap_pct": 5,
        "early_termination": False,
        "notice_days": 60,
        "major_repairs": "landlord",
        "minor_repairs": "tenant",
        "subletting_allowed": False,
        "pets_allowed": False,
        "furnished": True,
        "inventory_items": [{"item": "Built-in Wardrobe", "quantity": 3, "condition": "New"}],
    }
    gen = HybridTenancyGenerator()
    r1 = gen.generate(ts, contract_id="CTR-REG-01")
    r2 = gen.generate(ts, contract_id="CTR-REG-01")

    assert r1["draft_text"] == r2["draft_text"]
    assert r1["verification"]["passed"] is True
    assert r1["verification"]["summary_metrics"]["value_match_rate"] == 1.0
    assert r1["verification"]["summary_metrics"]["approved_clause_traceability_rate"] == 1.0

    # Verify zero prohibited legal-advice claims anywhere in findings
    for f in r1["findings"]:
        blob = f"{f['finding']} {f['discussion_guidance']} {f['reason']}".lower()
        for banned in PROHIBITED_LEGAL_CLAIMS:
            assert banned not in blob
