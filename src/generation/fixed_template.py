"""Baseline 1: Fixed-Template Tenancy Agreement Generator (Member 2).

Uses a static residential tenancy template with direct variable substitution and no
semantic retrieval, dependency rule engine, perspective adaptation, or verification.
Receives the exact same term-sheet schema as the prompt-only and proposed systems.
"""

from __future__ import annotations

from typing import Any

from src.rules.rule_engine import build_variable_map
from src.rules.term_sheet import validate_term_sheet


FIXED_TEMPLATE_TEXT = """TENANCY AGREEMENT

This Agreement is made on {EFFECTIVE_DATE} between {LANDLORD} (the "Landlord") and {TENANT} (the "Tenant") for {PROPERTY}.

1. TERM AND RENT
1.1 The term is {DURATION_MONTHS} months commencing on {START_DATE} and expiring on {END_DATE}.
1.2 The Tenant shall pay monthly rent of {MONTHLY_RENT_FMT} on the {PAYMENT_DAY_ORD} day of each month.

2. DEPOSITS
2.1 The Tenant shall pay a security deposit of {SECURITY_DEPOSIT_FMT} and a utility deposit of {UTILITY_DEPOSIT_FMT}.

3. UTILITIES AND REPAIRS
3.1 The Tenant shall pay all utility bills.
3.2 The Landlord shall maintain the building structure and the Tenant shall keep the interior clean.

4. RESTRICTIONS
4.1 The Tenant shall not sublet the Property without consent.
4.2 No pets are allowed on the Property.

5. GOVERNING LAW
5.1 This Agreement is governed by the laws of Malaysia.

Signed by {LANDLORD} and {TENANT}.
"""


class FixedTemplateGenerator:
    """Reproducible fixed-template baseline generator."""

    model_name = "fixed_template_baseline"
    model_version = "1.0.0"

    def generate(self, term_sheet: dict[str, Any]) -> dict[str, Any]:
        val = validate_term_sheet(term_sheet)
        ts = val.normalized_term_sheet
        variables = build_variable_map(ts)
        draft = FIXED_TEMPLATE_TEXT
        for k, v in variables.items():
            draft = draft.replace("{" + k + "}", v)
        return {
            "generator_name": self.model_name,
            "generator_version": self.model_version,
            "term_sheet": ts,
            "selected_clauses": [],  # Fixed template has no clause-library provenance IDs
            "draft_text": draft,
            "config": {"template": "static_my_tenancy_v1", "deterministic": True},
        }
