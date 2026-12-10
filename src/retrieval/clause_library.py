"""Approved Clause Library loader, schema validator, and provenance guard (Member 2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.common.constants import CLAUSE_LIBRARY_DIR
from src.common.schema_utils import assert_valid_schema


class ApprovedClauseLibrary:
    """Manages versioned, human-approved contractual clause templates."""

    def __init__(self, library_path: Path | None = None, validate_on_load: bool = True) -> None:
        self.library_path = library_path or (CLAUSE_LIBRARY_DIR / "malaysia_residential_tenancy_v1.json")
        raw = json.loads(self.library_path.read_text(encoding="utf-8"))
        self.library_id: str = raw["library_id"]
        self.library_version: str = raw["library_version"]
        self._all_clauses: list[dict[str, Any]] = raw["clauses"]
        if validate_on_load:
            for c in self._all_clauses:
                assert_valid_schema(c, "clause.schema.json")
        self._by_id: dict[str, dict[str, Any]] = {c["clause_id"]: c for c in self._all_clauses}

    @property
    def all_clauses(self) -> list[dict[str, Any]]:
        return list(self._all_clauses)

    def get(self, clause_id: str) -> dict[str, Any] | None:
        return self._by_id.get(clause_id)

    def is_approved(
        self,
        clause_id: str,
        version: str | None = None,
        agreement_type: str = "residential_tenancy",
        jurisdiction: str = "Malaysia",
    ) -> bool:
        c = self._by_id.get(clause_id)
        if not c:
            return False
        if c["approval_status"] != "approved":
            return False
        if c["agreement_type"] != agreement_type or c["jurisdiction"] != jurisdiction:
            return False
        if version is not None and c["version"] != version:
            return False
        return True

    def filter_approved(
        self,
        agreement_type: str = "residential_tenancy",
        jurisdiction: str = "Malaysia",
        topic: str | None = None,
        perspective: str | None = None,
    ) -> list[dict[str, Any]]:
        """Metadata filter strictly allowing ONLY approved clauses for the requested scope."""
        matches: list[dict[str, Any]] = []
        for c in self._all_clauses:
            if c["approval_status"] != "approved":
                continue
            if c["agreement_type"] != agreement_type:
                continue
            if c["jurisdiction"] != jurisdiction:
                continue
            if topic is not None and c["topic"] != topic:
                continue
            if perspective is not None and perspective != "balanced":
                # Permit clauses matching the requested perspective OR balanced fallback
                if c["perspective"] not in (perspective, "balanced"):
                    continue
            matches.append(c)
        return matches

    def check_conflicts(self, selected_clause_ids: list[str]) -> list[dict[str, str]]:
        """Detect any pairwise conflicts declared in ``conflicts_with`` among selected clauses."""
        selected_set = set(selected_clause_ids)
        conflicts: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for cid in selected_clause_ids:
            c = self._by_id.get(cid)
            if not c:
                continue
            for other_id in c.get("conflicts_with", []):
                if other_id in selected_set:
                    pair = tuple(sorted((cid, other_id)))
                    if pair not in seen:
                        seen.add(pair)
                        conflicts.append(
                            {
                                "clause_a": pair[0],
                                "clause_b": pair[1],
                                "reason": f"Clause {pair[0]} conflicts with {pair[1]}",
                            }
                        )
        return conflicts
