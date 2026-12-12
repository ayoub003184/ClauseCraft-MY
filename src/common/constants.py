"""Shared label vocabularies, version metadata, and legal-safety constants for ClauseCraft-MY."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = REPO_ROOT / "schemas"
PLAYBOOKS_DIR = REPO_ROOT / "playbooks"
CLAUSE_LIBRARY_DIR = REPO_ROOT / "clause_library"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"

DATASET_DEV_VERSION = "dev-synthetic-v0.1"
DATASET_RELEASE_VERSION = "v1.0-source-gold"
PROCESSING_VERSION = "v1.0"

# 18 defined entity labels (aligned with Team 1 & AI_PROJECT_BRIEF.md Section 13)
ENTITY_LABELS = [
    "AGREEMENT_TITLE",
    "LANDLORD",
    "TENANT",
    "PROPERTY",
    "EFFECTIVE_DATE",
    "START_DATE",
    "END_DATE",
    "DURATION",
    "GOVERNING_LAW",
    "SIGNATURE",
    "MONTHLY_RENT",
    "PAYMENT_DATE",
    "SECURITY_DEPOSIT",
    "UTILITY_DEPOSIT",
    "OTHER_DEPOSIT",
    "LATE_PAYMENT",
    "RENT_REVIEW",
    "STAMP_DUTY",
]

# 19 defined clause labels + core financial/structural clause categories
CLAUSE_LABELS = [
    "RENEWAL",
    "EARLY_TERMINATION",
    "NOTICE",
    "REPAIRS",
    "MAINTENANCE",
    "UTILITIES",
    "DAMAGE",
    "ALTERATIONS",
    "SUBLETTING",
    "PETS",
    "OCCUPANCY",
    "INSPECTION",
    "ENTRY_RIGHTS",
    "HANDOVER",
    "INVENTORY",
    "DISPUTE_RESOLUTION",
    "LIABILITY",
    "INDEMNITY",
    "SCHEDULE_REFERENCE",
    # Core financial / metadata clause categories
    "RENT",
    "DEPOSITS",
    "STAMP_DUTY",
    "GOVERNING_LAW",
]

RELATION_TYPES = [
    "OBLIGATION",
    "PERMISSION",
    "PROHIBITION",
    "ENTITLEMENT",
    "EXCEPTION",
    "CONDITION",
]

FIELD_STATUSES = [
    "present",
    "not_found",
    "ambiguous",
    "conflicting",
    "not_applicable",
]

FINDING_CATEGORIES = ["red", "amber", "green", "grey", "informational"]

# Prohibited legal-advice phrases that MUST NEVER appear in review findings or guidance
PROHIBITED_LEGAL_CLAIMS = [
    "legally valid",
    "legally binding",
    "is illegal",
    "is unlawful",
    "legally safe",
    "is enforceable",
    "is unenforceable",
    "you should sign",
    "do not sign",
    "reject this agreement",
    "guaranteed compliant",
]

LEGAL_DISCLAIMER = (
    "DRAFT / DECISION-SUPPORT NOTICE: ClauseCraft-MY is a document-understanding and "
    "decision-support tool. It does not determine legal validity, enforceability, or "
    "provide legal advice, and does not replace review by a qualified legal professional."
)
