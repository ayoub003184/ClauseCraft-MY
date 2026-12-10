"""Baseline 2: Prompt-Only LLM Generator (Member 2).

Constructs a reproducible prompt from the exact same structured term sheet.
Supports:
- External OpenAI-compatible HTTP endpoint via environment variable ``CLAUSECRAFT_LLM_API_KEY``
  (NEVER hardcodes or commits keys; never sends private contracts without explicit opt-in).
- Deterministic offline prompt-only simulation mode (``mode="offline_reproducible"``) for
  controlled benchmarking and CI tests, modelling well-documented prompt-only failure modes
  (no approved clause provenance, occasional value drift, omitted dependency clauses, or
  conflicting boilerplate) with a fixed seed.
"""

from __future__ import annotations

import json
import os
import random
from typing import Any

from src.rules.rule_engine import build_variable_map
from src.rules.term_sheet import validate_term_sheet


PROMPT_TEMPLATE_VERSION = "prompt-only-v1.0"

SYSTEM_PROMPT = (
    "You are drafting a Malaysian residential tenancy agreement from the supplied JSON term sheet. "
    "Write a complete tenancy agreement covering term, rent, deposits, repairs, restrictions, "
    "termination, and governing law."
)


def build_prompt(term_sheet: dict[str, Any]) -> dict[str, str]:
    return {
        "prompt_version": PROMPT_TEMPLATE_VERSION,
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": (
            "Generate a Malaysian residential tenancy agreement in plain text matching these terms:\n"
            + json.dumps(term_sheet, indent=2, sort_keys=True)
        ),
    }


class PromptOnlyLLMGenerator:
    """Reproducible prompt-only LLM baseline generator."""

    model_name = "prompt_only_llm_baseline"
    model_version = "1.0.0"

    def __init__(
        self,
        llm_model: str = "gpt-4o-mini-simulated",
        temperature: float = 0.7,
        seed: int = 42,
        mode: str = "offline_reproducible",
    ) -> None:
        self.llm_model = llm_model
        self.temperature = temperature
        self.seed = seed
        self.mode = mode

    def _call_external_llm(self, prompt: dict[str, str]) -> str:
        """Optional external LLM hook (requires explicit env key + CLAUSECRAFT_ALLOW_EXTERNAL_LLM=1)."""
        api_key = os.environ.get("CLAUSECRAFT_LLM_API_KEY")
        allow_ext = os.environ.get("CLAUSECRAFT_ALLOW_EXTERNAL_LLM") == "1"
        base_url = os.environ.get("CLAUSECRAFT_LLM_BASE_URL", "https://api.openai.com/v1/chat/completions")
        if not (api_key and allow_ext):
            raise RuntimeError(
                "External LLM disabled. Set CLAUSECRAFT_ALLOW_EXTERNAL_LLM=1 and CLAUSECRAFT_LLM_API_KEY "
                "or use mode='offline_reproducible'."
            )
        import httpx

        resp = httpx.post(
            base_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": self.llm_model,
                "temperature": self.temperature,
                "seed": self.seed,
                "messages": [
                    {"role": "system", "content": prompt["system_prompt"]},
                    {"role": "user", "content": prompt["user_prompt"]},
                ],
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _simulate_unconstrained_llm(self, ts: dict[str, Any], variables: dict[str, str]) -> str:
        """Deterministic offline baseline representing unconstrained prompt-only LLM output."""
        rng = random.Random(f"{self.seed}:{ts.get('landlord')}:{ts.get('monthly_rent')}:{ts.get('start_date')}")
        # Unconstrained prompt-only LLMs often:
        # 1. Lack approved clause provenance
        # 2. Occasionally round/drift a deposit or notice period, omit deposit return deadline,
        #    leave a placeholder like [BANK_ACCOUNT], or insert contradictory lock-in + break boilerplate
        rent_str = variables["MONTHLY_RENT_FMT"]
        dep_val = float(ts["security_deposit"])
        if rng.random() < 0.25 and dep_val > 0:
            # Occasional LLM arithmetic/value drift (e.g. defaulting to 2x rent instead of custom deposit)
            dep_str = f"RM{float(ts['monthly_rent']) * 2:,.2f}"
        else:
            dep_str = variables["SECURITY_DEPOSIT_FMT"]

        include_conflict = (ts.get("early_termination") is False) or (rng.random() < 0.20)
        include_placeholder = rng.random() < 0.30

        lines = [
            "RESIDENTIAL TENANCY AGREEMENT",
            "",
            f"This Tenancy Agreement is made on {variables['EFFECTIVE_DATE']} between {variables['LANDLORD']} "
            f"(the \"Landlord\") and {variables['TENANT']} (the \"Tenant\") for {variables['PROPERTY']}.",
            "",
            "1. TERM AND RENT",
            f"1.1 The tenancy is for {variables['DURATION_MONTHS']} months starting on {variables['START_DATE']} and ending on {variables['END_DATE']}.",
            f"1.2 The Tenant shall pay monthly rent of {rent_str} on the {variables['PAYMENT_DAY_ORD']} day of each month"
            + (" to account {LANDLORD_BANK_ACCOUNT}." if include_placeholder else "."),
            "",
            "2. DEPOSITS",
            f"2.1 The Tenant shall pay a security deposit of {dep_str} and a utility deposit of {variables['UTILITY_DEPOSIT_FMT']}.",
            "",
            "3. REPAIRS AND UTILITIES",
            "3.1 The Landlord handles structural repairs and the Tenant pays utilities and minor upkeep.",
            "",
            "4. TERMINATION",
        ]
        if include_conflict:
            lines.append("4.1 The Tenant shall not terminate this Agreement early during the fixed term.")
            lines.append(f"4.2 Either party may terminate this Agreement early by giving {variables['NOTICE_DAYS']} days written notice.")
        else:
            lines.append(f"4.1 Either party may terminate this Agreement early by giving {variables['NOTICE_DAYS']} days written notice.")

        if ts.get("furnished"):
            # Prompt-only LLM often references a Schedule without attaching it
            lines.extend(["", "5. INVENTORY", "5.1 All furnishings are listed in the Second Schedule."])

        lines.extend(
            [
                "",
                "6. GOVERNING LAW",
                "6.1 Governed by the laws of Malaysia.",
                "",
                f"Signed by {variables['LANDLORD']} and {variables['TENANT']}.",
            ]
        )
        return "\n".join(lines)

    def generate(self, term_sheet: dict[str, Any]) -> dict[str, Any]:
        val = validate_term_sheet(term_sheet)
        ts = val.normalized_term_sheet
        variables = build_variable_map(ts)
        prompt = build_prompt(ts)

        if self.mode == "external":
            draft = self._call_external_llm(prompt)
        else:
            draft = self._simulate_unconstrained_llm(ts, variables)

        return {
            "generator_name": self.model_name,
            "generator_version": self.model_version,
            "llm_model": self.llm_model,
            "prompt": prompt,
            "parameters": {"temperature": self.temperature, "seed": self.seed, "mode": self.mode},
            "term_sheet": ts,
            "selected_clauses": [],  # Prompt-only generation has zero approved clause provenance
            "draft_text": draft,
        }
