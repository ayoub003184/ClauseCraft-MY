# ClauseCraft-MY — Team 2 Model & System Architecture

> **Decision-Support Boundary:** ClauseCraft-MY is a document-understanding and controlled-drafting tool for Malaysian residential tenancy agreements. It does not determine legal validity or enforceability, provide legal advice, or replace a qualified legal professional.

## 1. End-to-End Architecture Diagram

```mermaid
flowchart TD
    TS["Structured Tenancy Term Sheet<br/>(term_sheet.schema.json)"] --> VAL["Term-Sheet Validator<br/>Missing Questions & Contradiction Check"]
    VAL --> RET["Semantic Clause Retriever<br/>Metadata Pre-Filter + Dense LSI Embeddings"]
    LIB[("Approved Clause Library v1.0<br/>clause.schema.json<br/>(approved + Malaysia only)")] --> RET
    RET --> RULE["Contract Rule Engine<br/>Dependencies, Conflicts, Numbering, Schedules"]
    RULE --> EDIT["Constrained LLM Editor<br/>Variable Masking + Redline + Semantic Guard"]
    EDIT --> DRAFT["Assembled Draft Agreement"]

    UP["Uploaded Agreement<br/>(TXT / DOCX / Team 1 JSONL)"] --> SEG["Document Record Builder<br/>(document.schema.json)"]
    DRAFT --> SEG

    SEG --> NER["NER & Value Normaliser<br/>Contextual BIO NER + Legal-BERT Interface"]
    SEG --> CLS["Multi-Label Clause Classifier<br/>Hybrid Word/Char TF-IDF + Disambiguation Cues"]
    SEG --> REL["Party & Obligation Extractor<br/>Obligations, Prohibitions, Conditions, Exceptions"]

    NER --> EXT["Unified Extraction Output<br/>(extraction_output.schema.json)"]
    CLS --> EXT
    REL --> EXT

    EXT --> VER["Closed-Loop Verifier<br/>Term Fidelity, Conflicts, Provenance, Schedules<br/>(verification.schema.json)"]
    TS -.-> VER

    EXT --> PB["Party-Specific Playbook Engine<br/>Tenant v1.0 / Landlord v1.0<br/>(finding.schema.json)"]
    EXT --> SUM["Verified Party-Specific Summariser<br/>(Evidence-linked or 'Not found')"]

    VER --> GATE{"Mandatory Checks Passed<br/>& Human Reviewer Approved?"}
    GATE -- "No (Blocked HTTP 409)" --> REVIEW["Human Reviewer Resolves Issues"]
    GATE -- "Yes" --> EXP["Exports (DOCX, PDF, JSON, Report)<br/>& Mock E-Signature Handoff"]
    PB --> API["FastAPI REST Service, Webhooks & Web UI"]
    SUM --> API
    VER --> API
```

## 2. Closed-Loop Generation & Approval Sequence

```mermaid
sequenceDiagram
    participant U as User / External App
    participant API as FastAPI Service
    participant RE as Retrieval & Rule Engine
    participant ED as Constrained LLM Editor
    participant M1 as Member 1 Extraction Pipeline
    participant VR as Closed-Loop Verifier
    participant PB as Tenant/Landlord Playbook

    U->>API: POST /api/v1/contracts/generate (term_sheet)
    API->>RE: Validate term sheet, check contradictions, retrieve approved clauses
    RE-->>API: Numbered draft + clause provenance + triggered rules
    API->>ED: Mask protected values & polish grammar/terminology
    ED-->>API: Edited text (or reverted if meaning drift) + visible redlines
    API->>M1: Re-extract entities, values, clauses, relations from draft
    M1-->>VR: Unified extraction_output record
    VR-->>API: Verification report (passed / approval_eligible)
    API->>PB: Review draft under selected perspective
    PB-->>API: Evidence-linked findings (Red/Amber/Green/Grey/Info)
    API-->>U: Draft, redlines, verification report, findings (approved=false)
    U->>API: POST /api/v1/contracts/{id}/approve (reviewer_id)
    API-->>U: Approved (only if verification.approval_eligible == true)
    U->>API: POST /api/v1/contracts/{id}/handoff-signature
    API-->>U: Mock E-Signature Envelope ID (blocked with HTTP 409 if unapproved)
```

## 3. Repository Ownership & Module Map

| Area | Path | Responsibility |
| --- | --- | --- |
| Shared Schemas | `schemas/document.schema.json`, `extraction_output.schema.json`, `finding.schema.json`, `term_sheet.schema.json`, `clause.schema.json`, `verification.schema.json` | JSON Schema Draft 2020-12 contracts aligned with Team 1 |
| Member 1 Extraction | `src/extraction/` (`normalizer.py`, `regex_baseline.py`, `ner_model.py`, `pipeline.py`) | Value normalisation, regex baseline, trainable BIO NER + Legal-BERT interface |
| Member 1 Classification | `src/classification/` (`tfidf_baseline.py`, `clause_classifier.py`) | TF-IDF LogReg/SVM baselines + hybrid multi-label classifier |
| Member 1 Relations | `src/relations/obligation_extractor.py` | Party-linked obligations, permissions, prohibitions, conditions, exceptions |
| Member 1 Review | `playbooks/tenant/v1.0.json`, `playbooks/landlord/v1.0.json`, `src/review/` | Versioned playbooks, safety guards, generic vs verified summariser, evaluator |
| Member 2 Retrieval | `clause_library/malaysia_residential_tenancy_v1.json`, `src/retrieval/` | Approved Malaysian clause library + metadata-filtered dense retriever |
| Member 2 Rules | `src/rules/` (`term_sheet.py`, `rule_engine.py`) | Validation, follow-up questions, dependencies, conflict checks, assembly |
| Member 2 Generation | `src/generation/` (`fixed_template.py`, `prompt_only_llm.py`, `constrained_editor.py`, `hybrid_generator.py`) | Baselines, variable masking, redlining, semantic-drift blocker, hybrid pipeline |
| Member 2 Verification | `src/verification/verifier.py` | Closed-loop re-extraction, provenance audit, approval gating |
| Exports, API & UI | `src/export/exporter.py`, `src/api/` (`app.py`, `webhooks.py`), `src/ui/index.html` | DOCX/PDF/JSON/MD exports, OpenAPI endpoints, async jobs, webhooks, web UI |

## 4. Team 1 Frozen-Dataset Handoff Protocol

All development metrics currently use synthetic fixtures (`dataset_version: dev-synthetic-v0.1`, split strictly by `template_family`). When Team 1 publishes the frozen train/validation/hidden-test release:

1. Validate Team 1's JSONL files against `schemas/document.schema.json`.
2. Re-run reproducible training and validation without inspecting the hidden test set:
   ```bash
   PYTHONPATH=. .venv/bin/python experiments/run_all_experiments.py \
     --docs data/processed/train_val_documents.jsonl \
     --annotations data/annotations/train_val_annotations.jsonl \
     --dataset-version v1.0
   ```
3. Run final evaluation once on Team 1's frozen hidden test split and archive versioned outputs under `experiments/results/`.
4. Fine-tune `LegalBertNERModel` (`nlpaueb/legal-bert-base-uncased`) and `LegalBertClauseClassifier` on GPU using the exact same `fit` / `extract_entities` / `classify_document` interfaces.

## 5. Version Registry

| Artifact | Identifier | Version |
| --- | --- | --- |
| Document Schema | `clausecraft-my/document.schema.json` | Aligned with Team 1 `v0.2` |
| Development Fixtures | `dev-synthetic-v0.1` | 12 docs, 6 template families (`FAM-DEV-01..06`) |
| Approved Clause Library | `MY-RES-TENANCY-LIB` | `1.0.0` (29 approved MY clauses + 2 blocked control clauses) |
| Tenant Playbook | `PB-TENANT-MY-RESIDENTIAL` | `1.0.0` (18 rules) |
| Landlord Playbook | `PB-LANDLORD-MY-RESIDENTIAL` | `1.0.0` (14 rules) |
| Prompt-Only Baseline Prompt | `prompt-only-v1.0` | `1.0.0` |
| Constrained Edit Prompt | `constrained-polish-v1.0` | `1.0.0` |
