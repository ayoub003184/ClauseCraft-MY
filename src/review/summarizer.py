"""Agreement Summarisation (Member 1): Generic extractive baseline vs Party-specific structured summary."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from src.common.constants import LEGAL_DISCLAIMER


class GenericSummaryBaseline:
    """Unsupervised extractive TF-IDF sentence-scoring summary baseline (non-party-specific)."""

    model_name = "generic_tfidf_summary_baseline"
    model_version = "1.0.0"

    def summarize(self, doc: dict[str, Any], max_sentences: int = 5) -> dict[str, Any]:
        text = doc["clean_text"]
        raw_sents = [s.strip() for s in re.split(r"(?<=[.\n])\s+", text) if len(s.strip()) >= 25]
        if not raw_sents:
            return {
                "document_id": doc["document_id"],
                "model_name": self.model_name,
                "summary_sentences": [],
                "summary_text": "",
            }
        if len(raw_sents) <= max_sentences:
            chosen = raw_sents
        else:
            vec = TfidfVectorizer(stop_words="english")
            X = vec.fit_transform(raw_sents)
            scores = np.asarray(X.sum(axis=1)).ravel()
            top_indices = sorted(np.argsort(scores)[-max_sentences:].tolist())
            chosen = [raw_sents[i] for i in top_indices]
        return {
            "document_id": doc["document_id"],
            "model_name": self.model_name,
            "summary_sentences": chosen,
            "summary_text": " ".join(chosen),
        }


class PartySpecificSummarizer:
    """Structured party-specific summary built strictly from verified extracted fields and clauses.

    Covers: rent, deposits, duration, renewal, termination, repairs, utilities,
    restrictions, and dispute resolution. Never invents unsupported values; missing items
    explicitly report ``Not found``.
    """

    model_name = "party_specific_verified_summarizer"
    model_version = "1.0.0"

    def summarize(
        self,
        doc: dict[str, Any],
        extraction: dict[str, Any],
        perspective: str = "tenant",
        findings: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        fields = extraction.get("fields", {})
        clauses = extraction.get("clauses", [])

        def _field_item(label: str, fmt: str | None = None) -> dict[str, Any]:
            f = fields.get(label, {})
            if f.get("status") != "present" or f.get("value") in (None, "Not found"):
                return {
                    "status": "not_found",
                    "value": "Not found",
                    "source_clauses": [],
                }
            val = f["value"]
            if fmt == "currency" and isinstance(val, (int, float)):
                display = f"{f.get('unit_or_currency') or 'MYR'} {val:,.2f}"
            elif fmt == "duration" and isinstance(val, (int, float)):
                display = f"{val} {f.get('unit_or_currency') or 'months'}"
            else:
                display = str(val)
            ev = f.get("evidence") or {}
            src = [ev["clause_id"]] if ev.get("clause_id") else []
            return {
                "status": "present",
                "value": display,
                "source_clauses": src,
            }

        def _clause_topic_item(target_labels: list[str]) -> dict[str, Any]:
            matched = [c for c in clauses if any(lbl in c["labels"] for lbl in target_labels)]
            if not matched:
                return {
                    "status": "not_found",
                    "summary": "Not found",
                    "source_clauses": [],
                }
            return {
                "status": "present",
                "summary": " | ".join(c["text"] for c in matched),
                "source_clauses": [c["clause_id"] for c in matched],
            }

        sections = {
            "parties_and_property": {
                "landlord": _field_item("LANDLORD"),
                "tenant": _field_item("TENANT"),
                "property": _field_item("PROPERTY"),
            },
            "rent": {
                "monthly_rent": _field_item("MONTHLY_RENT", fmt="currency"),
                "payment_date": _field_item("PAYMENT_DATE"),
                "late_payment": _field_item("LATE_PAYMENT"),
            },
            "deposits": {
                "security_deposit": _field_item("SECURITY_DEPOSIT", fmt="currency"),
                "utility_deposit": _field_item("UTILITY_DEPOSIT", fmt="currency"),
                "other_deposit": _field_item("OTHER_DEPOSIT", fmt="currency"),
                "deposit_clauses": _clause_topic_item(["DEPOSITS"]),
            },
            "duration": {
                "start_date": _field_item("START_DATE"),
                "end_date": _field_item("END_DATE"),
                "duration": _field_item("DURATION", fmt="duration"),
            },
            "renewal": _clause_topic_item(["RENEWAL"]),
            "termination": _clause_topic_item(["EARLY_TERMINATION", "NOTICE"]),
            "repairs": _clause_topic_item(["REPAIRS", "MAINTENANCE"]),
            "utilities": _clause_topic_item(["UTILITIES"]),
            "restrictions": _clause_topic_item(["SUBLETTING", "PETS", "ALTERATIONS", "OCCUPANCY"]),
            "dispute_resolution": _clause_topic_item(["DISPUTE_RESOLUTION"]),
        }

        finding_counts: dict[str, int] = {"red": 0, "amber": 0, "green": 0, "grey": 0, "informational": 0}
        if findings:
            for item in findings:
                cat = item["category"]
                finding_counts[cat] = finding_counts.get(cat, 0) + 1

        return {
            "document_id": doc["document_id"],
            "model_name": self.model_name,
            "model_version": self.model_version,
            "perspective": perspective,
            "disclaimer": LEGAL_DISCLAIMER,
            "sections": sections,
            "finding_overview": finding_counts,
        }
