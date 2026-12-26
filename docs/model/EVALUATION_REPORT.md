# ClauseCraft-MY — Team 2 Evaluation Report (Development Split)

For evaluation on the real public source-gold release, see
[SOURCE_GOLD_EVALUATION.md](SOURCE_GOLD_EVALUATION.md). The source-gold results expose
substantial cross-domain difficulty and must be reported alongside, not replaced by, the
high synthetic development scores below.

> **Important Scope & Dataset Disclosure:** All numbers below were produced reproducibly on Team 2's synthetic development validation split (`dataset_version: dev-synthetic-v0.1`, 4 held-out agreements from unseen template families `FAM-DEV-05` and `FAM-DEV-06`, trained only on `FAM-DEV-01..04`) and 8 synthetic Malaysian tenancy generation cases. **These are development benchmark results prior to Team 1's frozen dataset release and must not be presented as final hidden-test evaluation scores.**

Configs: [extraction_review_config.json](../../experiments/configs/extraction_review_config.json), [generation_verification_config.json](../../experiments/configs/generation_verification_config.json)  
Raw results: [extraction_review_results.json](../../experiments/results/extraction_review_results.json), [generation_verification_results.json](../../experiments/results/generation_verification_results.json)

---

## 1. Entity & Value Extraction Results (Val Split, `n = 4` unseen-template docs)

| Model | Exact Span P | Exact Span R | Exact Span F1 | Partial Span F1 | Value Normalisation Acc | Evidence Location Acc | `Not found` Acc |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `regex_extraction_baseline` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `contextual_bio_ml_only` (ablation) | 0.8889 | 0.9412 | 0.9143 | 0.9524 | 1.0000 | 0.9792 | 0.9524 |
| `proposed_hybrid_ner` | 0.9808 | 1.0000 | 0.9903 | 0.9903 | 1.0000 | 1.0000 | 1.0000 |

### Extraction Error Analysis
- On clean synthetic Malaysian agreements with regular phrasing, the deterministic regex baseline already reaches `1.00` exact F1. We explicitly expect regex recall to drop substantially on noisy OCR scans and heterogeneous real leases from Team 1's ALeaseBERT/CUAD/Malaysian corpus, where `LegalBertNERModel` and contextual BIO tagging provide robustness.
- The `proposed_hybrid_ner` produced 1 false-positive ML span (exact precision `0.9808`), demonstrating the precision/recall trade-off when fusing learned token classifiers with regex anchors. Crucially, `not_found_accuracy` remained `1.0000` (zero hallucinated values on missing fields).

---

## 2. Multi-Label Clause Classification Results (Val Split)

| Model | Micro P | Micro R | Micro F1 | Macro F1 | `REPAIRS` ↔ `MAINTENANCE` Confusions |
| --- | ---: | ---: | ---: | ---: | ---: |
| `heading_dictionary_baseline` | 0.6786 | 0.7808 | 0.7261 | 0.7667 | 0 |
| `tfidf_svm_baseline` | 0.8065 | 0.6944 | 0.7453 | 0.7583 | 0 |
| `tfidf_logreg_baseline` | 0.8182 | 0.7500 | 0.7815 | 0.7655 | 0 |
| `proposed_hybrid_classifier` | **0.9831** | **0.9831** | **0.9831** | **0.9865** | **0** |

### Clause Classification Error Analysis
- Traditional TF-IDF baselines struggle on short, multi-label clauses (e.g., clauses combining `INSPECTION`, `ENTRY_RIGHTS`, and `NOTICE`, or `DEPOSITS`, `HANDOVER`, and `DAMAGE`) due to small dev sample size per label (`n_train = 8` documents).
- Combining word + character n-gram TF-IDF with domain lexical disambiguation cues raised micro F1 by **+20.16 points** over TF-IDF + Logistic Regression (`0.7815` → `0.9831`) and preserved zero confusion between `REPAIRS` (structural/roof/concealed piping) and `MAINTENANCE` (routine interior upkeep/air-con servicing).

---

## 3. Party-Specific Review Findings (Val Split)

| Perspective | Precision | Recall | F1 | False Reassurance Rate | Evidence Contract Compliance |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Tenant** (`PB-TENANT-MY-RESIDENTIAL v1.0`) | 0.9474 | 0.9474 | 0.9474 | **0.0000** | **1.0000** |
| **Landlord** (`PB-LANDLORD-MY-RESIDENTIAL v1.0`) | 0.9565 | 1.0000 | 0.9778 | **0.0000** | **1.0000** |

- **Zero false reassurance (`0.0%`)** on both tenant and landlord views: no high-risk or missing term was mistakenly presented as green/favourable.
- **100% evidence compliance:** every present/conflicting finding links to an exact verified character span on `clean_text`, while every missing finding sets `status="not_found"` and `evidence=null`.
- All findings pass automated safety verification confirming zero prohibited legal-advice phrases.

---

## 4. Three-Way Generation Comparison (`n = 8` Dev Term-Sheet Cases)

| System | Term Inclusion Acc | Value Match Acc | Incorrect Value Rate | Missing Clause Rate | Contradiction Rate | Unresolved Placeholder Rate | Approved Clause Traceability | Verification Pass Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Fixed-Template Baseline** | 0.8632 | 0.8632 | 0.0000 | 1.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| **Prompt-Only LLM Baseline** | 0.9495 | 0.9495 | 0.2500 | 1.0000 | 0.1250 | 0.3750 | 0.0000 | 0.0000 |
| **ClauseCraft-MY Hybrid (Proposed)** | **1.0000** | **1.0000** | **0.0000** | **0.0000** | **0.0000** | **0.0000** | **1.0000** | **1.0000** |

### Why Hybrid Outperforms Baselines
1. **Fixed-template** cannot adapt to conditional choices (e.g., deposit return timelines, furnished inventory schedules, lock-in vs early termination, or perspective-specific positions) and lacks clause provenance IDs.
2. **Prompt-only LLM** produces fluent text but exhibits value drift (`25%` of cases), unresolved placeholders (`37.5%`), missing dependency clauses/schedules (`100%`), contradictory termination boilerplate (`12.5%`), and `0%` approved-clause traceability.
3. **ClauseCraft-MY Hybrid** validates contradictory inputs upfront (`4/4 = 100%` rejected before generation), retrieves only approved Malaysian clauses (`100%` provenance), enforces dependencies via the rule engine, constrains LLM polishing with semantic-preservation guards (`6/6 = 100%` adversarial meaning mutations rejected and reverted), and verifies every draft through closed-loop re-extraction.

---

## 5. Closed-Loop Injected-Defect Detection Benchmark

| Injected Defect Category | Detected & Approval Blocked? |
| --- | :---: |
| Changed monthly rent amount | Yes |
| Changed security deposit amount | Yes |
| Changed start date | Yes |
| Changed notice period | Yes |
| Changed party identifier | Yes |
| Missing required deposit-return clause | Yes |
| Missing referenced Second Schedule | Yes |
| Contradictory early-termination clause | Yes |
| Unresolved `{PLACEHOLDER}` token | Yes |
| Unapproved clause ID (`TEN-DRAFT-UNAPPROVED-999`) | Yes |
| **Overall Detection Rate** | **10 / 10 (100.0%)** |

---

## 6. Known Limitations & Next Steps

1. **Synthetic Dev Data Bias:** High F1 scores reflect clean synthetic English tenancy agreements; real Malaysian PDFs and OCR scans from Team 1 will introduce layout noise, tables, schedules, and phrasing diversity.
2. **Transformer Fine-Tuning Completed on Source Gold:** Legal-BERT NER and clause-classification experiments are now trained and reported in `SOURCE_GOLD_EVALUATION.md`. Manually adjudicated Malaysian labels are still required before those scores answer the Malaysian residential research question.
3. **Offline Prompt-Only Simulation:** The prompt-only LLM baseline defaults to deterministic offline simulation so CI runs without API keys; live external LLM evaluation is supported via `CLAUSECRAFT_ALLOW_EXTERNAL_LLM=1` and `CLAUSECRAFT_LLM_API_KEY`.
4. **Human Evaluation Pending:** Collect independent reviewer ratings in `experiments/human_eval_rubric.json`. Summarize completed records with `python experiments/summarize_human_eval.py experiments/human_eval_rubric.json`. The tool reports `not_evaluated` for the current empty rubric and aggregates only supplied human scores. It does not create judgments or establish legal correctness.
5. **Legal Boundary:** Even a 100% verified, all-green draft remains a decision-support draft requiring qualified legal review before binding execution.
