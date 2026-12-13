"""Bounded, in-memory upload ingestion with page-aware automatic English OCR."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi import HTTPException

from src.common.document_builder import text_to_document_record

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_TEXT_CHARS = 500_000
MAX_PDF_PAGES = 100


def read_upload(raw: bytes, filename: str, document_id: str) -> dict:
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds 20 MB. Upload a smaller document.")
    suffix = Path(filename).suffix.lower()
    warnings: list[str] = []
    ocr_used = False
    ocr_pages = []
    if suffix == ".pdf":
        import pymupdf
        from scripts.extract_pdf import ocr_page, setup_ocr

        try:
            pdf = pymupdf.open(stream=raw, filetype="pdf")
        except Exception as exc:
            raise HTTPException(400, "Cannot read this PDF. It may be damaged.") from exc
        with pdf:
            if pdf.needs_pass:
                raise HTTPException(400, "Password-protected PDF. Upload an unlocked copy.")
            if len(pdf) > MAX_PDF_PAGES:
                raise HTTPException(413, "PDF exceeds 100 pages. Split it into smaller files.")
            if pdf.is_repaired:
                warnings.append("PDF was repaired while opening. Check the extracted text.")
            pages = []
            backend = None
            for index, page in enumerate(pdf, 1):
                content = page.get_text(sort=True).strip()
                if len(content) < 60 and (page.get_images() or (not content and page.get_drawings())):
                    if page.rect.width * page.rect.height > 2_000_000:
                        raise HTTPException(413, "A scanned page is too large to OCR. Resize the PDF pages.")
                    if backend is None:
                        try:
                            backend, _ = setup_ocr()
                        except SystemExit as exc:
                            raise HTTPException(503, "OCR is unavailable. Install Tesseract or run scripts/setup_ocr.py.") from exc
                    try:
                        blocks, confidence, doubtful = ocr_page(page, backend)
                    except Exception as exc:
                        raise HTTPException(422, f"OCR could not read page {index}. Try a clearer scan.") from exc
                    content = "\n\n".join(blocks).strip() or content
                    ocr_used = True
                    ocr_pages.append({"page_number": index, "mean_confidence": confidence})
                    if confidence is None or confidence < 80:
                        warnings.append(f"Page {index}: low OCR confidence. Check against the original.")
                    if doubtful:
                        warnings.append(f"Page {index}: verify numbers and dates against the scan.")
                if not content:
                    warnings.append(f"Page {index}: no readable text.")
                pages.append(content)
                if sum(map(len, pages)) > MAX_TEXT_CHARS:
                    raise HTTPException(413, "Document text is too long. Split it into smaller files.")
            text = "\f".join(pages)
        file_type = "pdf_scanned" if ocr_used else "pdf"
    elif suffix == ".docx":
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if sum(info.file_size for info in archive.infolist()) > 80 * 1024 * 1024:
                    raise HTTPException(413, "Expanded DOCX exceeds 80 MB.")
            document = Document(io.BytesIO(raw))
            parts = []
            # Preserve paragraph/table ordering, including agreement terms in tables.
            for block in document.iter_inner_content():
                if isinstance(block, Paragraph):
                    parts.append(block.text)
                elif isinstance(block, Table):
                    for row in block.rows:
                        cells, seen = [], set()
                        for cell in row.cells:
                            if cell._tc not in seen:
                                cells.append(cell.text.replace("\n", " "))
                                seen.add(cell._tc)
                        parts.append("| " + " | ".join(cells) + " |")
            text = "\n\n".join(parts)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(400, "Cannot read this DOCX. It may be damaged.") from exc
        file_type = "docx"
    elif suffix == ".txt":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(400, "Save the text file as UTF-8 and try again.") from exc
        file_type = "txt"
    else:
        raise HTTPException(415, "Use a PDF, DOCX or UTF-8 TXT file.")
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(413, "Document text is too long. Split it into smaller files.")
    if len(text.strip()) < 20:
        raise HTTPException(400, "Insufficient readable text. Try a clearer scan or another file.")
    doc = text_to_document_record(
        text, document_id=document_id, source_id="SRC-UPLOAD", source_filename=filename,
        file_type=file_type, ocr_used=ocr_used, processing_warnings=warnings,
        jurisdiction="unknown",
    )
    return {"document": doc, "processing": {"ocr_used": ocr_used, "ocr_pages": ocr_pages,
            "page_count": doc["page_count"], "warnings": warnings, "ocr_language": "eng" if ocr_used else None}}
