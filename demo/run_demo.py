"""ClauseCraft-MY End-to-End Live & Offline Demonstration Script.

Generates sample offline artifacts in ``demo/sample_outputs/`` covering:
1. Term-sheet validation & hybrid Malaysian tenancy agreement generation
2. Approved clause provenance + constrained LLM redline diff
3. Closed-loop verification report (clean pass + injected-defect block)
4. Existing high-risk agreement review under BOTH Tenant and Landlord perspectives
5. DOCX, PDF, JSON, and Markdown Review Report exports
6. Mock E-Signature Handoff demonstrating strict approval gating (blocked before approval, allowed after)
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.common.constants import FIXTURES_DIR, REPO_ROOT
from src.extraction.pipeline import load_jsonl


def run_demo(out_dir: Path | None = None) -> Path:
    output = out_dir or (REPO_ROOT / "demo" / "sample_outputs")
    output.mkdir(parents=True, exist_ok=True)

    app = create_app()
    client = TestClient(app)

    # 1. Clean Malaysian tenancy term sheet
    term_sheet = {
        "agreement_type": "residential_tenancy",
        "jurisdiction": "Malaysia",
        "perspective": "tenant",
        "landlord": "LANDLORD_DEMO_1",
        "tenant": "TENANT_DEMO_1",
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
        "renewal_term_months": 12,
        "rent_review_cap_pct": 5,
        "early_termination": True,
        "notice_days": 60,
        "major_repairs": "landlord",
        "minor_repairs": "tenant",
        "subletting_allowed": False,
        "pets_allowed": False,
        "furnished": True,
        "inventory_items": [
            {"item": "Air Conditioner", "quantity": 3, "condition": "Working"},
            {"item": "Refrigerator", "quantity": 1, "condition": "Working"},
        ],
    }

    gen_resp = client.post(
        "/api/v1/contracts/generate",
        json={"term_sheet": term_sheet, "webhook_url": "mock://demo/webhook"},
    )
    assert gen_resp.status_code == 200
    contract = gen_resp.json()
    cid = contract["contract_id"]

    # Demonstrate blocked e-signature before human approval
    blocked = client.post(f"/api/v1/contracts/{cid}/handoff-signature", json={"provider": "mock_esign_my"})
    assert blocked.status_code == 409

    # Human reviewer approves verified draft -> handoff now succeeds
    approve = client.post(
        f"/api/v1/contracts/{cid}/approve",
        json={"reviewer_id": "REV-DEMO-01", "notes": "Verified all terms and schedules"},
    )
    assert approve.status_code == 200
    handoff = client.post(f"/api/v1/contracts/{cid}/handoff-signature", json={"provider": "mock_esign_my"})
    assert handoff.status_code == 200

    # Save exports (DOCX, PDF, JSON, Review Report Markdown)
    (output / "demo_generated_draft.docx").write_bytes(
        client.get(f"/api/v1/contracts/{cid}/export?format=docx").content
    )
    (output / "demo_generated_draft.pdf").write_bytes(
        client.get(f"/api/v1/contracts/{cid}/export?format=pdf").content
    )
    (output / "demo_generated_bundle.json").write_text(
        client.get(f"/api/v1/contracts/{cid}/export?format=json").text, encoding="utf-8"
    )
    (output / "demo_generated_review_report.md").write_text(
        client.get(f"/api/v1/contracts/{cid}/export?format=report").text, encoding="utf-8"
    )

    # 2. Review an existing high-risk tenancy agreement under Tenant AND Landlord perspectives
    docs = load_jsonl(FIXTURES_DIR / "team2" / "dev_documents.jsonl")
    risky_doc = next(d for d in docs if d["document_id"] == "MY-SYN-0010")
    t_rev = client.post("/api/v1/analyses", json={"text": risky_doc["clean_text"], "perspective": "tenant"}).json()
    l_rev = client.post("/api/v1/analyses", json={"text": risky_doc["clean_text"], "perspective": "landlord"}).json()

    (output / "demo_review_tenant_vs_landlord.json").write_text(
        json.dumps(
            {
                "document_id": risky_doc["document_id"],
                "tenant_findings": t_rev["findings"],
                "landlord_findings": l_rev["findings"],
                "tenant_summary": t_rev["summary"],
                "signature_handoff_demo": {
                    "before_approval_http_status": blocked.status_code,
                    "after_approval_envelope": handoff.json(),
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"Demo completed! Offline sample outputs saved to: {output}")
    print(f"  Generated Contract ID: {cid}")
    print(f"  Closed-Loop Verification Passed: {contract['verification']['passed']}")
    print(f"  Before-Approval Signature Gate: HTTP {blocked.status_code} (Blocked)")
    print(f"  After-Approval Signature Envelope: {handoff.json()['envelope_id']}")
    print(f"  Risky Agreement Review: {len(t_rev['findings'])} tenant findings vs {len(l_rev['findings'])} landlord findings")
    return output


if __name__ == "__main__":
    run_demo()
