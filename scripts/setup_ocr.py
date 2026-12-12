"""Install the pinned English Tesseract model for the portable Windows OCR backend."""

from __future__ import annotations

import argparse
import hashlib
import os
import urllib.request
from pathlib import Path

MODEL_URL = (
    "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/"
    "923915d4ced2a7235221788285785a29c4a42d4a/eng.traineddata"
)
MODEL_SHA256 = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
DEFAULT_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local")) / "ClauseCraft-MY" / "tessdata"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    args.target.mkdir(parents=True, exist_ok=True)
    model = args.target / "eng.traineddata"
    if model.exists() and not args.force and sha256(model) == MODEL_SHA256:
        print(f"OK   verified existing {model}")
    else:
        temporary = model.with_suffix(".download")
        request = urllib.request.Request(MODEL_URL, headers={"User-Agent": "ClauseCraft-MY research setup"})
        with urllib.request.urlopen(request) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        actual = sha256(temporary)
        if actual != MODEL_SHA256:
            temporary.unlink(missing_ok=True)
            raise SystemExit(f"English Tesseract model checksum mismatch: {actual}")
        temporary.replace(model)
        print(f"OK   downloaded and verified {model}")

    try:
        import tesserocr
    except ImportError as exc:
        raise SystemExit("Install requirements-data.txt first (tesserocr is the Windows fallback).") from exc
    languages = tesserocr.get_languages(str(args.target))[1]
    if "eng" not in languages:
        raise SystemExit(f"Tesseract could not load English from {args.target}")
    print(tesserocr.tesseract_version().splitlines()[0])
    print("Languages:", ", ".join(languages))


if __name__ == "__main__":
    main()
