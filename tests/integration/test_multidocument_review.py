"""Regression coverage for profile routing, upload failures and source evidence."""

import io
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.common.document_builder import text_to_document_record
from src.common.schema_utils import assert_valid_schema
from src.review.document_profiles import detect_document_type, review_profile

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app())


@pytest.mark.parametrize("kind,title,body", [
    ("residential_tenancy", "RESIDENTIAL TENANCY AGREEMENT", "The Tenant pays monthly rent to the Landlord for the apartment."),
    ("commercial_tenancy", "COMMERCIAL LEASE AGREEMENT", "The Tenant rents commercial premises from the Landlord for retail business use."),
    ("employment", "EMPLOYMENT CONTRACT", "The Employer pays the Employee a monthly salary of RM5,000."),
    ("service", "SERVICES AGREEMENT", "The Service Provider delivers a website to the Client for fees of RM8,000."),
    ("supplier", "SUPPLY AGREEMENT", "The Supplier delivers goods matching specifications to the Buyer."),
    ("nda", "NON-DISCLOSURE AGREEMENT", "The Receiving Party keeps Confidential Information from the Disclosing Party confidential."),
    ("sale_purchase", "SALE AND PURCHASE AGREEMENT", "The Seller transfers the assets to the Buyer for a purchase price of RM100,000."),
])
def test_routes_each_type_without_residential_flags(client, kind, title, body):
    text = f"{title}\n\n{body}\nEither party may terminate with 30 days written notice."
    response = client.post("/api/v1/analyses", json={"text": text, "perspective": "neutral"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["document_type"] == kind
    assert_valid_schema(result["document"], "document.schema.json")
    assert_valid_schema(result["extraction"], "extraction_output.schema.json")
    if kind != "residential_tenancy":
        assert not any(f["playbook_rule_id"].startswith("PB-TENANT") for f in result["findings"])
        assert result["review_method"] == "experimental_rules_v1"
        assert any(f["category"] == "green" and f["topic"] == "MUTUAL_NOTICE" for f in result["findings"])
    for finding in result["findings"]:
        ev = finding["evidence"]
        if ev:
            assert result["document"]["clean_text"][ev["start_char"]:ev["end_char"]] == ev["source_text"]


def test_detection_unknown_ambiguous_and_override(client):
    assert detect_document_type("Meeting minutes\nA discussion will take place next week.")["document_type"] == "general"
    assert detect_document_type("Agreement\nThe employee and employer discuss salary. The supplier and buyer discuss goods.")["document_type"] == "general"
    # Confidentiality clauses do not override the actual employment title.
    text = "EMPLOYMENT CONTRACT\nThe employee and employer agree the salary.\nThe Receiving Party and Disclosing Party shall sign a non-disclosure agreement for confidential information."
    assert detect_document_type(text)["document_type"] == "employment"
    response = client.post("/api/v1/analyses", json={"text": text, "document_type": "nda", "perspective": "receiving_party"}).json()
    assert response["document_type"] == "nda"
    assert response["type_detection"]["needs_confirmation"]
    assert response["perspective"] == "receiving_party"
    invalid = client.post("/api/v1/analyses", json={"text": text, "document_type": "made_up"})
    assert invalid.status_code == 422


def test_headings_negation_and_missing_are_not_positive_findings():
    text = "SERVICES AGREEMENT\nLIABILITY\nThe provider does not have unlimited liability.\nAmendments shall not require written consent of both parties.\nTERMINATION"
    doc = text_to_document_record(text)
    extraction, findings, _ = review_profile(doc, "service", "client", "A-TEST")
    assert extraction["fields"]["TERMINATION"]["status"] == "not_found"
    assert not any(f["category"] in ("green", "amber") for f in findings)
    assert all(f["evidence"] is None for f in findings if f["status"] == "not_found")


def test_explicit_risk_and_positive_nda_exclusion():
    text = "NON-DISCLOSURE AGREEMENT\nThe receiving party has unlimited liability for all losses.\nConfidential information excludes material in the public domain."
    _, findings, _ = review_profile(text_to_document_record(text), "nda", "receiving_party", "A-TEST")
    assert any(f["category"] == "amber" and f["topic"] == "UNLIMITED_LIABILITY" for f in findings)
    assert any(f["category"] == "green" and f["topic"] == "INFORMATION_EXCLUSIONS" for f in findings)


def test_compact_terms_and_role_questions(client):
    text = "Employment agreement\nSalary: RM5,000\nProbation: 3 months\nThe employee may resign."
    reviews = [client.post("/api/v1/analyses", json={"text": text, "perspective": role}).json()
               for role in ("employee", "employer")]
    for review in reviews:
        assert review["extraction"]["fields"]["SALARY"]["value"] == "Salary: RM5,000"
    discussions = [next(f for f in review["findings"] if f["topic"] == "PROBATION") for review in reviews]
    assert discussions[0]["evidence"] == discussions[1]["evidence"]
    assert discussions[0]["discussion_guidance"] != discussions[1]["discussion_guidance"]


def test_mixed_pdf_with_blank_cover_and_scanned_page(client):
    import pymupdf
    from scripts.extract_pdf import setup_ocr
    try:
        setup_ocr()
    except SystemExit:
        pytest.skip("OCR unavailable")
    with pymupdf.open() as pdf, pymupdf.open(ROOT / "tests/fixtures/pdf/02_scanned.pdf") as scan:
        pdf.new_page()
        pdf.new_page().insert_text((40, 60), "COMMERCIAL TENANCY AGREEMENT\nThe tenant pays service charges of RM400.")
        pdf.insert_pdf(scan)
        raw = pdf.tobytes()
    response = client.post("/api/v1/analyses/upload", files={"file": ("mixed.pdf", raw)})
    assert response.status_code == 200
    data = response.json()
    assert data["document_type"] == "commercial_tenancy"
    assert data["processing"]["ocr_pages"][0]["page_number"] == 3
    assert data["extraction"]["fields"]["SERVICE_CHARGES"]["evidence"]["page_number"] == 2


def test_pdf_upload_preserves_page_evidence(client):
    import pymupdf
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40,60), "EMPLOYMENT CONTRACT\nBetween Example Employer and Example Employee.\nThe employment starts on 1 January 2027.")
        pdf.new_page().insert_text((40,60), "Monthly salary is RM5,000.\nEither party may terminate with 30 days written notice.")
        raw = pdf.tobytes()
    result = client.post("/api/v1/analyses/upload", files={"file": ("work.pdf", raw, "application/pdf")}).json()
    assert result["document_type"] == "employment"
    assert result["document"]["file_type"] == "pdf"
    assert result["processing"]["page_count"] == 2
    assert result["processing"]["ocr_used"] is False
    assert result["extraction"]["fields"]["SALARY"]["evidence"]["page_number"] == 2
    assert_valid_schema(result["document"], "document.schema.json")
    for f in result["findings"]:
        if f["evidence"]:
            ev = f["evidence"]
            assert result["document"]["clean_text"][ev["start_char"]:ev["end_char"]] == ev["source_text"]


def test_actual_scanned_pdf_ocr(client):
    from scripts.extract_pdf import setup_ocr
    try:
        setup_ocr()
    except SystemExit:
        pytest.skip("Tesseract not installed; CI installs it")
    raw = (ROOT / "tests/fixtures/pdf/02_scanned.pdf").read_bytes()
    response = client.post("/api/v1/analyses/upload", files={"file": ("scan.pdf", raw, "application/pdf")})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["processing"]["ocr_used"] is True
    assert result["processing"]["ocr_pages"]
    assert len(result["document"]["clean_text"]) > 50
    assert_valid_schema(result["document"], "document.schema.json")


def test_docx_table_terms_are_included(client):
    doc = Document()
    doc.add_paragraph("EMPLOYMENT CONTRACT")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0,0).text = "Monthly salary"
    table.cell(0,1).text = "RM5,000 paid by the Employer to the Employee"
    doc.add_paragraph("Either party may terminate with 30 days written notice.")
    buffer = io.BytesIO(); doc.save(buffer)
    response = client.post("/api/v1/analyses/upload", files={"file": ("work.docx", buffer.getvalue())})
    assert response.status_code == 200
    data = response.json()
    assert "RM5,000" in data["extraction"]["fields"]["SALARY"]["value"]
    assert data["document"]["tables"]


@pytest.mark.parametrize("filename,content,expected", [
    ("bad.pdf", b"not a PDF", 400), ("bad.docx", b"not a DOCX", 400),
    ("script.exe", b"not supported", 415), ("empty.txt", b"hello", 400),
    ("large.txt", b"x" * (20*1024*1024 + 1), 413),
])
def test_upload_validation(client, filename, content, expected):
    response = client.post("/api/v1/analyses/upload", files={"file": (filename, content)})
    assert response.status_code == expected
    assert response.json()["detail"]


def test_password_protected_and_ocr_unavailable(client, monkeypatch):
    raw = (ROOT / "tests/fixtures/pdf/05_password.pdf").read_bytes()
    response = client.post("/api/v1/analyses/upload", files={"file": ("locked.pdf", raw)})
    assert response.status_code == 400
    assert "Password" in response.json()["detail"]
    def unavailable():
        raise SystemExit("missing OCR")
    monkeypatch.setattr("scripts.extract_pdf.setup_ocr", unavailable)
    raw = (ROOT / "tests/fixtures/pdf/02_scanned.pdf").read_bytes()
    response = client.post("/api/v1/analyses/upload", files={"file": ("scan.pdf", raw)})
    assert response.status_code == 503


def test_async_profile_propagation_and_unknown_fallback(client):
    response = client.post("/api/v1/analyses", json={"text": "A record of a project meeting between two teams about a possible future collaboration.", "document_type":"nda", "perspective":"receiving_party", "async_mode":True})
    assert response.status_code == 202
    job = client.get(f"/api/v1/jobs/{response.json()['job_id']}").json()
    assert job["status"] == "completed"
    data = client.get(f"/api/v1/analyses/{response.json()['analysis_id']}").json()
    assert data["document_type"] == "nda" and data["perspective"] == "receiving_party"
    general = client.post("/api/v1/analyses", json={"text":"A project meeting will be arranged after the holiday to discuss possible future collaboration."}).json()
    assert general["document_type"] == "general"
    assert not any(f["category"] == "grey" for f in general["findings"])
    assert general["summary"]["summary_text"]
