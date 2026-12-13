"""Convert raw tenancy agreement text into a Team-1-compatible document.schema.json record."""

from __future__ import annotations

import re
from typing import Any

from src.common.constants import PROCESSING_VERSION


_MAJOR_CLAUSE_RE = re.compile(r"^(\d+)\.\s+([A-Z][A-Z0-9\s,&/\-()]{1,80})$")
_SUBCLAUSE_RE = re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s+(.+)$")
_LETTER_SUBCLAUSE_RE = re.compile(r"^(\([a-z]\))\s+(.+)$")
_SCHEDULE_RE = re.compile(
    r"^((?:FIRST|SECOND|THIRD|FOURTH)?\s*SCHEDULE(?:\s+[A-Z0-9]+)?(?:\s*[:\-–]\s*.*)?)$",
    re.IGNORECASE,
)


def text_to_document_record(
    text: str,
    document_id: str = "MY-GEN-0001",
    source_id: str = "SRC-UPLOAD",
    source_filename: str = "agreement.txt",
    jurisdiction: str = "Malaysia",
    language: str = "en",
    file_type: str = "synthetic",
    template_family: str | None = None,
    duplicate_of: str | None = None,
    processing_warnings: list[str] | None = None,
    ocr_used: bool = False,
) -> dict[str, Any]:
    """Segment raw agreement text into a schema-valid Team 1 document record.

    Preserves exact character offsets against ``clean_text``.
    """
    raw_text = text
    # Form feeds represent physical pages, including blank first/last pages.
    clean_text = text.replace("\r\n", "\n").replace("\r", "\n").strip(" \t\n")

    # Split pages by form-feed if present, otherwise single page
    raw_pages = clean_text.split("\f")
    pages: list[dict[str, Any]] = []
    if len(raw_pages) > 1:
        rebuilt_parts: list[str] = []
        cursor = 0
        for idx, p in enumerate(raw_pages, start=1):
            p_clean = p.strip()
            if idx > 1:
                rebuilt_parts.append("\n\n")
                cursor += 2
            start = cursor
            rebuilt_parts.append(p_clean)
            cursor += len(p_clean)
            pages.append({"page_number": idx, "start_char": start, "end_char": cursor})
        clean_text = "".join(rebuilt_parts)
    else:
        pages.append({"page_number": 1, "start_char": 0, "end_char": len(clean_text)})

    def _page_for_offset(offset: int) -> int:
        for p in pages:
            if p["start_char"] <= offset <= p["end_char"]:
                return p["page_number"]
        return 1

    # Paragraphs
    paragraphs: list[dict[str, Any]] = []
    for idx, match in enumerate(re.finditer(r"[^\n]+(?:\n(?!\n)[^\n]+)*", clean_text), start=1):
        p_text = match.group(0)
        start, end = match.start(), match.end()
        first_line = p_text.split("\n", 1)[0].strip()
        if idx == 1 and len(first_line) < 100:
            kind = "title"
        elif first_line.upper().startswith(("WHEREAS", "THIS TENANCY AGREEMENT", "THIS AGREEMENT")):
            kind = "recital"
        elif first_line.upper().startswith(("IN WITNESS WHEREOF", "SIGNED BY")):
            kind = "signature"
        elif _MAJOR_CLAUSE_RE.match(first_line):
            kind = "heading"
        elif _LETTER_SUBCLAUSE_RE.match(first_line):
            kind = "list_item"
        else:
            kind = "body"
        paragraphs.append(
            {
                "paragraph_id": f"P{idx:03d}",
                "page_number": _page_for_offset(start),
                "kind": kind,
                "start_char": start,
                "end_char": end,
            }
        )

    # Line offsets for hierarchical clauses & schedules
    lines_with_offsets: list[tuple[str, int, int]] = []
    pos = 0
    for line in clean_text.split("\n"):
        lines_with_offsets.append((line, pos, pos + len(line)))
        pos += len(line) + 1

    clauses: list[dict[str, Any]] = []
    schedules: list[dict[str, Any]] = []

    # First pass: locate major section headers, subclauses, and schedules
    current_major_idx: int | None = None
    schedule_starts: list[tuple[int, str, int]] = []  # (line_idx, title, start_char)
    subclause_entries: list[tuple[int, str, str | None, int, int, str | None]] = []

    for i, (line, start, end) in enumerate(lines_with_offsets):
        stripped = line.strip()
        if not stripped:
            continue
        sched_m = _SCHEDULE_RE.match(stripped)
        if sched_m:
            schedule_starts.append((i, sched_m.group(1).strip(), start))
            current_major_idx = None
            continue
        if schedule_starts:
            # Lines inside schedules are tracked under schedules, not numbered body clauses
            continue
        major_m = _MAJOR_CLAUSE_RE.match(stripped)
        if major_m:
            num, heading = major_m.group(1), major_m.group(2).strip()
            clause_id = f"C{num}"
            clauses.append(
                {
                    "clause_id": clause_id,
                    "clause_number": num,
                    "heading": heading,
                    "parent_clause_id": None,
                    "page_number": _page_for_offset(start),
                    "start_char": start,
                    "end_char": end,
                }
            )
            current_major_idx = len(clauses) - 1
            continue
        sub_m = _SUBCLAUSE_RE.match(stripped)
        if sub_m:
            num = sub_m.group(1)
            parent_id = clauses[current_major_idx]["clause_id"] if current_major_idx is not None else None
            subclause_entries.append((i, num, parent_id, start, end, None))
            continue

    # Extend each subclause to cover continuation lines until next subclause/major/blank-section
    all_clause_boundaries: set[int] = set()
    for i, (line, _, _) in enumerate(lines_with_offsets):
        s = line.strip()
        if (
            _MAJOR_CLAUSE_RE.match(s)
            or _SUBCLAUSE_RE.match(s)
            or _SCHEDULE_RE.match(s)
            or s.upper().startswith(("IN WITNESS WHEREOF", "SIGNED BY"))
        ):
            all_clause_boundaries.add(i)

    final_clauses: list[dict[str, Any]] = []
    # Map major clause IDs to their children so parent end_char wraps children
    major_map: dict[str, dict[str, Any]] = {c["clause_id"]: c for c in clauses}
    for c in clauses:
        final_clauses.append(c)

    for line_idx, num, parent_id, start, end, heading in subclause_entries:
        cur_end = end
        j = line_idx + 1
        while j < len(lines_with_offsets) and j not in all_clause_boundaries:
            nxt_line, _, nxt_end = lines_with_offsets[j]
            if nxt_line.strip():
                cur_end = nxt_end
            else:
                # Stop on blank line if next non-empty line is a boundary
                break
            j += 1
        entry = {
            "clause_id": f"C{num}",
            "clause_number": num,
            "heading": heading,
            "parent_clause_id": parent_id,
            "page_number": _page_for_offset(start),
            "start_char": start,
            "end_char": cur_end,
        }
        final_clauses.append(entry)
        if parent_id and parent_id in major_map:
            major_map[parent_id]["end_char"] = max(major_map[parent_id]["end_char"], cur_end)

    # Sort clauses by start_char, parent before child
    final_clauses.sort(key=lambda c: (c["start_char"], 0 if c["parent_clause_id"] is None else 1))

    # Build schedules spans
    for s_idx, (line_idx, title, start) in enumerate(schedule_starts):
        if s_idx + 1 < len(schedule_starts):
            end_line_idx = schedule_starts[s_idx + 1][0] - 1
        else:
            # Stop before signature block if present after schedule
            end_line_idx = len(lines_with_offsets) - 1
            for k in range(line_idx + 1, len(lines_with_offsets)):
                if lines_with_offsets[k][0].strip().upper().startswith(("IN WITNESS WHEREOF", "SIGNED BY")):
                    end_line_idx = k - 1
                    break
        while end_line_idx > line_idx and not lines_with_offsets[end_line_idx][0].strip():
            end_line_idx -= 1
        end = lines_with_offsets[end_line_idx][2]
        schedules.append(
            {
                "schedule_id": f"SCH{s_idx + 1}",
                "title": title,
                "start_char": start,
                "end_char": end,
            }
        )

    # Simple pipe-table detection (| col1 | col2 |)
    tables: list[dict[str, Any]] = []
    t_idx = 0
    i = 0
    while i < len(lines_with_offsets):
        line, start, end = lines_with_offsets[i]
        if "|" in line and line.strip().startswith("|") and line.strip().endswith("|"):
            rows = []
            t_start = start
            t_end = end
            while i < len(lines_with_offsets) and "|" in lines_with_offsets[i][0] and lines_with_offsets[i][0].strip().startswith("|"):
                row_line, _, r_end = lines_with_offsets[i]
                cells = [c.strip() for c in row_line.strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                t_end = r_end
                i += 1
            if rows:
                t_idx += 1
                tables.append(
                    {
                        "table_id": f"T{t_idx:03d}",
                        "page_number": _page_for_offset(t_start),
                        "rows": rows,
                        "start_char": t_start,
                        "end_char": t_end,
                    }
                )
        else:
            i += 1

    return {
        "document_id": document_id,
        "source_id": source_id,
        "source_filename": source_filename,
        "language": language,
        "jurisdiction": jurisdiction,
        "file_type": file_type,
        "page_count": len(pages),
        "ocr_used": ocr_used,
        "template_family": template_family,
        "duplicate_of": duplicate_of,
        "raw_text": raw_text,
        "clean_text": clean_text,
        "pages": pages,
        "paragraphs": paragraphs,
        "clauses": final_clauses,
        "tables": tables,
        "schedules": schedules,
        "processing_warnings": processing_warnings or [],
        "processing_version": PROCESSING_VERSION,
    }
