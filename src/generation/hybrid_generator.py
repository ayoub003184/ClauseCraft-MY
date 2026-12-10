"""Proposed Hybrid Agreement Generator: Retrieval + Rule Engine + Constrained Editing + Closed-Loop Verification + Review."""

from __future__ import annotations

import uuid
from typing import Any

from src.common.constants import LEGAL_DISCLAIMER
from src.extraction.pipeline import ExtractionPipeline
from src.generation.constrained_editor import ConstrainedLLMEditor
from src.retrieval.clause_library import ApprovedClauseLibrary
from src.retrieval.retriever import SemanticClauseRetriever
from src.review.playbook_engine import PlaybookEngine
from src.review.summarizer import PartySpecificSummarizer
from src.rules.rule_engine import ContractRuleEngine
from src.rules.term_sheet import validate_term_sheet
from src.verification.verifier import ClosedLoopVerifier


class HybridTenancyGenerator:
    """Complete ClauseCraft-MY controlled generation & closed-loop verification pipeline."""

    model_name = "clausecraft_my_hybrid_generator"
    model_version = "1.0.0"

    def __init__(
        self,
        library: ApprovedClauseLibrary | None = None,
        retriever: SemanticClauseRetriever | None = None,
        rule_engine: ContractRuleEngine | None = None,
        editor: ConstrainedLLMEditor | None = None,
        extraction_pipeline: ExtractionPipeline | None = None,
        verifier: ClosedLoopVerifier | None = None,
        playbook_engine: PlaybookEngine | None = None,
    ) -> None:
        self.library = library or ApprovedClauseLibrary()
        self.retriever = retriever or SemanticClauseRetriever(self.library)
        self.rule_engine = rule_engine or ContractRuleEngine(self.library, self.retriever)
        self.editor = editor or ConstrainedLLMEditor()
        self.extraction_pipeline = extraction_pipeline or ExtractionPipeline()
        self.verifier = verifier or ClosedLoopVerifier(self.extraction_pipeline, self.library)
        self.playbook_engine = playbook_engine or PlaybookEngine()
        self.summarizer = PartySpecificSummarizer()

    def generate(
        self,
        term_sheet: dict[str, Any],
        contract_id: str | None = None,
        enable_constrained_editing: bool = True,
    ) -> dict[str, Any]:
        """Validate term sheet, assemble from approved clauses, apply constrained editing, verify, and review."""
        cid = contract_id or f"CTR-{uuid.uuid4().hex[:8].upper()}"
        val = validate_term_sheet(term_sheet)
        if not val.valid:
            return {
                "contract_id": cid,
                "status": "validation_failed",
                "validation": val.to_dict(),
                "approval_eligible": False,
                "approved": False,
            }

        assembled = self.rule_engine.assemble(val.normalized_term_sheet)
        ts = assembled["term_sheet"]
        variables = assembled["variables"]
        extra_protected = [
            variables["LANDLORD"],
            variables["TENANT"],
            variables["PROPERTY"],
            variables["START_DATE"],
            variables["END_DATE"],
            variables["MONTHLY_RENT_FMT"],
            variables["SECURITY_DEPOSIT_FMT"],
            variables["UTILITY_DEPOSIT_FMT"],
        ]

        # Apply constrained LLM editing clause-by-clause with visible redlines
        edit_audit: list[dict[str, Any]] = []
        final_clauses: list[dict[str, Any]] = []
        draft_text = assembled["draft_text"]

        for clause in assembled["selected_clauses"]:
            clause_copy = dict(clause)
            if enable_constrained_editing:
                ed = self.editor.edit_clause(
                    clause_id=clause["clause_id"],
                    approved_text=clause["rendered_text"],
                    extra_protected=extra_protected,
                )
                edit_audit.append(ed)
                clause_copy["final_text"] = ed["final_text"]
                clause_copy["redline"] = ed["redline"]
                clause_copy["edit_decision"] = ed["decision"]
                if ed["final_text"] != clause["rendered_text"]:
                    draft_text = draft_text.replace(clause["rendered_text"], ed["final_text"], 1)
            else:
                clause_copy["final_text"] = clause["rendered_text"]
                clause_copy["redline"] = {"has_changes": False, "ops": [], "markdown_redline": clause["rendered_text"], "unified_diff": ""}
                clause_copy["edit_decision"] = "disabled"
            final_clauses.append(clause_copy)

        # Closed-loop verification
        verification = self.verifier.verify(
            contract_id=cid,
            term_sheet=ts,
            draft_text=draft_text,
            selected_clauses=final_clauses,
            edit_audit=edit_audit,
        )

        # Party-specific review & verified summary
        review_perspective = ts["perspective"] if ts["perspective"] in ("tenant", "landlord") else "tenant"
        doc, extraction = self.extraction_pipeline.extract_text(
            text=draft_text,
            document_id="MY-GEN-0001",
            source_filename=f"{cid}.txt",
        )
        findings = self.playbook_engine.review(
            doc=doc,
            extraction=extraction,
            perspective=review_perspective,
            analysis_id=f"A-{cid}",
        )
        summary = self.summarizer.summarize(
            doc=doc,
            extraction=extraction,
            perspective=review_perspective,
            findings=findings,
        )

        return {
            "contract_id": cid,
            "status": "ready_for_approval" if verification["approval_eligible"] else "blocked_verification_failed",
            "generator_name": self.model_name,
            "generator_version": self.model_version,
            "library_id": assembled["library_id"],
            "library_version": assembled["library_version"],
            "playbook_version": self.playbook_engine.playbook_version,
            "disclaimer": LEGAL_DISCLAIMER,
            "validation": val.to_dict(),
            "term_sheet": ts,
            "draft_text": draft_text,
            "selected_clauses": final_clauses,
            "triggered_rules": assembled["triggered_rules"],
            "retrieval_log": assembled["retrieval_log"],
            "attached_schedules": assembled["attached_schedules"],
            "edit_audit": edit_audit,
            "verification": verification,
            "review_perspective": review_perspective,
            "findings": findings,
            "summary": summary,
            "approval_eligible": verification["approval_eligible"],
            "approved": False,
            "approval_record": None,
        }
