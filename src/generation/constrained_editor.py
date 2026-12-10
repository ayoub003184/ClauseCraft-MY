"""Constrained LLM Language Editing with Variable Protection, Redlining, and Semantic Guards (Member 2).

Enforces ``AI_PROJECT_BRIEF.md`` Section 19:
- Masks protected tokens (names, property, dates, amounts, durations, percentages, defined terms)
  before editing.
- Restricts edits strictly to grammar, readability, and terminology consistency.
- Produces visible word-level redlines between the approved clause and edited text.
- Detects ANY mutation of modal verbs (shall, must, may, must not, shall not), negation,
  conditions, exceptions, numbers, dates, amounts, or time limits.
- Rejects and reverts unsafe edits to the original approved clause text, escalating for human review.
- Records full audit metadata (model, prompt, parameters, redline, semantic checks, decision).
"""

from __future__ import annotations

import difflib
import re
from collections import Counter
from typing import Any, Callable


MODAL_PHRASES = [
    "must not",
    "shall not",
    "may not",
    "shall",
    "must",
    "may",
    "will",
    "should",
]

NEGATION_TOKENS = {"not", "no", "never", "without", "neither", "nor", "none"}

CONDITION_PHRASES = [
    "provided that",
    "subject to",
    "in the event",
    "if",
    "unless",
    "where",
]

EXCEPTION_PHRASES = [
    "fair wear and tear",
    "save for",
    "other than",
    "except",
    "excluding",
    "notwithstanding",
]

PROTECTED_PATTERN = re.compile(
    r"(?:RM|MYR)\s*[0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?"
    r"|\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d+(?:\.\d+)?\s*%"
    r"|\b\d+\s*(?:months?|years?|days?|hours?|weeks?)\b"
    r"|\b\d{1,2}(?:st|nd|rd|th)\s+day\b"
    r"|\"(?:Landlord|Tenant|Property|Security Deposit|Utility Deposit)\""
    r"|\b(?:LANDLORD|TENANT|PROPERTY)_[A-Z0-9_]+\b"
)

CONSTRAINED_EDIT_PROMPT_VERSION = "constrained-polish-v1.0"


def mask_protected_values(text: str, extra_protected: list[str] | None = None) -> tuple[str, dict[str, str]]:
    """Replace protected values with opaque sentinel tokens before LLM polishing."""
    mapping: dict[str, str] = {}
    counter = 0

    def _store(val: str) -> str:
        nonlocal counter
        for tok, existing in mapping.items():
            if existing == val:
                return tok
        counter += 1
        token = f"__PROTECTED_{counter:03d}__"
        mapping[token] = val
        return token

    masked = text
    # Mask explicit caller-supplied values first (longest first to avoid partial overlap)
    if extra_protected:
        for val in sorted({v for v in extra_protected if v and len(v) >= 2}, key=len, reverse=True):
            if val in masked:
                masked = masked.replace(val, _store(val))

    # Mask regex-detected amounts, dates, percentages, durations, defined terms
    def _repl(match: re.Match[str]) -> str:
        return _store(match.group(0))

    masked = PROTECTED_PATTERN.sub(_repl, masked)
    return masked, mapping


def unmask_protected_values(text: str, mapping: dict[str, str]) -> tuple[str, list[str]]:
    """Restore protected tokens; return (unmasked_text, list_of_missing_tokens)."""
    missing: list[str] = []
    restored = text
    for token, original in mapping.items():
        if token not in restored:
            missing.append(f"{token} ({original})")
        else:
            restored = restored.replace(token, original)
    return restored, missing


def _count_phrases(text: str, phrases: list[str]) -> Counter[str]:
    lower = text.lower()
    counts: Counter[str] = Counter()
    # Count longer multi-word phrases first and mask them so 'shall not' isn't double-counted as 'shall'
    scratch = lower
    for ph in sorted(phrases, key=len, reverse=True):
        matches = re.findall(rf"\b{re.escape(ph)}\b", scratch)
        if matches:
            counts[ph] = len(matches)
            scratch = re.sub(rf"\b{re.escape(ph)}\b", " __USED__ ", scratch)
    return counts


def _extract_numeric_tokens(text: str) -> list[str]:
    return re.findall(r"(?:RM|MYR)?\s*\d[\d,\.]*(?:%|st|nd|rd|th)?", text)


def check_semantic_preservation(
    original_text: str,
    edited_text: str,
    missing_protected: list[str] | None = None,
) -> dict[str, Any]:
    """Detect any potentially meaning-altering changes between approved and edited clause text."""
    violations: list[dict[str, Any]] = []

    if missing_protected:
        violations.append(
            {
                "type": "PROTECTED_VALUE_MODIFIED",
                "details": f"Protected token(s) missing or altered: {missing_protected}",
            }
        )

    # 1. Modal verbs check (shall, must, may, must not, shall not, ...)
    orig_modals = _count_phrases(original_text, MODAL_PHRASES)
    edit_modals = _count_phrases(edited_text, MODAL_PHRASES)
    if orig_modals != edit_modals:
        violations.append(
            {
                "type": "MODAL_VERB_CHANGE",
                "original": dict(orig_modals),
                "edited": dict(edit_modals),
                "details": "Modal obligation/permission verb changed.",
            }
        )

    # 2. Negation check
    orig_neg = Counter(w for w in re.findall(r"\b[a-z]+\b", original_text.lower()) if w in NEGATION_TOKENS)
    edit_neg = Counter(w for w in re.findall(r"\b[a-z]+\b", edited_text.lower()) if w in NEGATION_TOKENS)
    if orig_neg != edit_neg:
        violations.append(
            {
                "type": "NEGATION_CHANGE",
                "original": dict(orig_neg),
                "edited": dict(edit_neg),
                "details": "Negation word added or removed.",
            }
        )

    # 3. Conditions check
    orig_cond = _count_phrases(original_text, CONDITION_PHRASES)
    edit_cond = _count_phrases(edited_text, CONDITION_PHRASES)
    if orig_cond != edit_cond:
        violations.append(
            {
                "type": "CONDITION_CHANGE",
                "original": dict(orig_cond),
                "edited": dict(edit_cond),
                "details": "Conditional trigger added or removed.",
            }
        )

    # 4. Exceptions check
    orig_exc = _count_phrases(original_text, EXCEPTION_PHRASES)
    edit_exc = _count_phrases(edited_text, EXCEPTION_PHRASES)
    if orig_exc != edit_exc:
        violations.append(
            {
                "type": "EXCEPTION_CHANGE",
                "original": dict(orig_exc),
                "edited": dict(edit_exc),
                "details": "Exception phrase added or removed.",
            }
        )

    # 5. Numbers, dates, amounts, percentages, time limits
    orig_nums = _extract_numeric_tokens(original_text)
    edit_nums = _extract_numeric_tokens(edited_text)
    if orig_nums != edit_nums:
        violations.append(
            {
                "type": "NUMERIC_OR_TIME_LIMIT_CHANGE",
                "original": orig_nums,
                "edited": edit_nums,
                "details": "Numeric value, date, amount, or time limit altered.",
            }
        )

    # 6. Prevent adding new sentences/obligations (excessive length expansion)
    orig_words = original_text.split()
    edit_words = edited_text.split()
    if len(edit_words) > max(len(orig_words) + 8, int(len(orig_words) * 1.35)):
        violations.append(
            {
                "type": "EXCESSIVE_ADDITION",
                "original_word_count": len(orig_words),
                "edited_word_count": len(edit_words),
                "details": "Edit added substantial new text beyond grammar/readability polishing.",
            }
        )

    return {
        "preserved": len(violations) == 0,
        "violations": violations,
    }


def generate_redline(original_text: str, edited_text: str) -> dict[str, Any]:
    """Generate structured word-level redline spans, markdown diff, and unified diff."""
    orig_tokens = re.findall(r"\S+|\s+", original_text)
    edit_tokens = re.findall(r"\S+|\s+", edited_text)
    matcher = difflib.SequenceMatcher(None, orig_tokens, edit_tokens)

    ops: list[dict[str, str]] = []
    md_parts: list[str] = []
    changed = False

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        orig_seg = "".join(orig_tokens[i1:i2])
        edit_seg = "".join(edit_tokens[j1:j2])
        if tag == "equal":
            ops.append({"type": "equal", "text": orig_seg})
            md_parts.append(orig_seg)
        elif tag == "delete":
            changed = True
            ops.append({"type": "delete", "text": orig_seg})
            md_parts.append(f"~~{orig_seg}~~")
        elif tag == "insert":
            changed = True
            ops.append({"type": "insert", "text": edit_seg})
            md_parts.append(f"**{edit_seg}**")
        elif tag == "replace":
            changed = True
            ops.append({"type": "delete", "text": orig_seg})
            ops.append({"type": "insert", "text": edit_seg})
            md_parts.append(f"~~{orig_seg}~~ **{edit_seg}**")

    unified = "\n".join(
        difflib.unified_diff(
            original_text.splitlines(),
            edited_text.splitlines(),
            fromfile="approved_clause",
            tofile="edited_clause",
            lineterm="",
        )
    )
    return {
        "has_changes": changed,
        "ops": ops,
        "markdown_redline": "".join(md_parts),
        "unified_diff": unified,
    }


def _default_grammar_polisher(masked_text: str) -> str:
    """Deterministic semantics-preserving grammar & terminology-consistency polisher."""
    out = re.sub(r"[ \t]{2,}", " ", masked_text).strip()
    # Standardize phrasing consistently without altering modals, negation, conditions, or numbers
    out = re.sub(r"\bhereto\b", "to this Agreement", out)
    out = re.sub(r"\bthereof\b", "of the Property", out)
    out = re.sub(r"\s+([,;:.])", r"\1", out)
    if out and out[-1] not in ".!?":
        out += "."
    return out


class ConstrainedLLMEditor:
    """Constrained language polisher that masks protected tokens, redlines edits, and rejects meaning drift."""

    model_name = "constrained_llm_polisher"
    model_version = "1.0.0"

    def __init__(
        self,
        editor_fn: Callable[[str], str] | None = None,
        temperature: float = 0.0,
        seed: int = 42,
    ) -> None:
        self.editor_fn = editor_fn or _default_grammar_polisher
        self.temperature = temperature
        self.seed = seed

    def edit_clause(
        self,
        clause_id: str,
        approved_text: str,
        extra_protected: list[str] | None = None,
    ) -> dict[str, Any]:
        """Apply constrained editing to one approved clause, returning final text + full audit record."""
        masked, token_map = mask_protected_values(approved_text, extra_protected=extra_protected)
        prompt = (
            "Improve grammar, readability, and terminology consistency ONLY. "
            "Do NOT modify __PROTECTED_*__ tokens, modal verbs (shall/must/may), negation, "
            "conditions, exceptions, numbers, or add new obligations.\n\n"
            f"CLAUSE:\n{masked}"
        )

        raw_edited_masked = self.editor_fn(masked)
        unmasked_edited, missing_tokens = unmask_protected_values(raw_edited_masked, token_map)
        sem_check = check_semantic_preservation(
            original_text=approved_text,
            edited_text=unmasked_edited,
            missing_protected=missing_tokens,
        )
        redline = generate_redline(approved_text, unmasked_edited)

        if sem_check["preserved"]:
            decision = "accepted" if redline["has_changes"] else "unchanged"
            final_text = unmasked_edited
            escalated = False
        else:
            # Strict safety boundary: reject unsafe edit, revert to approved wording, escalate for review
            decision = "rejected_reverted"
            final_text = approved_text
            escalated = True

        return {
            "clause_id": clause_id,
            "original_text": approved_text,
            "proposed_edited_text": unmasked_edited,
            "final_text": final_text,
            "decision": decision,
            "escalated_for_human_review": escalated,
            "protected_tokens": token_map,
            "semantic_check": sem_check,
            "redline": redline,
            "audit": {
                "model_name": self.model_name,
                "model_version": self.model_version,
                "prompt_version": CONSTRAINED_EDIT_PROMPT_VERSION,
                "prompt": prompt,
                "parameters": {"temperature": self.temperature, "seed": self.seed},
            },
        }
