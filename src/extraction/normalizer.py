"""Deterministic normalisation of amounts, dates, percentages, durations, and payment days."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def parse_written_number(text: str) -> float | None:
    """Parse English written numbers such as 'One Thousand Eight Hundred'."""
    tokens = re.findall(r"[a-z]+", text.lower())
    if not tokens:
        return None
    total = 0
    current = 0
    matched_any = False
    for tok in tokens:
        if tok in ("and", "ringgit", "malaysia", "only", "sen"):
            continue
        if tok in _NUMBER_WORDS:
            current += _NUMBER_WORDS[tok]
            matched_any = True
        elif tok == "hundred":
            current = (current or 1) * 100
            matched_any = True
        elif tok == "thousand":
            total += (current or 1) * 1000
            current = 0
            matched_any = True
        elif tok == "million":
            total += (current or 1) * 1_000_000
            current = 0
            matched_any = True
    if not matched_any:
        return None
    return float(total + current)


def normalize_amount(raw: str) -> tuple[float | None, str | None]:
    """Normalize monetary strings like 'RM1,800.00', 'MYR 3,600', or 'Ringgit Malaysia Two Thousand'."""
    if not raw:
        return None, None
    currency = "MYR" if re.search(r"\b(RM|MYR|Ringgit)\b", raw, re.IGNORECASE) else (
        "USD" if re.search(r"(\$|USD)", raw) else (
            "SGD" if re.search(r"\bSGD\b", raw, re.IGNORECASE) else None
        )
    )
    m = re.search(r"(?:RM|MYR|SGD|USD|\$)?\s*([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]{1,2}))?", raw, re.IGNORECASE)
    if m:
        num_str = m.group(1).replace(",", "")
        if m.group(2):
            num_str += "." + m.group(2)
        return float(num_str), currency or "MYR"
    written = parse_written_number(raw)
    if written is not None:
        return written, currency or "MYR"
    return None, currency


def normalize_date(raw: str) -> str | None:
    """Normalize date strings into ISO-8601 YYYY-MM-DD."""
    if not raw:
        return None
    s = raw.strip()
    # ISO YYYY-MM-DD
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(y, mo, d).strftime("%Y-%m-%d")
        except ValueError:
            return None

    # DD/MM/YYYY or DD-MM-YYYY (Malaysian day-first convention)
    m = re.search(r"\b(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})\b", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(y, mo, d).strftime("%Y-%m-%d")
        except ValueError:
            return None

    # DD Month YYYY (e.g., 10 March 2026 or 1st day of January 2027)
    m = re.search(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?([A-Za-z]+)\s*,?\s*(\d{4})\b",
        s,
        re.IGNORECASE,
    )
    if m:
        d = int(m.group(1))
        mo = _MONTH_MAP.get(m.group(2).lower())
        y = int(m.group(3))
        if mo:
            try:
                return datetime(y, mo, d).strftime("%Y-%m-%d")
            except ValueError:
                return None

    # Month DD, YYYY
    m = re.search(r"\b([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*(\d{4})\b", s, re.IGNORECASE)
    if m:
        mo = _MONTH_MAP.get(m.group(1).lower())
        d = int(m.group(2))
        y = int(m.group(3))
        if mo:
            try:
                return datetime(y, mo, d).strftime("%Y-%m-%d")
            except ValueError:
                return None

    return None


def normalize_percentage(raw: str) -> tuple[float | None, str]:
    """Normalize percentage strings like '5% per annum' or '8.5 percent'."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)", raw, re.IGNORECASE)
    if m:
        return float(m.group(1)), "%"
    return None, "%"


def normalize_duration(raw: str) -> tuple[int | None, str | None]:
    """Normalize durations to (value, unit), converting years to months when standard."""
    m = re.search(r"\b(\d+)\s*(months?|years?|days?|weeks?|hours?)\b", raw, re.IGNORECASE)
    if m:
        val = int(m.group(1))
        unit_raw = m.group(2).lower()
        if unit_raw.startswith("year"):
            return val * 12, "months"
        if unit_raw.startswith("month"):
            return val, "months"
        if unit_raw.startswith("week"):
            return val * 7, "days"
        if unit_raw.startswith("day"):
            return val, "days"
        if unit_raw.startswith("hour"):
            return val, "hours"
    # Written single number before unit, e.g. "two (2) years" or "twelve months"
    m_words = re.search(r"\b([a-z]+)\s+(months?|years?|days?)\b", raw, re.IGNORECASE)
    if m_words and m_words.group(1).lower() in _NUMBER_WORDS:
        val = _NUMBER_WORDS[m_words.group(1).lower()]
        unit_raw = m_words.group(2).lower()
        if unit_raw.startswith("year"):
            return val * 12, "months"
        if unit_raw.startswith("month"):
            return val, "months"
        return val, "days"
    return None, None


def normalize_payment_day(raw: str) -> tuple[int | None, str]:
    """Normalize monthly payment day expressions like '1st day of each month' -> (1, 'day_of_month')."""
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", raw)
    if m:
        day = int(m.group(1))
        if 1 <= day <= 31:
            return day, "day_of_month"
    return None, "day_of_month"


def normalize_entity_value(label: str, raw_text: str) -> tuple[Any, str | None]:
    """Dispatch normalization based on ClauseCraft-MY entity label."""
    if label in ("MONTHLY_RENT", "SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "OTHER_DEPOSIT", "STAMP_DUTY"):
        return normalize_amount(raw_text)
    if label == "LATE_PAYMENT":
        if "%" in raw_text or "percent" in raw_text.lower():
            return normalize_percentage(raw_text)
        return normalize_amount(raw_text)
    if label == "RENT_REVIEW":
        return normalize_percentage(raw_text)
    if label in ("EFFECTIVE_DATE", "START_DATE", "END_DATE"):
        return normalize_date(raw_text), None
    if label == "DURATION":
        return normalize_duration(raw_text)
    if label == "PAYMENT_DATE":
        return normalize_payment_day(raw_text)
    if label == "GOVERNING_LAW":
        if "malaysia" in raw_text.lower():
            return "Malaysia", None
        return raw_text.strip(), None
    return raw_text.strip(), None
