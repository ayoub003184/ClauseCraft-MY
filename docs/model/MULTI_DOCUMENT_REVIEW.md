# Multi-document review (v1.1)

The review workspace accepts text PDFs, scanned/mixed PDFs, DOCX and UTF-8 TXT.
The UI follows the user's BIMT desktop design: bundled Poppins (OFL), a white
window, rounded grey top navigation, blue pill tabs and grey section cards.
Generation remains scoped to Malaysian residential tenancy.

## Review profiles

| API document_type | Main terms | Roles |
| --- | --- | --- |
| residential_tenancy | Rent, deposit, repairs, entry, termination | Tenant, landlord, neutral (both playbooks) |
| commercial_tenancy | Rent, use, service charges, fit-out, repairs, renewal, assignment | Tenant, landlord |
| employment | Role, salary, hours, leave, probation, confidentiality, restrictions | Employee, employer |
| service | Scope, fees, acceptance, deadlines, IP, changes, confidentiality | Client, provider |
| supplier | Goods, price, delivery, inspection, warranty, title, returns | Buyer, supplier |
| nda | Confidential information, purpose, exclusions, disclosure, duration, return, compelled disclosure | Disclosing / receiving party |
| sale_purchase | Subject matter, price, deposit, completion, conditions, title, warranties, default | Buyer, seller |
| general | Located common terms and extractive overview | Neutral |

New profiles use experimental English rules. Selecting a role tailors the
discussion question for recurring charges, probation, acceptance, delivery,
confidentiality duration or deposit release. Coverage checks are shared.
The residential model and playbooks continue to handle residential tenancy.

## Detection and evidence

`auto` combines first-line title patterns and supporting terms. Ties and weak
signals fall back to general review. A user can explicitly select a profile;
disagreement with detection is surfaced. Scores are heuristic and uncalibrated.

Topic matches produce informational findings, not automatic positive ratings.
Specific notice, written-change and NDA-exclusion patterns produce qualified
positive findings. Uncapped liability, unilateral changes and action without
notice produce discussion flags. Negation guards reduce simple false positives,
but do not establish semantic understanding of all exceptions or complex clauses.
Missing means wording was not located, not proof of legal absence.

Every evidence offset points into `document.clean_text`. PDF page boundaries and
DOCX table order are retained. Multiple matching passages are returned as an
ambiguous field with all matching text. The summary is extractive. Review details
expose limitations in the UI.

## Upload processing

- Maximum: 20 MB, 100 PDF pages, 500,000 extracted characters.
- PDF pages with little/no text are OCR'd automatically with English Tesseract.
- OCR confidence and uncertain numbers generate processing warnings.
- Empty, unsupported, encrypted, damaged and over-limit files return useful HTTP errors.
- DOCX tables and paragraphs retain order; archive expansion is bounded.
- OCR runs in a worker thread. Uploads are processed in memory, not saved as datasets.
- Analysis results live in API memory until restart. The local demo has no authentication
  or durable storage; bind it to 127.0.0.1.

## API

`GET /api/v1/document-types` returns profile IDs, roles and upload limits.
`POST /api/v1/analyses` accepts `text`, `document_type` (default `auto`),
`perspective`, `source_filename`, and existing async/webhook options.
`POST /api/v1/analyses/upload` accepts multipart `file`, `document_type` and
`perspective`. Responses add `document_type`, `type_detection`, `review_method`
and `processing`. JSON export preserves source text, findings and evidence for
other software to consume.

## Validation

`tests/integration/test_multidocument_review.py` covers all named types,
unknown/ambiguous detection, overrides, headings and negation, exact offsets and
PDF pages, real scanned-PDF OCR, DOCX table terms, upload failures, OCR availability,
async propagation and general fallback. These are engineering regression tests
with synthetic samples. Research claims still require a separately annotated
corpus and domain-expert evaluation.
