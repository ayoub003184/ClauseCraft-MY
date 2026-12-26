# ClauseCraft-MY — API, Exports, Webhooks & UI Guide

## 1. Running the Service Locally

```bash
source .venv/bin/activate
uvicorn src.api.app:app --reload --port 8000
```

- **Interactive Web UI:** `http://127.0.0.1:8000/`
- **Swagger / OpenAPI 3.1 Docs:** `http://127.0.0.1:8000/docs`
- **OpenAPI JSON Spec:** `http://127.0.0.1:8000/openapi.json`

## 2. Core REST Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check and active library/playbook versions |
| `POST` | `/api/v1/term-sheet/validate` | Validate term sheet, detect contradictions, return targeted follow-up questions |
| `POST` | `/api/v1/clauses/retrieve` | Metadata-filtered semantic clause retrieval with ranked alternatives |
| `POST` | `/api/v1/contracts/generate` | End-to-end hybrid generation, constrained editing, closed-loop verification, and review (supports `async_mode` + `webhook_url`) |
| `GET` | `/api/v1/contracts/{contract_id}` | Fetch generated draft, clause provenance, redlines, verification report, and approval state |
| `POST` | `/api/v1/contracts/{contract_id}/review` | Re-evaluate generated contract under `tenant` or `landlord` perspective |
| `POST` | `/api/v1/contracts/{contract_id}/approve` | Record explicit human approval (returns **HTTP 409** if mandatory verification checks failed) |
| `GET` | `/api/v1/contracts/{contract_id}/export?format=docx\|pdf\|json\|report` | Export DRAFT DOCX, PDF, structured JSON, or Markdown review report |
| `POST` | `/api/v1/contracts/{contract_id}/handoff-signature` | Mock e-signature handoff (returns **HTTP 409** unless contract is verified AND human-approved) |
| `POST` | `/api/v1/analyses` | Extract and review raw agreement text (supports `async_mode` + `webhook_url`) |
| `POST` | `/api/v1/analyses/upload` | Upload PDF (automatic OCR), DOCX or TXT with `document_type` and `perspective` |
| `GET` | `/api/v1/document-types` | List review profiles, roles and upload limits |
| `GET` | `/api/v1/analyses/{analysis_id}` | Retrieve full analysis (extraction, summary, findings) |
| `GET` | `/api/v1/analyses/{analysis_id}/findings` | Retrieve evidence-linked findings only |
| `GET` / `POST` | `/api/v1/playbooks` | List or register custom versioned tenant/landlord playbooks |
| `GET` | `/api/v1/jobs/{job_id}` | Poll asynchronous job status (`queued`, `running`, `completed`, `failed`) |
| `GET` | `/api/v1/audit-log` | Inspect privacy-safe system audit trail |

## 3. Webhook Payload Contract

When `webhook_url` is provided on `POST /api/v1/contracts/generate` or `POST /api/v1/analyses`, ClauseCraft-MY dispatches:

```json
{
  "event": "contract.generated",
  "job_id": "JOB-1A2B3C4D",
  "resource_id": "CTR-9F8E7D6C",
  "status": "completed",
  "timestamp": "2026-12-10T02:30:00+00:00",
  "details": {
    "approval_eligible": true
  }
}
```

Failure events emit `contract.generation_failed` or `analysis.failed` with `status: "failed"` and error details.
