"""Integration tests for FastAPI endpoints, OpenAPI, async jobs, webhooks, DOCX/PDF/JSON exports, and signature gate."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.webhooks import WebhookDispatcher


def _valid_term_sheet():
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


def test_full_contract_lifecycle_exports_and_signature_approval_gate():
    received_webhooks: list[tuple[str, dict]] = []
    dispatcher = WebhookDispatcher(sender=lambda url, payload: (received_webhooks.append((url, payload)), 200)[1])
    app = create_app(webhook_dispatcher=dispatcher)
    client = TestClient(app)

    # UI, health & OpenAPI
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
    openapi = client.get("/openapi.json").json()
    assert "/api/v1/contracts/generate" in openapi["paths"]
    assert "/api/v1/analyses" in openapi["paths"]

    # Validate term sheet & retrieve clauses
    val_resp = client.post("/api/v1/term-sheet/validate", json=_valid_term_sheet())
    assert val_resp.status_code == 200
    assert val_resp.json()["valid"] is True

    ret_resp = client.post(
        "/api/v1/clauses/retrieve",
        json={"query": "refund security deposit days", "topic": "SECURITY_DEPOSIT_RETURN", "perspective": "tenant"},
    )
    assert ret_resp.status_code == 200
    assert ret_resp.json()["selected"]["clause_id"] == "TEN-DEPRET-002"

    # Generate contract synchronously with webhook notification
    gen_resp = client.post(
        "/api/v1/contracts/generate",
        json={"term_sheet": _valid_term_sheet(), "webhook_url": "mock://webhook/gen"},
    )
    assert gen_resp.status_code == 200
    contract = gen_resp.json()
    cid = contract["contract_id"]
    assert contract["verification"]["passed"] is True
    assert contract["approval_eligible"] is True
    assert any(p["event"] == "contract.generated" for _, p in received_webhooks)

    # Switch review perspective to landlord
    rev_resp = client.post(f"/api/v1/contracts/{cid}/review", json={"perspective": "landlord"})
    assert rev_resp.status_code == 200
    assert rev_resp.json()["perspective"] == "landlord"

    # Unapproved contract MUST be blocked from signing handoff (HTTP 409)
    blocked_handoff = client.post(f"/api/v1/contracts/{cid}/handoff-signature", json={"provider": "mock_esign_my"})
    assert blocked_handoff.status_code == 409

    # Approve contract explicitly with human reviewer ID
    app_resp = client.post(f"/api/v1/contracts/{cid}/approve", json={"reviewer_id": "REV-HUMAN-01", "notes": "Checked"})
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "approved"

    # Signing handoff now succeeds!
    ok_handoff = client.post(f"/api/v1/contracts/{cid}/handoff-signature", json={"provider": "mock_esign_my"})
    assert ok_handoff.status_code == 200
    assert ok_handoff.json()["envelope_id"].startswith("ENV-")

    # Exports: DOCX, PDF, JSON, Review Report Markdown
    docx_resp = client.get(f"/api/v1/contracts/{cid}/export?format=docx")
    assert docx_resp.status_code == 200
    assert docx_resp.content[:2] == b"PK"  # valid DOCX ZIP archive

    pdf_resp = client.get(f"/api/v1/contracts/{cid}/export?format=pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    json_resp = client.get(f"/api/v1/contracts/{cid}/export?format=json")
    assert json_resp.status_code == 200
    assert json_resp.json()["approved"] is True

    md_resp = client.get(f"/api/v1/contracts/{cid}/export?format=report")
    assert md_resp.status_code == 200
    assert "Closed-Loop Verification" in md_resp.text

    # Upload exported DOCX back into /api/v1/analyses/upload for full round-trip review!
    upload_resp = client.post(
        "/api/v1/analyses/upload",
        files={"file": ("draft.docx", docx_resp.content, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        data={"perspective": "tenant"},
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["extraction"]["fields"]["MONTHLY_RENT"]["value"] == 1800.0


def test_async_jobs_webhooks_and_playbooks_api():
    events: list[dict] = []
    dispatcher = WebhookDispatcher(sender=lambda url, payload: (events.append(payload), 200)[1])
    app = create_app(webhook_dispatcher=dispatcher)
    client = TestClient(app)

    # Async generation job
    async_gen = client.post(
        "/api/v1/contracts/generate",
        json={"term_sheet": _valid_term_sheet(), "async_mode": True, "webhook_url": "mock://cb"},
    )
    assert async_gen.status_code == 202
    job_id = async_gen.json()["job_id"]
    job_state = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_state["status"] == "completed"
    assert any(e["event"] == "contract.generated" for e in events)

    # Async analysis job
    sample_text = (
        "TENANCY AGREEMENT\n\nMade on 2026-01-01 between LANDLORD_1 (the \"Landlord\") and TENANT_1 (the \"Tenant\") "
        "for No. 1 Jalan Ampang, Kuala Lumpur.\n\n1. RENT\n1.1 Monthly rent is RM2,000.00 on the 1st day of each month."
    )
    async_an = client.post(
        "/api/v1/analyses",
        json={"text": sample_text, "perspective": "landlord", "async_mode": True, "webhook_url": "mock://cb"},
    )
    assert async_an.status_code == 202
    aid = async_an.json()["analysis_id"]
    findings_resp = client.get(f"/api/v1/analyses/{aid}/findings")
    assert findings_resp.status_code == 200
    assert any(f["topic"] == "MISSING_SECURITY_DEPOSIT" for f in findings_resp.json()["findings"])

    # Playbooks list & audit log
    pbs = client.get("/api/v1/playbooks").json()
    assert "tenant" in pbs and "landlord" in pbs
    audit = client.get("/api/v1/audit-log").json()
    assert len(audit["entries"]) >= 2
