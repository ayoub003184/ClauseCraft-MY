"""Term-sheet validation, missing-field follow-up questions, and contradiction detection (Member 2)."""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from src.common.schema_utils import validate_against_schema


REQUIRED_TERM_FIELDS = [
    "agreement_type",
    "jurisdiction",
    "perspective",
    "landlord",
    "tenant",
    "property",
    "start_date",
    "duration_months",
    "monthly_rent",
    "currency",
    "security_deposit",
    "utility_deposit",
    "payment_day",
]

FOLLOW_UP_QUESTION_MAP: dict[str, str] = {
    "landlord": "What is the Landlord's identifier or full name (e.g., LANDLORD_1)?",
    "tenant": "What is the Tenant's identifier or full name (e.g., TENANT_1)?",
    "property": "What is the residential property address?",
    "start_date": "On what date should the tenancy start (YYYY-MM-DD)?",
    "duration_months": "What is the fixed tenancy duration in months (e.g., 12 or 24)?",
    "monthly_rent": "What is the agreed monthly rent in MYR?",
    "security_deposit": "What is the security deposit amount in MYR (commonly 2 months' rent)?",
    "utility_deposit": "What is the utility deposit amount in MYR (commonly 0.5 month's rent)?",
    "payment_day": "On which day of the month is monthly rent due (1-28)?",
    "deposit_return_days": "Within how many days after handover must the security and utility deposits be refunded (e.g., 14 or 30 days)?",
    "early_termination": "Should either party be permitted to terminate the agreement early with written notice?",
    "notice_days": "How many days of prior written notice are required for early termination or renewal (e.g., 60 days)?",
    "renewal": "Should the Tenant have an option to renew at expiry?",
    "major_repairs": "Who is responsible for major structural and roof repairs (landlord, tenant, or shared)?",
    "minor_repairs": "Who is responsible for routine minor maintenance (tenant, landlord, or shared)?",
    "subletting_allowed": "Is subletting or short-term rental permitted?",
    "pets_allowed": "Are pets permitted on the premises?",
    "furnished": "Is the property furnished (requiring an attached Inventory Schedule)?",
}


def compute_end_date(start_iso: str, duration_months: int) -> str:
    """Compute tenancy end date as (start_date + duration_months - 1 day)."""
    y, m, d = map(int, start_iso.split("-"))
    total_months = (y * 12 + (m - 1)) + duration_months
    end_y = total_months // 12
    end_m = (total_months % 12) + 1
    max_day = calendar.monthrange(end_y, end_m)[1]
    end_dt = date(end_y, end_m, min(d, max_day))
    # Subtract 1 day for inclusive tenancy term (e.g. 2027-01-01 + 12 months -> 2027-12-31)
    from datetime import timedelta
    return (end_dt - timedelta(days=1)).isoformat()


@dataclass
class TermSheetValidationResult:
    valid: bool
    normalized_term_sheet: dict[str, Any]
    schema_errors: list[str] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)
    contradictions: list[dict[str, Any]] = field(default_factory=list)
    follow_up_questions: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "schema_errors": self.schema_errors,
            "missing_required": self.missing_required,
            "contradictions": self.contradictions,
            "follow_up_questions": self.follow_up_questions,
            "warnings": self.warnings,
            "normalized_term_sheet": self.normalized_term_sheet,
        }


def validate_term_sheet(term_sheet: dict[str, Any]) -> TermSheetValidationResult:
    """Validate term sheet against JSON Schema, detect contradictions, and produce follow-up questions."""
    ts = dict(term_sheet)
    missing_required = [f for f in REQUIRED_TERM_FIELDS if ts.get(f) in (None, "")]
    schema_errors = validate_against_schema(ts, "term_sheet.schema.json")
    contradictions: list[dict[str, Any]] = []
    warnings: list[str] = []
    follow_ups: list[dict[str, str]] = []

    # Follow-up questions for missing required fields first
    for f in missing_required:
        if f in FOLLOW_UP_QUESTION_MAP:
            follow_ups.append({"field": f, "priority": "required", "question": FOLLOW_UP_QUESTION_MAP[f]})

    # Follow-up questions for missing important optional choices (never silently guess critical choices!)
    optional_check_fields = [
        "deposit_return_days",
        "early_termination",
        "renewal",
        "major_repairs",
        "minor_repairs",
        "subletting_allowed",
        "pets_allowed",
    ]
    for f in optional_check_fields:
        if ts.get(f) is None and f in FOLLOW_UP_QUESTION_MAP:
            follow_ups.append({"field": f, "priority": "recommended", "question": FOLLOW_UP_QUESTION_MAP[f]})

    if ts.get("early_termination") is True and ts.get("notice_days") is None:
        follow_ups.append(
            {"field": "notice_days", "priority": "required_conditional", "question": FOLLOW_UP_QUESTION_MAP["notice_days"]}
        )

    # Validate date semantics & check contradictions
    start_str = ts.get("start_date")
    end_str = ts.get("end_date")
    dur_m = ts.get("duration_months")

    start_dt: date | None = None
    end_dt: date | None = None
    if isinstance(start_str, str):
        try:
            start_dt = date.fromisoformat(start_str)
        except ValueError:
            schema_errors.append(f"start_date: Invalid calendar date {start_str!r}")
    if isinstance(end_str, str):
        try:
            end_dt = date.fromisoformat(end_str)
        except ValueError:
            schema_errors.append(f"end_date: Invalid calendar date {end_str!r}")

    if start_dt and end_dt:
        if end_dt <= start_dt:
            contradictions.append(
                {
                    "code": "END_BEFORE_START",
                    "fields": ["start_date", "end_date"],
                    "message": f"end_date ({end_str}) must be after start_date ({start_str}).",
                }
            )
        elif isinstance(dur_m, int) and dur_m >= 1:
            expected_end = compute_end_date(start_str, dur_m)
            exp_dt = date.fromisoformat(expected_end)
            if abs((end_dt - exp_dt).days) > 5:
                contradictions.append(
                    {
                        "code": "DURATION_END_DATE_MISMATCH",
                        "fields": ["start_date", "duration_months", "end_date"],
                        "message": (
                            f"end_date ({end_str}) conflicts with start_date ({start_str}) + "
                            f"{dur_m} months (expected ~{expected_end})."
                        ),
                    }
                )

    # Contradictory user choices
    if ts.get("landlord") and ts.get("tenant") and str(ts["landlord"]).strip().lower() == str(ts["tenant"]).strip().lower():
        contradictions.append(
            {
                "code": "SAME_LANDLORD_AND_TENANT",
                "fields": ["landlord", "tenant"],
                "message": "Landlord and Tenant cannot be the same party.",
            }
        )

    if ts.get("early_termination") is False and ts.get("notice_days") is not None and ts.get("renewal") is False:
        contradictions.append(
            {
                "code": "NOTICE_WITHOUT_EARLY_TERMINATION_OR_RENEWAL",
                "fields": ["early_termination", "renewal", "notice_days"],
                "message": "notice_days was supplied while both early_termination and renewal are disabled.",
            }
        )

    if ts.get("renewal") is False and ts.get("renewal_term_months") is not None:
        contradictions.append(
            {
                "code": "RENEWAL_DISABLED_WITH_RENEWAL_TERM",
                "fields": ["renewal", "renewal_term_months"],
                "message": "renewal is false but renewal_term_months was provided.",
            }
        )

    if ts.get("pets_allowed") is False and (ts.get("pet_deposit") or 0) > 0:
        contradictions.append(
            {
                "code": "PETS_PROHIBITED_WITH_PET_DEPOSIT",
                "fields": ["pets_allowed", "pet_deposit"],
                "message": "pets_allowed is false but a non-zero pet_deposit was specified.",
            }
        )

    if ts.get("furnished") is False and ts.get("inventory_items"):
        contradictions.append(
            {
                "code": "UNFURNISHED_WITH_INVENTORY",
                "fields": ["furnished", "inventory_items"],
                "message": "furnished is false but inventory_items were provided.",
            }
        )

    # Practical warnings (non-blocking)
    rent = ts.get("monthly_rent")
    sec_dep = ts.get("security_deposit")
    if isinstance(rent, (int, float)) and isinstance(sec_dep, (int, float)) and rent > 0:
        if sec_dep > 3.0 * rent:
            warnings.append(
                f"Security deposit (MYR {sec_dep:,.2f}) exceeds 3x monthly rent (MYR {rent:,.2f})."
            )
    if ts.get("major_repairs") == "tenant":
        warnings.append("Allocating major structural repairs to the Tenant is unusual in Malaysian residential tenancies.")

    # Populate derived end_date when valid and omitted
    if not end_str and start_dt and isinstance(dur_m, int) and dur_m >= 1:
        ts["end_date"] = compute_end_date(start_str, dur_m)

    is_valid = not missing_required and not schema_errors and not contradictions
    return TermSheetValidationResult(
        valid=is_valid,
        normalized_term_sheet=ts,
        schema_errors=schema_errors,
        missing_required=missing_required,
        contradictions=contradictions,
        follow_up_questions=follow_ups,
        warnings=warnings,
    )
