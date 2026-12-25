"""Sidecar loading and validation (SPEC §4.2)."""

from __future__ import annotations

import json
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .config import Law


@cache
def _validator(schema_path: Path) -> Draft202012Validator:
    schema = json.loads(schema_path.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def schema_errors(data: Any, schema_path: Path) -> list[str]:
    """Validate against the JSON Schema. Returns messages, empty when valid."""
    errors = sorted(_validator(schema_path).iter_errors(data), key=lambda e: e.json_path)
    return [f"{e.json_path}: {e.message}" for e in errors]


def record(sidecar: dict[str, Any], name: str, result: dict[str, Any]) -> bool:
    """Set a dated result in ``qa``. False if it is the same as before: the date then stays."""
    last = dict(sidecar["qa"].get(name) or {})
    last.pop("date", None)
    if last == result:
        return False
    sidecar["qa"][name] = {**result, "date": date.today().isoformat()}
    return True


def write_sidecar(path: Path, sidecar: dict[str, Any]) -> None:
    path.write_text(json.dumps(sidecar, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def law_errors(data: dict[str, Any], law: Law) -> list[str]:
    """Check that a schema-valid sidecar belongs to the law in its filename."""
    errors = []
    legal = data["legal"]
    if legal["law"] != law.prefix:
        errors.append(f"$.legal.law: {legal['law']!r} does not match the filename ({law.prefix})")
    if legal["bwb_id"] != law.bwb_id:
        errors.append(f"$.legal.bwb_id: {legal['bwb_id']!r} is not {law.prefix} ({law.bwb_id})")
    if not data["source"]["sources_path"].startswith(f"sources/{law.prefix}/"):
        errors.append(f"$.source.sources_path: not in sources/{law.prefix}/")
    return errors
