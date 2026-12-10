"""Rule- and regex-based information extraction baseline (Member 1).

Extracts dates, amounts, percentages, durations, clause numbers, parties, property,
and tenancy fields while preserving exact character spans and clause/page locations.
Outputs strictly adhere to ``schemas/extraction_output.schema.json``.
"""

from __future__ import annotations

import re
from typing import Any

from src.common.constants import DATASET_DEV_VERSION, ENTITY_LABELS
from src.extraction.normalizer import normalize_entity_value


# Reusable primitive regexes (exported for tests & documentation)
DATE_PATTERN = (
    r"(?:\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b"
    r"|\b\d{1,2}/\d{1,2}/\d{4}\b)"
)
AMOUNT_PATTERN = r"(?:(?:RM|MYR)\s*[0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|Ringgit\s+Malaysia\s+[A-Za-z\s]+(?:Only)?)"
PERCENT_PATTERN = r"\b\d+(?:\.\d+)?\s*%(?:\s*per\s*annum)?"
DURATION_PATTERN = r"\b\d+\s*(?:months?|years?|days?)\b"
CLAUSE_NUMBER_PATTERN = r"(?:^|\n)\s*(\d+(?:\.\d+)*|\([a-z]\))\s+"

# Heading dictionary mapping common tenancy section titles -> clause topics
SECTION_HEADING_RULES: dict[str, list[str]] = {
    "RENT": ["RENT", "RENTAL", "MONTHLY RENT", "TERM AND RENT", "TERM AND RENTAL"],
    "DEPOSITS": ["DEPOSIT", "DEPOSITS", "SECURITY DEPOSIT", "UTILITY DEPOSIT"],
    "RENEWAL": ["RENEWAL", "OPTION TO RENEW", "EXTENSION"],
    "EARLY_TERMINATION": ["EARLY TERMINATION", "TERMINATION", "BREAK CLAUSE"],
    "NOTICE": ["NOTICE", "NOTICES"],
    "REPAIRS": ["REPAIR", "REPAIRS", "STRUCTURAL REPAIRS"],
    "MAINTENANCE": ["MAINTENANCE", "UPKEEP"],
    "UTILITIES": ["UTILITIES", "UTILITY", "BILLS"],
    "DAMAGE": ["DAMAGE", "DILAPIDATION", "WEAR AND TEAR"],
    "ALTERATIONS": ["ALTERATION", "ALTERATIONS", "RENOVATION"],
    "SUBLETTING": ["SUBLETTING", "SUBLET", "ASSIGNMENT"],
    "PETS": ["PET", "PETS", "ANIMALS"],
    "OCCUPANCY": ["OCCUPANCY", "OCCUPANTS", "USE OF PREMISES"],
    "INSPECTION": ["INSPECTION", "VIEWING"],
    "ENTRY_RIGHTS": ["ENTRY", "ENTRY RIGHTS", "ACCESS"],
    "HANDOVER": ["HANDOVER", "VACANT POSSESSION", "YIELDING UP"],
    "INVENTORY": ["INVENTORY", "FURNITURE", "FIXTURES"],
    "DISPUTE_RESOLUTION": ["DISPUTE", "DISPUTE RESOLUTION", "MEDIATION", "ARBITRATION"],
    "LIABILITY": ["LIABILITY"],
    "INDEMNITY": ["INDEMNITY", "INDEMNIFICATION"],
    "STAMP_DUTY": ["STAMP DUTY", "LEGAL FEES"],
    "GOVERNING_LAW": ["GOVERNING LAW", "JURISDICTION"],
    "SCHEDULE_REFERENCE": ["SCHEDULE"],
}


def locate_clause_and_page(
    doc: dict[str, Any], start_char: int, end_char: int
) -> tuple[str | None, str | None, int | None]:
    """Find the most specific (deepest) clause and page containing [start_char, end_char)."""
    page_num = 1
    for p in doc.get("pages", []):
        if p["start_char"] <= start_char <= p["end_char"]:
            page_num = p["page_number"]
            break

    best_clause: dict[str, Any] | None = None
    best_len = float("inf")
    for c in doc.get("clauses", []):
        if c["start_char"] <= start_char and end_char <= c["end_char"]:
            span_len = c["end_char"] - c["start_char"]
            if span_len < best_len:
                best_len = span_len
                best_clause = c

    if best_clause is not None:
        return best_clause["clause_id"], best_clause["clause_number"], best_clause.get("page_number") or page_num
    return None, None, page_num


def infer_party_for_entity(label: str, context_text: str) -> str:
    """Link an extracted entity to landlord, tenant, both, or neutral."""
    if label == "LANDLORD":
        return "landlord"
    if label == "TENANT":
        return "tenant"
    if label in (
        "MONTHLY_RENT",
        "PAYMENT_DATE",
        "SECURITY_DEPOSIT",
        "UTILITY_DEPOSIT",
        "OTHER_DEPOSIT",
        "LATE_PAYMENT",
    ):
        return "tenant"
    if label == "STAMP_DUTY":
        lower = context_text.lower()
        if "shared" in lower or "equally" in lower or "both parties" in lower:
            return "both"
        if "landlord" in lower and "tenant" not in lower:
            return "landlord"
        return "tenant"
    return "neutral"


class RegexExtractionBaseline:
    """Deterministic regex and pattern-based baseline extractor."""

    model_name = "regex_extraction_baseline"
    model_version = "1.0.0"

    def extract_entities(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        text = doc["clean_text"]
        found: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, int, int]] = set()

        def _add(label: str, start: int, end: int, confidence: float) -> None:
            key = (label, start, end)
            if key in seen_keys or start < 0 or end <= start or end > len(text):
                return
            seen_keys.add(key)
            raw = text[start:end]
            norm_val, unit = normalize_entity_value(label, raw)
            cid, cnum, pnum = locate_clause_and_page(doc, start, end)
            ctx_start = max(0, start - 60)
            ctx_end = min(len(text), end + 60)
            party = infer_party_for_entity(label, text[ctx_start:ctx_end])
            found.append(
                {
                    "label": label,
                    "source_text": raw,
                    "normalized_value": norm_val,
                    "unit_or_currency": unit,
                    "start_char": start,
                    "end_char": end,
                    "clause_id": cid,
                    "clause_number": cnum,
                    "page_number": pnum,
                    "party": party,
                    "confidence": round(confidence, 4),
                }
            )

        # 1. AGREEMENT_TITLE (first non-empty line if contains agreement/tenancy/lease)
        first_line_m = re.match(r"^\s*([^\n]{5,90})", text)
        if first_line_m and re.search(r"(?:TENANCY|RENTAL|LEASE)\s+AGREEMENT", first_line_m.group(1), re.IGNORECASE):
            _add("AGREEMENT_TITLE", first_line_m.start(1), first_line_m.end(1), 0.95)

        # 2. LANDLORD & TENANT
        m_ll = re.search(
            r"(?:between|Landlord\s*[:\-])\s*([A-Z][A-Za-z0-9_\s\.,'\-/]{1,60}?)\s*(?:\(\s*(?:the\s+)?[\"']?Landlord[\"']?\s*\)|(?:\n|$))",
            text,
            re.IGNORECASE,
        )
        if m_ll:
            _add("LANDLORD", m_ll.start(1), m_ll.end(1), 0.92)

        m_tn = re.search(
            r"(?:and|Tenant\s*[:\-])\s*([A-Z][A-Za-z0-9_\s\.,'\-/]{1,60}?)\s*(?:\(\s*(?:the\s+)?[\"']?Tenant[\"']?\s*\)|(?:\n|$))",
            text,
            re.IGNORECASE,
        )
        if m_tn:
            _add("TENANT", m_tn.start(1), m_tn.end(1), 0.92)

        # 3. PROPERTY
        m_prop = re.search(
            r"(?:for\s+(?:the\s+)?residential\s+premises\s+at|(?:the\s+)?residential\s+premises\s+at|premises\s+known\s+as|premises\s+at|property\s+at|for)\s+"
            r"([A-Za-z0-9][^\n\(\)]{6,120}?)(?:\s*\(\s*[\"']?(?:the\s+)?PROPERTY[A-Z0-9_]*[\"']?\s*\)|\s*\(\s*[\"']?the\s+Property[\"']?\s*\)|\.)",
            text,
            re.IGNORECASE,
        )
        if m_prop:
            s_p, e_p = m_prop.start(1), m_prop.end(1)
            raw_p = text[s_p:e_p].strip(" ,;.")
            if raw_p and not raw_p.lower().startswith(("a fixed term", "a duration", "12 ", "24 ")):
                adj_s = text.find(raw_p, s_p)
                _add("PROPERTY", adj_s, adj_s + len(raw_p), 0.86)

        # 4. EFFECTIVE_DATE (in header/recital before clause 1)
        recital_end = text.find("\n1.")
        recital = text[: recital_end if recital_end > 0 else min(len(text), 400)]
        m_eff = re.search(
            rf"(?:made\s+on|entered\s+into\s+on|entered\s+on|executed\s+on|dated)\s+({DATE_PATTERN})",
            recital,
            re.IGNORECASE,
        )
        if m_eff:
            _add("EFFECTIVE_DATE", m_eff.start(1), m_eff.end(1), 0.91)

        # 5. START_DATE and END_DATE
        m_start = re.search(
            rf"(?:commencing\s+on|starting\s+on|starts\s+on|from)\s+({DATE_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_start:
            _add("START_DATE", m_start.start(1), m_start.end(1), 0.92)

        m_end = re.search(
            rf"(?:expiring\s+on|ending\s+on|ends\s+on|to|until)\s+({DATE_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_end:
            _add("END_DATE", m_end.start(1), m_end.end(1), 0.90)

        # 6. DURATION (prefer tenancy term clause rather than renewal or notice)
        m_dur = re.search(
            r"(?:fixed\s+term\s+of|term\s+shall\s+be|term\s+is|fixed\s+duration\s+of|duration\s*(?:of|:)\s*|tenancy\s+(?:period\s+is|runs\s+for|shall\s+be\s+for)|for)\s+"
            r"(\d+\s*(?:months?|years?))",
            text,
            re.IGNORECASE,
        )
        if m_dur:
            _add("DURATION", m_dur.start(1), m_dur.end(1), 0.90)

        # 7. MONTHLY_RENT
        m_rent = re.search(
            rf"(?:monthly\s+rent(?:al)?(?:\s+of|\s+is|\s*:\s*))\s*({AMOUNT_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_rent:
            _add("MONTHLY_RENT", m_rent.start(1), m_rent.end(1), 0.94)

        # 8. PAYMENT_DATE
        m_pay = re.search(
            r"(?:on\s+or\s+before\s+the|on\s+the|due\s+on\s+the|payable\s+on\s+the)\s+(\d{1,2}(?:st|nd|rd|th)\s+day\s+of\s+each\s+month)",
            text,
            re.IGNORECASE,
        )
        if m_pay:
            _add("PAYMENT_DATE", m_pay.start(1), m_pay.end(1), 0.93)

        # 9. SECURITY_DEPOSIT
        m_sec = re.search(
            rf"security\s+deposit(?:\s+of|\s+is|\s*:\s*)\s*({AMOUNT_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_sec:
            _add("SECURITY_DEPOSIT", m_sec.start(1), m_sec.end(1), 0.94)

        # 10. UTILITY_DEPOSIT
        m_util = re.search(
            rf"utility\s+deposit(?:\s+of|\s+is|\s*:\s*)\s*({AMOUNT_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_util:
            _add("UTILITY_DEPOSIT", m_util.start(1), m_util.end(1), 0.94)

        # 11. OTHER_DEPOSIT (access card / key / pet deposit)
        m_oth = re.search(
            rf"(?:access\s+card|key|pet|furniture)\s+deposit(?:\s+of|\s+is|\s*:\s*)\s*({AMOUNT_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_oth:
            _add("OTHER_DEPOSIT", m_oth.start(1), m_oth.end(1), 0.89)

        # 12. LATE_PAYMENT
        m_late = re.search(
            rf"(?:late\s+payment\s+(?:charge|fee|interest)|late\s+rent\s+attracts\s+a\s+penalty|overdue\s+rent[^\n]*?(?:interest|fee|charge)|incurs\s+a\s+fee)\s+(?:of\s+)?({PERCENT_PATTERN}|{AMOUNT_PATTERN}(?:\s*per\s*(?:week|day|month))?)",
            text,
            re.IGNORECASE,
        )
        if m_late:
            _add("LATE_PAYMENT", m_late.start(1), m_late.end(1), 0.87)

        # 13. RENT_REVIEW
        m_rev = re.search(
            rf"rent\s+review[^\n\.%]*?(?:increase\s+of|not\s+exceeding|capped\s+at|of)\s+({PERCENT_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_rev:
            _add("RENT_REVIEW", m_rev.start(1), m_rev.end(1), 0.86)

        # 14. STAMP_DUTY
        m_stamp = re.search(
            rf"stamp\s+duty(?:\s+of|\s+is|\s*:\s*)\s*({AMOUNT_PATTERN})",
            text,
            re.IGNORECASE,
        )
        if m_stamp:
            _add("STAMP_DUTY", m_stamp.start(1), m_stamp.end(1), 0.90)

        # 15. GOVERNING_LAW
        m_law = re.search(r"\b(laws?\s+of\s+Malaysia)\b", text, re.IGNORECASE)
        if m_law:
            _add("GOVERNING_LAW", m_law.start(1), m_law.end(1), 0.95)

        # 16. SIGNATURE
        m_sig = re.search(r"(Signed\s+by\s+[^\n]+)", text)
        if m_sig:
            _add("SIGNATURE", m_sig.start(1), m_sig.end(1), 0.90)

        found.sort(key=lambda x: (x["start_char"], x["end_char"]))
        return found

    def build_fields_summary(self, entities: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """Produce structured fields map where missing items are explicitly 'Not found'."""
        by_label: dict[str, list[dict[str, Any]]] = {}
        for ent in entities:
            by_label.setdefault(ent["label"], []).append(ent)

        fields: dict[str, dict[str, Any]] = {}
        for label in ENTITY_LABELS:
            matches = by_label.get(label, [])
            if not matches:
                fields[label] = {
                    "status": "not_found",
                    "value": "Not found",
                    "unit_or_currency": None,
                    "confidence": 1.0,
                    "evidence": None,
                }
            else:
                distinct_vals = {str(m["normalized_value"]) for m in matches}
                best = max(matches, key=lambda m: m["confidence"])
                status = "conflicting" if len(distinct_vals) > 1 else "present"
                fields[label] = {
                    "status": status,
                    "value": best["normalized_value"],
                    "unit_or_currency": best["unit_or_currency"],
                    "confidence": best["confidence"],
                    "evidence": {
                        "source_text": best["source_text"],
                        "start_char": best["start_char"],
                        "end_char": best["end_char"],
                        "clause_id": best["clause_id"],
                        "clause_number": best["clause_number"],
                        "page_number": best["page_number"],
                    },
                }
        return fields

    def classify_clauses_by_heading(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        """Simple heading + keyword dictionary baseline for clause classification."""
        text = doc["clean_text"]
        clause_map = {c["clause_id"]: c for c in doc.get("clauses", [])}
        results: list[dict[str, Any]] = []

        for c in doc.get("clauses", []):
            # Skip top-level container headers if they have child subclauses
            if c.get("parent_clause_id") is None and any(
                other.get("parent_clause_id") == c["clause_id"] for other in doc.get("clauses", [])
            ):
                continue
            c_text = text[c["start_char"] : c["end_char"]]
            parent = clause_map.get(c.get("parent_clause_id") or "")
            heading = c.get("heading") or (parent.get("heading") if parent else None)
            combined_upper = f"{heading or ''} {c_text}".upper()

            scores: dict[str, float] = {}
            labels: list[str] = []
            for topic, keywords in SECTION_HEADING_RULES.items():
                hits = sum(1 for kw in keywords if kw in combined_upper)
                if hits > 0:
                    score = min(0.95, 0.55 + 0.15 * hits)
                    scores[topic] = round(score, 4)
                    labels.append(topic)

            results.append(
                {
                    "clause_id": c["clause_id"],
                    "clause_number": c["clause_number"],
                    "heading": heading,
                    "text": c_text,
                    "labels": sorted(set(labels)),
                    "label_scores": scores,
                    "page_number": c.get("page_number"),
                    "start_char": c["start_char"],
                    "end_char": c["end_char"],
                }
            )
        return results

    def predict(
        self,
        doc: dict[str, Any],
        dataset_version: str = DATASET_DEV_VERSION,
    ) -> dict[str, Any]:
        """Run full baseline extraction returning a schema-valid extraction_output record."""
        entities = self.extract_entities(doc)
        fields = self.build_fields_summary(entities)
        clauses = self.classify_clauses_by_heading(doc)
        return {
            "document_id": doc["document_id"],
            "model_name": self.model_name,
            "model_version": self.model_version,
            "dataset_version": dataset_version,
            "entities": entities,
            "fields": fields,
            "clauses": clauses,
            "relations": [],
        }
