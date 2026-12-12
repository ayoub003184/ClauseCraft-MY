# Download instructions

Raw datasets are not stored in this repository. Download them with the script below or manually, check the SHA-256 checksums, and unzip them into `data/raw/`, which Git ignores.

## Automatic download (recommended)

```text
python scripts/download_data.py
```

The script downloads both zips into `data/raw/downloads/`, checks the SHA-256 checksums below, unzips them into the folders described below and checks the number of files. A zip with a wrong checksum is not unzipped. To check files you already have without downloading anything, put the zips in `data/raw/downloads/` and run `python scripts/download_data.py --verify-only`.

If the download fails (for example, the repository is offline), use the manual steps below.

Checksums were recorded on 2026-12-10 from the files used to build processing version v0.2.

## 1. ALeaseBERT (`SRC-ALB`)

- Page: https://doi.org/10.21942/uva.19732993.v1 (University of Amsterdam repository)
- Licence: CC BY-NC 4.0
- Download: `annotated_dataset.zip` and `annotations-legend.json`. Do not download `ALeaseBert.zip` (model weights, not needed).
- SHA-256 of `annotated_dataset.zip`:
  `EEFD69346FDA26223ADE30C1D4EB2F8AD7088B03EA2660D56D6B6582DA909250`
- Unzip into `data/raw/aleasebert/`, so that the contracts are in `data/raw/aleasebert/pool/`.
- Put `annotations-legend.json` in `data/raw/aleasebert/`.
- Delete the `__MACOSX` folder if the archive creates one.
- Expected content of `pool/`: 335 `.plain.html` files and 179 `.ann.json` files.

## 2. CUAD v1 (`SRC-CUAD`)

- Page: https://doi.org/10.5281/zenodo.4595826 (Zenodo)
- Licence: CC BY 4.0
- Download: `CUAD_v1.zip`
- SHA-256 of `CUAD_v1.zip`:
  `88B694D99007D39777FA44CD72DAF8297773D285DC3EAB0091BA32078888D18E`
- Unzip into `data/raw/cuad/`, so that the PDFs are in `data/raw/cuad/CUAD_v1/full_contract_pdf/`.

## Checking a checksum

Windows PowerShell:

```powershell
(Get-FileHash <path to zip> -Algorithm SHA256).Hash
```

macOS or Linux:

```bash
shasum -a 256 <path to zip>
```

The output must match the value above exactly (letter case does not matter). If it does not match, the file is incomplete, corrupted or a different version: download it again and do not process it.

## After downloading

```text
pip install jsonschema pymupdf
python scripts/extract_aleasebert.py
python scripts/extract_pdf.py --input data/raw/cuad/CUAD_v1/full_contract_pdf --source-id SRC-CUAD --prefix CUAD-PDF- --limit 10
python scripts/validate_documents.py data/processed/aleasebert_v0.2.jsonl
python scripts/validate_documents.py data/processed/cuad_pdf_v0.2.jsonl
```
