"""JSON Schema validation helpers for ClauseCraft-MY interfaces."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from src.common.constants import SCHEMAS_DIR


@lru_cache(maxsize=16)
def load_schema(schema_name: str) -> dict[str, Any]:
    path = SCHEMAS_DIR / schema_name
    if not path.exists():
        raise FileNotFoundError(f"Schema not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_against_schema(instance: dict[str, Any], schema_name: str) -> list[str]:
    """Return a list of human-readable validation errors (empty if valid)."""
    schema = load_schema(schema_name)
    validator = Draft202012Validator(schema)
    errors = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.path)):
        path = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{path}: {err.message}")
    return errors


def assert_valid_schema(instance: dict[str, Any], schema_name: str) -> None:
    errors = validate_against_schema(instance, schema_name)
    if errors:
        joined = "\n  - ".join(errors)
        raise ValueError(f"Schema validation failed for {schema_name}:\n  - {joined}")
