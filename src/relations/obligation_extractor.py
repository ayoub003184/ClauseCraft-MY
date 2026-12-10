"""Party, obligation, permission, prohibition, entitlement, condition, and exception extractor (Member 1)."""

from __future__ import annotations

import re
from typing import Any


_MODALITY_RULES: list[tuple[str, re.Pattern[str], float]] = [
    (
        "PROHIBITION",
        re.compile(
            r"\b(?:shall\s+not|must\s+not|may\s+not|is\s+(?:strictly\s+)?prohibited|are\s+not\s+allowed|not\s+permitted|no\s+pets|no\s+structural\s+alterations)\b",
            re.IGNORECASE,
        ),
        0.92,
    ),
    (
        "OBLIGATION",
        re.compile(
            r"\b(?:shall\s+(?:pay|refund|return|bear|keep|maintain|repair|hand\s*over|compensate|indemnify|carry\s+out|perform|service|be\s+responsible)|must\s+\w+|is\s+responsible\s+for|is\s+payable\s+by|shall\s+be\s+(?:paid|borne|refunded|referred|delivered|submitted|occupied))\b",
            re.IGNORECASE,
        ),
        0.90,
    ),
    (
        "ENTITLEMENT",
        re.compile(
            r"\b(?:has\s+an?\s+(?:option|right|entitlement)|is\s+entitled\s+to|has\s+entry\s+rights)\b",
            re.IGNORECASE,
        ),
        0.88,
    ),
    (
        "PERMISSION",
        re.compile(
            r"\b(?:may\s+(?:renew|terminate|enter|inspect|keep|sublet|use)|is\s+permitted\s+to)\b",
            re.IGNORECASE,
        ),
        0.87,
    ),
]

_CONDITION_TRIGGERS = re.compile(
    r"\b(provided\s+that|subject\s+to|if|in\s+the\s+event(?:\s+that)?|upon\s+(?:giving|serving|\d+)|by\s+giving|after\s+the\s+first|prior\s+written\s+(?:consent|notice|approval|permission))\b",
    re.IGNORECASE,
)

_EXCEPTION_TRIGGERS = re.compile(
    r"\b(except(?:\s+for|\s+in\s+cases\s+of)?|excluding|save\s+for|unless|other\s+than|beyond\s+fair\s+wear\s+and\s+tear|less\s+(?:agreed|verified)\s+damage)\b",
    re.IGNORECASE,
)


def _detect_affected_party(sentence: str) -> str:
    lower = sentence.lower()
    if re.search(r"\b(?:either\s+party|both\s+parties|each\s+party|neither\s+party)\b", lower):
        return "both"
    # Check subject position first
    ll_pos = lower.find("landlord")
    tn_pos = lower.find("tenant")
    if ll_pos != -1 and tn_pos != -1:
        # Passive voice "shall be paid by the Tenant" / "borne by the Tenant"
        if re.search(r"\bby\s+the\s+tenant\b", lower):
            return "tenant"
        if re.search(r"\bby\s+the\s+landlord\b", lower):
            return "landlord"
        return "landlord" if ll_pos < tn_pos else "tenant"
    if tn_pos != -1:
        return "tenant"
    if ll_pos != -1:
        return "landlord"
    # Domain default when subject is implicit (e.g. "No pets are permitted", "Subletting is prohibited")
    if re.search(r"\b(?:pets|subletting|occupants|occupancy|alterations|utilities|rent|deposit)\b", lower):
        return "tenant"
    return "unknown"


class PartyObligationExtractor:
    """Extracts party-linked obligations, permissions, prohibitions, entitlements, conditions, and exceptions."""

    def extract_relations(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        clean_text = doc["clean_text"]
        relations: list[dict[str, Any]] = []
        rel_counter = 0

        # Evaluate leaf clauses
        leaf_clauses = [
            c
            for c in doc.get("clauses", [])
            if not (
                c.get("parent_clause_id") is None
                and any(other.get("parent_clause_id") == c["clause_id"] for other in doc.get("clauses", []))
            )
        ]

        for c in leaf_clauses:
            c_start = c["start_char"]
            c_text = clean_text[c["start_char"] : c["end_char"]]
            # Split into sentences while retaining offsets
            for sent_m in re.finditer(r"[^.;\n]+(?:[.;]|$)", c_text):
                sent = sent_m.group(0).strip()
                if len(sent) < 12:
                    continue
                rel_start = c_start + sent_m.start()
                rel_end = rel_start + len(sent)

                matched_type: str | None = None
                confidence = 0.0
                for r_type, pat, conf in _MODALITY_RULES:
                    if pat.search(sent):
                        matched_type = r_type
                        confidence = conf
                        break

                modifiers: list[dict[str, Any]] = []
                for cond_m in _CONDITION_TRIGGERS.finditer(sent):
                    m_start = rel_start + cond_m.start()
                    snippet = sent[cond_m.start() : min(len(sent), cond_m.start() + 90)].strip(" ,.;")
                    modifiers.append(
                        {
                            "modifier_type": "CONDITION",
                            "trigger": cond_m.group(1),
                            "text": snippet,
                            "start_char": m_start,
                            "end_char": m_start + len(snippet),
                        }
                    )
                for exc_m in _EXCEPTION_TRIGGERS.finditer(sent):
                    m_start = rel_start + exc_m.start()
                    snippet = sent[exc_m.start() : min(len(sent), exc_m.start() + 90)].strip(" ,.;")
                    modifiers.append(
                        {
                            "modifier_type": "EXCEPTION",
                            "trigger": exc_m.group(1),
                            "text": snippet,
                            "start_char": m_start,
                            "end_char": m_start + len(snippet),
                        }
                    )

                if matched_type is None and not modifiers:
                    continue
                if matched_type is None:
                    matched_type = modifiers[0]["modifier_type"]
                    confidence = 0.80

                rel_counter += 1
                relations.append(
                    {
                        "relation_id": f"R{rel_counter:04d}",
                        "relation_type": matched_type,
                        "party": _detect_affected_party(sent),
                        "action_text": sent,
                        "clause_id": c["clause_id"],
                        "clause_number": c["clause_number"],
                        "page_number": c.get("page_number"),
                        "start_char": rel_start,
                        "end_char": rel_end,
                        "has_condition_or_exception": len(modifiers) > 0,
                        "modifiers": modifiers,
                        "confidence": round(confidence, 4),
                    }
                )

        return relations
