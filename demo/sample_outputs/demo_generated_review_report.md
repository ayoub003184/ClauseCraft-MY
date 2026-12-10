# ClauseCraft-MY Review Report — CTR-ED32B6C5

> **DRAFT / DECISION-SUPPORT NOTICE: ClauseCraft-MY is a document-understanding and decision-support tool. It does not determine legal validity, enforceability, or provide legal advice, and does not replace review by a qualified legal professional.**

- **Perspective:** `tenant`
- **Total Findings:** 5

## Closed-Loop Verification
- **Passed:** `True` | **Approval Eligible:** `True`
- **Requested-Term Inclusion:** 100.0%
- **Value Match Rate:** 100.0%
- **Approved Clause Traceability:** 100.0%

## Findings by Category
### [GREEN] INSPECTION_NOTICE (`PB-TENANT-ENTRY-002`)
- **Status:** `present` | **Confidence:** 0.93 | **Human Review Required:** `False`
- **Finding:** Landlord entry for inspection requires prior written notice.
- **Reason:** Requiring advance notice supports tenant privacy and quiet enjoyment.
- **Discussion Guidance:** Check that the notice period and permitted viewing hours are practical for you.
- **Evidence:** Clause `18.1` (chars 3769–3975): "18.1 The Landlord or authorised representative may enter and inspect the Property at reasonable daytime hours upon giving at least 48 hours prior written notice to the Tenant, except in genuine emergencies."

### [GREEN] MAJOR_REPAIRS_LANDLORD (`PB-TENANT-REPAIR-003`)
- **Status:** `present` | **Confidence:** 0.93 | **Human Review Required:** `False`
- **Finding:** Major structural repairs are allocated to the Landlord.
- **Reason:** Allocating structural repairs to the Landlord aligns with common residential tenancy expectations.
- **Discussion Guidance:** Confirm how repair requests should be notified and within what response time.
- **Evidence:** Clause `10.1` (chars 2145–2362): "10.1 The Landlord shall be responsible for all major structural repairs, roofing, external walls, concealed plumbing, and main electrical wiring, except where damage is caused by the Tenant's wilful act or negligence."

### [GREEN] EARLY_TERMINATION (`PB-TENANT-TERM-004`)
- **Status:** `present` | **Confidence:** 0.93 | **Human Review Required:** `False`
- **Finding:** The agreement provides a clear notice-based early termination mechanism.
- **Reason:** Explicit notice-based termination provides clarity if plans change.
- **Discussion Guidance:** Confirm any minimum lock-in period and notice delivery method.
- **Evidence:** Clause `9.1` (chars 1894–2114): "9.1 Either party may terminate this Agreement early by serving at least 60 days prior written notice to the other party without forfeiture of the security deposit, provided all accrued rent and utility bills are settled."

### [GREEN] SECURITY_DEPOSIT_RETURN (`PB-TENANT-DEPOSIT-004`)
- **Status:** `present` | **Confidence:** 0.94 | **Human Review Required:** `False`
- **Finding:** The agreement specifies a timeframe and conditions for refunding the security deposit.
- **Reason:** Clear refund timelines reduce ambiguity at handover.
- **Discussion Guidance:** Verify that the stated refund timeframe and deduction rules match your expectations.
- **Evidence:** Clause `5.1` (chars 1011–1258): "5.1 The Landlord shall refund the security deposit and any utility deposit free of interest within 30 days after vacant possession and handover, subject to itemized deductions for unpaid rent, unpaid utilities, or damage beyond fair wear and tear."

### [INFORMATIONAL] MONTHLY_RENT_SUMMARY (`PB-TENANT-INFO-001`)
- **Status:** `present` | **Confidence:** 0.98 | **Human Review Required:** `False`
- **Finding:** Monthly rent is RM1,800.00 due on day 1 of each month.
- **Reason:** Core financial obligation extracted for verification.
- **Discussion Guidance:** Confirm the rent amount, currency, payment due date, and bank account details.
- **Evidence:** Clause `3.1` (chars 660–670): "RM1,800.00"

## Verified Structured Summary
```json
{
  "parties_and_property": {
    "landlord": {
      "status": "present",
      "value": "LANDLORD_DEMO_1",
      "source_clauses": []
    },
    "tenant": {
      "status": "present",
      "value": "TENANT_DEMO_1",
      "source_clauses": []
    },
    "property": {
      "status": "present",
      "value": "Unit 12-03, Residensi Damai, Kuala Lumpur",
      "source_clauses": []
    }
  },
  "rent": {
    "monthly_rent": {
      "status": "present",
      "value": "MYR 1,800.00",
      "source_clauses": [
        "C3.1"
      ]
    },
    "payment_date": {
      "status": "present",
      "value": "1",
      "source_clauses": [
        "C3.1"
      ]
    },
    "late_payment": {
      "status": "not_found",
      "value": "Not found",
      "source_clauses": []
    }
  },
  "deposits": {
    "security_deposit": {
      "status": "present",
      "value": "MYR 3,600.00",
      "source_clauses": [
        "C4.1"
      ]
    },
    "utility_deposit": {
      "status": "present",
      "value": "MYR 900.00",
      "source_clauses": [
        "C6.1"
      ]
    },
    "other_deposit": {
      "status": "not_found",
      "value": "Not found",
      "source_clauses": []
    },
    "deposit_clauses": {
      "status": "present",
      "summary": "1.1 In this Agreement, \"Landlord\", \"Tenant\", \"Property\", \"Security Deposit\", and \"Utility Deposit\" bear the meanings set out in the First Schedule. | 4.1 Upon execution of this Agreement, the Tenant shall pay a security deposit of RM3,600.00 to be held by the Landlord as security for the due performance of the Tenant's obligations. | 5.1 The Landlord shall refund the security deposit and any utility deposit free of interest within 30 days after vacant possession and handover, subject to itemized deductions for unpaid rent, unpaid utilities, or damage beyond fair wear and tear. | 6.1 Upon execution of this Agreement, the Tenant shall pay a utility deposit of RM900.00 as security for outstanding electricity, water, sewerage, and gas charges. | 9.1 Either party may terminate this Agreement early by serving at least 60 days prior written notice to the other party without forfeiture of the security deposit, provided all accrued rent and utility bills are settled.",
      "source_clauses": [
        "C1.1",
        "C4.1",
        "C5.1",
        "C6.1",
        "C9.1"
      ]
    }
  },
  "duration": {
    "start_date": {
      "status": "present",
      "value": "2027-01-01",
      "source_clauses": [
        "C2.1"
      ]
    },
    "end_date": {
      "status": "present",
      "value": "2027-12-31",
      "source_clauses": [
        "C2.1"
      ]
    },
    "duration": {
      "status": "present",
      "value": "12 months",
      "source_clauses": [
        "C2.1"
      ]
    }
  },
  "renewal": {
    "status": "present",
    "summary": "7.1 Provided that there is no unremedied breach, the Tenant may renew this tenancy for a further term of 12 months by giving 60 days prior written notice before expiry, subject to a rent review increase not exceeding 5%.",
    "source_clauses": [
      "C7.1"
    ]
  },
  "termination": {
    "status": "present",
    "summary": "7.1 Provided that there is no unremedied breach, the Tenant may renew this tenancy for a further term of 12 months by giving 60 days prior written notice before expiry, subject to a rent review increase not exceeding 5%. | 9.1 Either party may terminate this Agreement early by serving at least 60 days prior written notice to the other party without forfeiture of the security deposit, provided all accrued rent and utility bills are settled. | 18.1 The Landlord or authorised representative may enter and inspect the Property at reasonable daytime hours upon giving at least 48 hours prior written notice to the Tenant, except in genuine emergencies.",
    "source_clauses": [
      "C7.1",
      "C9.1",
      "C18.1"
    ]
  },
  "repairs": {
    "status": "present",
    "summary": "10.1 The Landlord shall be responsible for all major structural repairs, roofing, external walls, concealed plumbing, and main electrical wiring, except where damage is caused by the Tenant's wilful act or negligence. | 11.1 The Tenant shall keep the interior clean and bear routine minor maintenance costs up to RM150.00 per item, including regular air-conditioner servicing every 6 months, except for fair wear and tear.",
    "source_clauses": [
      "C10.1",
      "C11.1"
    ]
  },
  "utilities": {
    "status": "present",
    "summary": "6.1 Upon execution of this Agreement, the Tenant shall pay a utility deposit of RM900.00 as security for outstanding electricity, water, sewerage, and gas charges. | 9.1 Either party may terminate this Agreement early by serving at least 60 days prior written notice to the other party without forfeiture of the security deposit, provided all accrued rent and utility bills are settled. | 12.1 The Tenant shall pay all electricity, water, sewerage, gas, and internet utility bills incurred during the tenancy period.",
    "source_clauses": [
      "C6.1",
      "C9.1",
      "C12.1"
    ]
  },
  "restrictions": {
    "status": "present",
    "summary": "14.1 The Tenant shall not make any structural alterations, renovations, or permanent fixture installations to the Property without the prior written consent of the Landlord. | 15.1 The Tenant shall not sublet, assign, list for short-term rental, or part with possession of the Property or any part of the Property without the prior written consent of the Landlord. | 16.1 The Tenant shall not keep pets or domestic animals on the Property without the prior written approval of the Landlord and compliance with building management bylaws. | 17.1 The Property shall be occupied strictly as a private residence by no more than 4 occupants and shall not be used for any commercial or unlawful purpose.",
    "source_clauses": [
      "C14.1",
      "C15.1",
      "C16.1",
      "C17.1"
    ]
  },
  "dispute_resolution": {
    "status": "present",
    "summary": "23.1 Any dispute arising out of this Agreement shall first be referred to good-faith mediation in Malaysia before initiating court proceedings.",
    "source_clauses": [
      "C23.1"
    ]
  }
}
```