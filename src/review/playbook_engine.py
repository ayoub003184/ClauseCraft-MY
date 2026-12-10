"""Tenant and Landlord Review Playbook Engine (Member 1).

Produces schema-validated, evidence-linked findings categorized as red, amber, green,
grey, or informational. Strictly distinguishes missing information (status='not_found',
evidence=None) from unfavourable clauses (status='present', evidence=<exact clause span>)
and contradictions (status='conflicting').
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.common.constants import PLAYBOOKS_DIR, PROHIBITED_LEGAL_CLAIMS
from src.common.schema_utils import assert_valid_schema


def load_playbook(perspective: str, version: str = "v1.0") -> dict[str, Any]:
    if perspective not in ("tenant", "landlord"):
        raise ValueError("perspective must be 'tenant' or 'landlord'")
    path = PLAYBOOKS_DIR / perspective / f"{version}.json"
    if not path.exists():
        raise FileNotFoundError(f"Playbook not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _clause_evidence(clause: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_text": clause["text"],
        "clause_id": clause["clause_id"],
        "clause_number": clause["clause_number"],
        "page_number": clause.get("page_number"),
        "start_char": clause["start_char"],
        "end_char": clause["end_char"],
    }


def _has_schedule_reference_without_attachment(
    doc: dict[str, Any], clauses: list[dict[str, Any]]
) -> dict[str, Any] | None:
    attached_schedules = doc.get("schedules", [])
    attached_titles = " ".join((s.get("title") or "").lower() for s in attached_schedules)
    for c in clauses:
        m = re.search(r"\b((?:first|second|third)\s+schedule)\b", c["text"], re.IGNORECASE)
        if m:
            ref_name = m.group(1).lower()
            if not attached_schedules or (ref_name not in attached_titles and len(attached_schedules) == 0):
                return c
            if ref_name == "second schedule" and "second" not in attached_titles and len(attached_schedules) < 2:
                return c
    return None


def _detect_early_termination_conflict(clauses: list[dict[str, Any]]) -> dict[str, Any] | None:
    no_early: dict[str, Any] | None = None
    allow_early: dict[str, Any] | None = None
    for c in clauses:
        lower = c["text"].lower()
        if "EARLY_TERMINATION" in c.get("labels", []) or "terminate" in lower:
            if re.search(r"\b(?:shall\s+not\s+terminate|not\s+terminate\s+this\s+agreement\s+early|no\s+early\s+termination)\b", lower):
                no_early = c
            elif re.search(r"\b(?:either\s+party\s+may\s+terminate|may\s+terminate\s+this\s+agreement\s+early)\b", lower):
                allow_early = c
    if no_early and allow_early:
        return no_early
    return None


def assert_no_prohibited_legal_claims(findings: list[dict[str, Any]]) -> None:
    """Safety guard: ensure no finding states legal validity, illegality, safety, or enforceability."""
    for f in findings:
        blob = f"{f.get('finding', '')} {f.get('discussion_guidance', '')} {f.get('reason', '')}".lower()
        for phrase in PROHIBITED_LEGAL_CLAIMS:
            if phrase in blob:
                raise AssertionError(
                    f"Prohibited legal-advice phrase {phrase!r} detected in finding {f.get('finding_id')}"
                )


class PlaybookEngine:
    """Evaluates extracted document facts and clauses against versioned Tenant or Landlord playbooks."""

    def __init__(self, playbook_version: str = "v1.0") -> None:
        self.playbook_version = playbook_version
        self._playbooks: dict[str, dict[str, Any]] = {
            "tenant": load_playbook("tenant", playbook_version),
            "landlord": load_playbook("landlord", playbook_version),
        }

    def register_custom_playbook(self, playbook: dict[str, Any]) -> None:
        perspective = playbook["perspective"]
        self._playbooks[perspective] = playbook

    def get_playbook(self, perspective: str) -> dict[str, Any]:
        return self._playbooks[perspective]

    def review(
        self,
        doc: dict[str, Any],
        extraction: dict[str, Any],
        perspective: str = "tenant",
        analysis_id: str = "A-0001",
        validate: bool = True,
    ) -> list[dict[str, Any]]:
        if perspective not in ("tenant", "landlord"):
            raise ValueError("perspective must be 'tenant' or 'landlord'")

        pb = self._playbooks[perspective]
        pb_ver = pb["playbook_version"]
        rules_by_id = {r["rule_id"]: r for r in pb["rules"]}

        fields = extraction.get("fields", {})
        clauses = extraction.get("clauses", [])
        findings: list[dict[str, Any]] = []
        seq = 0

        def _emit(
            rule_id: str,
            status: str,
            evidence: dict[str, Any] | None,
            confidence: float = 0.92,
            finding_override: str | None = None,
        ) -> None:
            nonlocal seq
            rule = rules_by_id[rule_id]
            seq += 1
            item = {
                "finding_id": f"F-{seq:04d}",
                "analysis_id": analysis_id,
                "perspective": perspective,
                "category": rule["category"],
                "severity": rule["severity"],
                "topic": rule["topic"],
                "status": status,
                "finding": finding_override or rule["finding"],
                "discussion_guidance": rule["discussion_guidance"],
                "reason": rule["reason"],
                "evidence": evidence,
                "playbook_rule_id": rule["rule_id"],
                "playbook_version": pb_ver,
                "confidence": round(confidence, 4),
                "requires_human_review": bool(rule["requires_human_review"]),
            }
            if validate:
                assert_valid_schema(item, "finding.schema.json")
            findings.append(item)

        # Shared structural/contradiction checks
        conflict_clause = _detect_early_termination_conflict(clauses)
        missing_sched_clause = _has_schedule_reference_without_attachment(doc, clauses)

        if perspective == "tenant":
            self._evaluate_tenant_rules(
                doc, fields, clauses, conflict_clause, missing_sched_clause, _emit
            )
        else:
            self._evaluate_landlord_rules(
                doc, fields, clauses, conflict_clause, missing_sched_clause, _emit
            )

        assert_no_prohibited_legal_claims(findings)
        return findings

    def _evaluate_tenant_rules(
        self,
        doc: dict[str, Any],
        fields: dict[str, Any],
        clauses: list[dict[str, Any]],
        conflict_clause: dict[str, Any] | None,
        missing_sched_clause: dict[str, Any] | None,
        emit: Any,
    ) -> None:
        # 1. Entry rights / Inspection notice
        entry_clauses = [
            c for c in clauses if "ENTRY_RIGHTS" in c["labels"] or "INSPECTION" in c["labels"]
        ]
        no_notice_entry = next(
            (c for c in entry_clauses if re.search(r"\bwithout\s+(?:prior\s+)?notice\b", c["text"], re.I)),
            None,
        )
        notice_entry = next(
            (c for c in entry_clauses if re.search(r"\b\d+\s*(?:hours?|days?)\s+(?:prior\s+)?(?:written\s+)?notice\b", c["text"], re.I)),
            None,
        )
        if no_notice_entry:
            emit("PB-TENANT-ENTRY-001", "present", _clause_evidence(no_notice_entry), 0.96)
        elif notice_entry:
            emit("PB-TENANT-ENTRY-002", "present", _clause_evidence(notice_entry), 0.93)

        # 2. Repairs allocation (structural repairs)
        repair_clauses = [c for c in clauses if "REPAIRS" in c["labels"]]
        tenant_structural = next(
            (
                c
                for c in repair_clauses
                if re.search(r"\btenant\b[^\n]*\b(?:structural|roof)\s+repairs?\b", c["text"], re.I)
            ),
            None,
        )
        landlord_structural = next(
            (
                c
                for c in repair_clauses
                if re.search(r"\blandlord\b[^\n]*\b(?:structural|major|roof|main\s+structure|external)\b", c["text"], re.I)
            ),
            None,
        )
        if tenant_structural:
            emit("PB-TENANT-REPAIR-001", "present", _clause_evidence(tenant_structural), 0.95)
        elif landlord_structural:
            emit("PB-TENANT-REPAIR-003", "present", _clause_evidence(landlord_structural), 0.93)
        else:
            emit("PB-TENANT-REPAIR-002", "not_found", None, 0.90)

        # 3. Broad indemnity
        broad_indem = next(
            (
                c
                for c in clauses
                if ("INDEMNITY" in c["labels"] or "indemnif" in c["text"].lower())
                and re.search(r"\btenant\b[^\n]*\bindemnify\b[^\n]*\ball\s+claims[^\n]*whatsoever\b", c["text"], re.I)
            ),
            None,
        )
        if broad_indem:
            emit("PB-TENANT-INDEM-001", "present", _clause_evidence(broad_indem), 0.94)

        # 4. Contradictory early termination / Early termination presence
        if conflict_clause:
            emit("PB-TENANT-CONFLICT-001", "conflicting", _clause_evidence(conflict_clause), 0.97)
        else:
            term_clauses = [c for c in clauses if "EARLY_TERMINATION" in c["labels"]]
            no_early = next(
                (
                    c
                    for c in term_clauses
                    if re.search(r"\b(?:shall\s+not\s+terminate|forfeits\s+the\s+entire\s+security\s+deposit)\b", c["text"], re.I)
                ),
                None,
            )
            allow_early = next(
                (
                    c
                    for c in term_clauses
                    if re.search(r"\bmay\s+terminate\b[^\n]*\bnotice\b", c["text"], re.I)
                ),
                None,
            )
            if no_early:
                emit("PB-TENANT-TERM-002", "present", _clause_evidence(no_early), 0.93)
            elif allow_early:
                emit("PB-TENANT-TERM-004", "present", _clause_evidence(allow_early), 0.93)
            else:
                emit("PB-TENANT-TERM-003", "not_found", None, 0.91)

        # 5. Missing referenced schedule
        if missing_sched_clause:
            emit("PB-TENANT-SCHED-001", "present", _clause_evidence(missing_sched_clause), 0.95)

        # 6. Security deposit size & refund conditions
        rent_f = fields.get("MONTHLY_RENT", {})
        dep_f = fields.get("SECURITY_DEPOSIT", {})
        if dep_f.get("status") == "present":
            if (
                rent_f.get("status") == "present"
                and isinstance(rent_f.get("value"), (int, float))
                and isinstance(dep_f.get("value"), (int, float))
                and rent_f["value"] > 0
                and dep_f["value"] > 2.5 * rent_f["value"]
            ):
                ratio = dep_f["value"] / rent_f["value"]
                emit(
                    "PB-TENANT-DEPOSIT-001",
                    "present",
                    dep_f["evidence"],
                    0.95,
                    finding_override=(
                        f"The security deposit (RM{dep_f['value']:,.2f}) is {ratio:.1f}x the monthly rent "
                        f"(RM{rent_f['value']:,.2f}), exceeding typical 2-month Malaysian tenancy practice."
                    ),
                )

            refund_clause = next(
                (
                    c
                    for c in clauses
                    if re.search(r"\b(?:refund|return)\b[^\n]*\bdeposit\b[^\n]*\b\d+\s*days?\b", c["text"], re.I)
                    or re.search(r"\bdeposit(?:s)?\s+shall\s+be\s+refunded\s+within\s+\d+\s*days?\b", c["text"], re.I)
                ),
                None,
            )
            if refund_clause:
                emit("PB-TENANT-DEPOSIT-004", "present", _clause_evidence(refund_clause), 0.94)
            else:
                emit("PB-TENANT-DEPOSIT-003", "not_found", None, 0.93)

        # 7. High late payment rate
        late_f = fields.get("LATE_PAYMENT", {})
        if (
            late_f.get("status") == "present"
            and late_f.get("unit_or_currency") == "%"
            and isinstance(late_f.get("value"), (int, float))
            and late_f["value"] > 10.0
        ):
            emit(
                "PB-TENANT-LATE-001",
                "present",
                late_f["evidence"],
                0.92,
                finding_override=f"The late payment charge ({late_f['value']:.1f}% per annum) exceeds 10% per annum.",
            )

        # 8. Dispute resolution & Governing law presence
        disp_clause = next((c for c in clauses if "DISPUTE_RESOLUTION" in c["labels"]), None)
        if not disp_clause:
            emit("PB-TENANT-DISP-001", "not_found", None, 0.90)

        law_f = fields.get("GOVERNING_LAW", {})
        if law_f.get("status") != "present":
            emit("PB-TENANT-LAW-001", "not_found", None, 0.90)

        # 9. Informational monthly rent summary
        if rent_f.get("status") == "present":
            pay_f = fields.get("PAYMENT_DATE", {})
            pay_txt = f" due on day {pay_f['value']} of each month" if pay_f.get("status") == "present" else ""
            emit(
                "PB-TENANT-INFO-001",
                "present",
                rent_f["evidence"],
                rent_f["confidence"],
                finding_override=f"Monthly rent is RM{rent_f['value']:,.2f}{pay_txt}.",
            )

    def _evaluate_landlord_rules(
        self,
        doc: dict[str, Any],
        fields: dict[str, Any],
        clauses: list[dict[str, Any]],
        conflict_clause: dict[str, Any] | None,
        missing_sched_clause: dict[str, Any] | None,
        emit: Any,
    ) -> None:
        # 1. Security deposit
        sec_f = fields.get("SECURITY_DEPOSIT", {})
        if sec_f.get("status") == "present":
            emit(
                "PB-LANDLORD-DEPOSIT-003",
                "present",
                sec_f["evidence"],
                sec_f["confidence"],
                finding_override=f"Security deposit of RM{sec_f['value']:,.2f} is specified.",
            )
        else:
            emit("PB-LANDLORD-DEPOSIT-001", "not_found", None, 0.95)

        # 2. Utility deposit
        util_f = fields.get("UTILITY_DEPOSIT", {})
        if util_f.get("status") == "present":
            emit(
                "PB-LANDLORD-DEPOSIT-004",
                "present",
                util_f["evidence"],
                util_f["confidence"],
                finding_override=f"Utility deposit of RM{util_f['value']:,.2f} is specified.",
            )
        else:
            emit("PB-LANDLORD-DEPOSIT-002", "not_found", None, 0.92)

        # 3. Conflicts & missing schedules
        if conflict_clause:
            emit("PB-LANDLORD-CONFLICT-001", "conflicting", _clause_evidence(conflict_clause), 0.97)
        if missing_sched_clause:
            emit("PB-LANDLORD-SCHED-001", "present", _clause_evidence(missing_sched_clause), 0.95)

        # 4. Subletting control
        sublet_c = next((c for c in clauses if "SUBLETTING" in c["labels"]), None)
        if sublet_c:
            emit("PB-LANDLORD-SUBLET-002", "present", _clause_evidence(sublet_c), 0.93)
        else:
            emit("PB-LANDLORD-SUBLET-001", "not_found", None, 0.91)

        # 5. Inspection rights
        insp_c = next(
            (c for c in clauses if "INSPECTION" in c["labels"] or "ENTRY_RIGHTS" in c["labels"]),
            None,
        )
        if insp_c:
            emit("PB-LANDLORD-INSP-002", "present", _clause_evidence(insp_c), 0.93)
        else:
            emit("PB-LANDLORD-INSP-001", "not_found", None, 0.91)

        # 6. Handover condition
        handover_c = next((c for c in clauses if "HANDOVER" in c["labels"]), None)
        if not handover_c:
            emit("PB-LANDLORD-HAND-001", "not_found", None, 0.90)

        # 7. Inventory schedule
        inv_c = next((c for c in clauses if "INVENTORY" in c["labels"]), None)
        if inv_c and doc.get("schedules"):
            emit("PB-LANDLORD-INV-002", "present", _clause_evidence(inv_c), 0.93)
        elif not inv_c:
            emit("PB-LANDLORD-INV-001", "not_found", None, 0.90)

        # 8. Informational rent summary
        rent_f = fields.get("MONTHLY_RENT", {})
        if rent_f.get("status") == "present":
            emit(
                "PB-LANDLORD-INFO-001",
                "present",
                rent_f["evidence"],
                rent_f["confidence"],
                finding_override=f"Monthly rent of RM{rent_f['value']:,.2f} is recorded.",
            )
