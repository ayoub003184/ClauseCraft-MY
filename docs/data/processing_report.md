# Data Processing Report (Team 1, Member 1)

Status: processing version **v1.0**, frozen on 2026-12-11.
`clean_text`, document IDs and all character offsets in v1.0 are fixed. Any later change to the
cleaning rules creates a new processing version; annotations made on v1.0 stay valid for v1.0.

This report is for Member 2 (annotation, splits and release) and for the project report.
It covers what was collected, how it was processed, what was checked and what is still uncertain.

## 1. Sources

All sources are listed in `data/manifests/public_sources.csv` with licence, redistribution status
and download method. Raw files are kept out of Git (`data/raw/`); `scripts/download_data.py`
downloads them and checks their checksums (see `docs/data/download_instructions.md`).

| Source | Used in v1 | Role |
| --- | --- | --- |
| ALeaseBERT (`SRC-ALB`) | Yes, all 335 documents | Main corpus of lease agreements; 179 come with source annotations |
| CUAD v1 (`SRC-CUAD`) | 10 PDFs | Real-PDF extraction test set only. CUAD contains **no lease agreements** (no lease category among its contract-type folders and no file name containing "lease") |
| ContractNLI (`SRC-CNLI`) | No | Reviewed as a reference for evidence spans and "not mentioned" handling (NDAs, not leases) |
| LEDGAR via LexGLUE (`SRC-LEDGAR`) | No | Reviewed; single provisions rather than full agreements, so not annotation-ready documents |
| Material Contracts Corpus (`SRC-MCC`) | No | Reviewed; best candidate for more leases in v1.1 (CC BY-NC-SA 4.0; subset download by contract type) |
| SEC EDGAR (`SRC-EDGAR`) | No | Reviewed; original source of ALeaseBERT, CUAD and MCC, so MCC is preferred to crawling EDGAR |

ALeaseBERT is the only public, annotated lease dataset found. No public annotated Malaysian tenancy
dataset was found, and no government standard tenancy template exists yet (the Residential Tenancy
Act was still a draft Bill in 2026 sources); see `docs/data/malaysian_source_search.md`.

## 2. Processing pipeline

| Step | Script | Output |
| --- | --- | --- |
| Download and checksum check | `scripts/download_data.py` | `data/raw/aleasebert/`, `data/raw/cuad/` |
| ALeaseBERT HTML and source annotations | `scripts/extract_aleasebert.py` | `aleasebert_<ver>.jsonl`, `aleasebert_source_annotations_<ver>.jsonl` |
| PDF (searchable and scanned) | `scripts/extract_pdf.py` (`--ocr` for scanned pages) | `<source>_pdf_<ver>.jsonl`, `<source>_pdf_<ver>_failures.csv` |
| DOCX | `scripts/extract_docx.py` | `<source>_docx_<ver>.jsonl`, failure report |
| Schedules, appendices, exhibits; clause tidy-up | `scripts/structure.py` (used by all extractors) | `schedules` field, `clauses` |
| Duplicates and template families | `scripts/find_duplicates.py` | `template_family`, `duplicate_of`, `data/manifests/duplicates.csv` |
| Schema and offset validation | `scripts/validate_documents.py` | pass/fail per record |
| Statistics and meaning-preservation check | `scripts/report_stats.py` | `<file>_report.md` |
| Annotation candidate list | `scripts/make_annotation_list.py` | `data/manifests/annotation_candidates.csv` |
| Spot checks | `scripts/preview_docs.py`, `scripts/show_removed.py` | Markdown previews |

Every record follows `schemas/document.schema.json`. All character offsets refer to `clean_text`.
`raw_text` keeps the extracted text before cleaning. Document IDs follow the case-insensitive order
of the source file paths, which is the same on Windows, macOS and Linux.

### Cleaning rules (conservative)

- Contract wording is never paraphrased, lower-cased, stemmed or "corrected".
- Inside a paragraph, runs of spaces and tabs become one space; paragraph breaks are kept.
- Standalone page numbers ("- 2 -", "Page 3 of 9") are removed. A lone number ("7") at the top or
  bottom of a page is removed only if such numbers appear on at least half of the pages, or follow
  the page count on at least 3 pages; otherwise it may be a clause number and is kept.
- PDF only: text repeated at the top or bottom of at least half of the pages (headers and footers) is removed.
- PDF only: a word split across lines with a hyphen is joined. The hyphen is dropped only when the
  joined word appears elsewhere in the same document ("pay-/ment" -> "payment"); otherwise it is
  kept ("non-/exclusive" -> "non-exclusive").
- DOCX only: automatic Word numbering (1. / 1.1 / (a)) is rebuilt and written before the paragraph,
  because Word does not store it in the paragraph text. Text inside content controls is kept.
- Scanned PDF pages are read with Tesseract OCR (300 dpi). OCR output is **not** corrected automatically;
  low-confidence pages and low-confidence words containing digits are flagged for a manual check instead.
- Every change is logged in `processing_warnings` for the affected document.

A meaning-preservation check (`report_stats.py`) compares numbers, amounts, dates, percentages,
negation and modal words (not, no, never, shall, must, may, unless, except) between `raw_text`
and `clean_text`. Tokens may only disappear through a logged removal.

### Clauses and schedules

- Clause starts come from ALeaseBERT `clause_number` annotations where present, otherwise from
  heading patterns ("1.", "Clause 2", "Article III", "Section 4"). Only top-level clauses are listed;
  `parent_clause_id` is not filled.
- Schedules, appendices, annexes and exhibits are found by short heading paragraphs ("SCHEDULE 1",
  "Exhibit A - Floor Plan"). Contents-list entries and SEC labels such as "EXHIBIT 10.1" are ignored.
- Numbered sections inside schedules are not top-level clauses of the agreement and are removed from
  `clauses` (their text stays in `clean_text` and in `schedules`). This is done only when the first
  schedule starts after the first quarter of the text and after at least one clause, so a schedule
  placed at the front (common in Malaysian tenancy agreements) cannot remove the body clauses.

## 3. Results (v1.0)

### ALeaseBERT (335 documents)

- 335/335 extracted, 335/335 valid against the schema, 335/335 pass the meaning-preservation check.
- 179 documents have source annotations; all source annotation spans were mapped to `clean_text` (0 unmapped).
- Words per document: median 7,067 (min 48, max 50,582); 3,519,437 words in total.
- Top-level clauses per document: median 16 (max 174); schedules/exhibits detected in 171 documents.

| Warning | Documents | Meaning |
| --- | --- | --- |
| page boundaries not available in source HTML | 335 | The source is HTML without pages; the whole document is stored as page 1 |
| clauses detected by heading pattern, not by source annotation | 171 | Clause starts found by heading rules; boundaries should be checked |
| schedule/appendix/exhibit section detected | 171 | See the `schedules` field |
| no source annotations | 156 | Document is in the unannotated part of ALeaseBERT |
| ignored earlier repeat of a schedule heading | 88 | A contents list mentioned the schedule; the later, real heading was used |
| removed numbered sections inside schedules from top-level clauses | 54 | See Section 2, "Clauses and schedules" |
| removed standalone page-number paragraph | 53 | Logged removal |
| no top-level clauses detected | 48 | No reliable clause headings; clause segmentation must be done manually |
| clauses start after the first schedule heading; kept | 38 | The first schedule is near the start, so nothing was removed; check structure |
| possible non-real-estate lease | 20 | Keyword in the title area; all 20 were reviewed manually (Section 4) |
| very short document | 5 | Under 300 words; all 5 were reviewed manually (Section 4) |

### CUAD

- All 510 PDFs open and extract; none is corrupted or password-protected.
- 4 PDFs contain scanned pages (8 pages in total): CUAD-PDF-0254 (p. 52), 0307 (pp. 72-73),
  0414 (p. 12) and 0420 (pp. 10-13). With `--ocr`, OCR produced text for all 8 pages; 3 pages had a
  mean word confidence below 80 and are flagged. In 0420 (a rate table), several amounts were read
  with low confidence, e.g. "$2,000,000." (38/100). Without OCR these files are listed in the failure report.
- File formats in the CUAD download: 510 PDF (some with the extension ".PDF"), 511 TXT (the same
  contracts plus a README), 1 JSON (annotations), 1 CSV (master clauses), 28 XLSX (label groups); no DOCX.
- v1.0 test set (CUAD-PDF-0001, 0010, 0032, 0055, 0068, 0081, 0089, 0093, 0097, 0106): 10/10 extracted,
  10/10 valid, 10/10 pass the meaning-preservation check. Headers/footers removed in 9, compound words
  joined with the hyphen kept in 6, schedules detected in 7. Every removed header/footer is a CUAD
  source stamp ("Source: <company>, <form>, <date>"), not contract text.
- These 10 are excluded from annotation because they are not leases.

## 4. Manual document review

Documents flagged as possibly not real-property leases, very short documents, and documents related
to them were read manually. Decisions and reasons are in `data/manifests/document_review.csv` (55 documents).

Keep criterion: real-property leases are kept, including commercial leases, subleases, lease
amendments and renewals, and land leases with tenancy clauses (TEAM_1_DATASET.md: "tenancy
agreements, lease agreements, commercial leases"). Resource-extraction rights, equipment leases and
documents that are not leases (including a lease summary) are excluded.

| Decision | Documents |
| --- | --- |
| KEEP | 12 |
| EXCLUDE: resource-extraction lease (oil, gas, minerals, geothermal) | 15 |
| EXCLUDE: not a lease | 19 |
| EXCLUDE: equipment lease | 9 |

Note: six Uxin share-subscription agreements were excluded because they share the party list and
high text similarity (0.76 or higher) with ALB-LEASE-0026, whose full text was checked; their own
titles were not opened.

## 5. Duplicates and template families

Similarity is computed on `clean_text`: word 5-gram shingles with numbers replaced, bottom-k MinHash
(k = 512) Jaccard estimate, deterministic hashing.

- Near duplicate (`duplicate_of`): similarity >= 0.90.
- Template family: documents linked by similarity >= 0.30, plus manual links.
- Thresholds were chosen after reading all 155 pairs with similarity >= 0.20 (2026-12-10).
- Three manual links join documents that are the same agreement but have low text similarity
  (different translations, or signature vs execution copy): see `data/manifests/manual_family_links.csv`.

Results over 345 documents (335 ALB + 10 CUAD): 0 exact duplicates, 28 documents marked
`duplicate_of`, 148 pairs >= 0.30, 37 families with more than one document (110 documents,
largest 8), 272 families in total. Every related pair recorded in the review is in the same family,
except ALB-LEASE-0113 and 0273 (two unrelated equipment schedules, similarity 0.00; both excluded).

**For splitting:** keep every member of a `template_family` in the same split (TEAM_1_DATASET.md,
"Create leakage-safe splits").

## 6. Annotation candidates

`data/manifests/annotation_candidates.csv` gives one recommendation per document; nothing is deleted
and the final choice is Member 2's.

| Recommendation | Documents | Meaning |
| --- | --- | --- |
| ANNOTATE | 270 | Lease, not excluded, not a near duplicate. 238 template families; 142 have ALeaseBERT source annotations; 148 have schedules; 33 have no detected clauses |
| SKIP_DUPLICATE | 22 | Near duplicate of a kept document; annotate the original only |
| CHECK | 0 | All short documents have been reviewed |
| EXCLUDED | 53 | 43 excluded in the review, 10 CUAD test PDFs |

## 7. Tests

`tests/run_tests.py` runs 47 end-to-end checks on synthetic fixtures (`tests/make_pdf_fixtures.py`,
`tests/make_docx_fixtures.py`, `tests/fixtures/aleasebert/`). They cover:

- PDF: searchable, scanned, poor-quality scanned, rotated, damaged and password-protected files,
  headers and footers, hyphenation (removed and kept), and a clause number that must not be taken as a page number.
- DOCX: multi-level and restarted numbering, headings, tables, merged cells, content controls and schedules.
- ALeaseBERT format: source-annotation mapping, two clause numbers in one paragraph, exhibit sections and file checksums.
- Schedule-heading rules, the download script's checksum and safe-unzip logic, offsets of every
  paragraph, clause, table and schedule, schema validation, and identical output on a rerun.

All 47 pass. In the clean scanned fixture, OCR read "RM900.00" as "RMg00.00" (word confidence 43),
which the low-confidence digit check reported.

## 8. Changes from v0.2 to v1.0

`clean_text` of all ALeaseBERT documents is unchanged; document IDs, duplicates and families are unchanged.

| Change | Effect |
| --- | --- |
| Numbered sections inside schedules removed from top-level clauses | ALB clauses 9,976 -> 8,326; 54 ALB and 2 CUAD documents affected |
| One clause per start position (two clause numbers in one ALB paragraph) | 40 zero-length clauses removed |
| ALB checksum taken from the file bytes instead of the decoded text | Same values for the current files (they use LF line endings) |
| Lone numbers removed as page numbers only when they behave like page numbers | Across all 510 CUAD PDFs, 195 lone numbers in 66 documents are now kept (checked samples are section numbers); in the 10 test PDFs only one "40" is now kept |
| Hyphen kept in compound words split across lines | e.g. "non-exclusive" instead of "nonexclusive"; 6 of 10 CUAD test PDFs affected |
| Partly scanned PDFs without OCR are listed in the failure report | Status `extracted_with_problems` |
| DOCX: content controls read; numbering follows shared and restarted lists | No DOCX in v1.0 data; tested on fixtures |
| File order (and so IDs) made independent of the operating system; ".PDF" files found on every system | IDs on Windows unchanged |
| Package versions pinned in `requirements-data.txt` | Same `clean_text` on rerun |

## 9. Known limitations

- **No Malaysian documents.** All processed agreements are US (and a few other) commercial and
  property leases in English; `jurisdiction` is "unknown" for all records.
- **Clause segmentation is heuristic** for 171 ALB documents and all PDFs; only top-level clauses
  are listed and `parent_clause_id` is empty. 48 ALB documents (33 of them in the ANNOTATE list)
  have no detected top-level clauses, mainly because:
  - the source HTML puts the whole agreement in one paragraph (e.g. ALB-LEASE-0012, 0017, 0129);
  - UK-style numbering without a full stop ("1 Definitions") is not recognised (e.g. ALB-LEASE-0310).
- **Schedule detection is heuristic** (headings such as "SCHEDULE 1", "Exhibit A"); boundaries should be checked.
  In 38 ALB documents the first schedule is near the start, so clauses after it were kept.
- **Paragraph roles** (title, recital, definition, signature) are kept in the text but only DOCX records set `paragraph.kind`.
- **The source text itself is sometimes out of order** (e.g. ALB-LEASE-0310 "is made the 16THIS AGREEMENT th day";
  ALB-LEASE-0147 has the rent amount after the sentence). Text is kept as the source gives it.
- **Some page numbers stay in the text** when they share a text block with contract text
  (e.g. CUAD-PDF-0081, pages 18 and 24) or appear only once.
- **No page boundaries for ALeaseBERT**, because the source is HTML.
- **OCR is flagged, not corrected.** Amounts and dates on OCR pages must be checked against the image.
- **DOCX extraction is tested on synthetic fixtures only**, because no public DOCX leases were found.
- **Template families depend on a similarity threshold**; families of translated or re-typed copies
  are only found when linked manually.
- **Document IDs follow file order.** This is stable for the fixed ALeaseBERT and CUAD releases;
  Malaysian sources added later need IDs assigned from a manifest instead.
- **Two empty documents would count as exact duplicates** of each other; no document in v1.0 is empty.

## 10. Reproducing v1.0

```
pip install -r requirements-data.txt
python scripts/download_data.py
python scripts/extract_aleasebert.py --version v1.0
python scripts/extract_pdf.py --input data/raw/cuad/CUAD_v1/full_contract_pdf --source-id SRC-CUAD --prefix CUAD-PDF- --limit 10 --version v1.0
python scripts/find_duplicates.py data/processed/aleasebert_v1.0.jsonl data/processed/cuad_pdf_v1.0.jsonl
python scripts/validate_documents.py data/processed/aleasebert_v1.0.jsonl
python scripts/validate_documents.py data/processed/cuad_pdf_v1.0.jsonl
python scripts/report_stats.py data/processed/aleasebert_v1.0.jsonl
python scripts/make_annotation_list.py data/processed/aleasebert_v1.0.jsonl data/processed/cuad_pdf_v1.0.jsonl
python tests/make_pdf_fixtures.py
python tests/make_docx_fixtures.py
python tests/run_tests.py
```

Extraction must be followed by `find_duplicates.py`, because re-extraction clears `template_family`
and `duplicate_of`. OCR additionally needs the Tesseract program (v1.0 used Tesseract 5.5.3; the
v1.0 test set needs no OCR).

SHA-256 of the v1.0 output files (Windows, Python 3.10, package versions in `requirements-data.txt`).
A rerun with the same versions should give the same files:

| File | SHA-256 |
| --- | --- |
| `aleasebert_v1.0.jsonl` | `AE262CD6D677EE16D9CFB6A5F19E97EAE1508B4C871A431CAB4819DA226E453E` |
| `aleasebert_source_annotations_v1.0.jsonl` | `2684E8CE17022B14737478427D8630D889813D0C7ED204C2AF1E3CEA5DCFF923` |
| `cuad_pdf_v1.0.jsonl` | `2D59594E733B8927C63240848A45A352EF5C5EABB407EE8D584C2C7B4023C130` |
