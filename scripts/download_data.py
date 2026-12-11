"""Download the public datasets, verify their SHA-256 checksums and unzip them into data/raw/.

Both sources allow direct download of their files:
  SRC-ALB   ALeaseBERT, University of Amsterdam repository (figshare), CC BY-NC 4.0
  SRC-CUAD  CUAD v1, Zenodo, CC BY 4.0
The checksums are the ones recorded on 2026-12-10 for the files used to build the dataset
(see docs/data/download_instructions.md). A file whose checksum does not match is not unzipped.

What it does, per source:
  1. If the zip is already in data/raw/downloads/ with the right checksum, it is not downloaded again.
  2. Otherwise it is downloaded (one request at a time) and the checksum is checked.
  3. The zip is unzipped into the source folder, skipping macOS "__MACOSX" entries.
     An existing folder is left as it is unless --force is given.
  4. The expected number of files is checked.

Usage:
  python scripts/download_data.py                 download, verify, unzip and count (both sources)
  python scripts/download_data.py --source SRC-ALB
  python scripts/download_data.py --verify-only   no network: check the zips already downloaded and the file counts
  python scripts/download_data.py --force         unzip again even if the folder exists
"""
import argparse
import hashlib
import shutil
import urllib.error
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DOWNLOADS = RAW / "downloads"
USER_AGENT = "ClauseCraft-MY dataset download (university NLP course project)"

SOURCES = {
    "SRC-ALB": {
        "name": "ALeaseBERT annotated dataset",
        "url": "https://ndownloader.figshare.com/files/35058109",
        "zip": "annotated_dataset.zip",
        "sha256": "EEFD69346FDA26223ADE30C1D4EB2F8AD7088B03EA2660D56D6B6582DA909250",
        "target": RAW / "aleasebert",
        # extra files: (url, name, MD5 published by the repository for that file)
        "extras": [("https://ndownloader.figshare.com/files/35058112", "annotations-legend.json",
                    "74de06dc9a2f9da64ee510355f97bf19")],
        "counts": [("pool", "*.plain.html", 335), ("pool", "*.ann.json", 179)],
    },
    "SRC-CUAD": {
        "name": "CUAD v1",
        "url": "https://zenodo.org/records/4595826/files/CUAD_v1.zip?download=1",
        "zip": "CUAD_v1.zip",
        "sha256": "88B694D99007D39777FA44CD72DAF8297773D285DC3EAB0091BA32078888D18E",
        "target": RAW / "cuad",
        "extras": [],
        "counts": [("CUAD_v1/full_contract_pdf", "*.pdf", 510), ("CUAD_v1/full_contract_txt", "*.txt", 510)],
    },
}


def sha256(path):
    return file_hash(path, hashlib.sha256())


def md5(path):
    return file_hash(path, hashlib.md5()).lower()


def file_hash(path, h):
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def download(url, dest):
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    print(f"  downloading {url}")
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        for chunk in iter(lambda: resp.read(1 << 20), b""):
            out.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r  {done / 1e6:.1f} / {total / 1e6:.1f} MB", end="", flush=True)
    print()
    tmp.replace(dest)


def safe_extract(zip_path, target):
    """Unzip without writing outside the target folder and without __MACOSX entries."""
    target = target.resolve()
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.filename.startswith("__MACOSX/") or "/__MACOSX/" in info.filename:
                continue
            dest = (target / info.filename).resolve()
            if target not in dest.parents and dest != target:
                raise SystemExit(f"Refusing to unzip {info.filename}: path leaves {target}")
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            n += 1
    return n


def check_counts(src):
    ok = True
    for folder, pattern, expected in src["counts"]:
        # any letter case (CUAD has ".pdf" and ".PDF"); CUAD PDFs sit in sub-folders
        found = sum(1 for p in (src["target"] / folder).rglob("*") if p.is_file() and p.name.lower().endswith(pattern[1:]))
        good = found == expected
        ok &= good
        print(f"  {'OK  ' if good else 'FAIL'} {folder}/{pattern}: {found} (expected {expected})")
    return ok


def process(source_id, src, verify_only, force):
    print(f"\n{source_id}: {src['name']}")
    zip_path = DOWNLOADS / src["zip"]
    if zip_path.exists():
        digest = sha256(zip_path)
        print(f"  found {zip_path.relative_to(ROOT)}")
    elif verify_only:
        print(f"  {src['zip']} not in {DOWNLOADS.relative_to(ROOT)}; skipping checksum, checking unzipped files only")
        return check_counts(src)
    else:
        DOWNLOADS.mkdir(parents=True, exist_ok=True)
        download(src["url"], zip_path)
        digest = sha256(zip_path)
    if digest != src["sha256"]:
        print(f"  FAIL checksum\n    expected {src['sha256']}\n    got      {digest}")
        print("  The file is incomplete, corrupted or a different version. It was not unzipped.")
        print(f"  Delete {zip_path.relative_to(ROOT)} and run the script again to download it afresh.")
        return False
    print("  OK   checksum matches")
    if verify_only:
        return check_counts(src)

    already = src["target"].exists() and any(src["target"].iterdir())
    if already and not force:
        print(f"  {src['target'].relative_to(ROOT)} already exists; not unzipped again (use --force to redo)")
    else:
        n = safe_extract(zip_path, src["target"])
        print(f"  unzipped {n} files into {src['target'].relative_to(ROOT)}")
    ok = True
    for url, name, expected_md5 in src["extras"]:
        dest = src["target"] / name
        if not dest.exists():
            download(url, dest)
        good = md5(dest) == expected_md5
        ok &= good
        print(f"  {'OK  ' if good else 'FAIL'} {name} checksum (MD5 published by the repository)"
              + ("" if good else f"; delete {dest.relative_to(ROOT)} and run again"))
    return check_counts(src) and ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=sorted(SOURCES), help="only this source (default: all)")
    ap.add_argument("--verify-only", action="store_true", help="no downloads; check existing zips and file counts")
    ap.add_argument("--force", action="store_true", help="unzip again even if the folder already exists")
    args = ap.parse_args()
    chosen = {args.source: SOURCES[args.source]} if args.source else SOURCES
    results = {}
    for sid, src in chosen.items():
        try:
            results[sid] = process(sid, src, args.verify_only, args.force)
        except (urllib.error.URLError, OSError) as exc:  # network or disk problem: go on with the next source
            print(f"  FAIL could not download: {exc}")
            results[sid] = False
    print()
    for sid, ok in results.items():
        print(f"{'OK  ' if ok else 'FAIL'} {sid}")
    if not all(results.values()):
        print("\nIf a download keeps failing, follow the manual steps in docs/data/download_instructions.md.")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
