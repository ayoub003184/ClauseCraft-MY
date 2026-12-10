# Data Processing Report (Team 1, Member 1)

Status: processing version **v0.2**, prepared on 2026-12-11 before the v1.0 freeze.
The figures will be regenerated with the same commands when v1.0 is frozen.

This report is for Member 2 (annotation, splits and release) and for the project report.
It covers what was collected, how it was processed, what was checked and what is still uncertain.

## 1. Sources

All sources are listed in `data/manifests/public_sources.csv` with licence, redistribution status
and download method. Raw files are kept out of Git (`data/raw/`); see `docs/data/download_instructions.md`.

| Source | Used in v1 | Role |
| --- | --- | --- |
| ALeaseBERT (`SRC-ALB`) | Yes, all 335 documents | Main corpus of lease agreements; 179 come with source annotations |
| CUAD v1 (`SRC-CUAD`) | 10 PDFs | Real-PDF extraction test set only. CUAD contains **no lease agreements** (no lease category among its contract-type folders and no file name containing "lease") |
| ContractNLI (`SRC-CNLI`) | No | Reviewed as a reference for evidence spans and "not mentioned" handling (NDAs, not leases) |
| LEDGAR via LexGLUE (`SRC-LEDGAR`) | No | Reviewed; single provisions rather than full agreements, so not annotation-ready documents |
| Material Contracts Corpus (`SRC-MCC`) | No | Reviewed; best candidate for more leases in v1.1 (CC BY-NC-SA 4.0; subset download by contract type) |
| SEC EDGAR (`SRC-EDGAR`) | No | Reviewed; original source of ALeaseBERT, CUAD and MCC, so MCC is preferred to crawling EDGAR |

ALeaseBERT is the only public, annotated lease dataset found. No public annotated Malaysian tenancy
dataset was found (see the search log in `docs/data/malaysian_source_search.md`).

## 2. Processing pipeline

| Step | Script | Output |
| --- | --- | --- |
| ALeaseBERT HTML and source annotations | `scripts/extract_aleasebert.py` | `aleasebert_<ver>.jsonl`, `aleasebert_source_annotations_<ver>.jsonl` |
| PDF (searchable and scanned) | `scripts/extract_pdf.py` (`--ocr` for scanned pages) | `<source>_pdf_<ver>.jsonl`, `<source>_pdf_<ver>_failures.csv` |
| DOCX | `scripts/extract_docx.py` | `<source>_docx_<ver>.jsonl`, failure report |
| Schedules, appendices, exhibits | `scripts/structure.py` (used by all extractors) | `schedules` field |
| Duplicates and template families | `scripts/find_duplicates.py` | `template_family`, `duplicate_of`, `data/manifests/duplicates.csv` |
| Schema and offset validation | `scripts/validate_documents.py` | pass/fail per record |
| Statistics and meaning-preservation check | `scripts/report_stats.py` | `<file>_report.md` |
| Annotation candidate list | `scripts/make_annotation_list.py` | `data/manifests/annotation_candidates.csv` |

Every record follows `schemas/document.schema.json`. All character offsets refer to `clean_text`,
which is frozen per processing version. `raw_text` keeps the extracted text before cleaning.

### Cleaning rules (conservative)

- Contract wording is never paraphrased, lower-cased, stemmed or "corrected".
- Inside a paragraph, runs of spaces and tabs become one space; paragraph breaks are kept.
- Standalone page numbers ("- 2 -", "Page 3 of 9") are removed.
- PDF only: text repeated at the top or bottom of at least half of the pages (headers and footers) is removed.
- PDF only: a line-break hyphen is repaired only when two lower-case word parts are split across lines.
- DOCX only: automatic Word numbering (1. / 1.1 / (a)) is rebuilt and written before the paragraph,
  because Word does not store it in the paragraph text.
- Scanned PDF pages are read with Tesseract OCR (300 dpi). OCR output is **not** corrected automatically;
  low-confidence pages and low-confidence words containing digits are flagged for a manual check instead.
- Every change is logged in `processing_warnings` for the affected document.

A meaning-preservation check (`report_stats.py`) compares numbers, amounts, dates, percentages,
negation and modal words (not, no, never, shall, must, may, unless, except) between `raw_text`
and `clean_text`. Tokens may only disappear through a logged removal.

## 3. Results

### ALeaseBERT (335 documents)

- 335/335 extracted, 335/335 valid against the schema, 335/335 pass the meaning-preservation check.
- 179 documents have source annotations; all source annotation spans were mapped to `clean_text` (0 unmapped).
- Words per document: median 7,067 (min 48, max 50,582); 3,519,437 words in total.
- Top-level clauses per document: median 18; schedules/exhibits detected in 171 documents.

| Warning | Documents | Meaning |
| --- | --- | --- |
| page boundaries not available in source HTML | 335 | The source is HTML without pages; the whole document is stored as page 1 |
| clauses detected by heading pattern, not by source annotation | 171 | Clause starts found by heading rules; boundaries should be checked |
| schedule/appendix/exhibit section detected | 171 | See the `schedules` field |
| no source annotations | 156 | Document is in the unannotated part of ALeaseBERT |
| ignored earlier repeat of a schedule heading | 88 | A contents list mentioned the schedule; the later, real heading was used |
| removed standalone page-number paragraph | 53 | Logged removal |
| no top-level clauses detected | 48 | No reliable clause headings; clause segmentation must be done manually |
| possible non-real-estate lease | 20 | Keyword in the title area; all 20 were reviewed manually (Section 4) |
| very short document | 5 | Under 300 words; may be an excerpt or amendment |

### CUAD (all 510 PDFs checked; 10 kept as a test set)

- 510/510 PDFs opened and extracted; none corrupted or password-protected.
- 4 PDFs contain scanned pages (8 pages in total): CUAD-PDF-0254 (p. 52), 0307 (pp. 72-73),
  0414 (p. 12) and 0420 (pp. 10-13). OCR produced text for all 8 pages; 3 pages had a mean word
  confidence below 80 and are flagged for a manual check. In 0420 (a rate table), several amounts
  were read with low confidence, e.g. "$2,000,000." (38/100).
- Headers/footers removed in 338 documents, hyphenation repaired in 172, page numbers removed in 115.
- 510/510 pass the meaning-preservation check.
- File formats in the CUAD download: 510 PDF, 511 TXT (the same contracts plus a README), 1 JSON
  (annotations), 1 CSV (master clauses), 28 XLSX (label groups); no DOCX.
- Only 10 PDFs (CUAD-PDF-0001, 0010, 0032, 0055, 0068, 0081, 0089, 0093, 0097, 0106) are in the v1
  manifests, as a real-PDF test set. They are excluded from annotation because they are not leases.

## 4. Manual document review

Documents flagged as possibly not real-property leases, and documents related to them, were read
manually. Decisions and reasons are in `data/manifests/document_review.csv` (50 documents).

Keep criterion: real-property leases are kept, including commercial leases and land leases with
tenancy clauses (TEAM_1_DATASET.md: "tenancy agreements, lease agreements, commercial leases").
Resource-extraction rights, equipment leases and documents that are not leases are excluded.

| Decision | Documents |
| --- | --- |
| KEEP | 9 |
| EXCLUDE: resource-extraction lease (oil, gas, minerals, geothermal) | 15 |
| EXCLUDE: not a lease | 17 |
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
| ANNOTATE | 268 | Lease, not excluded, not a near duplicate. 236 template families; 140 have ALeaseBERT source annotations; 148 have schedules; 32 have no detected clauses |
| SKIP_DUPLICATE | 22 | Near duplicate of a kept document; annotate the original only |
| CHECK | 4 | Very short documents (ALB-LEASE-0016, 0024, 0137, 0147); quick decision needed |
| EXCLUDED | 51 | 41 excluded in the review, 10 CUAD test PDFs |

## 7. Tests

`tests/run_tests.py` runs 26 end-to-end checks on synthetic fixtures (`tests/make_pdf_fixtures.py`,
`tests/make_docx_fixtures.py`): searchable, scanned, poor-quality scanned, rotated, damaged and
password-protected PDFs; DOCX numbering, headings, tables, merged cells and schedules; offsets of every
paragraph, clause, table and schedule; schema validation; and identical output on a rerun.
All 26 pass. In the clean scanned fixture, OCR read "RM900.00" as "RMg00.00" (word confidence 43),
which the low-confidence digit check reported.

## 8. Known limitations

- **No Malaysian documents.** All processed agreements are US (and a few other) commercial and
  property leases in English; `jurisdiction` is "unknown" for all records.
- **Clause segmentation is heuristic** for 171 ALB documents and all PDFs; 48 ALB documents
  (32 of them in the ANNOTATE list) have no detected top-level clauses.
- **Schedule detection is heuristic** (headings such as "SCHEDULE 1", "Exhibit A"); boundaries should be checked.
- **No page boundaries for ALeaseBERT**, because the source is HTML.
- **OCR is flagged, not corrected.** Amounts and dates on OCR pages must be checked against the image.
- **DOCX extraction is tested on synthetic fixtures only**, because no public DOCX leases were found.
- **Template families depend on a similarity threshold**; families of translated or re-typed copies
  are only found when linked manually.

## 9. Reproducing the results

```
pip install -r requirements-data.txt
python scripts/extract_aleasebert.py
python scripts/extract_pdf.py --input data/raw/cuad/CUAD_v1/full_contract_pdf --source-id SRC-CUAD --prefix CUAD-PDF- --limit 10
python scripts/find_duplicates.py data/processed/aleasebert_v0.2.jsonl data/processed/cuad_pdf_v0.2.jsonl
python scripts/validate_documents.py data/processed/aleasebert_v0.2.jsonl
python scripts/validate_documents.py data/processed/cuad_pdf_v0.2.jsonl
python scripts/report_stats.py data/processed/aleasebert_v0.2.jsonl
python scripts/make_annotation_list.py data/processed/aleasebert_v0.2.jsonl data/processed/cuad_pdf_v0.2.jsonl
python tests/make_pdf_fixtures.py
python tests/make_docx_fixtures.py
python tests/run_tests.py
```

Extraction must be followed by `find_duplicates.py`, because re-extraction clears `template_family`
and `duplicate_of`. OCR additionally needs the Tesseract program.
