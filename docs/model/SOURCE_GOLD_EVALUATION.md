# Source-Gold Model Evaluation

Dataset: **v1.0-source-gold**
Processing: **v1.0**
Split: template-family safe, seed 42

This evaluation replaces synthetic-only model claims with a reproducible public-source
benchmark. The source is ALeaseBERT, so the results measure cross-jurisdiction lease
extraction and clause-topic transfer—not Malaysian legal correctness.

Raw results:

- `experiments/results/v1.0-source-gold-validation/`
- `experiments/results/v1.0-source-gold-test/`

## Leakage checks

| Evaluation | Training documents | Evaluation documents | Template-family overlap |
| --- | ---: | ---: | ---: |
| Validation | 99 | 21 | 0 |
| Protected test | 120 (train + validation) | 22 | 0 |

The protected test was run once after the model/data integration was fixed. Test gold and
test error text are not committed.

## Entity extraction

### Validation

| Model | Exact F1 | Partial F1 | Normalisation accuracy |
| --- | ---: | ---: | ---: |
| Regex baseline | 0.0000 | 0.0303 | 0.0000 |
| Contextual BIO, ML only | 0.0017 | 0.0150 | 0.2228 |
| Proposed hybrid NER | **0.0263** | **0.1231** | **0.3333** |

### Protected test

| Model | Exact F1 | Partial F1 | Normalisation accuracy |
| --- | ---: | ---: | ---: |
| Regex baseline | 0.0095 | 0.0095 | **1.0000** |
| Contextual BIO, ML only | 0.0017 | 0.0091 | 0.3333 |
| Proposed hybrid NER | **0.0270** | **0.0755** | 0.4821 |

Exact scores are low because ALeaseBERT frequently labels broad party/property passages,
whereas ClauseCraft-MY extraction prefers the smallest useful value span. Partial F1 shows
that the hybrid improves evidence overlap, but a manually adjudicated Malaysian corpus is
required before claiming task-level readiness.

`Not found` accuracy is intentionally not reported: source-imported labels do not say
whether an absent field is genuinely missing or simply unannotated.

## Clause classification

### Validation

| Model | Micro precision | Micro recall | Micro F1 | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| Heading dictionary | 0.2362 | 0.5840 | 0.3364 | 0.4098 |
| TF-IDF logistic regression | 0.3938 | 0.9200 | **0.5516** | **0.5379** |
| TF-IDF SVM | 0.3559 | **0.9680** | 0.5204 | 0.5142 |
| Malaysian hybrid classifier | 0.3653 | 0.4880 | 0.4178 | 0.4012 |

### Protected test

| Model | Micro precision | Micro recall | Micro F1 | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| Heading dictionary | 0.1703 | 0.6548 | 0.2703 | 0.3670 |
| TF-IDF logistic regression | **0.3636** | 0.9524 | **0.5263** | **0.5181** |
| TF-IDF SVM | 0.3158 | **1.0000** | 0.4800 | 0.4644 |
| Malaysian hybrid classifier | 0.2754 | 0.5476 | 0.3665 | 0.4770 |

The traditional TF-IDF logistic baseline is the best source-domain model. The hybrid's
Malaysian residential lexical cues do not transfer cleanly to heterogeneous commercial
leases. This is a meaningful domain-shift result and supports the project's research gap:
public lease data alone is insufficient for high-confidence Malaysian residential review.

## Legal-BERT fine-tuning

The optional transformer experiments were run on an NVIDIA RTX 4050 Laptop GPU using
`nlpaueb/legal-bert-small-uncased` (CC BY-SA 4.0), PyTorch 2.15.0 + CUDA 13.2 and
Transformers 5.27.1. Template-family overlap remains zero.

| Task | Training examples | Validation examples | Validation result |
| --- | ---: | ---: | ---: |
| Entity token classification | 745 entity-centred windows | 209 windows | **0.6219 token F1** |
| Multi-label clause classification | 369 labelled clauses | 98 clauses | **0.2474 micro F1** |

The entity score is token-level and is not comparable to the document-level exact/partial
span table above. The clause transformer underperforms TF-IDF logistic regression
(`0.5516` micro F1), consistent with limited labelled clauses and source-domain mismatch.
Raw results are stored in `experiments/results/legalbert_ner_source_gold_results.json` and
`experiments/results/legalbert_clause_source_gold_results.json`.

## Review and summarisation boundary

The source-gold release has no adjudicated tenant/landlord findings, missing-term labels or
summary references. Review F1 is therefore marked **not evaluated**, rather than reported
as zero or inferred from automatic rules. Synthetic development tests continue to verify
the software contracts, evidence links and safety rules, but they are not final legal
effectiveness evidence.

## Generation and verification

Generation remains evaluated on eight structured Malaysian development cases because
ALeaseBERT does not provide term sheets for controlled generation. The proposed hybrid
retains 1.0000 term inclusion, value match, approved-clause traceability and verification
pass rates; all 10 injected defects and all six semantic-drift edits are blocked. These are
engineering tests, not lawyer validation of contractual wording.

## Reproduction

```powershell
python experiments/run_all_experiments.py `
  --docs data/processed/aleasebert_v1.0.jsonl `
  --annotations data/releases/v1.0-source-gold/annotations_train_val.jsonl `
  --dataset-version v1.0-source-gold `
  --eval-split val `
  --out-dir experiments/results/v1.0-source-gold-validation
```

The final test additionally requires the ignored private test annotations generated with
`scripts/build_dataset_release.py --include-test-gold`.

Transformer experiments additionally require a CUDA-enabled PyTorch wheel and
`requirements-transformers.txt`. Their weights are written to the ignored `.models/`
directory.
