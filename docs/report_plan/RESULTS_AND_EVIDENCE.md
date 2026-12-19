# Results and Evidence Guide for the Report

This file is a fact-checking aid for the report team. It is not a replacement for reading the linked result files, checking raw outputs and reproducing values where required. Cite the repository evaluation documents as project artifacts, and cite academic sources for research claims.

## Dataset facts

- The v1.0 source-gold release contains 142 source-annotated agreements after review and duplicate exclusion. Its split has 99 training, 21 validation and 22 protected test documents, with zero template-family overlap.
- Labels were imported from ALeaseBERT and mapped to ClauseCraft processing text. They are not independently created or adjudicated Malaysian tenancy judgments.
- The release contains 1,107 mapped entity spans across seven supported source-equivalent labels and 676 clause-topic labels across nine labels.
- The source is predominantly mixed-jurisdiction commercial leases. It does not establish Malaysian residential missing-term labels, party-specific legal-risk judgments or human reference summaries.
- Annotation quality documentation says 128 eligible unannotated documents remain in a manual annotation queue. Do not claim inter-annotator agreement for imported source labels.

Verify these counts in `docs/data/annotation_quality_report.md`, `docs/data/dataset_datasheet.md` and the release manifests before final submission.

## Main source-gold benchmark

Reference: `docs/model/SOURCE_GOLD_EVALUATION.md`.

| Task and split | Result to report | Interpretation and caution |
| --- | --- | --- |
| Entity extraction, validation | Hybrid exact F1 0.0263; partial F1 0.1231; normalization accuracy 0.3333 | Very weak exact span transfer. Broad source party/property spans differ from the system's narrower target spans. |
| Entity extraction, protected test | Hybrid exact F1 0.0270; partial F1 0.0755; normalization accuracy 0.4821 | Do not claim task readiness. Imported labels and target-span definitions differ. |
| Clause classification, validation | TF-IDF logistic regression micro F1 0.5516, macro F1 0.5379; Malaysian hybrid micro F1 0.4178 | The simpler source-domain baseline outperforms the Malaysian lexical hybrid on this source. |
| Clause classification, protected test | TF-IDF logistic regression micro F1 0.5263, macro F1 0.5181; Malaysian hybrid micro F1 0.3665 | Indicates domain shift and limited transfer. Include precision and recall for a fuller comparison. |
| Legal-BERT, validation | Entity token F1 0.6219 on 745 train / 209 validation windows; clause micro F1 0.2474 on 369 / 98 examples | Token F1 is not comparable with document span F1. Clause result trails TF-IDF logistic regression. |
| Review and summarisation | Not evaluated on source gold | No adjudicated findings or summary references. Do not substitute synthetic tests or rule outputs as human effectiveness evaluation. |
| Generation | Eight synthetic Malaysian development term-sheet cases; 1.0000 inclusion, value-match, traceability and verification rates for hybrid | Engineering development evidence only, too small and synthetic to establish general performance. |
| Defect checks | 10/10 injected defects blocked; 6/6 semantic-drift edits rejected/reverted | Demonstrates tested safeguards on injected cases, not a population detection rate or lawyer validation. |

## Synthetic development results

Reference: `docs/model/EVALUATION_REPORT.md`.

- The report labels these as synthetic development results on four held-out agreements from unseen synthetic template families and eight synthetic generation cases.
- The proposed hybrid's high scores must be presented next to the public source-gold results, with the sample size and data type stated prominently.
- The synthetic review findings include strong development precision/recall and evidence-compliance results, but there is no human-adjudicated real-data review benchmark. They do not show real-world legal effectiveness.
- Fixed-template and prompt-only comparison results are generated development comparisons. Do not imply that a live external LLM was used unless configuration and logs confirm this.

## What can and cannot be concluded

**Evidence supports:** the prototype implements an end-to-end workflow; its term verifier catches specified injected deviations in the tested cases; evidence spans and API outputs can be exercised; source-domain performance is materially weaker than synthetic development scores; data mismatch and domain shift are important limitations.

**Evidence does not support:** that the tool gives reliable legal advice; that rules identify all risks; that summaries are complete or preferred by users; that non-residential profiles are validated; that generated clauses are legally correct; that closed-loop generation outperforms baselines on a representative real-world test set; or that a Malaysian legal-domain dataset has been independently annotated to a measured agreement level.

## Required analyses for the paper

- For each RQ, state **answered**, **partially answered**, or **not answered** and cite the exact experiment. Explain why.
- Discuss the source-gold failure cases, label/target-span mismatch and jurisdiction/template shift. Do not frame weak transfer solely as a limitation with no research value.
- Include at least one error analysis grounded in actual prediction/reference examples, after checking permissions and protected-test handling.
- Explain that document-family split reduces template leakage but does not establish national or jurisdictional representativeness.
- Distinguish confidence scores, rule matches, model metrics, software tests and human evaluation.
- State that extraction and type-detection features use heuristics where applicable. The newly added agreement profiles are experimental English rules.
- Never fabricate a missing user study, lawyer review, Malaysian corpus, annotation agreement statistic, legal citation or baseline result.

## Reproduction and audit trail

Use the exact commands and prerequisites in `docs/model/SOURCE_GOLD_EVALUATION.md`. Record the commit, Python/dependency versions, dataset release, split, configuration, random seed and output directory. Protected test gold is intentionally excluded from the repository. Do not publish or reconstruct the private labels or test error text.
