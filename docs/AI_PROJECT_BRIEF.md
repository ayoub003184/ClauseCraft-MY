# ClauseCraft-MY AI Project Brief

## 1. Purpose of This File

This file is the source of truth for AI assistants and project contributors working on ClauseCraft-MY. Read it before proposing architecture changes, editing code, designing data, writing tests, or preparing project documentation. Do not silently broaden the assessed scope.

## 2. Project Summary

ClauseCraft-MY is an NLP application for generating and reviewing Malaysian residential tenancy agreements. It accepts either a structured tenancy term sheet or an uploaded agreement.

For generation, it retrieves reviewed contractual clauses, applies dependency and consistency rules, assembles a draft, and permits an LLM to improve grammar and terminology only under strict constraints. It then re-extracts the generated terms and checks them against the original user requirements.

For review, it extracts important values and clauses, evaluates them from either the tenant's or landlord's perspective, identifies favourable, concerning, ambiguous, conflicting, and missing provisions, and links every finding to source evidence.

The system is a document-understanding and decision-support tool. It does not determine legal validity, provide definitive legal advice, or replace a qualified legal professional.

## 3. Assessed Scope

### In scope

- Malaysian residential tenancy agreements.
- Tenant and landlord perspectives.
- Searchable PDF, scanned PDF, and DOCX inputs.
- Structured term-sheet intake.
- Text extraction and OCR.
- Clause segmentation and classification.
- Named-entity and value extraction.
- Reviewed clause retrieval.
- Rule-based agreement assembly.
- Constrained LLM grammar and terminology editing.
- Closed-loop re-extraction and consistency checking.
- Party-specific review findings.
- Clause-level evidence and confidence.
- DOCX, PDF, JSON, and review-report export.
- REST API and one demonstration integration.

### Out of scope for the assessed version

- Automatically deciding whether an agreement is legally enforceable.
- Automatically telling a user to sign or reject an agreement.
- Unsupervised generation of new legal rights or obligations.
- Automatic negotiation with another party.
- Automatic transmission for signature without human approval.
- Court-document summarisation.
- Production support for every legal-document type.
- Definitive multilingual support.

### Future extensions

- Employment agreements.
- Nondisclosure agreements.
- Service agreements.
- Commercial leases.
- Bahasa Malaysia and bilingual agreements.
- Contract comparison and redlining across versions.

## 4. Problem Statement

Tenancy agreements are lengthy, contain specialised language, and distribute important obligations across clauses, schedules, and tables. Users may overlook missing terms, inconsistent amounts, unclear responsibilities, one-sided provisions, or referenced schedules that are not attached. Prompt-only LLM drafting can produce fluent language while changing requested terms, inventing provisions, or creating conflicts between clauses.

ClauseCraft-MY addresses this problem through controlled clause retrieval, rule-based assembly, constrained language editing, evidence-linked review, and closed-loop verification.

## 5. Research Gap

Prior work covers contract clause extraction, contract natural-language inference, lease red-flag detection, clause recommendation, clause retrieval, summarisation, and LLM-assisted drafting. These tasks are commonly studied separately, and major public datasets predominantly contain United States corporate contracts.

The project's defensible gap is the limited work on a closed-loop system that:

1. Converts a structured Malaysian tenancy term sheet into a draft using reviewed clauses.
2. Restricts an LLM to semantics-preserving language editing.
3. Re-extracts the generated terms and compares them with the original input.
4. Performs evidence-linked review from the tenant's or landlord's perspective.
5. Exposes structured results for external software integration.

Do not claim that no related system or Malaysian legal NLP work exists. Use the cautious claim that publicly available annotated Malaysian tenancy resources and integrated closed-loop research are limited.

## 6. Research Questions

1. Does retrieval-based clause assembly with constrained LLM editing produce more complete and internally consistent tenancy agreements than fixed-template and prompt-only generation?
2. Does closed-loop re-extraction reduce differences between the user's requested terms and the generated agreement?
3. Does evidence-linked, party-specific review improve the relevance and traceability of identified risks, missing terms, and favourable provisions compared with generic contract summarisation?

## 7. Expected Contributions

- A small, privacy-conscious Malaysian tenancy dataset or annotation layer.
- A controlled and versioned tenancy clause library.
- A structured term-sheet schema.
- Tenancy clause and entity extraction models.
- A hybrid generator combining retrieval, rules, and constrained LLM editing.
- A closed-loop verification method.
- Tenant and landlord review playbooks.
- Evidence-linked review output.
- An interoperable API and working prototype.
- An evaluation comparing fixed-template, prompt-only LLM, and proposed hybrid generation.

## 8. Primary Users and Roles

### Tenant

Needs a clear summary of rent, deposits, duration, renewal, termination, repairs, utilities, restrictions, and responsibilities. The tenant view should highlight broad tenant obligations, missing deposit-return conditions, unclear repair responsibility, and other discussion points.

### Landlord

Needs clear payment, deposit, occupancy, maintenance, inspection, damage, subletting, termination, and handover provisions. The landlord view should highlight missing protections, unclear tenant duties, and operational gaps.

### Administrator or property manager

Needs structured values, consistent agreements, approval controls, exports, and integration with another system.

### Reviewer

Needs evidence, confidence, clause versions, rule explanations, redlines, and an audit trail. The reviewer must make the final decision.

## 9. Main Use Cases

### Generate an agreement

1. The user selects residential tenancy and a landlord or tenant perspective.
2. The user completes a structured questionnaire.
3. The system validates required fields and asks follow-up questions.
4. The retrieval component selects reviewed clauses.
5. The rule engine checks dependencies and conflicts.
6. The document assembler inserts variables and constructs the agreement.
7. The LLM may improve grammar under semantic constraints.
8. The verifier re-extracts all terms and compares them with the questionnaire.
9. The review engine creates party-specific findings.
10. A human resolves warnings and approves export.

### Review an existing agreement

1. The user uploads PDF or DOCX.
2. The system extracts text, layout, tables, and schedules.
3. The system identifies clauses, entities, and values.
4. The user selects tenant or landlord perspective.
5. The playbook engine generates findings.
6. Every finding links to the exact clause or states that a required item was not found.
7. The user exports the structured review.

### Integrate with external software

1. External software submits an agreement or term sheet through the API.
2. ClauseCraft-MY processes it asynchronously.
3. A webhook reports completion or failure.
4. The external system retrieves the result.
5. A human approves the draft before any signing step.

## 10. High-Level Architecture

```text
                    Structured term sheet
                             |
                             v
                  Validation and questions
                             |
                             v
Approved clause library -> Retrieval -> Rule engine
                             |
                             v
                     Document assembly
                             |
                             v
                   Constrained LLM edit
                             |
                             v
Uploaded agreement ----> Extraction pipeline
                             |
                             v
             Clause classification and NER
                             |
                             v
                  Closed-loop verification
                             |
                             v
           Tenant or landlord review playbook
                             |
                             v
           UI, report, DOCX/PDF, JSON, API
```

## 11. Data Sources

Potential research sources include:

- ALeaseBERT lease contract review data for annotated lease entities and red flags.
- CUAD for expert-annotated contract-review clause categories.
- ContractNLI for evidence-span and missing-information methodology.
- LEDGAR for large-scale clause classification.
- Material Contracts Corpus or SEC EDGAR for public lease examples where permitted.
- Permissioned and anonymised Malaysian tenancy agreements.
- Malaysian tenancy templates with explicit permission for research use.

Every source must have a data-register entry. Do not scrape or redistribute data without confirming its terms.

## 12. Document Data Schema

Each document should include at least:

```json
{
  "document_id": "MY-TEN-0001",
  "source": {
    "name": "source name",
    "url": "source URL or internal reference",
    "licence": "licence or consent basis",
    "redistribution_allowed": false
  },
  "language": "en",
  "file_type": "pdf",
  "ocr_used": false,
  "template_family": "family-001",
  "text": "clean document text",
  "pages": [],
  "clauses": [],
  "entities": [],
  "document_fields": {},
  "split": "train"
}
```

All annotations must preserve a source location wherever possible:

```json
{
  "label": "MONTHLY_RENT",
  "value": 1800,
  "currency": "MYR",
  "source_text": "monthly rental of Ringgit Malaysia One Thousand Eight Hundred",
  "page": 3,
  "clause": "2.1",
  "start_char": 4821,
  "end_char": 4885,
  "annotator": "A1"
}
```

## 13. Supported Clause and Field Labels

### Document and party information

- `AGREEMENT_TITLE`
- `LANDLORD`
- `TENANT`
- `PROPERTY`
- `EFFECTIVE_DATE`
- `START_DATE`
- `END_DATE`
- `DURATION`
- `GOVERNING_LAW`
- `SIGNATURE`

### Financial terms

- `MONTHLY_RENT`
- `PAYMENT_DATE`
- `SECURITY_DEPOSIT`
- `UTILITY_DEPOSIT`
- `OTHER_DEPOSIT`
- `LATE_PAYMENT`
- `RENT_REVIEW`
- `STAMP_DUTY`

### Rights and obligations

- `RENEWAL`
- `EARLY_TERMINATION`
- `NOTICE`
- `REPAIRS`
- `MAINTENANCE`
- `UTILITIES`
- `DAMAGE`
- `ALTERATIONS`
- `SUBLETTING`
- `PETS`
- `OCCUPANCY`
- `INSPECTION`
- `ENTRY_RIGHTS`
- `HANDOVER`
- `INVENTORY`
- `DISPUTE_RESOLUTION`
- `LIABILITY`
- `INDEMNITY`
- `SCHEDULE_REFERENCE`

Each field must support these states:

- `present`
- `missing`
- `ambiguous`
- `conflicting`
- `not_applicable`

## 14. Clause Library Schema

```json
{
  "clause_id": "TEN-TERMINATION-004",
  "version": "1.0",
  "agreement_type": "residential_tenancy",
  "jurisdiction": "Malaysia",
  "topic": "EARLY_TERMINATION",
  "perspective": "balanced",
  "text_template": "Either party may terminate... {NOTICE_DAYS} ...",
  "required_variables": ["NOTICE_DAYS"],
  "optional_variables": [],
  "dependencies": ["NOTICE_METHOD"],
  "conflicts_with": ["TEN-NO-EARLY-TERMINATION-001"],
  "source": "reviewed source reference",
  "approval_status": "approved",
  "approved_by": "reviewer ID",
  "plain_language_explanation": "Explains how either party may end the tenancy early."
}
```

The generator may use only clauses marked `approved` for the selected agreement type and jurisdiction.

## 15. Term-Sheet Schema

The intake record should include:

```json
{
  "agreement_type": "residential_tenancy",
  "jurisdiction": "Malaysia",
  "perspective": "tenant",
  "landlord": "LANDLORD_1",
  "tenant": "TENANT_1",
  "property": "PROPERTY_1",
  "start_date": "2027-01-01",
  "duration_months": 12,
  "monthly_rent": 1800,
  "currency": "MYR",
  "security_deposit": 3600,
  "utility_deposit": 900,
  "payment_day": 1,
  "renewal": true,
  "early_termination": true,
  "notice_days": 60,
  "major_repairs": "landlord",
  "minor_repairs": "tenant",
  "subletting_allowed": false,
  "pets_allowed": false
}
```

The term sheet must be validated before generation. Missing decisions must trigger targeted questions rather than guessed values.

## 16. Review Finding Schema

```json
{
  "finding_id": "F-0001",
  "analysis_id": "A-0001",
  "perspective": "tenant",
  "category": "missing",
  "severity": "medium",
  "topic": "SECURITY_DEPOSIT_RETURN",
  "status": "not_found",
  "finding": "A deadline for returning the security deposit was not found.",
  "discussion_guidance": "Ask for a specific return period and permitted deductions.",
  "reason": "The agreement specifies the deposit amount but not when it must be returned.",
  "evidence": null,
  "playbook_rule_id": "PB-TENANT-DEPOSIT-003",
  "confidence": 0.94,
  "requires_human_review": true
}
```

## 17. Finding Categories

- **Red:** potentially serious or highly unusual issue requiring professional review.
- **Amber:** negotiation or clarification point.
- **Green:** clear or favourable according to the selected party and playbook.
- **Grey:** required or important information was not found or is ambiguous.
- **Informational:** neutral extracted term that the user should know.

No colour means that the system has proven legal validity. Every category is relative to the selected playbook and perspective.

## 18. Model Components

### Baseline extraction

- Regular expressions for dates, currency, durations, percentages, and clause numbers.
- Dictionaries or rules for common headings.
- TF-IDF plus a traditional classifier for clause labels.

### Proposed extraction

- Legal-domain token classification for named entities.
- Sentence or clause classification for clause types.
- Layout-aware extraction for schedules and tables where feasible.
- Normalisation of values into structured types.

### Retrieval

- Dense embeddings for user requirements and approved clauses.
- Metadata filtering before semantic search.
- Optional cross-encoder or rule-based re-ranking.
- Retrieval output must include clause ID, version, source, and similarity score.

### Generation

- Deterministic document structure and variable insertion.
- Retrieved approved clauses.
- Rule-based dependency and conflict resolution.
- LLM limited to language polishing.
- Redline and semantic-preservation checks for every LLM edit.

### Review

- Extraction output plus party-specific playbook rules.
- Optional NLI or semantic checks for contradictions.
- Evidence required for any finding about present text.
- `Not found` required when evidence is absent.

## 19. LLM Constraints

The LLM may:

- Correct grammar.
- Improve readability.
- Harmonise terminology.
- Produce a plain-language explanation from verified structured data.

The LLM may not independently:

- Invent a clause.
- Change an amount, date, duration, party, or property.
- Add or remove an obligation, permission, prohibition, exception, or remedy.
- Decide whether a clause is legally valid.
- Recommend signing or rejecting an agreement.
- Create unsupported legal citations.

Protect variables before LLM processing. Compare the edited text with the approved source. Escalate changes to modal verbs, negation, conditions, defined terms, numbers, or time periods.

## 20. Baselines and Experimental Comparison

### Generation systems

1. Fixed template with variable substitution.
2. Prompt-only LLM generation.
3. ClauseCraft-MY hybrid retrieval, rules, constrained editing, and verification.

### Review systems

1. Generic summary.
2. Extraction without party playbooks.
3. Party-specific, evidence-linked ClauseCraft-MY review.

All systems must receive equivalent input information. Preserve prompts, model versions, temperature, and random seeds where supported.

## 21. Evaluation Metrics

### Extraction

- Precision, recall, and F1 by label.
- Micro and macro F1.
- Exact and partial span match.
- Value-normalisation accuracy.
- Evidence-location accuracy.

### Generation

- Requested-term inclusion accuracy.
- Incorrect value rate.
- Missing-clause rate.
- Contradiction rate.
- Unresolved-placeholder rate.
- Approved-clause traceability.
- Semantic-preservation rate after LLM editing.
- Human completeness, consistency, and readability ratings.

### Review

- Finding precision, recall, and F1.
- Evidence accuracy.
- Correct `Not found` rate.
- False reassurance rate.
- Perspective correctness.
- Human usefulness and traceability ratings.

### Software

- Successful processing rate.
- API schema conformance.
- Export correctness.
- Processing time as a secondary operational metric.
- Failure recovery and audit completeness.

## 22. API Requirements

Suggested endpoints:

```text
POST /api/v1/analyses
GET  /api/v1/analyses/{analysis_id}
GET  /api/v1/analyses/{analysis_id}/findings
POST /api/v1/contracts/generate
GET  /api/v1/contracts/{contract_id}
POST /api/v1/contracts/{contract_id}/review
POST /api/v1/contracts/{contract_id}/approve
GET  /api/v1/contracts/{contract_id}/export
POST /api/v1/playbooks
```

Long-running jobs should return an ID. Completion and failure should be available through polling and webhooks. Use OpenAPI and JSON Schema.

## 23. User Interface Requirements

- Term-sheet questionnaire.
- Targeted missing-information questions.
- Document upload.
- Perspective selector.
- Extracted-value table.
- Clause-source viewer.
- Finding list with category, reason, evidence, confidence, and rule.
- Source-page or source-clause navigation.
- LLM-edit redline.
- Closed-loop comparison between requested and generated terms.
- Human approval control.
- DOCX, PDF, JSON, and report export.

## 24. Safety, Privacy, and Legal Boundaries

- Treat all uploaded agreements as confidential.
- Do not send private data to an external model without explicit authorisation.
- Do not log raw identity information.
- Require consent for privately supplied training documents.
- Anonymise documents before annotation or model training.
- Provide source evidence and confidence.
- Require human approval before export or e-signature handoff.
- Label generated agreements as drafts.
- Present guidance as discussion or review points, not definitive legal advice.
- Do not claim enforceability, compliance, or professional equivalence without qualified review and appropriate evidence.

## 25. Suggested Repository Structure

```text
ClauseCraft-MY/
  README.md
  PROJECT_PLAN.md
  AI_PROJECT_BRIEF.md
  data/
    raw/
    private/
    anonymised/
    interim/
    processed/
    annotations/
    splits/
  schemas/
    document.schema.json
    term_sheet.schema.json
    clause.schema.json
    finding.schema.json
  clause_library/
  playbooks/
    tenant/
    landlord/
  src/
    ingestion/
    ocr/
    preprocessing/
    segmentation/
    extraction/
    classification/
    retrieval/
    rules/
    generation/
    verification/
    review/
    api/
    ui/
    export/
  tests/
    unit/
    integration/
    regression/
    fixtures/
  experiments/
    configs/
    baselines/
    results/
  docs/
    annotation_guidelines.md
    data_register.md
    api.md
    evaluation_protocol.md
  report/
  slides/
  demo/
```

Private data must not be committed to a public repository. Add appropriate ignore rules before collecting it.

## 26. Definition of Done

The assessed project is complete only when:

- Data sources and permissions are documented.
- Private data is anonymised and controlled.
- The dataset schema and annotation guide are complete.
- The final test set is frozen and protected from training leakage.
- Extraction and clause classification are evaluated against baselines.
- The controlled clause library and dependency rules work.
- A term sheet can generate a draft tenancy agreement.
- LLM edits are constrained and visible as redlines.
- The generated draft is re-extracted and checked against the term sheet.
- Tenant and landlord findings include evidence or explicitly state `Not found`.
- The proposed system is compared with fixed-template and prompt-only generation.
- Unit, integration, regression, and injected-defect tests pass.
- The UI, API, export, and one external integration demonstration work.
- Results, errors, limitations, privacy, and legal boundaries are reported honestly.
- The report, slides, and recorded demo satisfy the coursework requirements.

## 27. Instructions for Future AI Assistants

- Read `PROJECT_PLAN.md` and this file before making changes.
- Keep the assessed scope focused on Malaysian residential tenancy agreements.
- Treat employment, NDA, and service agreements as future work unless the user explicitly changes the scope.
- Do not replace approved clauses with free-form LLM output.
- Do not remove evidence, versioning, or human approval requirements to simplify implementation.
- Do not train on or expose private documents without confirmed permission.
- Do not mix template families across train and test sets.
- Do not report a metric without its dataset split, sample size, and evaluation definition.
- Do not claim that a green finding means legally safe.
- Do not claim that the system provides professional legal advice.
- Preserve user changes and unrelated work in the repository.
- Record assumptions and ask for direction when a decision would materially change the research design.
- Ensure any coursework prose is reviewed and rewritten by the student group in accordance with the assignment's academic-integrity policy.

