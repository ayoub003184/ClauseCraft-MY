"""Generate schema-valid synthetic Malaysian tenancy development fixtures for Team 2.

IMPORTANT: These fixtures are strictly for development, unit testing, and baseline prototyping
before Team 1 releases the frozen train/validation/hidden-test dataset splits. They must NEVER
be reported as final evaluation data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.common.constants import DATASET_DEV_VERSION, FIXTURES_DIR
from src.common.document_builder import text_to_document_record
from src.common.schema_utils import assert_valid_schema


def _locate(text: str, needle: str, occurrence: int = 0) -> tuple[int, int]:
    """Return exact (start_char, end_char) of ``needle`` in ``text``."""
    start = -1
    for _ in range(occurrence + 1):
        start = text.find(needle, start + 1)
        if start == -1:
            raise ValueError(f"Needle not found in document text: {needle!r}")
    return start, start + len(needle)


def _make_entity(
    text: str,
    label: str,
    needle: str,
    normalized_value: Any,
    unit_or_currency: str | None = None,
    party: str = "neutral",
    occurrence: int = 0,
) -> dict[str, Any]:
    s, e = _locate(text, needle, occurrence=occurrence)
    return {
        "label": label,
        "source_text": needle,
        "normalized_value": normalized_value,
        "unit_or_currency": unit_or_currency,
        "start_char": s,
        "end_char": e,
        "party": party,
    }


def build_synthetic_corpus() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build 12 diverse Malaysian residential tenancy dev documents + gold annotations.

    Split cleanly by template_family (FAM-DEV-01..04 -> train, FAM-DEV-05..06 -> val).
    """
    specs: list[dict[str, Any]] = [
        # 1. Balanced KL Condominium Tenancy (complete, clean)
        {
            "document_id": "MY-SYN-0001",
            "template_family": "FAM-DEV-01",
            "split": "train",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "This Tenancy Agreement is made on 2026-01-15 between LANDLORD_1 (the \"Landlord\") "
                "and TENANT_1 (the \"Tenant\") for the residential premises at Unit 12-03, Residensi Damai, "
                "Kuala Lumpur (\"PROPERTY_1\").\n\n"
                "1. TERM AND DURATION\n"
                "1.1 The Landlord lets and the Tenant takes the Property for a fixed term of 12 months "
                "commencing on 2026-02-01 and expiring on 2027-01-31.\n\n"
                "2. MONTHLY RENT AND PAYMENT\n"
                "2.1 The Tenant shall pay a monthly rental of RM2,200.00 in advance on or before the 1st day of each month.\n"
                "2.2 If rent remains unpaid for more than 7 days, the Tenant shall pay a late payment charge of 5% per annum.\n\n"
                "3. DEPOSITS\n"
                "3.1 The Tenant shall pay a security deposit of RM4,400.00 and a utility deposit of RM1,100.00 upon signing.\n"
                "3.2 The Landlord shall refund the security deposit and utility deposit within 30 days after handover, "
                "subject to deductions for unpaid utilities or damage beyond fair wear and tear.\n\n"
                "4. RENEWAL AND EARLY TERMINATION\n"
                "4.1 The Tenant may renew this tenancy for a further term of 12 months by giving 60 days written notice prior to expiry, "
                "subject to a maximum rent review increase of 5%.\n"
                "4.2 Either party may terminate this Agreement early by serving 60 days written notice to the other party.\n\n"
                "5. REPAIRS AND MAINTENANCE\n"
                "5.1 The Landlord shall be responsible for all major structural repairs, roofing, and concealed plumbing.\n"
                "5.2 The Tenant shall keep the interior clean and bear minor maintenance costs up to RM150.00 per item, "
                "except for fair wear and tear.\n\n"
                "6. UTILITIES AND RESTRICTIONS\n"
                "6.1 The Tenant shall pay all electricity, water, sewerage, and internet utility bills during the tenancy.\n"
                "6.2 The Tenant shall not sublet or part with possession of the Property without the prior written consent of the Landlord.\n"
                "6.3 The Tenant shall not keep pets in the Property without prior written approval.\n"
                "6.4 The Property shall be occupied strictly as a private residence by no more than 3 occupants.\n\n"
                "7. INSPECTION, HANDOVER AND INVENTORY\n"
                "7.1 The Landlord may enter and inspect the Property upon giving at least 48 hours prior written notice.\n"
                "7.2 Upon expiry, the Tenant shall hand over the Property and all items listed in the First Schedule in good tenantable condition.\n\n"
                "8. STAMP DUTY, DISPUTE RESOLUTION AND GOVERNING LAW\n"
                "8.1 Stamp duty of RM110.00 on this Agreement shall be borne by the Tenant.\n"
                "8.2 Any dispute shall first be referred to mediation before litigation.\n"
                "8.3 This Agreement shall be governed by the laws of Malaysia.\n\n"
                "FIRST SCHEDULE: INVENTORY LIST\n"
                "| Item | Quantity | Condition |\n"
                "| Air Conditioner | 3 | Working |\n"
                "| Refrigerator | 1 | Working |\n\n"
                "IN WITNESS WHEREOF the parties have signed this Agreement.\n"
                "Signed by LANDLORD_1 and TENANT_1."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-01-15", "2026-01-15"),
                _make_entity(t, "LANDLORD", "LANDLORD_1", "LANDLORD_1", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_1", "TENANT_1", party="tenant"),
                _make_entity(t, "PROPERTY", "Unit 12-03, Residensi Damai, Kuala Lumpur", "Unit 12-03, Residensi Damai, Kuala Lumpur"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2026-02-01", "2026-02-01"),
                _make_entity(t, "END_DATE", "2027-01-31", "2027-01-31"),
                _make_entity(t, "MONTHLY_RENT", "RM2,200.00", 2200.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "LATE_PAYMENT", "5% per annum", 5.0, "%", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM4,400.00", 4400.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM1,100.00", 1100.0, "MYR", party="tenant"),
                _make_entity(t, "RENT_REVIEW", "5%", 5.0, "%", occurrence=1),
                _make_entity(t, "STAMP_DUTY", "RM110.00", 110.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_1 and TENANT_1.", "Signed by LANDLORD_1 and TENANT_1."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C2.1": ["RENT"],
                "C2.2": ["RENT"],
                "C3.1": ["DEPOSITS"],
                "C3.2": ["DEPOSITS", "HANDOVER", "DAMAGE"],
                "C4.1": ["RENEWAL", "NOTICE"],
                "C4.2": ["EARLY_TERMINATION", "NOTICE"],
                "C5.1": ["REPAIRS"],
                "C5.2": ["MAINTENANCE", "DAMAGE"],
                "C6.1": ["UTILITIES"],
                "C6.2": ["SUBLETTING"],
                "C6.3": ["PETS"],
                "C6.4": ["OCCUPANCY"],
                "C7.1": ["INSPECTION", "ENTRY_RIGHTS", "NOTICE"],
                "C7.2": ["HANDOVER", "INVENTORY", "SCHEDULE_REFERENCE"],
                "C8.1": ["STAMP_DUTY"],
                "C8.2": ["DISPUTE_RESOLUTION"],
                "C8.3": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD", "INSPECTION_NOTICE", "EARLY_TERMINATION"],
                    "grey": [],
                    "red": [],
                },
                "landlord": {
                    "green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INVENTORY_SCHEDULE", "INSPECTION_RIGHTS"],
                    "grey": [],
                    "red": [],
                },
            },
        },
        # 2. Tenant-risk Landlord-heavy Agreement (missing deposit return timeline, entry without notice, tenant pays ALL repairs including structural, broad indemnity)
        {
            "document_id": "MY-SYN-0002",
            "template_family": "FAM-DEV-02",
            "split": "train",
            "text": (
                "TENANCY AGREEMENT\n\n"
                "Made on 10 March 2026 between LANDLORD_2 (the \"Landlord\") and TENANT_2 (the \"Tenant\") "
                "for No. 88 Jalan Bukit Indah, Petaling Jaya, Selangor (\"PROPERTY_2\").\n\n"
                "1. TERM\n"
                "1.1 The tenancy shall be for 24 months starting on 2026-04-01 and ending on 2028-03-31.\n\n"
                "2. RENTAL\n"
                "2.1 The Tenant shall pay monthly rent of RM3,000.00 on or before the 5th day of each month.\n"
                "2.2 Late rent attracts a penalty of 18% per annum.\n\n"
                "3. DEPOSITS\n"
                "3.1 The Tenant shall pay a security deposit of RM9,000.00 and an access card deposit of RM300.00.\n\n"
                "4. REPAIRS AND ALTERATIONS\n"
                "4.1 The Tenant shall bear all structural repairs, roof repairs, and internal maintenance at the Tenant's sole cost.\n"
                "4.2 The Tenant shall not make any alterations or install fixtures without prior written consent.\n\n"
                "5. ENTRY AND LIABILITY\n"
                "5.1 The Landlord may enter the Property at any time without prior notice to inspect the premises.\n"
                "5.2 The Tenant shall fully indemnify and hold harmless the Landlord against all claims, losses, and liability whatsoever.\n\n"
                "6. TERMINATION\n"
                "6.1 The Tenant shall not terminate this Agreement before expiry; early vacation forfeits the entire security deposit.\n\n"
                "7. GOVERNING LAW\n"
                "7.1 This Agreement is governed by the laws of Malaysia.\n\n"
                "Signed by LANDLORD_2 and TENANT_2."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "TENANCY AGREEMENT", "TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "10 March 2026", "2026-03-10"),
                _make_entity(t, "LANDLORD", "LANDLORD_2", "LANDLORD_2", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_2", "TENANT_2", party="tenant"),
                _make_entity(t, "PROPERTY", "No. 88 Jalan Bukit Indah, Petaling Jaya, Selangor", "No. 88 Jalan Bukit Indah, Petaling Jaya, Selangor"),
                _make_entity(t, "DURATION", "24 months", 24, "months"),
                _make_entity(t, "START_DATE", "2026-04-01", "2026-04-01"),
                _make_entity(t, "END_DATE", "2028-03-31", "2028-03-31"),
                _make_entity(t, "MONTHLY_RENT", "RM3,000.00", 3000.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "5th day of each month", 5, "day_of_month", party="tenant"),
                _make_entity(t, "LATE_PAYMENT", "18% per annum", 18.0, "%", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM9,000.00", 9000.0, "MYR", party="tenant"),
                _make_entity(t, "OTHER_DEPOSIT", "RM300.00", 300.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_2 and TENANT_2.", "Signed by LANDLORD_2 and TENANT_2."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C2.1": ["RENT"],
                "C2.2": ["RENT"],
                "C3.1": ["DEPOSITS"],
                "C4.1": ["REPAIRS", "MAINTENANCE"],
                "C4.2": ["ALTERATIONS"],
                "C5.1": ["INSPECTION", "ENTRY_RIGHTS"],
                "C5.2": ["INDEMNITY", "LIABILITY"],
                "C6.1": ["EARLY_TERMINATION", "DEPOSITS"],
                "C7.1": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "red": ["ENTRY_WITHOUT_NOTICE", "TENANT_STRUCTURAL_REPAIRS", "BROAD_INDEMNITY"],
                    "grey": ["SECURITY_DEPOSIT_RETURN", "DISPUTE_RESOLUTION"],
                    "amber": ["HIGH_SECURITY_DEPOSIT", "NO_EARLY_TERMINATION"],
                },
                "landlord": {
                    "grey": ["UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INVENTORY_SCHEDULE", "HANDOVER_CONDITION"],
                    "green": ["SECURITY_DEPOSIT"],
                },
            },
        },
        # 3. Minimalist / Missing-protections Agreement (risks for BOTH landlord and tenant)
        {
            "document_id": "MY-SYN-0003",
            "template_family": "FAM-DEV-03",
            "split": "train",
            "text": (
                "HOUSE RENTAL AGREEMENT\n\n"
                "Agreement between LANDLORD_3 (the \"Landlord\") and TENANT_3 (the \"Tenant\") "
                "for 15 Lorong Melati, George Town, Penang (\"PROPERTY_3\").\n\n"
                "1. RENT\n"
                "1.1 The Tenant shall pay monthly rent of RM1,500.00 on the 7th day of each month.\n"
                "1.2 The tenancy starts on 2026-05-01 for a duration of 12 months.\n\n"
                "2. UTILITIES\n"
                "2.1 Electricity and water bills shall be paid by the Tenant.\n\n"
                "3. PETS\n"
                "3.1 The Tenant may keep small indoor pets provided that the Property is kept clean."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "HOUSE RENTAL AGREEMENT", "HOUSE RENTAL AGREEMENT"),
                _make_entity(t, "LANDLORD", "LANDLORD_3", "LANDLORD_3", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_3", "TENANT_3", party="tenant"),
                _make_entity(t, "PROPERTY", "15 Lorong Melati, George Town, Penang", "15 Lorong Melati, George Town, Penang"),
                _make_entity(t, "MONTHLY_RENT", "RM1,500.00", 1500.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "7th day of each month", 7, "day_of_month", party="tenant"),
                _make_entity(t, "START_DATE", "2026-05-01", "2026-05-01"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["UTILITIES"],
                "C3.1": ["PETS"],
            },
            "expected_findings": {
                "tenant": {
                    "grey": ["REPAIRS_ALLOCATION", "EARLY_TERMINATION", "DISPUTE_RESOLUTION", "GOVERNING_LAW"],
                },
                "landlord": {
                    "red": ["MISSING_SECURITY_DEPOSIT"],
                    "grey": ["UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INSPECTION_RIGHTS", "HANDOVER_CONDITION", "INVENTORY_SCHEDULE"],
                },
            },
        },
        # 4. Standard Johor Bahru Apartment Lease with Written Currency Words
        {
            "document_id": "MY-SYN-0004",
            "template_family": "FAM-DEV-01",
            "split": "train",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "This Tenancy Agreement is entered into on 2026-06-01 between LANDLORD_4 (the \"Landlord\") "
                "and TENANT_4 (the \"Tenant\") for Block B-09-02, Taman Austin, Johor Bahru (\"PROPERTY_4\").\n\n"
                "1. TERM\n"
                "1.1 The term shall be 12 months commencing on 2026-06-15 and ending on 2027-06-14.\n\n"
                "2. RENT AND DEPOSITS\n"
                "2.1 The Tenant shall pay monthly rental of MYR 1,800.00 on or before the 1st day of each month.\n"
                "2.2 The Tenant shall pay a security deposit of MYR 3,600.00 and a utility deposit of MYR 900.00.\n"
                "2.3 The Landlord shall return the security deposit within 14 days of vacant possession, less agreed damage costs.\n\n"
                "3. MAINTENANCE AND REPAIRS\n"
                "3.1 The Landlord shall maintain the main structure, external walls, and water piping.\n"
                "3.2 The Tenant shall perform routine cleaning and air-conditioner servicing every 6 months.\n"
                "3.3 Any damage caused by negligence of the Tenant shall be rectified at the Tenant's expense, excluding fair wear and tear.\n\n"
                "4. SUBLETTING, OCCUPANCY AND ALTERATIONS\n"
                "4.1 The Tenant shall not sublet, assign, or allow unauthorised occupants without written consent.\n"
                "4.2 The Tenant shall not carry out structural alterations or drill into load-bearing walls.\n\n"
                "5. NOTICE AND TERMINATION\n"
                "5.1 Either party may terminate this Agreement after 6 months by serving 60 days written notice.\n"
                "5.2 All notices shall be delivered by email and registered post.\n\n"
                "6. INSPECTION AND HANDOVER\n"
                "6.1 The Landlord may inspect the Property with 24 hours prior written notice at reasonable hours.\n"
                "6.2 The Tenant shall hand over all keys and access cards on the expiry date in accordance with the First Schedule.\n\n"
                "7. DISPUTE RESOLUTION AND GOVERNING LAW\n"
                "7.1 Disputes shall be resolved through amicable negotiation or mediation in Malaysia.\n"
                "7.2 This Agreement shall be governed by the laws of Malaysia.\n\n"
                "FIRST SCHEDULE: FIXTURES AND INVENTORY\n"
                "| Item | Quantity |\n"
                "| Queen Bed | 2 |\n"
                "| Washing Machine | 1 |\n\n"
                "Signed by LANDLORD_4 and TENANT_4."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-06-01", "2026-06-01"),
                _make_entity(t, "LANDLORD", "LANDLORD_4", "LANDLORD_4", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_4", "TENANT_4", party="tenant"),
                _make_entity(t, "PROPERTY", "Block B-09-02, Taman Austin, Johor Bahru", "Block B-09-02, Taman Austin, Johor Bahru"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2026-06-15", "2026-06-15"),
                _make_entity(t, "END_DATE", "2027-06-14", "2027-06-14"),
                _make_entity(t, "MONTHLY_RENT", "MYR 1,800.00", 1800.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "MYR 3,600.00", 3600.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "MYR 900.00", 900.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_4 and TENANT_4.", "Signed by LANDLORD_4 and TENANT_4."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C2.1": ["RENT"],
                "C2.2": ["DEPOSITS"],
                "C2.3": ["DEPOSITS", "HANDOVER", "DAMAGE"],
                "C3.1": ["REPAIRS"],
                "C3.2": ["MAINTENANCE"],
                "C3.3": ["DAMAGE"],
                "C4.1": ["SUBLETTING", "OCCUPANCY"],
                "C4.2": ["ALTERATIONS"],
                "C5.1": ["EARLY_TERMINATION", "NOTICE"],
                "C5.2": ["NOTICE"],
                "C6.1": ["INSPECTION", "ENTRY_RIGHTS", "NOTICE"],
                "C6.2": ["HANDOVER", "INVENTORY", "SCHEDULE_REFERENCE"],
                "C7.1": ["DISPUTE_RESOLUTION"],
                "C7.2": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD", "INSPECTION_NOTICE", "EARLY_TERMINATION"],
                    "red": [],
                },
                "landlord": {
                    "green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INVENTORY_SCHEDULE", "INSPECTION_RIGHTS"],
                    "red": [],
                },
            },
        },
        # 5. Conflicting Clauses Agreement (No early termination AND 30 days early termination + missing referenced schedule)
        {
            "document_id": "MY-SYN-0005",
            "template_family": "FAM-DEV-04",
            "split": "train",
            "text": (
                "TENANCY AGREEMENT\n\n"
                "This Agreement is made on 2026-07-01 between LANDLORD_5 (the \"Landlord\") "
                "and TENANT_5 (the \"Tenant\") for Unit 5A, Mont Kiara Residences, Kuala Lumpur (\"PROPERTY_5\").\n\n"
                "1. TERM AND RENT\n"
                "1.1 The term is 12 months from 2026-07-15 to 2027-07-14.\n"
                "1.2 The Tenant shall pay monthly rent of RM4,500.00 on the 1st day of each month.\n\n"
                "2. DEPOSITS\n"
                "2.1 The Tenant shall pay a security deposit of RM9,000.00 and a utility deposit of RM2,250.00.\n"
                "2.2 The security deposit shall be refunded within 30 days of handover.\n\n"
                "3. TERMINATION\n"
                "3.1 The Tenant shall not terminate this Agreement early during the fixed term under any circumstances.\n"
                "3.2 Either party may terminate this Agreement early by giving 30 days written notice.\n\n"
                "4. INVENTORY AND HANDOVER\n"
                "4.1 The Tenant shall return all furniture specified in the First Schedule upon handover.\n\n"
                "5. REPAIRS AND UTILITIES\n"
                "5.1 The Landlord shall handle structural repairs.\n"
                "5.2 The Tenant shall pay all utility charges and maintain internal fittings.\n\n"
                "6. GOVERNING LAW\n"
                "6.1 Governed by the laws of Malaysia."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "TENANCY AGREEMENT", "TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-07-01", "2026-07-01"),
                _make_entity(t, "LANDLORD", "LANDLORD_5", "LANDLORD_5", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_5", "TENANT_5", party="tenant"),
                _make_entity(t, "PROPERTY", "Unit 5A, Mont Kiara Residences, Kuala Lumpur", "Unit 5A, Mont Kiara Residences, Kuala Lumpur"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2026-07-15", "2026-07-15"),
                _make_entity(t, "END_DATE", "2027-07-14", "2027-07-14"),
                _make_entity(t, "MONTHLY_RENT", "RM4,500.00", 4500.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM9,000.00", 9000.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM2,250.00", 2250.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C2.2": ["DEPOSITS", "HANDOVER"],
                "C3.1": ["EARLY_TERMINATION"],
                "C3.2": ["EARLY_TERMINATION", "NOTICE"],
                "C4.1": ["INVENTORY", "HANDOVER", "SCHEDULE_REFERENCE"],
                "C5.1": ["REPAIRS"],
                "C5.2": ["UTILITIES", "MAINTENANCE"],
                "C6.1": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "red": ["CONFLICTING_EARLY_TERMINATION", "MISSING_REFERENCED_SCHEDULE"],
                },
                "landlord": {
                    "red": ["CONFLICTING_EARLY_TERMINATION", "MISSING_REFERENCED_SCHEDULE"],
                },
            },
        },
        # 6. Subang Jaya Student / Shared Residence Tenancy (train)
        {
            "document_id": "MY-SYN-0006",
            "template_family": "FAM-DEV-03",
            "split": "train",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "Dated 2026-08-01 between LANDLORD_6 (the \"Landlord\") and TENANT_6 (the \"Tenant\") "
                "for No. 12 Jalan SS15/4, Subang Jaya, Selangor (\"PROPERTY_6\").\n\n"
                "1. TERM AND RENT\n"
                "1.1 Duration: 12 months commencing on 2026-09-01 and ending on 2027-08-31.\n"
                "1.2 The Tenant shall pay monthly rent of RM1,600.00 on the 3rd day of each month.\n\n"
                "2. DEPOSITS\n"
                "2.1 Security deposit is RM3,200.00 and utility deposit is RM800.00.\n"
                "2.2 Deposits shall be refunded within 21 days after handover if no arrears remain.\n\n"
                "3. OCCUPANCY, SUBLETTING AND PETS\n"
                "3.1 The Property is limited to 2 registered occupants.\n"
                "3.2 Subletting or short-term rental listing is strictly prohibited.\n"
                "3.3 No pets are permitted on the Property.\n\n"
                "4. REPAIRS, MAINTENANCE AND UTILITIES\n"
                "4.1 The Landlord shall repair major appliances, roof leaks, and electrical wiring.\n"
                "4.2 The Tenant shall keep the Property tidy and pay monthly electricity and water utilities.\n\n"
                "5. RENEWAL AND INSPECTION\n"
                "5.1 The Tenant has an option to renew for 12 months with 60 days notice.\n"
                "5.2 The Landlord may inspect the Property upon 48 hours written notice.\n\n"
                "6. LIABILITY AND STAMP DUTY\n"
                "6.1 Neither party shall be liable for indirect or consequential loss except in cases of wilful default.\n"
                "6.2 Stamp duty of RM80.00 is payable by the Tenant.\n"
                "6.3 This Agreement is governed by the laws of Malaysia.\n\n"
                "Signed by LANDLORD_6 and TENANT_6."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-08-01", "2026-08-01"),
                _make_entity(t, "LANDLORD", "LANDLORD_6", "LANDLORD_6", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_6", "TENANT_6", party="tenant"),
                _make_entity(t, "PROPERTY", "No. 12 Jalan SS15/4, Subang Jaya, Selangor", "No. 12 Jalan SS15/4, Subang Jaya, Selangor"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2026-09-01", "2026-09-01"),
                _make_entity(t, "END_DATE", "2027-08-31", "2027-08-31"),
                _make_entity(t, "MONTHLY_RENT", "RM1,600.00", 1600.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "3rd day of each month", 3, "day_of_month", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM3,200.00", 3200.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM800.00", 800.0, "MYR", party="tenant"),
                _make_entity(t, "STAMP_DUTY", "RM80.00", 80.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_6 and TENANT_6.", "Signed by LANDLORD_6 and TENANT_6."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C2.2": ["DEPOSITS", "HANDOVER"],
                "C3.1": ["OCCUPANCY"],
                "C3.2": ["SUBLETTING"],
                "C3.3": ["PETS"],
                "C4.1": ["REPAIRS"],
                "C4.2": ["MAINTENANCE", "UTILITIES"],
                "C5.1": ["RENEWAL", "NOTICE"],
                "C5.2": ["INSPECTION", "ENTRY_RIGHTS", "NOTICE"],
                "C6.1": ["LIABILITY"],
                "C6.2": ["STAMP_DUTY"],
                "C6.3": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {"green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD", "INSPECTION_NOTICE"]},
                "landlord": {"green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INSPECTION_RIGHTS"]},
            },
        },
        # 7. Shah Alam Landed House Tenancy (train, FAM-DEV-02)
        {
            "document_id": "MY-SYN-0007",
            "template_family": "FAM-DEV-02",
            "split": "train",
            "text": (
                "TENANCY AGREEMENT\n\n"
                "Entered on 2026-09-10 between LANDLORD_7 (the \"Landlord\") and TENANT_7 (the \"Tenant\") "
                "for No. 42 Jalan Kristal, Seksyen 7, Shah Alam (\"PROPERTY_7\").\n\n"
                "1. TERM AND RENT\n"
                "1.1 The tenancy period is 24 months from 2026-10-01 to 2028-09-30.\n"
                "1.2 Monthly rent is RM2,500.00 due on the 1st day of each month.\n"
                "1.3 Late payment beyond 10 days incurs a fee of RM50.00 per week.\n\n"
                "2. DEPOSITS\n"
                "2.1 Security deposit of RM5,000.00 and utility deposit of RM1,250.00 shall be paid upon execution.\n"
                "2.2 The Landlord shall return the deposits within 30 days of handover after deducting verified damage.\n\n"
                "3. MAINTENANCE, DAMAGE AND ALTERATIONS\n"
                "3.1 The Landlord shall repair roof leaks, main plumbing, and structural defects.\n"
                "3.2 The Tenant shall maintain the garden and replace light bulbs.\n"
                "3.3 The Tenant shall compensate the Landlord for damage caused by misuse, except fair wear and tear.\n"
                "3.4 No structural alterations are permitted without prior written consent.\n\n"
                "4. TERMINATION AND RENEWAL\n"
                "4.1 Either party may terminate early with 60 days written notice after the first 12 months.\n"
                "4.2 The Tenant may renew for a further 12 months with 60 days written notice at a rent review not exceeding 8%.\n\n"
                "5. INSPECTION, HANDOVER AND DISPUTES\n"
                "5.1 The Landlord has entry rights for inspection upon 48 hours written notice.\n"
                "5.2 The Tenant shall hand over vacant possession in clean condition as recorded in the First Schedule.\n"
                "5.3 Any dispute shall be submitted to mediation prior to court proceedings.\n"
                "5.4 Governed by the laws of Malaysia.\n\n"
                "FIRST SCHEDULE: HANDOVER INVENTORY\n"
                "| Item | Quantity |\n"
                "| Gate Remote | 2 |\n"
                "| Water Heater | 3 |\n\n"
                "Signed by LANDLORD_7 and TENANT_7."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "TENANCY AGREEMENT", "TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-09-10", "2026-09-10"),
                _make_entity(t, "LANDLORD", "LANDLORD_7", "LANDLORD_7", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_7", "TENANT_7", party="tenant"),
                _make_entity(t, "PROPERTY", "No. 42 Jalan Kristal, Seksyen 7, Shah Alam", "No. 42 Jalan Kristal, Seksyen 7, Shah Alam"),
                _make_entity(t, "DURATION", "24 months", 24, "months"),
                _make_entity(t, "START_DATE", "2026-10-01", "2026-10-01"),
                _make_entity(t, "END_DATE", "2028-09-30", "2028-09-30"),
                _make_entity(t, "MONTHLY_RENT", "RM2,500.00", 2500.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "LATE_PAYMENT", "RM50.00 per week", 50.0, "MYR", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM5,000.00", 5000.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM1,250.00", 1250.0, "MYR", party="tenant"),
                _make_entity(t, "RENT_REVIEW", "8%", 8.0, "%"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_7 and TENANT_7.", "Signed by LANDLORD_7 and TENANT_7."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C1.3": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C2.2": ["DEPOSITS", "HANDOVER", "DAMAGE"],
                "C3.1": ["REPAIRS"],
                "C3.2": ["MAINTENANCE"],
                "C3.3": ["DAMAGE"],
                "C3.4": ["ALTERATIONS"],
                "C4.1": ["EARLY_TERMINATION", "NOTICE"],
                "C4.2": ["RENEWAL", "NOTICE"],
                "C5.1": ["INSPECTION", "ENTRY_RIGHTS", "NOTICE"],
                "C5.2": ["HANDOVER", "INVENTORY", "SCHEDULE_REFERENCE"],
                "C5.3": ["DISPUTE_RESOLUTION"],
                "C5.4": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {"green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD", "INSPECTION_NOTICE", "EARLY_TERMINATION"]},
                "landlord": {"green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "INVENTORY_SCHEDULE", "INSPECTION_RIGHTS"]},
            },
        },
        # 8. Cyberjaya Serviced Suite (train, FAM-DEV-04)
        {
            "document_id": "MY-SYN-0008",
            "template_family": "FAM-DEV-04",
            "split": "train",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "Agreement made on 2026-10-05 between LANDLORD_8 (the \"Landlord\") and TENANT_8 (the \"Tenant\") "
                "for Suite 18-08, Cyberia Crescent, Cyberjaya (\"PROPERTY_8\").\n\n"
                "1. TERM AND RENT\n"
                "1.1 Fixed duration of 12 months commencing on 2026-11-01 and expiring on 2027-10-31.\n"
                "1.2 Monthly rental is RM1,400.00 payable on the 1st day of each month.\n\n"
                "2. DEPOSITS\n"
                "2.1 Security deposit: RM2,800.00. Utility deposit: RM700.00. Access card deposit: RM200.00.\n"
                "2.2 The Landlord shall refund all deposits within 30 days of handover unless arrears or damage exist.\n\n"
                "3. RESTRICTIONS AND UTILITIES\n"
                "3.1 The Tenant shall pay electricity, water, and Wi-Fi bills.\n"
                "3.2 The Tenant shall not sublet the suite or allow more than 2 occupants.\n"
                "3.3 Pets are not allowed.\n"
                "3.4 No alterations or painting without Landlord approval.\n\n"
                "4. REPAIRS, INDEMNITY AND DISPUTE RESOLUTION\n"
                "4.1 The Landlord is responsible for structural and major plumbing repairs.\n"
                "4.2 The Tenant shall service air conditioners every 6 months and handle minor maintenance.\n"
                "4.3 Each party shall indemnify the other only for losses directly caused by its own gross negligence.\n"
                "4.4 Any dispute shall be referred to mediation in Malaysia.\n"
                "4.5 Governed by the laws of Malaysia.\n\n"
                "Signed by LANDLORD_8 and TENANT_8."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-10-05", "2026-10-05"),
                _make_entity(t, "LANDLORD", "LANDLORD_8", "LANDLORD_8", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_8", "TENANT_8", party="tenant"),
                _make_entity(t, "PROPERTY", "Suite 18-08, Cyberia Crescent, Cyberjaya", "Suite 18-08, Cyberia Crescent, Cyberjaya"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2026-11-01", "2026-11-01"),
                _make_entity(t, "END_DATE", "2027-10-31", "2027-10-31"),
                _make_entity(t, "MONTHLY_RENT", "RM1,400.00", 1400.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM2,800.00", 2800.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM700.00", 700.0, "MYR", party="tenant"),
                _make_entity(t, "OTHER_DEPOSIT", "RM200.00", 200.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_8 and TENANT_8.", "Signed by LANDLORD_8 and TENANT_8."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C2.2": ["DEPOSITS", "HANDOVER", "DAMAGE"],
                "C3.1": ["UTILITIES"],
                "C3.2": ["SUBLETTING", "OCCUPANCY"],
                "C3.3": ["PETS"],
                "C3.4": ["ALTERATIONS"],
                "C4.1": ["REPAIRS"],
                "C4.2": ["MAINTENANCE"],
                "C4.3": ["INDEMNITY", "LIABILITY"],
                "C4.4": ["DISPUTE_RESOLUTION"],
                "C4.5": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {"green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD"]},
                "landlord": {"green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "SUBLETTING_CONTROL"]},
            },
        },
        # 9. VALIDATION 1: Balanced Bangsar Condo (FAM-DEV-05 -> val)
        {
            "document_id": "MY-SYN-0009",
            "template_family": "FAM-DEV-05",
            "split": "val",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "This Agreement is executed on 2026-11-12 between LANDLORD_9 (the \"Landlord\") "
                "and TENANT_9 (the \"Tenant\") for Unit 22-01, Bangsar South Vista, Kuala Lumpur (\"PROPERTY_9\").\n\n"
                "1. TERM AND RENT\n"
                "1.1 The tenancy runs for 12 months starting on 2027-01-01 and ending on 2027-12-31.\n"
                "1.2 The Tenant shall pay monthly rent of RM3,200.00 on or before the 1st day of each month.\n"
                "1.3 Overdue rent after 7 days bears interest of 6% per annum.\n\n"
                "2. DEPOSITS\n"
                "2.1 The Tenant shall pay a security deposit of RM6,400.00 and a utility deposit of RM1,600.00.\n"
                "2.2 The Landlord shall refund the deposits within 30 days after handover, subject to deductions for unpaid bills or damage beyond fair wear and tear.\n\n"
                "3. RENEWAL AND TERMINATION\n"
                "3.1 The Tenant may renew for 12 months with 60 days written notice, subject to a rent review capped at 5%.\n"
                "3.2 Either party may terminate this Agreement early by giving 60 days written notice.\n\n"
                "4. REPAIRS, MAINTENANCE AND UTILITIES\n"
                "4.1 The Landlord shall carry out major structural repairs and concealed pipe repairs.\n"
                "4.2 The Tenant shall perform routine minor maintenance up to RM200.00 and pay all electricity and water utilities.\n"
                "4.3 The Tenant shall not make structural alterations without written consent.\n\n"
                "5. RESTRICTIONS, INSPECTION AND HANDOVER\n"
                "5.1 The Tenant shall not sublet the Property or keep pets without prior written permission.\n"
                "5.2 Maximum occupancy is 4 persons.\n"
                "5.3 The Landlord may inspect the Property upon 48 hours prior written notice.\n"
                "5.4 Upon expiry, the Tenant shall hand over the Property and inventory listed in the First Schedule.\n\n"
                "6. STAMP DUTY, DISPUTES AND GOVERNING LAW\n"
                "6.1 Stamp duty of RM160.00 shall be paid by the Tenant.\n"
                "6.2 Disputes shall be referred first to mediation.\n"
                "6.3 This Agreement is governed by the laws of Malaysia.\n\n"
                "FIRST SCHEDULE: INVENTORY\n"
                "| Item | Quantity |\n"
                "| Sofa Set | 1 |\n"
                "| Air Conditioner | 4 |\n\n"
                "Signed by LANDLORD_9 and TENANT_9."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-11-12", "2026-11-12"),
                _make_entity(t, "LANDLORD", "LANDLORD_9", "LANDLORD_9", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_9", "TENANT_9", party="tenant"),
                _make_entity(t, "PROPERTY", "Unit 22-01, Bangsar South Vista, Kuala Lumpur", "Unit 22-01, Bangsar South Vista, Kuala Lumpur"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2027-01-01", "2027-01-01"),
                _make_entity(t, "END_DATE", "2027-12-31", "2027-12-31"),
                _make_entity(t, "MONTHLY_RENT", "RM3,200.00", 3200.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "LATE_PAYMENT", "6% per annum", 6.0, "%", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM6,400.00", 6400.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM1,600.00", 1600.0, "MYR", party="tenant"),
                _make_entity(t, "RENT_REVIEW", "5%", 5.0, "%"),
                _make_entity(t, "STAMP_DUTY", "RM160.00", 160.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_9 and TENANT_9.", "Signed by LANDLORD_9 and TENANT_9."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C1.3": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C2.2": ["DEPOSITS", "HANDOVER", "DAMAGE"],
                "C3.1": ["RENEWAL", "NOTICE"],
                "C3.2": ["EARLY_TERMINATION", "NOTICE"],
                "C4.1": ["REPAIRS"],
                "C4.2": ["MAINTENANCE", "UTILITIES"],
                "C4.3": ["ALTERATIONS"],
                "C5.1": ["SUBLETTING", "PETS"],
                "C5.2": ["OCCUPANCY"],
                "C5.3": ["INSPECTION", "ENTRY_RIGHTS", "NOTICE"],
                "C5.4": ["HANDOVER", "INVENTORY", "SCHEDULE_REFERENCE"],
                "C6.1": ["STAMP_DUTY"],
                "C6.2": ["DISPUTE_RESOLUTION"],
                "C6.3": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD", "INSPECTION_NOTICE", "EARLY_TERMINATION"],
                    "red": [],
                    "grey": [],
                },
                "landlord": {
                    "green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INVENTORY_SCHEDULE", "INSPECTION_RIGHTS"],
                    "red": [],
                    "grey": [],
                },
            },
        },
        # 10. VALIDATION 2: High-risk Tenant Agreement (FAM-DEV-06 -> val)
        {
            "document_id": "MY-SYN-0010",
            "template_family": "FAM-DEV-06",
            "split": "val",
            "text": (
                "TENANCY AGREEMENT\n\n"
                "Made on 2026-11-20 between LANDLORD_10 (the \"Landlord\") and TENANT_10 (the \"Tenant\") "
                "for No. 7 Jalan Ampang Hilir, Kuala Lumpur (\"PROPERTY_10\").\n\n"
                "1. TERM AND RENTAL\n"
                "1.1 Duration of 12 months commencing on 2027-01-01 and ending on 2027-12-31.\n"
                "1.2 Monthly rent is RM2,800.00 payable on the 1st day of each month.\n\n"
                "2. DEPOSITS\n"
                "2.1 The Tenant shall pay a security deposit of RM11,200.00.\n\n"
                "3. REPAIRS AND ENTRY\n"
                "3.1 The Tenant shall bear all structural repairs and roof repairs.\n"
                "3.2 The Landlord may enter the Property at any time without prior notice.\n\n"
                "4. LIABILITY AND INDEMNITY\n"
                "4.1 The Tenant shall indemnify and hold harmless the Landlord against all claims and liability whatsoever.\n\n"
                "5. GOVERNING LAW\n"
                "5.1 Governed by the laws of Malaysia."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "TENANCY AGREEMENT", "TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-11-20", "2026-11-20"),
                _make_entity(t, "LANDLORD", "LANDLORD_10", "LANDLORD_10", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_10", "TENANT_10", party="tenant"),
                _make_entity(t, "PROPERTY", "No. 7 Jalan Ampang Hilir, Kuala Lumpur", "No. 7 Jalan Ampang Hilir, Kuala Lumpur"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2027-01-01", "2027-01-01"),
                _make_entity(t, "END_DATE", "2027-12-31", "2027-12-31"),
                _make_entity(t, "MONTHLY_RENT", "RM2,800.00", 2800.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM11,200.00", 11200.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C3.1": ["REPAIRS"],
                "C3.2": ["INSPECTION", "ENTRY_RIGHTS"],
                "C4.1": ["INDEMNITY", "LIABILITY"],
                "C5.1": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "red": ["ENTRY_WITHOUT_NOTICE", "TENANT_STRUCTURAL_REPAIRS", "BROAD_INDEMNITY"],
                    "amber": ["HIGH_SECURITY_DEPOSIT"],
                    "grey": ["SECURITY_DEPOSIT_RETURN", "EARLY_TERMINATION", "DISPUTE_RESOLUTION"],
                },
                "landlord": {
                    "green": ["SECURITY_DEPOSIT"],
                    "grey": ["UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "HANDOVER_CONDITION", "INVENTORY_SCHEDULE"],
                },
            },
        },
        # 11. VALIDATION 3: Sparse Agreement with Missing Key Clauses (FAM-DEV-05 -> val)
        {
            "document_id": "MY-SYN-0011",
            "template_family": "FAM-DEV-05",
            "split": "val",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "Between LANDLORD_11 (the \"Landlord\") and TENANT_11 (the \"Tenant\") "
                "for 33 Jalan Dato Keramat, Ipoh, Perak (\"PROPERTY_11\").\n\n"
                "1. RENT\n"
                "1.1 The Tenant shall pay monthly rent of RM1,200.00 on the 1st day of each month.\n"
                "1.2 Tenancy starts on 2027-02-01 for 12 months.\n\n"
                "2. UTILITIES AND DAMAGE\n"
                "2.1 The Tenant shall pay electricity and water bills.\n"
                "2.2 The Tenant shall pay for any damage beyond fair wear and tear.\n\n"
                "3. TERMINATION\n"
                "3.1 The Tenant shall not terminate this Agreement early.\n"
                "3.2 Either party may terminate this Agreement early by giving 60 days written notice."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "LANDLORD", "LANDLORD_11", "LANDLORD_11", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_11", "TENANT_11", party="tenant"),
                _make_entity(t, "PROPERTY", "33 Jalan Dato Keramat, Ipoh, Perak", "33 Jalan Dato Keramat, Ipoh, Perak"),
                _make_entity(t, "MONTHLY_RENT", "RM1,200.00", 1200.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "START_DATE", "2027-02-01", "2027-02-01"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["UTILITIES"],
                "C2.2": ["DAMAGE"],
                "C3.1": ["EARLY_TERMINATION"],
                "C3.2": ["EARLY_TERMINATION", "NOTICE"],
            },
            "expected_findings": {
                "tenant": {
                    "red": ["CONFLICTING_EARLY_TERMINATION"],
                    "grey": ["REPAIRS_ALLOCATION", "DISPUTE_RESOLUTION", "GOVERNING_LAW"],
                },
                "landlord": {
                    "red": ["MISSING_SECURITY_DEPOSIT", "CONFLICTING_EARLY_TERMINATION"],
                    "grey": ["UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INSPECTION_RIGHTS", "HANDOVER_CONDITION", "INVENTORY_SCHEDULE"],
                },
            },
        },
        # 12. VALIDATION 4: Balanced Penang Condo with Missing Referenced Schedule (FAM-DEV-06 -> val)
        {
            "document_id": "MY-SYN-0012",
            "template_family": "FAM-DEV-06",
            "split": "val",
            "text": (
                "RESIDENTIAL TENANCY AGREEMENT\n\n"
                "Executed on 2026-12-01 between LANDLORD_12 (the \"Landlord\") and TENANT_12 (the \"Tenant\") "
                "for Unit 10-05, Gurney Marina, Penang (\"PROPERTY_12\").\n\n"
                "1. TERM AND RENT\n"
                "1.1 The fixed term is 12 months from 2027-01-15 to 2028-01-14.\n"
                "1.2 Monthly rental is RM2,600.00 payable on the 1st day of each month.\n\n"
                "2. DEPOSITS\n"
                "2.1 Security deposit is RM5,200.00 and utility deposit is RM1,300.00.\n"
                "2.2 Deposits shall be refunded within 30 days of handover less verified deductions.\n\n"
                "3. REPAIRS, MAINTENANCE AND UTILITIES\n"
                "3.1 The Landlord shall be responsible for structural repairs and external piping.\n"
                "3.2 The Tenant shall carry out minor internal maintenance and pay all utility bills.\n\n"
                "4. SUBLETTING, INSPECTION AND HANDOVER\n"
                "4.1 Subletting is prohibited without prior written consent of the Landlord.\n"
                "4.2 The Landlord may inspect the Property upon 48 hours written notice.\n"
                "4.3 Upon expiry, the Tenant shall hand over the furniture listed in the Second Schedule.\n\n"
                "5. DISPUTES AND GOVERNING LAW\n"
                "5.1 Any dispute shall be referred to mediation in Malaysia.\n"
                "5.2 This Agreement is governed by the laws of Malaysia.\n\n"
                "Signed by LANDLORD_12 and TENANT_12."
            ),
            "entities": lambda t: [
                _make_entity(t, "AGREEMENT_TITLE", "RESIDENTIAL TENANCY AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT"),
                _make_entity(t, "EFFECTIVE_DATE", "2026-12-01", "2026-12-01"),
                _make_entity(t, "LANDLORD", "LANDLORD_12", "LANDLORD_12", party="landlord"),
                _make_entity(t, "TENANT", "TENANT_12", "TENANT_12", party="tenant"),
                _make_entity(t, "PROPERTY", "Unit 10-05, Gurney Marina, Penang", "Unit 10-05, Gurney Marina, Penang"),
                _make_entity(t, "DURATION", "12 months", 12, "months"),
                _make_entity(t, "START_DATE", "2027-01-15", "2027-01-15"),
                _make_entity(t, "END_DATE", "2028-01-14", "2028-01-14"),
                _make_entity(t, "MONTHLY_RENT", "RM2,600.00", 2600.0, "MYR", party="tenant"),
                _make_entity(t, "PAYMENT_DATE", "1st day of each month", 1, "day_of_month", party="tenant"),
                _make_entity(t, "SECURITY_DEPOSIT", "RM5,200.00", 5200.0, "MYR", party="tenant"),
                _make_entity(t, "UTILITY_DEPOSIT", "RM1,300.00", 1300.0, "MYR", party="tenant"),
                _make_entity(t, "GOVERNING_LAW", "laws of Malaysia", "Malaysia"),
                _make_entity(t, "SIGNATURE", "Signed by LANDLORD_12 and TENANT_12.", "Signed by LANDLORD_12 and TENANT_12."),
            ],
            "clause_labels": {
                "C1.1": ["RENT"],
                "C1.2": ["RENT"],
                "C2.1": ["DEPOSITS"],
                "C2.2": ["DEPOSITS", "HANDOVER"],
                "C3.1": ["REPAIRS"],
                "C3.2": ["MAINTENANCE", "UTILITIES"],
                "C4.1": ["SUBLETTING"],
                "C4.2": ["INSPECTION", "ENTRY_RIGHTS", "NOTICE"],
                "C4.3": ["HANDOVER", "INVENTORY", "SCHEDULE_REFERENCE"],
                "C5.1": ["DISPUTE_RESOLUTION"],
                "C5.2": ["GOVERNING_LAW"],
            },
            "expected_findings": {
                "tenant": {
                    "red": ["MISSING_REFERENCED_SCHEDULE"],
                    "green": ["SECURITY_DEPOSIT_RETURN", "MAJOR_REPAIRS_LANDLORD", "INSPECTION_NOTICE"],
                },
                "landlord": {
                    "red": ["MISSING_REFERENCED_SCHEDULE"],
                    "green": ["SECURITY_DEPOSIT", "UTILITY_DEPOSIT", "SUBLETTING_CONTROL", "INSPECTION_RIGHTS"],
                },
            },
        },
    ]

    docs: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []

    for spec in specs:
        doc = text_to_document_record(
            text=spec["text"],
            document_id=spec["document_id"],
            source_id="SRC-DEV-SYNTHETIC",
            source_filename=f"{spec['document_id'].lower()}.txt",
            jurisdiction="Malaysia",
            language="en",
            file_type="synthetic",
            template_family=spec["template_family"],
            duplicate_of=None,
            processing_warnings=["synthetic development fixture - not final evaluation data"],
        )
        assert_valid_schema(doc, "document.schema.json")
        docs.append(doc)

        clean_text = doc["clean_text"]
        ent_list = spec["entities"](clean_text)
        # Verify every single span matches clean_text exactly!
        for ent in ent_list:
            actual = clean_text[ent["start_char"] : ent["end_char"]]
            if actual != ent["source_text"]:
                raise AssertionError(
                    f"{spec['document_id']}: span mismatch for {ent['label']}: {actual!r} != {ent['source_text']!r}"
                )

        # Verify every annotated clause_id exists in the segmented document
        clause_ids = {c["clause_id"] for c in doc["clauses"]}
        for cid in spec["clause_labels"]:
            if cid not in clause_ids:
                raise AssertionError(
                    f"{spec['document_id']}: annotated clause {cid} not in parsed clauses {sorted(clause_ids)}"
                )

        annotations.append(
            {
                "document_id": spec["document_id"],
                "dataset_version": DATASET_DEV_VERSION,
                "template_family": spec["template_family"],
                "split": spec["split"],
                "entities": ent_list,
                "clause_labels": spec["clause_labels"],
                "expected_findings": spec["expected_findings"],
            }
        )

    return docs, annotations


def write_dev_fixtures(output_dir: Path | None = None) -> tuple[Path, Path]:
    out = output_dir or (FIXTURES_DIR / "team2")
    out.mkdir(parents=True, exist_ok=True)
    docs, annotations = build_synthetic_corpus()

    docs_path = out / "dev_documents.jsonl"
    ann_path = out / "dev_annotations.jsonl"

    with docs_path.open("w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    with ann_path.open("w", encoding="utf-8") as f:
        for a in annotations:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")

    return docs_path, ann_path


if __name__ == "__main__":
    d_path, a_path = write_dev_fixtures()
    print(f"Wrote schema-valid Team 2 dev fixtures:\n  {d_path}\n  {a_path}")
