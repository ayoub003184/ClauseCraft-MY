# ClauseCraft-MY Annotation Handbook

Version: **1.0**  
Schema: `schemas/annotation.schema.json`  
Frozen text: processing version **v1.0**

## Purpose and safety boundary

This handbook defines evidence annotations for tenancy-agreement information extraction,
clause classification and later party-specific review. Annotators describe what the text
states; they do not decide whether wording is lawful, enforceable, fair or suitable legal
advice. Every `present` label must point to exact characters in frozen `clean_text`.

The public source-gold release imports only directly equivalent ALeaseBERT labels. Absence
of a source label is recorded as `not_annotated`, not `missing`. Malaysian residential
missing-clause, relation and review labels require a separate manual pass.

## General rules

1. Do not edit `clean_text`, offsets or document IDs after annotation starts.
2. Select the smallest complete span that preserves the value or legal effect.
3. Preserve negation, exceptions, conditions, units, currencies and date wording.
4. Annotate repeated values separately when each occurrence has a material function.
5. Use the clause containing the evidence. Do not label a contents-list reference.
6. If two incompatible values are stated, preserve both spans and mark the field
   `conflicting` at document level.
7. If wording could support more than one interpretation, mark it `ambiguous` and add it
   to adjudication; do not guess.
8. `missing` means the handbook requires the topic for the selected agreement type and a
   full-document review found no evidence. `not_annotated` means no such review occurred.
9. Schedules and tables are part of the agreement. Annotate their exact text and retain
   the schedule/table location.
10. Cross-references receive `SCHEDULE_REFERENCE`; the referenced schedule receives its
    substantive topic labels when its text is available.

## Document statuses

| Status | Use |
| --- | --- |
| `present` | Supported by one or more exact evidence spans. |
| `missing` | Required review completed and no evidence exists. |
| `ambiguous` | Evidence exists but does not support one stable interpretation. |
| `conflicting` | Two or more incompatible provisions or values exist. |
| `not_applicable` | The field/topic does not apply to this agreement type or scenario. |
| `not_annotated` | The source or annotator did not assess absence. |

## Entity labels

| Label | Include | Exclude / common confusion |
| --- | --- | --- |
| `AGREEMENT_TITLE` | The written title of the agreement. | File names and headers repeated on every page. |
| `LANDLORD` | Full party name acting as landlord/lessor. | The landlord's address unless the annotation task explicitly adds address labels. |
| `TENANT` | Full party name acting as tenant/lessee. | Guarantors and permitted occupiers. |
| `PROPERTY` | The leased premises description or address. | A party's correspondence address. |
| `EFFECTIVE_DATE` | Date the agreement takes legal/contractual effect as written. | Signature date when no effective-date role is stated. |
| `START_DATE` | Beginning of the tenancy term. | Date negotiations began. |
| `END_DATE` | End/expiry of the tenancy term. | A renewal-option deadline. |
| `DURATION` | The complete duration expression. | Notice or renewal periods. |
| `GOVERNING_LAW` | Jurisdiction named in the governing-law provision. | Property location alone. |
| `SIGNATURE` | Signature block or executed-signature text. | A typed party name in the recitals. |
| `MONTHLY_RENT` | Periodic base rent amount and currency. | Deposits, service charges and late fees. |
| `PAYMENT_DATE` | Due-day/date for periodic rent. | The first payment amount. |
| `SECURITY_DEPOSIT` | General security/performance deposit. | Utility, key, pet or other named deposits. |
| `UTILITY_DEPOSIT` | Deposit specifically securing utilities. | Monthly utility charges. |
| `OTHER_DEPOSIT` | A separately named deposit outside the two labels above. | Advance rent. |
| `LATE_PAYMENT` | Late fee, interest rate or late-payment charge. | Ordinary rent amount. |
| `RENT_REVIEW` | Review/increase percentage, formula or review value. | Renewal duration. |
| `STAMP_DUTY` | Stated stamp-duty amount. | General statement allocating responsibility without an amount. |

## Clause labels

Clauses may have multiple labels. Apply a label only where its operative content appears.

| Label | Definition and decision rule |
| --- | --- |
| `RENEWAL` | Option, process or conditions for extending the tenancy. |
| `EARLY_TERMINATION` | Ending the agreement before ordinary expiry, including break options. |
| `NOTICE` | Method, recipient or time period for contractual notice. |
| `REPAIRS` | Responsibility for defects, breakage or restorative work, especially structural/major work. |
| `MAINTENANCE` | Routine upkeep, servicing, cleaning and continuing condition duties. |
| `UTILITIES` | Payment, supply or transfer of electricity, water, internet, sewerage or service charges. |
| `DAMAGE` | Responsibility, reporting or deductions connected to property damage. |
| `ALTERATIONS` | Renovation, painting, drilling, fixtures or structural changes. |
| `SUBLETTING` | Assignment, subletting, licence or parting with possession. |
| `PETS` | Permission, prohibition or conditions for animals. |
| `OCCUPANCY` | Permitted use, named occupants or occupancy limits. |
| `INSPECTION` | Inspection purpose, frequency or procedure. |
| `ENTRY_RIGHTS` | Right to enter the property and its conditions. Add `NOTICE` when notice is stated. |
| `HANDOVER` | Vacant possession, return of premises, keys or end-of-term delivery. |
| `INVENTORY` | Furniture/item inventory and condition record. |
| `DISPUTE_RESOLUTION` | Negotiation, mediation, arbitration, courts or other dispute process. |
| `LIABILITY` | Allocation or limitation of responsibility for loss or injury. |
| `INDEMNITY` | Duty to indemnify, reimburse or hold another party harmless. |
| `SCHEDULE_REFERENCE` | Operative reference to a schedule, annex or inventory. |
| `RENT` | Rent amount, due date, payment mechanism or rent review. |
| `DEPOSITS` | Security, utility or other contractual deposits and return/deduction conditions. |
| `STAMP_DUTY` | Responsibility for or amount of stamp duty. |
| `GOVERNING_LAW` | Express governing-law or jurisdiction clause. |

### Repairs versus maintenance

Use `REPAIRS` for restoring a failed, damaged or defective item. Use `MAINTENANCE` for
routine continuing care. A clause can receive both when it expressly covers both functions.

### Inspection versus entry rights

Use `INSPECTION` for the inspection activity and `ENTRY_RIGHTS` for authority to enter.
Where a single clause grants entry to inspect, use both. Add `NOTICE` only when the clause
contains a notice requirement.

## Relations

Annotate `OBLIGATION`, `PERMISSION`, `PROHIBITION`, `ENTITLEMENT`, `EXCEPTION` and
`CONDITION`. Record the affected party and the smallest complete evidence span. Link a
condition or exception to the obligation it modifies. Do not infer a party where the text
and defined-term context do not establish one; use `unknown` and adjudicate.

## Pilot, agreement and adjudication procedure

1. Select documents across template families, including schedules, tables and extraction
   warnings.
2. Two annotators independently label the same pilot without discussing individual cases.
3. Compute exact and overlap entity-span agreement, clause-label F1 and relation agreement.
4. Discuss disagreements, update this handbook and repeat the affected pilot items.
5. Double-annotate an agreed main-corpus sample. A reviewer adjudicates disagreements while
   preserving both original records.
6. Freeze handbook, schema, processing and split versions before final evaluation.

Source-imported annotations use annotator ID `ALeaseBERT-source` and status `source_gold`.
They measure reproducible source-label conversion, not inter-annotator agreement by the
ClauseCraft-MY team.

