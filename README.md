# ClauseCraft-MY

ClauseCraft-MY is a research prototype for evidence-linked review and controlled
generation of Malaysian residential tenancy agreements. The repository combines:

- a reproducible legal-document collection and preprocessing pipeline;
- clause, term and obligation extraction;
- tenant- and landlord-specific agreement review;
- risk, positive-point and missing-clause findings with evidence spans;
- controlled contract generation and closed-loop verification; and
- API, export and demonstration interfaces.

This is a research and decision-support system, not a substitute for advice from a
qualified Malaysian lawyer.

## Setup

Python 3.10 or newer is required. Create an isolated environment and install both
the application and data-pipeline dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-data.txt
```

OCR uses the external Tesseract program when available. On Windows, where a system
installer is unavailable, install the pinned portable backend and English model:

```powershell
python scripts/setup_ocr.py
```

Team 1 froze data-processing version 1.0 using Tesseract 5.5.3. OCR engine or model
changes require a new processing version because text and offsets can change.

## Tests

Run the model, API, integration and regression tests:

```powershell
python -m pytest
```

Run the deterministic data-processing tests:

```powershell
python tests/run_tests.py
```

## Data pipeline

Raw and processed legal documents are excluded from Git. Follow
[`docs/data/download_instructions.md`](docs/data/download_instructions.md) to
download the approved public sources and reproduce the frozen processed dataset.
Source, licence, review, duplicate and annotation-candidate records are stored in
`data/manifests/`.

Build the validated, template-family-safe source-gold release after processing
ALeaseBERT:

```powershell
python scripts/build_dataset_release.py
```

The committed release contains 99 training, 21 validation and 22 protected test IDs.
Test gold remains ignored. Use `--include-test-gold` only for the controlled final
evaluation environment.

## Main documentation

- [Results notebook](notebooks/ClauseCraft-MY_Results.ipynb): visual exploration of data and recorded evaluations
- [`docs/data/processing_report.md`](docs/data/processing_report.md): dataset processing results
- [`docs/data/annotation_handbook.md`](docs/data/annotation_handbook.md): annotation rules
- [`docs/data/dataset_datasheet.md`](docs/data/dataset_datasheet.md): release scope and limitations
- [`docs/model/ARCHITECTURE.md`](docs/model/ARCHITECTURE.md): model and system architecture
- [`docs/model/API_GUIDE.md`](docs/model/API_GUIDE.md): API usage
- [`docs/model/EVALUATION_REPORT.md`](docs/model/EVALUATION_REPORT.md): current evaluation results
- [`docs/model/SOURCE_GOLD_EVALUATION.md`](docs/model/SOURCE_GOLD_EVALUATION.md): real public-source benchmark

## Results notebook

The notebook reads the committed release manifests, synthetic fixtures and saved evaluation
results. It includes executed charts and can be rerun from the repository root.

```powershell
python -m pip install -r requirements-notebook.txt
python -m jupyter lab notebooks/ClauseCraft-MY_Results.ipynb
```

The notebook does not require private test annotations or model weights. Source-gold
annotations retain the CC BY-NC 4.0 terms described in
`data/releases/v1.0-source-gold/NOTICE.md`.

## Demonstration

```powershell
python demo/run_demo.py
```

## Multi-document workspace

Run `python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000` and open
<http://127.0.0.1:8000>. Review supports PDF/scanned PDF, DOCX and TXT, with automatic
type detection for tenancy, employment, services, supply, NDA and sale/purchase
agreements. The white-and-blue UI uses BIMT's Poppins font and top navigation.
See [multi-document review](docs/model/MULTI_DOCUMENT_REVIEW.md) for profile limits,
OCR setup, evidence format and integration details. New domain profiles are
experimental rules; generation remains residential tenancy only.

## Optional Legal-BERT experiments

Install a CUDA-enabled PyTorch wheel appropriate for the machine, then:

```powershell
python -m pip install -r requirements-transformers.txt
python experiments/train_legalbert_ner.py
python experiments/train_legalbert_clause_classifier.py
```

Model weights are written to the ignored `.models/` directory. Reproducible metrics are
stored under `experiments/results/`.
