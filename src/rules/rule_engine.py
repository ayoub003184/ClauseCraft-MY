"""Deterministic Contract Rule Engine and Document Assembler (Member 2).

Converts validated term sheets into required/optional clause topics, enforces clause
dependencies and conflict checks, inserts variables without altering values, generates
definitions, hierarchical numbering, schedules, and signature blocks, and logs every
rule triggered during assembly.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from src.common.constants import LEGAL_DISCLAIMER
from src.retrieval.clause_library import ApprovedClauseLibrary
from src.retrieval.retriever import SemanticClauseRetriever
from src.rules.term_sheet import compute_end_date, validate_term_sheet


_PLACEHOLDER_RE = re.compile(r"\{[A-Z0-9_]+\}")


def _ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def _format_myr(amount: float) -> str:
    return f"RM{amount:,.2f}"


def _party_label(party: str) -> str:
    mapping = {
        "landlord": "Landlord",
        "tenant": "Tenant",
        "shared": "Landlord and Tenant equally",
    }
    return mapping.get(party, "Landlord")


def build_variable_map(ts: dict[str, Any]) -> dict[str, str]:
    """Build deterministic formatted variable map without changing any requested user values."""
    start_date = ts["start_date"]
    duration = int(ts["duration_months"])
    end_date = ts.get("end_date") or compute_end_date(start_date, duration)
    eff_date = ts.get("effective_date") or date.today().isoformat()

    rent = float(ts["monthly_rent"])
    sec_dep = float(ts["security_deposit"])
    util_dep = float(ts["utility_deposit"])
    pay_day = int(ts["payment_day"])
    dep_ret_days = int(ts.get("deposit_return_days") or 30)
    notice_days = int(ts.get("notice_days") or 60)
    late_rate = ts.get("late_payment_rate_pct")
    late_grace = int(ts.get("late_payment_grace_days") or 7)
    ren_months = int(ts.get("renewal_term_months") or duration)
    rent_cap = ts.get("rent_review_cap_pct")
    minor_cap = float(ts.get("minor_repair_cap_myr") if ts.get("minor_repair_cap_myr") is not None else 150.0)
    max_occ = int(ts.get("max_occupants") or 4)
    insp_hours = int(ts.get("inspection_notice_hours") or 48)
    stamp_amt = ts.get("stamp_duty_amount")
    if stamp_amt is None:
        # Indicative placeholder only when user did not provide stamp_duty_amount
        stamp_amt = round(max(50.0, rent * 0.05), 2)

    return {
        "EFFECTIVE_DATE": eff_date,
        "LANDLORD": str(ts["landlord"]),
        "TENANT": str(ts["tenant"]),
        "PROPERTY": str(ts["property"]),
        "START_DATE": start_date,
        "END_DATE": end_date,
        "DURATION_MONTHS": str(duration),
        "MONTHLY_RENT_FMT": _format_myr(rent),
        "PAYMENT_DAY_ORD": _ordinal(pay_day),
        "SECURITY_DEPOSIT_FMT": _format_myr(sec_dep),
        "UTILITY_DEPOSIT_FMT": _format_myr(util_dep),
        "DEPOSIT_RETURN_DAYS": str(dep_ret_days),
        "LATE_PAYMENT_RATE_PCT": str(late_rate if late_rate is not None else 6),
        "LATE_PAYMENT_GRACE_DAYS": str(late_grace),
        "RENEWAL_TERM_MONTHS": str(ren_months),
        "NOTICE_DAYS": str(notice_days),
        "RENT_REVIEW_CAP_PCT": str(rent_cap if rent_cap is not None else 5),
        "MAJOR_REPAIRS_PARTY": _party_label(ts.get("major_repairs") or "landlord"),
        "MINOR_REPAIRS_PARTY": _party_label(ts.get("minor_repairs") or "tenant"),
        "MINOR_REPAIR_CAP_FMT": _format_myr(minor_cap),
        "UTILITIES_PARTY": _party_label(ts.get("utilities_borne_by") or "tenant"),
        "MAX_OCCUPANTS": str(max_occ),
        "INSPECTION_NOTICE_HOURS": str(insp_hours),
        "STAMP_DUTY_FMT": _format_myr(float(stamp_amt)),
        "STAMP_DUTY_PARTY": _party_label(ts.get("stamp_duty_borne_by") or "tenant"),
        "DISPUTE_RESOLUTION_METHOD": str(ts.get("dispute_resolution") or "mediation"),
    }


class ContractRuleEngine:
    """Rule engine converting a validated term sheet into an assembled, auditable agreement draft."""

    engine_version = "1.0.0"

    def __init__(
        self,
        library: ApprovedClauseLibrary | None = None,
        retriever: SemanticClauseRetriever | None = None,
    ) -> None:
        self.library = library or ApprovedClauseLibrary()
        self.retriever = retriever or SemanticClauseRetriever(self.library)

    def determine_topics_and_dependencies(
        self, ts: dict[str, Any]
    ) -> tuple[list[tuple[str, str]], list[dict[str, str]]]:
        """Map validated term sheet to ordered (topic, query) list + triggered-rule audit log."""
        triggered: list[dict[str, str]] = []
        topics: list[tuple[str, str]] = []
        seen_topics: set[str] = set()

        def _add(topic: str, query: str, rule_id: str, reason: str) -> None:
            if topic not in seen_topics:
                seen_topics.add(topic)
                topics.append((topic, query))
                triggered.append({"rule_id": rule_id, "topic": topic, "reason": reason})

        # Core mandatory tenancy sections
        _add("TERM", "fixed tenancy term start date end date duration", "RULE-CORE-001", "Mandatory tenancy term clause")
        _add("RENT", "monthly rental payment due date bank transfer", "RULE-CORE-002", "Mandatory monthly rent clause")

        if ts.get("late_payment_rate_pct") is not None:
            _add("LATE_PAYMENT", "late payment interest charge grace period overdue rent", "RULE-FIN-001", "Late payment rate specified in term sheet")

        if float(ts.get("security_deposit") or 0) > 0:
            _add("SECURITY_DEPOSIT", "security deposit payment held by landlord", "RULE-DEP-001", "Non-zero security deposit requested")
            _add("SECURITY_DEPOSIT_RETURN", "refund security deposit return days itemized deductions fair wear and tear", "RULE-DEP-DEP01", "Dependency: security deposit requires deposit return conditions")

        if float(ts.get("utility_deposit") or 0) > 0:
            _add("UTILITY_DEPOSIT", "utility deposit electricity water sewerage bills", "RULE-DEP-002", "Non-zero utility deposit requested")
            _add("SECURITY_DEPOSIT_RETURN", "refund security deposit utility deposit return days", "RULE-DEP-DEP02", "Dependency: utility deposit requires deposit return conditions")

        # Renewal vs no renewal
        if ts.get("renewal") is True:
            _add("RENEWAL", "option to renew further term written notice rent review cap", "RULE-REN-001", "Renewal option requested")
            _add("NOTICE", "written notice email registered post delivery method", "RULE-REN-DEP01", "Dependency: renewal requires notice delivery clause")
        elif ts.get("renewal") is False:
            _add("RENEWAL_NONE", "expiry without automatic renewal new written agreement", "RULE-REN-002", "No automatic renewal selected")

        # Early termination vs fixed lock-in (mutually exclusive!)
        if ts.get("early_termination") is True:
            _add("EARLY_TERMINATION", "early termination written notice without forfeiture", "RULE-TERM-001", "Early termination with notice selected")
            _add("NOTICE", "written notice email registered post delivery method", "RULE-TERM-DEP01", "Dependency: early termination requires notice delivery clause")
        elif ts.get("early_termination") is False:
            _add("NO_EARLY_TERMINATION", "fixed term lock-in no early termination", "RULE-TERM-002", "Fixed-term lock-in without early termination selected")

        # Repairs, maintenance, utilities, damage, alterations
        _add("REPAIRS", "major structural repairs roofing concealed plumbing", "RULE-REP-001", "Mandatory major repair allocation")
        _add("MAINTENANCE", "routine minor maintenance interior cleaning air conditioner servicing", "RULE-REP-002", "Mandatory routine maintenance allocation")
        _add("UTILITIES", "electricity water sewerage internet utility bills", "RULE-UTIL-001", "Mandatory utilities responsibility")
        _add("DAMAGE", "damage negligence misuse excluding fair wear and tear", "RULE-DMG-001", "Standard damage and fair wear and tear boundary")
        _add("ALTERATIONS", "structural alterations renovations prior written consent", "RULE-ALT-001", "Standard alterations control")

        # Subletting & pets (mutually exclusive choices)
        if ts.get("subletting_allowed") is True:
            _add("SUBLETTING_ALLOWED", "subletting allowed with reasonable written landlord approval", "RULE-SUB-001", "Subletting permitted with consent")
        else:
            _add("SUBLETTING_PROHIBITED", "subletting prohibited no short term rental without consent", "RULE-SUB-002", "Subletting restricted by default or request")

        if ts.get("pets_allowed") is True:
            _add("PETS_ALLOWED", "domestic indoor pets permitted management bylaws damage", "RULE-PET-001", "Pets permitted in term sheet")
        else:
            _add("PETS_PROHIBITED", "pets prohibited no domestic animals without approval", "RULE-PET-002", "Pets prohibited by default or request")

        _add("OCCUPANCY", "private residence maximum occupants residential use", "RULE-OCC-001", "Standard residential occupancy limit")
        _add("INSPECTION", "landlord inspection entry rights prior written notice hours", "RULE-INSP-001", "Balanced inspection and entry rights with notice")
        _add("NOTICE", "written notice email registered post delivery method", "RULE-INSP-DEP01", "Dependency: inspection notice requires notice delivery clause")
        _add("HANDOVER", "handover vacant possession keys access cards clean condition", "RULE-HAND-001", "Mandatory handover obligations")

        if ts.get("furnished") is True or ts.get("inventory_items"):
            _add("INVENTORY", "inventory furnishings appliances second schedule handover check", "RULE-INV-001", "Furnished property / inventory items require Inventory clause and Second Schedule")

        _add("STAMP_DUTY", "stamp duty Malaysia borne by tenant or landlord", "RULE-STAMP-001", "Malaysian tenancy stamp duty allocation")
        _add("LIABILITY_INDEMNITY", "balanced mutual indemnity direct loss negligence", "RULE-LIAB-001", "Balanced fault-based liability and indemnity")
        _add("DISPUTE_RESOLUTION", "dispute resolution mediation Malaysia before court", "RULE-DISP-001", "Dispute resolution pathway")
        _add("GOVERNING_LAW", "governing law laws of Malaysia", "RULE-LAW-001", "Mandatory Malaysian governing law clause")

        return topics, triggered

    def assemble(self, term_sheet: dict[str, Any]) -> dict[str, Any]:
        """Validate term sheet, retrieve approved clauses, check conflicts, insert variables, and assemble draft."""
        val = validate_term_sheet(term_sheet)
        if not val.valid:
            raise ValueError(
                f"Term sheet failed validation: missing={val.missing_required}, "
                f"schema_errors={val.schema_errors}, contradictions={val.contradictions}"
            )

        ts = val.normalized_term_sheet
        variables = build_variable_map(ts)
        topic_plan, triggered_rules = self.determine_topics_and_dependencies(ts)

        selected_clauses: list[dict[str, Any]] = []
        retrieval_log: list[dict[str, Any]] = []
        perspective = ts["perspective"]

        for topic, query in topic_plan:
            ret = self.retriever.retrieve(
                query=query,
                agreement_type=ts["agreement_type"],
                jurisdiction=ts["jurisdiction"],
                topic=topic,
                perspective=perspective,
                top_k=3,
            )
            chosen = ret["selected"]
            if chosen is None:
                raise RuntimeError(f"No approved clause found in library for topic={topic!r}")

            rendered_text = chosen["text_template"]
            for var_name, var_val in variables.items():
                rendered_text = rendered_text.replace("{" + var_name + "}", var_val)

            selected_clauses.append(
                {
                    "clause_id": chosen["clause_id"],
                    "version": chosen["version"],
                    "topic": chosen["topic"],
                    "heading": chosen["heading"],
                    "perspective": chosen["perspective"],
                    "source": chosen["source"],
                    "approval_status": chosen["approval_status"],
                    "similarity_score": chosen["similarity_score"],
                    "plain_language_explanation": chosen["plain_language_explanation"],
                    "template_text": chosen["text_template"],
                    "rendered_text": rendered_text,
                    "alternatives": [
                        {"clause_id": alt["clause_id"], "version": alt["version"], "perspective": alt["perspective"], "similarity_score": alt["similarity_score"]}
                        for alt in ret["alternatives"]
                    ],
                }
            )
            retrieval_log.append(
                {
                    "topic": topic,
                    "query": query,
                    "selected_clause_id": chosen["clause_id"],
                    "version": chosen["version"],
                    "similarity_score": chosen["similarity_score"],
                    "alternatives_count": len(ret["alternatives"]),
                }
            )

        # Pairwise conflict check across selected clause IDs
        conflicts = self.library.check_conflicts([c["clause_id"] for c in selected_clauses])
        if conflicts:
            raise ValueError(f"Rule engine detected conflicting clauses: {conflicts}")

        # Assemble structured agreement text with Definitions, Numbered Clauses, Schedules, and Signatures
        lines: list[str] = [
            "RESIDENTIAL TENANCY AGREEMENT",
            "",
            f"This Tenancy Agreement is made on {variables['EFFECTIVE_DATE']} between {variables['LANDLORD']} "
            f"(the \"Landlord\") and {variables['TENANT']} (the \"Tenant\") for the residential premises at "
            f"{variables['PROPERTY']} (\"the Property\").",
            "",
            "1. DEFINITIONS AND INTERPRETATION",
            "1.1 In this Agreement, \"Landlord\", \"Tenant\", \"Property\", \"Security Deposit\", and \"Utility Deposit\" "
            "bear the meanings set out in the First Schedule.",
            "",
        ]

        numbered_clauses: list[dict[str, Any]] = []
        section_num = 2
        for c in selected_clauses:
            c_num = f"{section_num}.1"
            lines.append(f"{section_num}. {c['heading']}")
            lines.append(f"{c_num} {c['rendered_text']}")
            lines.append("")
            entry = dict(c)
            entry["section_number"] = str(section_num)
            entry["clause_number"] = c_num
            numbered_clauses.append(entry)
            section_num += 1

        # First Schedule: Particulars (always attached)
        attached_schedules = ["First Schedule"]
        lines.extend(
            [
                "FIRST SCHEDULE: PARTICULAR OF TENANCY",
                "| Item | Particulars |",
                f"| Landlord | {variables['LANDLORD']} |",
                f"| Tenant | {variables['TENANT']} |",
                f"| Property | {variables['PROPERTY']} |",
                f"| Tenancy Term | {variables['DURATION_MONTHS']} months ({variables['START_DATE']} to {variables['END_DATE']}) |",
                f"| Monthly Rent | {variables['MONTHLY_RENT_FMT']} (due {variables['PAYMENT_DAY_ORD']} day of each month) |",
                f"| Security Deposit | {variables['SECURITY_DEPOSIT_FMT']} |",
                f"| Utility Deposit | {variables['UTILITY_DEPOSIT_FMT']} |",
                "",
            ]
        )

        # Second Schedule: Inventory (attached whenever INVENTORY clause is included)
        if any(c["topic"] == "INVENTORY" for c in numbered_clauses):
            attached_schedules.append("Second Schedule")
            lines.append("SECOND SCHEDULE: INVENTORY LIST")
            lines.append("| Item | Quantity | Condition |")
            items = ts.get("inventory_items") or [{"item": "Standard Fixtures and Keys", "quantity": 1, "condition": "Good"}]
            for it in items:
                lines.append(f"| {it['item']} | {it['quantity']} | {it.get('condition', 'Good')} |")
            lines.append("")

        # Signature block
        lines.extend(
            [
                "IN WITNESS WHEREOF the parties hereto have executed this Agreement on the date first above written.",
                f"Signed by {variables['LANDLORD']} and {variables['TENANT']}.",
                "",
                f"[{LEGAL_DISCLAIMER}]",
            ]
        )

        draft_text = "\n".join(lines)

        # Self-check: detect any unresolved placeholders or missing referenced schedules
        unresolved_placeholders = sorted(set(_PLACEHOLDER_RE.findall(draft_text)))
        missing_schedules: list[str] = []
        for sched_name in ("First Schedule", "Second Schedule", "Third Schedule"):
            if re.search(rf"\b{sched_name}\b", draft_text, re.IGNORECASE) and sched_name not in attached_schedules:
                missing_schedules.append(sched_name)

        return {
            "engine_version": self.engine_version,
            "library_id": self.library.library_id,
            "library_version": self.library.library_version,
            "term_sheet": ts,
            "variables": variables,
            "selected_clauses": numbered_clauses,
            "retrieval_log": retrieval_log,
            "triggered_rules": triggered_rules,
            "attached_schedules": attached_schedules,
            "conflicts": conflicts,
            "unresolved_placeholders": unresolved_placeholders,
            "missing_schedules": missing_schedules,
            "draft_text": draft_text,
        }
