"""Transparent English-language review profiles, not jurisdictional legal assessments.

New domains use rule-based topic extraction. Keyword presence is informational;
only specific protective wording gets a qualified positive finding. Detection
scores and extraction confidence are heuristic, not measured probabilities.
"""

from __future__ import annotations

import re
from typing import Literal

from src.common.constants import LEGAL_DISCLAIMER
from src.common.schema_utils import assert_valid_schema
from src.review.playbook_engine import assert_no_prohibited_legal_claims

DocumentType = Literal["auto", "residential_tenancy", "commercial_tenancy", "employment",
                       "service", "supplier", "nda", "sale_purchase", "general"]
ReviewPerspective = Literal["neutral", "tenant", "landlord", "employee", "employer",
                            "client", "provider", "buyer", "supplier", "seller",
                            "disclosing_party", "receiving_party"]

PROFILES = {
    "residential_tenancy": {"label": "Residential tenancy", "roles": ["tenant", "landlord"],
        "title": r"\b(?:residential\s+(?:tenancy|lease|rental)|(?<!commercial )tenancy agreement)\b",
        "signals": [r"\btenant\b", r"\blandlord\b", r"\b(?:residential|dwelling|apartment)\b"],
        "topics": {}},
    "commercial_tenancy": {"label": "Commercial tenancy", "roles": ["tenant", "landlord"],
        "title": r"\bcommercial\s+(?:tenancy|lease|rental)(?:\s+agreement)?\b",
        "signals": [r"\b(?:tenant|lessee)\b", r"\b(?:landlord|lessor)\b", r"\b(?:commercial premises|office space|retail|warehouse|shoplot|business use)\b"],
        "topics": {"RENT": r"\b(?:rent|rental)\b", "PERMITTED_USE": r"\b(?:permitted use|business use|use of (?:the )?premises)\b", "SERVICE_CHARGES": r"\b(?:service charges?|outgoings|maintenance charges?)\b", "REPAIRS": r"\b(?:repairs?|maintenance)\b", "FIT_OUT": r"\b(?:fit[ -]?out|reinstatement|alterations?)\b", "DEPOSIT": r"\bdeposits?\b", "RENEWAL": r"\brenew(?:al)?\b", "ASSIGNMENT": r"\b(?:assign(?:ment)?|sublet(?:ting)?)\b"}},
    "employment": {"label": "Employment", "roles": ["employee", "employer"],
        "title": r"\b(?:employment (?:agreement|contract)|contract of employment|offer of employment)\b",
        "signals": [r"\bemployee\b", r"\bemployer\b", r"\b(?:salary|probation|annual leave)\b"],
        "topics": {"ROLE": r"\b(?:job title|position|duties|role)\b", "SALARY": r"\b(?:salary|wages|remuneration)\b", "HOURS": r"\b(?:working hours|hours of work|overtime)\b", "LEAVE": r"\b(?:annual leave|sick leave|paid leave|holidays?)\b", "PROBATION": r"\bprobation\b", "CONFIDENTIALITY": r"\bconfidential(?:ity)?\b", "RESTRICTIONS": r"\b(?:non[ -]?compet(?:e|ition)|restraint|non[ -]?solicitation)\b"}},
    "service": {"label": "Services", "roles": ["client", "provider"],
        "title": r"\b(?:(?:master\s+)?services? agreement|consultancy agreement|services? contract)\b",
        "signals": [r"\b(?:client|customer)\b", r"\b(?:service provider|consultant|contractor)\b", r"\b(?:deliverables|statement of work|milestones)\b"],
        "topics": {"SCOPE": r"\b(?:scope|services|statement of work|deliverables)\b", "FEES": r"\b(?:fees?|invoices?|payment)\b", "ACCEPTANCE": r"\b(?:acceptance|approval criteria)\b", "DEADLINES": r"\b(?:milestones?|deadlines?|delivery dates?|completion date)\b", "INTELLECTUAL_PROPERTY": r"\b(?:intellectual property|copyright|ownership of (?:work|deliverables))\b", "CHANGE_CONTROL": r"\b(?:change request|change control|variation)\b", "CONFIDENTIALITY": r"\bconfidential(?:ity)?\b"}},
    "supplier": {"label": "Supply agreement", "roles": ["buyer", "supplier"],
        "title": r"\b(?:supply agreement|supplier agreement|supply contract|goods supply agreement)\b",
        "signals": [r"\bsupplier\b", r"\b(?:buyer|purchaser)\b", r"\b(?:goods|purchase orders?|specifications)\b"],
        "topics": {"GOODS": r"\b(?:goods|products|specifications)\b", "PRICE": r"\b(?:price|payment|invoices?)\b", "DELIVERY": r"\b(?:delivery|shipment|shipping)\b", "INSPECTION": r"\b(?:inspection|acceptance|rejection)\b", "WARRANTY": r"\b(?:warranty|warranties|defects)\b", "TITLE_AND_RISK": r"\b(?:title|risk of loss|ownership)\b", "RETURNS": r"\b(?:returns?|replacement|refund)\b"}},
    "nda": {"label": "Non-disclosure (NDA)", "roles": ["disclosing_party", "receiving_party"],
        "title": r"\b(?:non[ -]?disclosure agreement|confidentiality agreement|mutual nda|nda)\b",
        "signals": [r"\bdisclosing party\b", r"\breceiving party\b", r"\bconfidential information\b"],
        "topics": {"CONFIDENTIAL_INFORMATION": r"\bconfidential information\b", "PURPOSE": r"\b(?:permitted purpose|purpose|use restrictions?)\b", "EXCLUSIONS": r"\b(?:exclusions?|public domain|independently developed|already known)\b", "DISCLOSURE": r"\b(?:disclos(?:e|ure)|representatives|need.to.know)\b", "DURATION": r"\b(?:duration|survival|survive|years?|months?)\b", "RETURN_OR_DESTRUCTION": r"\b(?:return|destroy|destruction|delete)\b", "COMPELLED_DISCLOSURE": r"\b(?:compelled disclosure|required by law|court order)\b"}},
    "sale_purchase": {"label": "Sale & purchase", "roles": ["buyer", "seller"],
        "title": r"\b(?:sale and purchase agreement|sale & purchase agreement|purchase and sale agreement|(?:asset |share |property )?purchase agreement|sales? agreement)\b",
        "signals": [r"\b(?:buyer|purchaser)\b", r"\b(?:seller|vendor)\b", r"\b(?:purchase price|completion|closing)\b"],
        "topics": {"SUBJECT_MATTER": r"\b(?:property|assets?|shares?|goods|subject matter)\b", "PURCHASE_PRICE": r"\b(?:purchase price|consideration|price)\b", "DEPOSIT": r"\b(?:deposit|earnest money)\b", "COMPLETION": r"\b(?:completion|closing|transfer date)\b", "CONDITIONS": r"\b(?:conditions? precedent|subject to|due diligence)\b", "TITLE": r"\b(?:title|ownership|encumbrances?)\b", "WARRANTIES": r"\b(?:warranties|warranty|representations?)\b", "DEFAULT": r"\b(?:default|breach|refund)\b"}},
    "general": {"label": "General document", "roles": [], "title": r"(?!)", "signals": [], "topics": {}},
}
COMMON_TOPICS = {"PARTIES": r"\b(?:between|party|parties)\b", "TERM": r"\b(?:effective date|commencement|commenc(?:e|ing)|term|expiry|expires)\b",
                 "TERMINATION": r"\bterminat(?:e|ion|ing)\b", "LIABILITY": r"\b(?:liability|liable|indemnif\w*)\b",
                 "GOVERNING_LAW": r"\b(?:governing law|governed by|laws of|jurisdiction)\b", "DISPUTES": r"\b(?:disputes?|arbitration|mediation)\b"}


# Wording checks are shared across roles. Each role gets a different question
# about the same passage, without drawing conclusions about legal effect.
DISCUSSION_RULES = {
    "commercial_tenancy": (
        "SERVICE_CHARGES", r"\b(?:service charges?|outgoings|maintenance charges?)\b",
        "Check how recurring charges are set.",
        {"tenant": "Can you inspect the cost breakdown and challenge an increase?",
         "landlord": "How will you document costs and notify tenants of changes?"},
    ),
    "employment": (
        "PROBATION", r"\bprobation(?:ary)?\b",
        "Check the conditions for completing probation.",
        {"employee": "When will you receive a decision, and can the period be extended?",
         "employer": "Who records the assessment and communicates the outcome?"},
    ),
    "service": (
        "ACCEPTANCE", r"\b(?:acceptance|deemed accepted|approval criteria)\b",
        "Check how the client accepts deliverables.",
        {"client": "How long do you have to test the work and request fixes?",
         "provider": "What triggers sign-off and payment if the client does not respond?"},
    ),
    "supplier": (
        "DELIVERY", r"\b(?:delivery|shipment|shipping)\b",
        "Check the delivery date and responsibility for delays.",
        {"buyer": "What options do you have if goods arrive late or damaged?",
         "supplier": "What proof of delivery do you need, and who pays for a second attempt?"},
    ),
    "nda": (
        "DURATION", r"\b(?:in perpetuity|indefinitely|perpetual|surviv\w*|duration|\d+ years?)\b",
        "Check when confidentiality obligations end.",
        {"receiving_party": "Which obligations continue after you return or delete the information?",
         "disclosing_party": "Does the period cover the information you expect to share later?"},
    ),
    "sale_purchase": (
        "DEPOSIT", r"\b(?:deposit|earnest money)\b",
        "Check what happens to the deposit if completion falls through.",
        {"buyer": "When can you recover the deposit, and who holds it until completion?",
         "seller": "What evidence is needed before the deposit is released to you?"},
    ),
}


def profile_catalog() -> list[dict]:
    return [{"id": key, "label": p["label"], "perspectives": ["neutral", *p["roles"]],
             "review_method": "tenancy_playbook" if key == "residential_tenancy" else "experimental_rules_v1"}
            for key, p in PROFILES.items()]


def detect_document_type(text: str, requested: str = "auto") -> dict:
    # Restrict title evidence to the first nonempty line; an NDA clause inside an
    # employment contract must not silently reclassify the whole agreement.
    title = next((line.strip() for line in text.splitlines() if line.strip()), "")[:200]
    title = re.sub(r"\s+", " ", title).replace("‑", "-").replace("–", "-")
    title = re.split(r"[.;]", title, maxsplit=1)[0]
    scores = {}
    for key, p in PROFILES.items():
        if key == "general":
            continue
        title_hit = bool(re.search(p["title"], title, re.I))
        hits = sum(bool(re.search(pattern, text, re.I)) for pattern in p["signals"])
        scores[key] = 5 * title_hit + hits
    ranked = sorted(scores, key=scores.get, reverse=True)
    best, runner_up = ranked[:2]
    detected = best if scores[best] >= 3 and scores[best] > scores[runner_up] else "general"
    # A generic tenancy title alone cannot overrule explicit commercial premises.
    if detected == "residential_tenancy" and scores["commercial_tenancy"] >= 3 and not re.search(r"\bresidential\b", title, re.I):
        detected = "commercial_tenancy"
    selected = detected if requested == "auto" else requested
    return {"document_type": selected, "detected_type": detected, "label": PROFILES[selected]["label"],
            "method": "heuristic_title_and_terms_v1" if requested == "auto" else "user_selected",
            "scores": scores, "needs_confirmation": detected == "general" or (requested != "auto" and detected not in (requested, "general")),
            "notice": "Type detection is heuristic. Confirm the selected profile."}


def _sentences(doc: dict) -> list[dict]:
    text = doc["clean_text"]
    spans = []
    # Keep offsets in the exact displayed source; do not reconstruct quotations.
    # Separate sentences even when the entire agreement was pasted as one line.
    cursor = 0
    for boundary in re.finditer(r"\n+|(?<=[.!?])[ \t]+(?=[A-Z])|\Z", text):
        end = boundary.start()
        line = text[cursor:end]
        span_start = cursor + len(line) - len(line.lstrip())
        end -= len(line) - len(line.rstrip())
        cursor = boundary.end()
        if end <= span_start:
            continue
        fragment = text[span_start:end]
        if not re.search(r"\w", fragment) or (
            not re.search(r"\d|[:|]", fragment) and len(fragment.split()) < 3
        ):
            continue  # Headings alone do not establish clause coverage.
        if re.fullmatch(r"(?:\d+(?:\.\d+)*\.?\s+)?[A-Z &/-]{2,80}", fragment):
            continue
        page = next((p["page_number"] for p in doc["pages"] if p["start_char"] <= span_start < p["end_char"]), 1)
        number = re.match(r"^(\d+(?:\.\d+)*)(?:\.|\s)", fragment)
        spans.append({"source_text": fragment, "start_char": span_start, "end_char": end,
                      "page_number": page, "clause_id": f"R{len(spans)+1:04d}",
                      "clause_number": number.group(1) if number else None})
    return spans


def review_profile(doc: dict, document_type: str, perspective: str, analysis_id: str) -> tuple[dict, list, dict]:
    profile = PROFILES[document_type]
    spans = _sentences(doc)
    topics = {**COMMON_TOPICS, **profile["topics"]}
    rule = DISCUSSION_RULES.get(document_type)
    fields, findings, clauses = {}, [], []

    def emit(topic, category, finding, guidance, evidence=None, suffix="COVERAGE"):
        item = {"finding_id": f"F-{len(findings)+1:04d}", "analysis_id": analysis_id,
                "perspective": perspective, "category": category,
                "severity": {"red": "high", "amber": "medium", "green": "info", "grey": "low", "informational": "info"}[category],
                "topic": topic, "status": "present" if evidence else "not_found",
                "finding": finding, "discussion_guidance": guidance,
                "reason": "Experimental textual review rule. Confirm the full clause and its exceptions.",
                "evidence": evidence, "playbook_rule_id": f"PROFILE-{document_type.upper()}-{topic}-{suffix}",
                "playbook_version": "experimental-v1", "confidence": 0.65 if evidence else 0.0,
                "requires_human_review": True}
        assert_valid_schema(item, "finding.schema.json")
        findings.append(item)

    discussion_topic = None
    if rule:
        topic, pattern, description, questions = rule
        topics[topic] = f"(?:{topics[topic]}|{pattern})"
        evidence = next((ev for ev in spans if re.search(pattern, ev["source_text"], re.I)), None)
        if evidence:
            discussion_topic = topic
            question = questions.get(perspective, " ".join(
                f"{role.replace('_', ' ').title()}: {prompt}" for role, prompt in questions.items()
            ))
            emit(topic, "amber", description, question, evidence, "DISCUSS")

    for topic, pattern in topics.items():
        matched = [ev for ev in spans if re.search(pattern, ev["source_text"], re.I)]
        fields[topic] = {"status": "present" if len(matched) == 1 else "ambiguous" if matched else "not_found",
                         "value": matched[0]["source_text"] if len(matched) == 1 else [ev["source_text"] for ev in matched] if matched else "Not found",
                         "confidence": 0.65 if matched else 0.0, "evidence": matched[0] if matched else None}
        if not matched and document_type != "general":
            emit(topic, "grey", f"{topic.replace('_', ' ').title()} wording was not located.",
                 "Check the full agreement and attachments. Add or clarify this term if relevant to your transaction.")
        elif matched and topic != discussion_topic:
            emit(topic, "informational", f"{topic.replace('_', ' ').title()} wording located.",
                 "Read the cited wording and confirm the responsibilities and exceptions.", matched[0])

    risk_patterns = [] if document_type == "general" else [
        ("UNLIMITED_LIABILITY", r"\b(?:unlimited liability|liability (?:is|shall be) unlimited|liable without (?:any )?limit)\b",
         "Potentially uncapped liability wording.", "Discuss the scope, exclusions and any agreed cap."),
        ("UNILATERAL_CHANGE", r"\b(?:may|can)\s+(?:unilaterally\s+)?(?:change|vary|amend)\b[^.\n]{0,180}\b(?:sole discretion|without (?:prior )?consent|at any time)\b",
         "One-sided change wording.", "Clarify notice, consent and your options if terms change."),
        ("WITHOUT_NOTICE", r"\b(?:terminate|enter|dismiss)\b[^.\n]{0,120}\bwithout (?:prior )?(?:written )?notice\b",
         "Action without notice is mentioned.", "Discuss when this applies, including breach and emergency exceptions."),
    ]
    for topic, pattern, finding, guidance in risk_patterns:
        for ev in spans:
            # Conservative negation guard: avoid asserting a risk from a prohibition.
            if re.search(pattern, ev["source_text"], re.I) and not re.search(r"\b(?:not|never|no|neither)\b", ev["source_text"], re.I):
                emit(topic, "amber", finding, guidance, ev, "DISCUSS")
                break

    positive_patterns = [] if document_type == "general" else [
        ("WRITTEN_CHANGES", r"\b(?:amendments?|changes?|variations?)\b[^.\n]{0,90}\b(?:must|shall)\b[^.\n]{0,100}\b(?:writing|written)\b[^.\n]{0,100}\bboth parties\b", "Changes require written agreement from both parties."),
        ("MUTUAL_NOTICE", r"\beither party may terminate\b[^.\n]{0,90}\b\d+\s*days?\b[^.\n]{0,60}\bnotice\b", "A notice period is stated for either party."),
    ]
    if document_type == "nda":
        positive_patterns.append(("INFORMATION_EXCLUSIONS", r"\b(?:excludes?|does not include)\b[^.\n]{0,100}\b(?:public domain|publicly available|independently developed)\b", "The confidentiality definition includes an explicit exclusion."))
    for topic, pattern, description in positive_patterns:
        for ev in spans:
            if re.search(pattern, ev["source_text"], re.I):
                if topic != "INFORMATION_EXCLUSIONS" and re.search(r"\b(?:not|never|unless|except)\b", ev["source_text"], re.I):
                    continue
                emit(topic, "green", description, "Potentially helpful clarity. Confirm scope and exceptions in context.", ev, "CLARITY")
                break

    for ev in spans:
        labels = [topic for topic, pattern in topics.items() if re.search(pattern, ev["source_text"], re.I)]
        clauses.append({"clause_id": ev["clause_id"], "clause_number": ev["clause_number"], "heading": None,
                        "text": ev["source_text"], "labels": labels, "label_scores": {label: 0.65 for label in labels},
                        "page_number": ev["page_number"], "start_char": ev["start_char"], "end_char": ev["end_char"]})
    extraction = {"document_id": doc["document_id"], "model_name": "document_profile_rules",
                  "model_version": "experimental-v1", "dataset_version": "not_trained",
                  "entities": [], "fields": fields, "clauses": clauses, "relations": []}
    assert_valid_schema(extraction, "extraction_output.schema.json")
    assert_no_prohibited_legal_claims(findings)
    # Extractive overview, with source links for every included line.
    relevant = [c for c in clauses if c["labels"]][:5] or clauses[:5]
    summary = {"document_id": doc["document_id"], "model_name": "profile_extractive_summary",
               "perspective": perspective, "disclaimer": LEGAL_DISCLAIMER,
               "summary_text": "\n".join(c["text"] for c in relevant),
               "evidence": [{k: c[k] for k in ("start_char", "end_char", "page_number", "clause_id")} for c in relevant],
               "finding_overview": {cat: sum(f["category"] == cat for f in findings) for cat in ("red", "amber", "green", "grey", "informational")},
               "limitations": ["Experimental English rules. Domain accuracy has not been validated.",
                               "Review the source and attachments for context and exceptions.",
                               "Role selection tailors discussion questions. Coverage checks are shared."]}
    return extraction, findings, summary
