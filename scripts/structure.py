"""Shared structure helpers used by the extractors (PDF, DOCX, ALeaseBERT HTML).

detect_schedules() finds schedules, appendices, annexes, exhibits and attachments at the end of
an agreement (the part where Malaysian tenancy agreements usually put the property particulars,
rent, deposits and inventory). Only short heading-like paragraphs count, for example
  "SCHEDULE 1", "THE FIRST SCHEDULE", "Schedule A - Inventory", "APPENDIX II", "Exhibit B".
A sentence that only mentions a schedule ("as set out in Schedule 1") is not a heading.
Lines of a table of contents (ending in a page number or dot leaders) are ignored, and when
the same schedule (e.g. "Exhibit A - Floor Plan" and "EXHIBIT A") appears twice, the later one is taken as the real start.
Each schedule runs until the next schedule heading or the end of clean_text.
"""
import re

ORDINAL = r"(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH)"
LABEL = r"(\d+[A-Z]?|[A-Z]|[IVXLC]+|PERTAMA|KEDUA|KETIGA|KEEMPAT|KELIMA)"
SCHEDULE_HEADING_RE = re.compile(
    rf"^(THE\s+)?((?P<ord>{ORDINAL})\s+)?(?P<kind>SCHEDULE|APPENDIX|ANNEXURE|ANNEX|EXHIBIT|ATTACHMENT|LAMPIRAN|JADUAL)"
    rf"(\s+(?P<label>{LABEL}))?(\s*[.:\-–—]\s*|\s+|$)",
    re.IGNORECASE)
SEC_EXHIBIT_RE = re.compile(r"^EXHIBIT\s+\d+\.\d+", re.IGNORECASE)  # "Exhibit 10.1" = SEC filing label, not an attachment
TOC_LEADER_RE = re.compile(r"(\.{4,}|\t)\s*\d*\s*$")          # "Schedule 1 ........ 23"
TOC_TITLE_PAGE_RE = re.compile(r"[A-Za-z].*\s\d{1,3}\s*$")     # "Schedule 2 Rent 14" (title then page no.)
MAX_HEADING_CHARS = 80


def is_schedule_heading(text):
    t = text.strip()
    if not t or len(t) > MAX_HEADING_CHARS:
        return False
    m = SCHEDULE_HEADING_RE.match(t)
    if not m:
        return False
    rest = t[m.end():]
    if TOC_LEADER_RE.search(t) or TOC_TITLE_PAGE_RE.search(rest) or SEC_EXHIBIT_RE.match(t):
        return False
    # A heading word in lower case followed by a long phrase is usually a sentence, not a heading.
    if t[:1].islower():
        return False
    if rest and rest[:1].islower() and len(rest.split()) > 4:
        return False
    return True


def heading_key(text):
    """'Exhibit A - Floor Plan' and 'EXHIBIT A' get the same key, so a contents list entry
    and the real heading are recognised as the same schedule."""
    m = SCHEDULE_HEADING_RE.match(text.strip())
    parts = [m.group("ord"), m.group("kind"), m.group("label")]
    return " ".join(p.upper() for p in parts if p)


def detect_schedules(paragraph_texts, paragraph_starts, text_length):
    """paragraph_texts[i] starts at paragraph_starts[i] in clean_text.
    Returns (schedules, warnings)."""
    candidates = [(start, text.strip()) for text, start in zip(paragraph_texts, paragraph_starts)
                  if is_schedule_heading(text)]
    last_by_key = {}
    for start, title in candidates:
        last_by_key[heading_key(title)] = (start, title)
    dropped = len(candidates) - len(last_by_key)
    heads = sorted(last_by_key.values())
    schedules = []
    for i, (start, title) in enumerate(heads):
        end = heads[i + 1][0] - 1 if i + 1 < len(heads) else text_length
        schedules.append({"schedule_id": f"S{i + 1:02d}", "title": title,
                          "start_char": start, "end_char": max(start, end)})
    warnings = []
    if schedules:
        warnings.append(f"{len(schedules)} schedule/appendix/exhibit section(s) detected by heading; check boundaries")
    if dropped:
        warnings.append(f"ignored {dropped} earlier repeat(s) of a schedule heading (likely a table of contents)")
    return schedules, warnings


def end_clauses_at_schedules(clauses, schedules):
    """The clause just before the first schedule should not run on into the schedules.
    Returns the number of clauses shortened."""
    if not schedules:
        return 0
    first = min(s["start_char"] for s in schedules)
    changed = 0
    for c in clauses:
        if c["start_char"] < first <= c["end_char"]:
            c["end_char"] = max(c["start_char"], first - 1)
            changed += 1
    return changed


MIN_BODY_SHARE = 0.25  # schedules starting in the first quarter are not trusted for removing clauses


def tidy_clauses(clauses, schedules, text_length):
    """Fix clause lists against the detected schedules, in place, and return warnings.
    - The clause just before the first schedule ends where the schedule starts.
    - Numbered sections inside schedules/exhibits are not top-level clauses of the agreement:
      they are removed from `clauses` (their text stays in clean_text and in `schedules`).
      This is done only when the first schedule starts after the first quarter of the text and
      after at least one clause, so a schedule placed at the front (common in Malaysian
      tenancy agreements) or a wrongly detected heading cannot remove the body clauses.
    - Clause IDs are renumbered C001, C002, ... afterwards."""
    warnings = []
    if not schedules or not clauses:
        return warnings
    first = min(s["start_char"] for s in schedules)
    end_clauses_at_schedules(clauses, schedules)
    inside = [c for c in clauses if c["start_char"] >= first]
    body = [c for c in clauses if c["start_char"] < first]
    if inside and body and first >= MIN_BODY_SHARE * text_length:
        clauses[:] = body
        warnings.append(f"removed {len(inside)} numbered section(s) inside schedules/exhibits from top-level clauses")
    elif inside:
        warnings.append(f"{len(inside)} clause(s) start after the first schedule heading; kept because the "
                        "schedule is near the start of the document; check structure")
    for i, c in enumerate(clauses, 1):
        c["clause_id"] = f"C{i:03d}"
    return warnings
