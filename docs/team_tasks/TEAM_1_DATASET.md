# Team 1: Dataset

## Team Objective

Team 1 owns the complete dataset workflow for ClauseCraft-MY. The team must find suitable public lease and contract datasets, download and process them, create the annotation scheme, label the data, check quality, and deliver final train, validation, and test datasets to Team 2.

The two members should work together and review each other's work. The division below identifies the primary owner of each task, but both members are responsible for understanding the entire dataset pipeline.

Use public research datasets and publicly released agreements. Do not collect private agreements from individuals. Do not commit large downloaded archives or files that cannot legally be redistributed to GitHub. Commit download scripts, manifests, schemas, processing code, permitted samples, annotations, and documentation.

## Member 1: Data Collection and Preprocessing

Member 1 is the primary owner of finding, downloading, extracting, and cleaning the public data.

### Find suitable datasets

- Find public datasets containing tenancy agreements, lease agreements, commercial leases, or general contracts with useful clause labels.
- Start with ALeaseBERT because it contains annotated lease agreements.
- Review CUAD for contract clause extraction.
- Review ContractNLI for evidence-span and missing-information examples.
- Review LEDGAR for clause-classification data.
- Review the Material Contracts Corpus or SEC EDGAR for additional lease documents.
- Record each dataset's source, jurisdiction, language, size, format, labels, licence, and download method.
- Prefer datasets with clear academic-research permissions and documentation.
- Do not bypass authentication, CAPTCHA, access controls, or download restrictions.

### Create source and document manifests

- Create `data/manifests/public_sources.csv`.
- Assign a stable `source_id` to every dataset.
- Create `data/manifests/documents.csv`.
- Assign a stable `document_id` to every agreement.
- Record source filename, checksum, format, processing status, and source ID.
- Keep licence links and record whether the source files may be redistributed through GitHub.

### Download and organise the data

- Write reproducible download scripts when automated downloads are permitted.
- Store downloaded data in ignored local directories such as `data/raw/`.
- Keep each public dataset in a separate source directory.
- Verify files using checksums.
- Add large, raw, downloaded, and temporary data directories to `.gitignore`.
- Document any manual download steps.

### Inspect and extract documents

- Count PDF, DOCX, TXT, JSON, JSONL, and CSV files.
- Identify searchable and scanned PDFs.
- Detect corrupted, incomplete, unreadable, and password-protected files.
- Extract text from searchable PDFs while preserving page boundaries.
- Apply OCR to scanned PDFs.
- Extract paragraphs, headings, lists, tables, and schedules from DOCX.
- Read existing structured source formats according to their documentation.
- Preserve document title, recitals, definitions, clauses, subclauses, schedules, appendices, and signatures.
- Assign stable page, paragraph, and clause IDs.

### Clean and preprocess the text

- Remove repeated headers, footers, and standalone page numbers.
- Preserve clause numbering and cross-references.
- Repair line-break hyphenation conservatively.
- Normalise whitespace without removing clause boundaries.
- Correct only obvious OCR errors.
- Preserve dates, monetary values, percentages, defined terms, negation, and modal verbs.
- Keep raw extracted text and cleaned text as separate fields.
- Do not paraphrase, summarise, or improve the contract language.
- Record processing warnings for every affected document.

### Detect duplicates and template families

- Compute checksums for exact duplicate detection.
- Use cleaned-text similarity to find near duplicates.
- Group agreements based on the same original template.
- Assign `duplicate_of` and `template_family` values.
- Keep duplicates recorded rather than deleting them automatically.
- Give template-family information to Member 2 for safe dataset splitting.

### Produce annotation-ready records

Create JSONL containing:

```text
document_id
source_id
source_filename
language
jurisdiction
file_type
page_count
ocr_used
template_family
duplicate_of
raw_text
clean_text
pages
paragraphs
clauses
tables
schedules
processing_warnings
processing_version
```

- Validate records using `schemas/document.schema.json`.
- Make character offsets refer to the frozen cleaned text.
- Create a small permitted or synthetic fixture for preprocessing tests.
- Freeze a processing version before annotation begins.

### Test preprocessing

- Test searchable PDFs, scanned PDFs, DOCX files, tables, and schedules.
- Test rotated pages and poor OCR.
- Confirm that dates, amounts, percentages, and negation remain unchanged.
- Confirm that page, paragraph, clause, and character offsets are correct.
- Confirm that rerunning the same version produces the same result.
- Produce processing statistics and a failure report.

## Member 2: Annotation, Quality, and Dataset Splits

Member 2 is the primary owner of the annotation schema, annotation process, quality control, and final dataset release.

### Define the annotation schema

- Define document-level, clause-level, entity-level, and relation-level labels.
- Keep labels focused on tenancy and lease agreements.
- Define how to mark `present`, `missing`, `ambiguous`, `conflicting`, and `not_applicable`.
- Ensure every label supports extraction, review, generation, or evaluation.
- Create `schemas/annotation.schema.json`.

### Define the entity labels

Include at least:

```text
AGREEMENT_TITLE
LANDLORD
TENANT
PROPERTY
EFFECTIVE_DATE
START_DATE
END_DATE
DURATION
GOVERNING_LAW
SIGNATURE
MONTHLY_RENT
PAYMENT_DATE
SECURITY_DEPOSIT
UTILITY_DEPOSIT
OTHER_DEPOSIT
LATE_PAYMENT
RENT_REVIEW
STAMP_DUTY
```

### Define the clause labels

Include at least:

```text
RENEWAL
EARLY_TERMINATION
NOTICE
REPAIRS
MAINTENANCE
UTILITIES
DAMAGE
ALTERATIONS
SUBLETTING
PETS
OCCUPANCY
INSPECTION
ENTRY_RIGHTS
HANDOVER
INVENTORY
DISPUTE_RESOLUTION
LIABILITY
INDEMNITY
SCHEDULE_REFERENCE
```

### Define party and obligation relations

- Identify whether a clause affects the landlord, tenant, or both.
- Label `OBLIGATION`, `PERMISSION`, `PROHIBITION`, `ENTITLEMENT`, `EXCEPTION`, and `CONDITION`.
- Link each action to the affected party.
- Link conditions and exceptions to the correct obligation.
- Preserve evidence spans for every present value and relation.

### Write the annotation handbook

- Define each label in plain language.
- State inclusion and exclusion rules.
- Provide positive and negative examples.
- Explain commonly confused labels such as repairs and maintenance.
- Explain tables, schedules, cross-references, nested entities, and repeated values.
- Define how to mark missing and conflicting information.
- Add a decision process for difficult cases.
- Version the handbook whenever definitions change.

### Configure and test the annotation tool

- Select the annotation tool.
- Import Member 1's frozen annotation-ready JSONL.
- Preserve document, page, paragraph, clause, and character-offset IDs.
- Configure entity, clause, status, party, and relation labels.
- Test annotation export and re-import.
- Verify that exported spans still match the frozen text.

### Conduct pilot and main annotation

- Select a pilot from different datasets and template families.
- Include OCR documents, tables, and schedules.
- Have both Team 1 members independently annotate the pilot.
- Record disagreements and revise unclear handbook rules.
- Assign complete documents for the main annotation work.
- Double-annotate an agreed portion of the dataset.
- Record annotator ID and handbook version.
- Mark uncertain examples for adjudication.
- Do not edit the frozen cleaned text inside the annotation tool.

### Check annotation quality

- Validate every span against the frozen text.
- Calculate exact and partial span agreement for entities.
- Calculate agreement for clause labels, statuses, party roles, and relations.
- Report agreement for individual labels.
- Investigate labels with low agreement.
- Resolve disagreements using the handbook.
- Preserve original annotations and adjudicated gold annotations.
- Record adjudication decisions and reasons.

### Create leakage-safe splits

- Use Member 1's duplicate and template-family information.
- Keep duplicates, near duplicates, amendments, and the same template family in one split.
- Create train, validation, and test document-ID files.
- Balance important labels where possible without causing leakage.
- Freeze final test IDs before model comparison.
- Keep the test set hidden from Team 2 during development.
- Never move test documents simply to improve model results.

### Create generation evaluation cases

- Write structured tenancy term sheets manually.
- Include normal tenant and landlord scenarios.
- Include missing optional terms.
- Include contradictory inputs that the system should reject.
- Include boundary values for rent, deposits, dates, duration, and notice.
- Define expected fields, values, and required clauses.
- Create injected-defect cases with changed values, missing clauses, and contradictions.
- Separate development cases from hidden test cases.

### Package the final dataset

- Export versioned train, validation, and test manifests.
- Export gold annotations where dataset licences permit.
- Include source ID, processing version, schema version, handbook version, and split version.
- Produce label frequencies, dataset statistics, and an annotation agreement report.
- Create `docs/data/dataset_datasheet.md`.
- Document known limitations, source bias, OCR issues, and class imbalance.
- Provide loading and validation instructions to Team 2.

## Shared Team 1 Tasks

Both members must work together on:

- Agreeing on stable document and annotation schemas.
- Reviewing the public source manifest.
- Testing preprocessing and annotation import/export.
- Double-annotating the pilot sample.
- Resolving preprocessing problems discovered during annotation.
- Reviewing duplicate and template-family assignments.
- Validating the final dataset release.
- Preparing dataset statistics and explanations for the report and slides.
- Ensuring that GitHub contains only permitted data and reproducible code.

## Team 1 Handoff to Team 2

Provide:

- Dataset version identifier.
- Train, validation, and hidden test manifests.
- Processed document schema.
- Annotation schema and handbook.
- Gold training and validation annotations.
- Label frequencies.
- Public source and licence manifest.
- Processing and OCR warnings.
- Template-family and duplicate information.
- Generation development cases.
- Hidden generation test cases held back for final evaluation.
- Dataset statistics, agreement results, and known limitations.
- Reproducible download, processing, and loading instructions.

## GitHub Workflow

- Member 1 suggested branch: `team1/data-collection-processing`.
- Member 2 suggested branch: `team1/data-annotation-release`.
- Use small commits with descriptive messages.
- Open pull requests rather than editing the shared branch directly.
- Each member reviews the other member's pull requests.
- Do not commit large raw archives when download scripts can reproduce them.
- Do not commit files whose licences prohibit redistribution.
- Treat document IDs, frozen cleaned text, schemas, and test splits as versioned interfaces.
- Document breaking changes before merging them.

## Team 1 Completion Criteria

- Public datasets are documented and reproducibly obtainable.
- Data preprocessing is tested and reproducible.
- Annotation-ready records pass schema validation.
- Annotation schema and handbook are complete.
- Pilot and main annotations are completed.
- Annotation quality and agreement are reported.
- Gold annotations are validated.
- Splits prevent duplicate and template-family leakage.
- Test data is frozen and protected.
- Dataset statistics and limitations are documented.
- Team 2 receives a versioned dataset and loading instructions.

