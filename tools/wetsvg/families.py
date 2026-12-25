"""Families: drawings that share a design element (SPEC §4.4).

``config/families.json`` describes the element once. The sidecar of every member names the family
in ``relations.families``, with the hash of the drawing when the family was last confirmed. A member
with another hash changed since, so the shared element may have to change in the others as well.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import KEBAB_RE, ConfigError
from .project import Project
from .score import drawing_hash
from .sidecar import write_sidecar


def load(project: Project) -> dict[str, str]:
    """Family name -> description of the shared element. Empty without a families.json."""
    path = project.root / "config" / "families.json"
    if not path.exists():
        return {}
    try:
        families = json.loads(path.read_bytes())["families"]
        described = {name: entry["element"] for name, entry in families.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ConfigError(f"families.json: every family needs an element: {exc!r}") from exc
    for name, element in described.items():
        if not KEBAB_RE.fullmatch(name):
            raise ConfigError(f"families.json: {name!r} is not kebab-case")
        if not isinstance(element, str) or not element.strip():
            raise ConfigError(f"families.json: {name} does not describe its element")
    return described


def entries(sidecar: dict[str, Any]) -> list[dict[str, str]]:
    return sidecar["relations"].get("families", [])


def changed(svg: Path, sidecar: dict[str, Any]) -> list[str]:
    """The families of this drawing that were not confirmed since it last changed."""
    if not entries(sidecar) or not svg.is_file():
        return []
    current = drawing_hash(svg)
    return [entry["name"] for entry in entries(sidecar) if entry.get("svg_sha256") != current]


def members(project: Project, prefix: str | None = None) -> dict[str, dict[Path, bool]]:
    """Family name -> its drawings (of one law), and whether each changed since the confirmation."""
    found: dict[str, dict[Path, bool]] = {name: {} for name in load(project)}
    for path in sorted(project.images.glob(f"{prefix}-*.json" if prefix else "*.json")):
        sidecar = json.loads(path.read_bytes())
        svg = path.with_suffix(".svg")
        pending = changed(svg, sidecar)
        for entry in entries(sidecar):
            found.setdefault(entry["name"], {})[svg] = entry["name"] in pending
    return found


def confirm(name: str, drawings: list[Path]) -> None:
    """Record that the shared element is the same in these members, as they are now."""
    for svg in drawings:
        if not svg.is_file():
            continue  # not drawn yet
        path = svg.with_suffix(".json")
        sidecar = json.loads(path.read_bytes())
        for entry in entries(sidecar):
            if entry["name"] == name:
                entry["svg_sha256"] = drawing_hash(svg)
        write_sidecar(path, sidecar)
