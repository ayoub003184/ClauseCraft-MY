"""Closed-Loop Agreement Verifier (Member 2).

Sends every generated agreement through Member 1's ExtractionPipeline, compares re-extracted
values against the original user term sheet, checks duplicates, contradictions, unresolved
placeholders, missing referenced schedules, approved-clause traceability, and semantic-edit
failures, and blocks final approval when mandatory checks fail.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from src.common.schema_utils import assert_valid_schema
from src.extraction.pipeline import ExtractionPipeline
from src.retrieval.clause_library import ApprovedClauseLibrary
from src.review.playbook_engine import (
    _detect_early_termination_conflict,
    _has_schedule_reference_without_attachment,
)
from src.rules.term_sheet import compute_end_date

_PLACEHOLDER_RE = re.compile(r"\{[A-Z0-9_]+\}")


def _values_equal(field: str, requested: Any, extracted: Any) -> bool:
    if requested is None:
        return True
    if extracted in (None, "Not found"):
        return False
    if field in ("monthly_rent", "security_deposit", "utility_deposit", "late_payment_rate_pct", "rent_review_cap_pct"):
        try:
            return abs(float(requested) - float(extracted)) < 0.01
        except (TypeError, ValueError):
            return False
    if field in ("duration_months", "payment_day"):
        try:
            return int(requested) == int(extracted)
        except (TypeError, ValueError):
            return False
    return str(requested).strip().lower() == str(extracted).strip().lower()


class ClosedLoopVerifier:
    """Re-extracts generated drafts and verifies full fidelity against requested terms and provenance."""

    verifier_version = "1.0.0"

    def __init__(
        self,
        extraction_pipeline: ExtractionPipeline | None = None,
        clause_library: ApprovedClauseLibrary | None = None,
    ) -> None:
        self.extraction_pipeline = extraction_pipeline or ExtractionPipeline()
        self.clause_library = clause_library or ApprovedClauseLibrary()

    def verify(
        self,
        contract_id: str,
        term_sheet: dict[str, Any],
        draft_text: str,
        selected_clauses: list[dict[str, Any]] | None = None,
        edit_audit: list[dict[str, Any]] | None = None,
        verification_id: str | None = None,
        validate_schema: bool = True,
    ) -> dict[str, Any]:
        """Run closed-loop extraction and mandatory consistency checks on a generated draft."""
        doc, extraction = self.extraction_pipeline.extract_text(
            text=draft_text,
            document_id=f"VER-{contract_id.replace('-', '')[-4:].zfill(4)}" if not re.match(r"^[A-Z0-9]+-[A-Z0-9]+-[0-9]{4,}$", contract_id) else contract_id,
            source_filename=f"{contract_id}.txt",
        )
        fields = extraction["fields"]
        clauses = extraction["clauses"]

        # 1. Compare requested term sheet values with re-extracted values
        derived_end = term_sheet.get("end_date") or (
            compute_end_date(term_sheet["start_date"], int(term_sheet["duration_months"]))
            if term_sheet.get("start_date") and term_sheet.get("duration_months")
            else None
        )
        term_checks_spec: list[tuple[str, Any, str]] = [
            ("landlord", term_sheet.get("landlord"), "LANDLORD"),
            ("tenant", term_sheet.get("tenant"), "TENANT"),
            ("property", term_sheet.get("property"), "PROPERTY"),
            ("start_date", term_sheet.get("start_date"), "START_DATE"),
            ("end_date", derived_end, "END_DATE"),
            ("duration_months", term_sheet.get("duration_months"), "DURATION"),
            ("monthly_rent", term_sheet.get("monthly_rent"), "MONTHLY_RENT"),
            ("payment_day", term_sheet.get("payment_day"), "PAYMENT_DATE"),
            ("security_deposit", term_sheet.get("security_deposit"), "SECURITY_DEPOSIT"),
            ("utility_deposit", term_sheet.get("utility_deposit"), "UTILITY_DEPOSIT"),
        ]
        if term_sheet.get("late_payment_rate_pct") is not None:
            term_checks_spec.append(("late_payment_rate_pct", term_sheet["late_payment_rate_pct"], "LATE_PAYMENT"))
        if term_sheet.get("renewal") is True and term_sheet.get("rent_review_cap_pct") is not None:
            term_checks_spec.append(("rent_review_cap_pct", term_sheet["rent_review_cap_pct"], "RENT_REVIEW"))

        checked_terms: list[dict[str, Any]] = []
        mismatches: list[dict[str, Any]] = []
        missing_terms: list[str] = []

        for ts_field, req_val, ent_label in term_checks_spec:
            if req_val is None or (ts_field in ("security_deposit", "utility_deposit") and float(req_val) == 0.0):
                checked_terms.append(
                    {
                        "field": ts_field,
                        "requested_value": req_val,
                        "extracted_value": fields.get(ent_label, {}).get("value", "Not found"),
                        "status": "not_applicable",
                        "evidence_clause_id": None,
                    }
                )
                continue

            ext_entry = fields.get(ent_label, {})
            ext_val = ext_entry.get("value", "Not found")
            ev_cid = (ext_entry.get("evidence") or {}).get("clause_id")

            if ext_entry.get("status") == "not_found" or ext_val == "Not found":
                checked_terms.append(
                    {
                        "field": ts_field,
                        "requested_value": req_val,
                        "extracted_value": "Not found",
                        "status": "missing",
                        "evidence_clause_id": None,
                    }
                )
                missing_terms.append(ts_field)
            elif _values_equal(ts_field, req_val, ext_val):
                checked_terms.append(
                    {
                        "field": ts_field,
                        "requested_value": req_val,
                        "extracted_value": ext_val,
                        "status": "matched",
                        "evidence_clause_id": ev_cid,
                    }
                )
            else:
                checked_terms.append(
                    {
                        "field": ts_field,
                        "requested_value": req_val,
                        "extracted_value": ext_val,
                        "status": "mismatch",
                        "evidence_clause_id": ev_cid,
                    }
                )
                mismatches.append(
                    {
                        "field": ts_field,
                        "requested_value": req_val,
                        "extracted_value": ext_val,
                        "evidence_clause_id": ev_cid,
                    }
                )

        # Notice days check when early_termination or renewal is enabled
        if (term_sheet.get("early_termination") is True or term_sheet.get("renewal") is True) and term_sheet.get("notice_days") is not None:
            req_notice = int(term_sheet["notice_days"])
            notice_nums = [int(m) for m in re.findall(r"\b(\d+)\s*days?\s+(?:prior\s+)?written\s+notice\b", draft_text, re.I)]
            if not notice_nums:
                checked_terms.append(
                    {"field": "notice_days", "requested_value": req_notice, "extracted_value": "Not found", "status": "missing", "evidence_clause_id": None}
                )
                missing_terms.append("notice_days")
            elif req_notice in notice_nums:
                checked_terms.append(
                    {"field": "notice_days", "requested_value": req_notice, "extracted_value": req_notice, "status": "matched", "evidence_clause_id": None}
                )
            else:
                checked_terms.append(
                    {"field": "notice_days", "requested_value": req_notice, "extracted_value": notice_nums[0], "status": "mismatch", "evidence_clause_id": None}
                )
                mismatches.append(
                    {"field": "notice_days", "requested_value": req_notice, "extracted_value": notice_nums[0]}
                )

        # Mandatory required clause presence check (deposit return when deposit > 0, governing law, early termination polarity)
        if float(term_sheet.get("security_deposit") or 0) > 0:
            has_refund = bool(re.search(r"\b(?:refund|return)\b[^\n]*\bdeposit\b[^\n]*\b\d+\s*days?\b", draft_text, re.I))
            if not has_refund:
                missing_terms.append("security_deposit_return_clause")

        if term_sheet.get("early_termination") is True:
            if not re.search(r"\bmay\s+terminate\b[^\n]*\bnotice\b", draft_text, re.I):
                missing_terms.append("early_termination_clause")
        elif term_sheet.get("early_termination") is False:
            if not re.search(r"\bshall\s+not\s+terminate\b", draft_text, re.I):
                missing_terms.append("fixed_term_lock_in_clause")

        if term_sheet.get("subletting_allowed") is False:
            if not re.search(r"\bshall\s+not\s+sublet\b|\bsubletting\s+is\s+prohibited\b", draft_text, re.I):
                missing_terms.append("subletting_prohibition_clause")

        # 2. Detect duplicated clauses (exact normalized body duplicates OR repeated clause_ids)
        duplicate_clauses: list[str] = []
        norm_bodies = Counter(re.sub(r"^\d+(?:\.\d+)*\s+", "", c["text"]).strip().lower() for c in clauses if len(c["text"]) > 20)
        for body, cnt in norm_bodies.items():
            if cnt > 1:
                duplicate_clauses.append(body[:80])
        if selected_clauses:
            id_counts = Counter(c.get("clause_id") for c in selected_clauses)
            for cid, cnt in id_counts.items():
                if cid and cnt > 1:
                    duplicate_clauses.append(f"Duplicate clause_id: {cid}")

        # 3. Detect contradictory clauses (clause-level, full-text fallback, AND library-level)
        conflicting_clauses: list[dict[str, Any]] = []
        conflict_c = _detect_early_termination_conflict(clauses)
        if conflict_c:
            conflicting_clauses.append(
                {
                    "type": "EARLY_TERMINATION_CONFLICT",
                    "clause_id": conflict_c["clause_id"],
                    "reason": "Draft contains both lock-in prohibition and early-termination permission.",
                }
            )
        elif re.search(
            r"\b(?:shall\s+not\s+terminate|not\s+terminate\s+this\s+agreement\s+early|no\s+early\s+termination)\b",
            draft_text,
            re.I,
        ) and re.search(
            r"\b(?:either\s+party\s+may\s+terminate|may\s+terminate\s+this\s+agreement\s+early)\b",
            draft_text,
            re.I,
        ):
            conflicting_clauses.append(
                {
                    "type": "EARLY_TERMINATION_CONFLICT",
                    "clause_id": None,
                    "reason": "Draft text contains both lock-in prohibition and early-termination permission.",
                }
            )
        if selected_clauses:
            lib_conflicts = self.clause_library.check_conflicts([c.get("clause_id", "") for c in selected_clauses])
            conflicting_clauses.extend(lib_conflicts)

        # Also check polarity contradiction against user term sheet (e.g. user said pets_allowed=false but text allows pets)
        if term_sheet.get("pets_allowed") is False and re.search(r"\btenant\s+may\s+keep\s+(?:domestic\s+)?(?:indoor\s+)?pets\b", draft_text, re.I):
            conflicting_clauses.append(
                {"type": "PETS_POLICY_CONTRADICTION", "reason": "Draft permits pets despite pets_allowed=false."}
            )
        if term_sheet.get("subletting_allowed") is False and re.search(r"\btenant\s+may\s+sublet\b", draft_text, re.I):
            conflicting_clauses.append(
                {"type": "SUBLETTING_POLICY_CONTRADICTION", "reason": "Draft permits subletting despite subletting_allowed=false."}
            )

        # 4. Unresolved placeholders
        unresolved_placeholders = sorted(set(_PLACEHOLDER_RE.findall(draft_text)))

        # 5. Missing referenced schedules
        missing_schedules: list[str] = []
        missing_sched_c = _has_schedule_reference_without_attachment(doc, clauses)
        if missing_sched_c:
            missing_schedules.append(f"Referenced in {missing_sched_c['clause_id']}: {missing_sched_c['text'][:80]}")

        # 6. Approved clause traceability
        unapproved_clauses: list[str] = []
        total_sel = len(selected_clauses or [])
        approved_sel = 0
        for sc in selected_clauses or []:
            cid = sc.get("clause_id")
            ver = sc.get("version")
            if cid and self.clause_library.is_approved(
                cid,
                version=ver,
                agreement_type=term_sheet.get("agreement_type", "residential_tenancy"),
                jurisdiction=term_sheet.get("jurisdiction", "Malaysia"),
            ):
                approved_sel += 1
            else:
                unapproved_clauses.append(f"{cid or 'UNKNOWN'}@{ver or 'UNKNOWN'}")

        traceability_rate = (approved_sel / total_sel) if total_sel > 0 else 0.0
        if total_sel == 0:
            unapproved_clauses.append("NO_APPROVED_CLAUSE_PROVENANCE")

        # 7. Semantic edit failures
        semantic_edit_failures: list[dict[str, Any]] = []
        for ed in edit_audit or []:
            if not ed.get("semantic_check", {}).get("preserved", True):
                semantic_edit_failures.append(
                    {
                        "clause_id": ed.get("clause_id"),
                        "decision": ed.get("decision"),
                        "violations": ed.get("semantic_check", {}).get("violations", []),
                    }
                )

        # Summary metrics & approval gating
        applicable = [ct for ct in checked_terms if ct["status"] != "not_applicable"]
        included_count = sum(1 for ct in applicable if ct["status"] in ("matched", "mismatch"))
        matched_count = sum(1 for ct in applicable if ct["status"] == "matched")

        inclusion_rate = (included_count / len(applicable)) if applicable else 1.0
        match_rate = (matched_count / len(applicable)) if applicable else 1.0

        mandatory_failures = (
            len(mismatches)
            + len(missing_terms)
            + len(duplicate_clauses)
            + len(conflicting_clauses)
            + len(unresolved_placeholders)
            + len(missing_schedules)
            + len(unapproved_clauses)
        )
        passed = mandatory_failures == 0

        report = {
            "verification_id": verification_id or f"VER-{contract_id}",
            "contract_id": contract_id,
            "passed": passed,
            "approval_eligible": passed,
            "checked_terms": checked_terms,
            "mismatches": mismatches,
            "missing_terms": missing_terms,
            "duplicate_clauses": duplicate_clauses,
            "conflicting_clauses": conflicting_clauses,
            "unresolved_placeholders": unresolved_placeholders,
            "missing_schedules": missing_schedules,
            "unapproved_clauses": unapproved_clauses,
            "semantic_edit_failures": semantic_edit_failures,
            "summary_metrics": {
                "requested_term_inclusion_rate": round(inclusion_rate, 4),
                "value_match_rate": round(match_rate, 4),
                "approved_clause_traceability_rate": round(traceability_rate, 4),
                "mandatory_failures_count": mandatory_failures,
            },
        }
        if validate_schema:
            assert_valid_schema(report, "verification.schema.json")
        return report
