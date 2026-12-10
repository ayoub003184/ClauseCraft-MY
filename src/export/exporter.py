"""Export generated drafts and review outputs to DOCX, PDF, JSON, and Markdown (Member 2)."""

from __future__ import annotations

import io
import json
from typing import Any

from docx import Document as DocxDocument
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from src.common.constants import LEGAL_DISCLAIMER


def export_docx_bytes(contract: dict[str, Any]) -> bytes:
    """Export a generated tenancy agreement draft to DOCX bytes with DRAFT notice & provenance table."""
    doc = DocxDocument()

    # DRAFT banner
    banner = doc.add_paragraph()
    run = banner.add_run("DRAFT AGREEMENT — NOT LEGAL ADVICE — REQUIRES HUMAN REVIEW")
    run.bold = True
    run.font.size = Pt(10)

    disc = doc.add_paragraph(LEGAL_DISCLAIMER)
    disc.runs[0].italic = True
    disc.runs[0].font.size = Pt(9)

    for line in contract["draft_text"].splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped == "RESIDENTIAL TENANCY AGREEMENT":
            doc.add_heading(stripped, level=0)
        elif stripped.startswith(("FIRST SCHEDULE", "SECOND SCHEDULE")) or (
            stripped[0].isdigit() and ". " in stripped[:5] and stripped == stripped.upper()
        ):
            doc.add_heading(stripped, level=2)
        else:
            doc.add_paragraph(stripped)

    # Appendix: Approved Clause Provenance Table
    selected = contract.get("selected_clauses", [])
    if selected:
        doc.add_heading("CLAUSE PROVENANCE & AUDIT APPENDIX", level=1)
        table = doc.add_table(rows=1, cols=4)
        hdr = table.rows[0].cells
        hdr[0].text = "Section"
        hdr[1].text = "Clause ID"
        hdr[2].text = "Version"
        hdr[3].text = "Source"
        for sc in selected:
            row = table.add_row().cells
            row[0].text = str(sc.get("clause_number", ""))
            row[1].text = str(sc.get("clause_id", ""))
            row[2].text = str(sc.get("version", ""))
            row[3].text = str(sc.get("source", ""))

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_pdf_bytes(contract: dict[str, Any]) -> bytes:
    """Export a generated tenancy agreement draft to formatted PDF bytes."""
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"ClauseCraft-MY Draft {contract.get('contract_id', '')}",
    )
    styles = getSampleStyleSheet()
    banner_style = ParagraphStyle(
        "DraftBanner",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor="#991B1B",
    )
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14)
    heading_style = ParagraphStyle("SecHeading", parent=styles["Heading2"], fontSize=11, leading=15, spaceBefore=8)

    story: list[Any] = [
        Paragraph("<b>DRAFT AGREEMENT — DECISION-SUPPORT OUTPUT (NOT LEGAL ADVICE)</b>", banner_style),
        Spacer(1, 4),
        Paragraph(LEGAL_DISCLAIMER, banner_style),
        Spacer(1, 10),
    ]

    def _esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    for line in contract["draft_text"].splitlines():
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 4))
            continue
        if stripped == "RESIDENTIAL TENANCY AGREEMENT":
            story.append(Paragraph(f"<b>{_esc(stripped)}</b>", styles["Title"]))
        elif stripped.startswith(("FIRST SCHEDULE", "SECOND SCHEDULE")) or (
            stripped[0].isdigit() and ". " in stripped[:5] and stripped == stripped.upper()
        ):
            story.append(Paragraph(_esc(stripped), heading_style))
        else:
            story.append(Paragraph(_esc(stripped), body_style))

    # Verification summary footer
    ver = contract.get("verification")
    if ver:
        story.append(Spacer(1, 12))
        story.append(Paragraph("<b>CLOSED-LOOP VERIFICATION SUMMARY</b>", heading_style))
        m = ver.get("summary_metrics", {})
        status_str = "PASSED" if ver.get("passed") else "FAILED (BLOCKED)"
        story.append(
            Paragraph(
                f"Status: <b>{status_str}</b> | Term Inclusion: {m.get('requested_term_inclusion_rate', 0)*100:.1f}% | "
                f"Value Match: {m.get('value_match_rate', 0)*100:.1f}% | "
                f"Approved Clause Traceability: {m.get('approved_clause_traceability_rate', 0)*100:.1f}%",
                body_style,
            )
        )

    pdf.build(story)
    return buf.getvalue()


def export_structured_json(contract: dict[str, Any]) -> str:
    """Export complete structured JSON bundle (terms, clauses, redlines, verification, findings, approval)."""
    payload = {
        "contract_id": contract.get("contract_id"),
        "status": contract.get("status"),
        "disclaimer": LEGAL_DISCLAIMER,
        "versions": {
            "generator_name": contract.get("generator_name"),
            "generator_version": contract.get("generator_version"),
            "library_id": contract.get("library_id"),
            "library_version": contract.get("library_version"),
            "playbook_version": contract.get("playbook_version"),
        },
        "term_sheet": contract.get("term_sheet"),
        "selected_clauses": contract.get("selected_clauses"),
        "triggered_rules": contract.get("triggered_rules"),
        "edit_audit": contract.get("edit_audit"),
        "verification": contract.get("verification"),
        "review_perspective": contract.get("review_perspective"),
        "findings": contract.get("findings"),
        "summary": contract.get("summary"),
        "approval_eligible": contract.get("approval_eligible"),
        "approved": contract.get("approved"),
        "approval_record": contract.get("approval_record"),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def export_review_report_markdown(
    title: str,
    perspective: str,
    findings: list[dict[str, Any]],
    summary: dict[str, Any],
    verification: dict[str, Any] | None = None,
) -> str:
    """Export a human-readable Markdown review report with evidence links and discussion points."""
    lines = [
        f"# ClauseCraft-MY Review Report — {title}",
        "",
        f"> **{LEGAL_DISCLAIMER}**",
        "",
        f"- **Perspective:** `{perspective}`",
        f"- **Total Findings:** {len(findings)}",
        "",
    ]
    if verification:
        m = verification.get("summary_metrics", {})
        lines.extend(
            [
                "## Closed-Loop Verification",
                f"- **Passed:** `{verification['passed']}` | **Approval Eligible:** `{verification['approval_eligible']}`",
                f"- **Requested-Term Inclusion:** {m.get('requested_term_inclusion_rate', 0)*100:.1f}%",
                f"- **Value Match Rate:** {m.get('value_match_rate', 0)*100:.1f}%",
                f"- **Approved Clause Traceability:** {m.get('approved_clause_traceability_rate', 0)*100:.1f}%",
                "",
            ]
        )

    lines.append("## Findings by Category")
    for f in findings:
        ev = f.get("evidence")
        ev_str = (
            f"Clause `{ev.get('clause_number') or ev.get('clause_id')}` (chars {ev['start_char']}–{ev['end_char']}): \"{ev['source_text']}\""
            if ev
            else "`Not found`"
        )
        lines.extend(
            [
                f"### [{f['category'].upper()}] {f['topic']} (`{f['playbook_rule_id']}`)",
                f"- **Status:** `{f['status']}` | **Confidence:** {f['confidence']:.2f} | **Human Review Required:** `{f['requires_human_review']}`",
                f"- **Finding:** {f['finding']}",
                f"- **Reason:** {f['reason']}",
                f"- **Discussion Guidance:** {f['discussion_guidance']}",
                f"- **Evidence:** {ev_str}",
                "",
            ]
        )

    lines.append("## Verified Structured Summary")
    lines.append("```json")
    lines.append(json.dumps(summary.get("sections", {}), indent=2, ensure_ascii=False))
    lines.append("```")
    return "\n".join(lines)
