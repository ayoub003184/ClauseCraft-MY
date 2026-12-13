"""ClauseCraft-MY FastAPI Model-Service API with OpenAPI docs, Async Jobs, Webhooks, Exports, and E-Signature Guard."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from src.api.webhooks import WebhookDispatcher
from src.api.document_upload import MAX_UPLOAD_BYTES, MAX_TEXT_CHARS, read_upload
from src.common.document_builder import text_to_document_record
from src.review.document_profiles import (
    DocumentType, ReviewPerspective, PROFILES, detect_document_type, profile_catalog, review_profile,
)
from src.common.constants import LEGAL_DISCLAIMER, REPO_ROOT
from src.export.exporter import (
    export_docx_bytes,
    export_pdf_bytes,
    export_review_report_markdown,
    export_structured_json,
)
from src.extraction.pipeline import ExtractionPipeline
from src.generation.hybrid_generator import HybridTenancyGenerator
from src.retrieval.clause_library import ApprovedClauseLibrary
from src.retrieval.retriever import SemanticClauseRetriever
from src.review.playbook_engine import PlaybookEngine
from src.review.summarizer import PartySpecificSummarizer
from src.rules.term_sheet import validate_term_sheet


class AnalysisRequest(BaseModel):
    text: str = Field(..., min_length=20, max_length=MAX_TEXT_CHARS, description="Agreement text to extract and review.")
    perspective: ReviewPerspective = "tenant"
    document_type: DocumentType = "auto"
    source_filename: str = "uploaded_agreement.txt"
    async_mode: bool = False
    webhook_url: str | None = None


class GenerateContractRequest(BaseModel):
    term_sheet: dict[str, Any]
    enable_constrained_editing: bool = True
    async_mode: bool = False
    webhook_url: str | None = None


class ReviewContractRequest(BaseModel):
    perspective: Literal["tenant", "landlord"] = "tenant"


class ApproveContractRequest(BaseModel):
    reviewer_id: str = Field(..., min_length=2)
    notes: str = ""


class SignatureHandoffRequest(BaseModel):
    provider: str = "mock_esign_my"
    recipient_roles: list[str] = Field(default_factory=lambda: ["landlord", "tenant"])


class RetrieveClausesRequest(BaseModel):
    query: str
    agreement_type: str = "residential_tenancy"
    jurisdiction: str = "Malaysia"
    topic: str | None = None
    perspective: Literal["tenant", "landlord", "balanced"] = "balanced"
    top_k: int = 3


class PlaybookPayload(BaseModel):
    playbook_id: str
    playbook_version: str
    perspective: Literal["tenant", "landlord"]
    jurisdiction: str = "Malaysia"
    agreement_type: str = "residential_tenancy"
    disclaimer: str = LEGAL_DISCLAIMER
    rules: list[dict[str, Any]]


def create_app(webhook_dispatcher: WebhookDispatcher | None = None) -> FastAPI:
    app = FastAPI(
        title="ClauseCraft-MY API",
        version="1.1.0",
        description=(
            "Controlled Malaysian residential tenancy generation, closed-loop verification, "
            "and multi-document review with automatic PDF OCR. "
            + LEGAL_DISCLAIMER
        ),
    )

    library = ApprovedClauseLibrary()
    retriever = SemanticClauseRetriever(library)
    extraction_pipeline = ExtractionPipeline()
    playbook_engine = PlaybookEngine()
    summarizer = PartySpecificSummarizer()
    generator = HybridTenancyGenerator(
        library=library,
        retriever=retriever,
        extraction_pipeline=extraction_pipeline,
        playbook_engine=playbook_engine,
    )
    webhooks = webhook_dispatcher or WebhookDispatcher()

    # In-memory state stores for API demonstration & tests
    analyses_store: dict[str, dict[str, Any]] = {}
    contracts_store: dict[str, dict[str, Any]] = {}
    jobs_store: dict[str, dict[str, Any]] = {}
    audit_log: list[dict[str, Any]] = []

    def _audit(event: str, resource_id: str, metadata: dict[str, Any] | None = None) -> None:
        # Privacy-safe audit entry: never store raw document text or personal identifiers
        audit_log.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "resource_id": resource_id,
                "metadata": metadata or {},
            }
        )

    def _run_analysis(analysis_id: str, text: str, perspective: str, filename: str,
                      document_type: str = "auto", document: dict | None = None,
                      processing: dict | None = None) -> dict[str, Any]:
        doc_id = f"MY-UPL-{int(analysis_id[2:], 16):010d}"
        doc = document if document is not None else text_to_document_record(
            text, document_id=doc_id, source_id="SRC-UPLOAD", source_filename=filename,
            jurisdiction="unknown", file_type="txt",
        )
        if len(doc["clean_text"].strip()) < 20:
            raise HTTPException(400, "Enter at least 20 characters of agreement text.")
        detection = detect_document_type(doc["clean_text"], document_type)
        selected_type = detection["document_type"]
        if perspective not in PROFILES[selected_type]["roles"]:
            perspective = "neutral"
        if selected_type == "residential_tenancy":
            extraction = extraction_pipeline.extract_document(doc)
            findings = []
            for role in (["tenant", "landlord"] if perspective == "neutral" else [perspective]):
                findings.extend(playbook_engine.review(doc, extraction, perspective=role, analysis_id=analysis_id))
            for index, finding in enumerate(findings, 1):
                finding["finding_id"] = f"F-{index:04d}"
            summary = summarizer.summarize(doc, extraction, perspective=perspective, findings=findings)
            summary["limitations"] = ["Residential review uses the Malaysian tenancy playbook. Confirm jurisdiction and source text."]
        else:
            extraction, findings, summary = review_profile(doc, selected_type, perspective, analysis_id)
        record = {
            "analysis_id": analysis_id,
            "status": "completed",
            "perspective": perspective,
            "document_type": selected_type,
            "type_detection": detection,
            "review_method": "tenancy_playbook" if selected_type == "residential_tenancy" else "experimental_rules_v1",
            "processing": processing or {"ocr_used": False, "page_count": doc["page_count"], "warnings": []},
            "document_id": doc["document_id"],
            "source_filename": filename,
            "disclaimer": LEGAL_DISCLAIMER,
            "document": doc,
            "extraction": extraction,
            "findings": findings,
            "summary": summary,
        }
        analyses_store[analysis_id] = record
        _audit("analysis.completed", analysis_id, {"perspective": perspective, "findings_count": len(findings)})
        return record

    def _run_analysis_job(job_id: str, analysis_id: str, req: AnalysisRequest) -> None:
        jobs_store[job_id]["status"] = "running"
        try:
            _run_analysis(analysis_id, req.text, req.perspective, req.source_filename, req.document_type)
            jobs_store[job_id]["status"] = "completed"
            jobs_store[job_id]["resource_id"] = analysis_id
            if req.webhook_url:
                webhooks.dispatch(req.webhook_url, "analysis.completed", job_id, analysis_id, "completed")
        except Exception as exc:
            jobs_store[job_id]["status"] = "failed"
            jobs_store[job_id]["error"] = str(exc)
            if req.webhook_url:
                webhooks.dispatch(
                    req.webhook_url, "analysis.failed", job_id, analysis_id, "failed", {"error": str(exc)}
                )

    def _run_generation_job(job_id: str, contract_id: str, req: GenerateContractRequest) -> None:
        jobs_store[job_id]["status"] = "running"
        try:
            result = generator.generate(
                term_sheet=req.term_sheet,
                contract_id=contract_id,
                enable_constrained_editing=req.enable_constrained_editing,
            )
            contracts_store[contract_id] = result
            if result["status"] == "validation_failed":
                jobs_store[job_id]["status"] = "failed"
                jobs_store[job_id]["error"] = "Term sheet validation failed"
                if req.webhook_url:
                    webhooks.dispatch(
                        req.webhook_url, "contract.generation_failed", job_id, contract_id, "failed",
                        {"validation": result["validation"]},
                    )
            else:
                jobs_store[job_id]["status"] = "completed"
                jobs_store[job_id]["resource_id"] = contract_id
                _audit(
                    "contract.generated",
                    contract_id,
                    {"approval_eligible": result["approval_eligible"], "clauses": len(result["selected_clauses"])},
                )
                if req.webhook_url:
                    webhooks.dispatch(
                        req.webhook_url, "contract.generated", job_id, contract_id, "completed",
                        {"approval_eligible": result["approval_eligible"]},
                    )
        except Exception as exc:
            jobs_store[job_id]["status"] = "failed"
            jobs_store[job_id]["error"] = str(exc)
            if req.webhook_url:
                webhooks.dispatch(
                    req.webhook_url, "contract.generation_failed", job_id, contract_id, "failed", {"error": str(exc)}
                )

    # Expose internals for integration testing
    app.state.webhooks = webhooks
    app.state.contracts_store = contracts_store
    app.state.analyses_store = analyses_store
    app.state.jobs_store = jobs_store

    app.mount("/ui-assets", StaticFiles(directory=REPO_ROOT / "src" / "ui"), name="ui-assets")

    @app.get("/api/v1/document-types")
    def document_types() -> dict[str, Any]:
        return {"profiles": profile_catalog(), "upload_formats": ["pdf", "docx", "txt"],
                "max_upload_mb": 20, "max_pdf_pages": 100, "ocr_language": "eng"}

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def serve_ui() -> HTMLResponse:
        ui_path = REPO_ROOT / "src" / "ui" / "index.html"
        if ui_path.exists():
            return HTMLResponse(ui_path.read_text(encoding="utf-8"))
        return HTMLResponse("<h1>ClauseCraft-MY API</h1><p>Visit <a href='/docs'>/docs</a> for OpenAPI.</p>")

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "clausecraft-my",
            "library_version": library.library_version,
            "playbook_version": playbook_engine.playbook_version,
        }

    @app.post("/api/v1/term-sheet/validate")
    def api_validate_term_sheet(term_sheet: dict[str, Any]) -> dict[str, Any]:
        return validate_term_sheet(term_sheet).to_dict()

    @app.post("/api/v1/clauses/retrieve")
    def api_retrieve_clauses(req: RetrieveClausesRequest) -> dict[str, Any]:
        return retriever.retrieve(
            query=req.query,
            agreement_type=req.agreement_type,
            jurisdiction=req.jurisdiction,
            topic=req.topic,
            perspective=req.perspective,
            top_k=req.top_k,
        )

    @app.post("/api/v1/analyses")
    def create_analysis(req: AnalysisRequest, background_tasks: BackgroundTasks) -> JSONResponse:
        analysis_id = f"A-{uuid.uuid4().hex[:8].upper()}"
        if req.async_mode:
            job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"
            jobs_store[job_id] = {
                "job_id": job_id,
                "job_type": "analysis",
                "status": "queued",
                "resource_id": analysis_id,
                "error": None,
            }
            background_tasks.add_task(_run_analysis_job, job_id, analysis_id, req)
            return JSONResponse(status_code=202, content={"job_id": job_id, "analysis_id": analysis_id, "status": "queued"})

        rec = _run_analysis(analysis_id, req.text, req.perspective, req.source_filename, req.document_type)
        if req.webhook_url:
            webhooks.dispatch(req.webhook_url, "analysis.completed", "sync", analysis_id, "completed")
        return JSONResponse(status_code=200, content=rec)

    @app.post("/api/v1/analyses/upload")
    async def upload_analysis(
        file: UploadFile = File(...),
        perspective: ReviewPerspective = Form("tenant"),
        document_type: DocumentType = Form("auto"),
    ) -> dict[str, Any]:
        raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
        filename = (file.filename or "uploaded.txt").replace("\\", "/").rsplit("/", 1)[-1]
        analysis_id = f"A-{uuid.uuid4().hex[:8].upper()}"
        doc_id = f"MY-UPL-{int(analysis_id[2:], 16):010d}"
        try:
            parsed = await run_in_threadpool(read_upload, raw_bytes, filename, doc_id)
        finally:
            await file.close()
        return await run_in_threadpool(_run_analysis, analysis_id, "", perspective, filename,
                                      document_type, parsed["document"], parsed["processing"])

    @app.get("/api/v1/analyses/{analysis_id}")
    def get_analysis(analysis_id: str) -> dict[str, Any]:
        rec = analyses_store.get(analysis_id)
        if not rec:
            raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found.")
        return rec

    @app.get("/api/v1/analyses/{analysis_id}/findings")
    def get_analysis_findings(analysis_id: str) -> dict[str, Any]:
        rec = analyses_store.get(analysis_id)
        if not rec:
            raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found.")
        return {
            "analysis_id": analysis_id,
            "perspective": rec["perspective"],
            "disclaimer": LEGAL_DISCLAIMER,
            "findings": rec["findings"],
        }

    @app.post("/api/v1/contracts/generate")
    def generate_contract(req: GenerateContractRequest, background_tasks: BackgroundTasks) -> JSONResponse:
        contract_id = f"CTR-{uuid.uuid4().hex[:8].upper()}"
        if req.async_mode:
            job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"
            jobs_store[job_id] = {
                "job_id": job_id,
                "job_type": "contract_generation",
                "status": "queued",
                "resource_id": contract_id,
                "error": None,
            }
            background_tasks.add_task(_run_generation_job, job_id, contract_id, req)
            return JSONResponse(status_code=202, content={"job_id": job_id, "contract_id": contract_id, "status": "queued"})

        result = generator.generate(
            term_sheet=req.term_sheet,
            contract_id=contract_id,
            enable_constrained_editing=req.enable_constrained_editing,
        )
        contracts_store[contract_id] = result
        if result["status"] == "validation_failed":
            if req.webhook_url:
                webhooks.dispatch(req.webhook_url, "contract.generation_failed", "sync", contract_id, "failed")
            return JSONResponse(status_code=422, content=result)

        _audit(
            "contract.generated",
            contract_id,
            {"approval_eligible": result["approval_eligible"], "clauses": len(result["selected_clauses"])},
        )
        if req.webhook_url:
            webhooks.dispatch(
                req.webhook_url, "contract.generated", "sync", contract_id, "completed",
                {"approval_eligible": result["approval_eligible"]},
            )
        return JSONResponse(status_code=200, content=result)

    @app.get("/api/v1/contracts/{contract_id}")
    def get_contract(contract_id: str) -> dict[str, Any]:
        c = contracts_store.get(contract_id)
        if not c:
            raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")
        return c

    @app.post("/api/v1/contracts/{contract_id}/review")
    def review_contract(contract_id: str, req: ReviewContractRequest) -> dict[str, Any]:
        c = contracts_store.get(contract_id)
        if not c or "draft_text" not in c:
            raise HTTPException(status_code=404, detail=f"Generated contract {contract_id} not found.")
        doc, extraction = extraction_pipeline.extract_text(c["draft_text"], document_id="MY-GEN-0001")
        findings = playbook_engine.review(doc, extraction, perspective=req.perspective, analysis_id=f"A-{contract_id}")
        summary = summarizer.summarize(doc, extraction, perspective=req.perspective, findings=findings)
        c["review_perspective"] = req.perspective
        c["findings"] = findings
        c["summary"] = summary
        _audit("contract.reviewed", contract_id, {"perspective": req.perspective, "findings_count": len(findings)})
        return {
            "contract_id": contract_id,
            "perspective": req.perspective,
            "disclaimer": LEGAL_DISCLAIMER,
            "findings": findings,
            "summary": summary,
        }

    @app.post("/api/v1/contracts/{contract_id}/approve")
    def approve_contract(contract_id: str, req: ApproveContractRequest) -> dict[str, Any]:
        c = contracts_store.get(contract_id)
        if not c:
            raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")
        if not c.get("approval_eligible"):
            raise HTTPException(
                status_code=409,
                detail="Approval blocked: mandatory closed-loop verification checks did not pass.",
            )
        approval_record = {
            "approved": True,
            "reviewer_id": req.reviewer_id,
            "notes": req.notes,
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "verification_id": c["verification"]["verification_id"],
        }
        c["approved"] = True
        c["status"] = "approved"
        c["approval_record"] = approval_record
        _audit("contract.approved", contract_id, {"reviewer_id": req.reviewer_id})
        return {"contract_id": contract_id, "status": "approved", "approval_record": approval_record}

    @app.get("/api/v1/contracts/{contract_id}/export")
    def export_contract(
        contract_id: str,
        format: Literal["docx", "pdf", "json", "report"] = Query("json"),
    ) -> Response:
        c = contracts_store.get(contract_id)
        if not c or "draft_text" not in c:
            raise HTTPException(status_code=404, detail=f"Generated contract {contract_id} not found.")
        if not c.get("approval_eligible") and format in ("docx", "pdf"):
            raise HTTPException(
                status_code=409,
                detail="DOCX/PDF export blocked because mandatory verification checks failed.",
            )
        _audit("contract.exported", contract_id, {"format": format, "approved": c.get("approved", False)})

        if format == "docx":
            data = export_docx_bytes(c)
            return Response(
                content=data,
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                headers={"Content-Disposition": f'attachment; filename="{contract_id}_draft.docx"'},
            )
        if format == "pdf":
            data = export_pdf_bytes(c)
            return Response(
                content=data,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{contract_id}_draft.pdf"'},
            )
        if format == "report":
            md = export_review_report_markdown(
                title=contract_id,
                perspective=c.get("review_perspective", "tenant"),
                findings=c.get("findings", []),
                summary=c.get("summary", {}),
                verification=c.get("verification"),
            )
            return PlainTextResponse(content=md, media_type="text/markdown")
        return Response(content=export_structured_json(c), media_type="application/json")

    @app.post("/api/v1/contracts/{contract_id}/handoff-signature")
    def handoff_to_signature(contract_id: str, req: SignatureHandoffRequest) -> dict[str, Any]:
        """Demonstration e-signature / property-management integration with strict human-approval gate."""
        c = contracts_store.get(contract_id)
        if not c:
            raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")
        if not c.get("approved") or not c.get("approval_eligible"):
            raise HTTPException(
                status_code=409,
                detail="Signature handoff blocked: contract must pass verification AND receive explicit human approval first.",
            )
        envelope_id = f"ENV-{uuid.uuid4().hex[:8].upper()}"
        handoff = {
            "envelope_id": envelope_id,
            "provider": req.provider,
            "contract_id": contract_id,
            "status": "sent_to_mock_signing_workflow",
            "recipient_roles": req.recipient_roles,
            "approved_by": c["approval_record"]["reviewer_id"],
            "handed_off_at": datetime.now(timezone.utc).isoformat(),
        }
        c["signature_handoff"] = handoff
        _audit("contract.signature_handoff", contract_id, {"envelope_id": envelope_id, "provider": req.provider})
        return handoff

    @app.get("/api/v1/playbooks")
    def list_playbooks() -> dict[str, Any]:
        return {
            "tenant": playbook_engine.get_playbook("tenant"),
            "landlord": playbook_engine.get_playbook("landlord"),
        }

    @app.post("/api/v1/playbooks")
    def register_playbook(payload: PlaybookPayload) -> dict[str, Any]:
        pb_dict = payload.model_dump()
        playbook_engine.register_custom_playbook(pb_dict)
        _audit("playbook.registered", payload.playbook_id, {"version": payload.playbook_version, "perspective": payload.perspective})
        return {"status": "registered", "playbook_id": payload.playbook_id, "version": payload.playbook_version}

    @app.get("/api/v1/jobs/{job_id}")
    def get_job_status(job_id: str) -> dict[str, Any]:
        job = jobs_store.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        return job

    @app.get("/api/v1/audit-log")
    def get_audit_log() -> dict[str, Any]:
        return {"entries": audit_log}

    return app


app = create_app()
