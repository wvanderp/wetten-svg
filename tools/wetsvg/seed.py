"""Seed framework: one-shot generators of first drafts (SPEC §6 step 4).

A family is a module ``tools/seed/<family>.py`` with ``seed(project, laws)``. It must write
through `write_seed`, which never overwrites an SVG.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys

from .config import ConfigError, Law
from .naming import FigureName
from .project import Project


def write_seed(project: Project, name: FigureName, svg: str) -> None:
    """Create the SVG for `name` and set ``qa.method`` to ``seeded`` in its sidecar.

    Raises FileExistsError if the SVG exists, and FileNotFoundError if ``wetsvg sync`` has not
    made the sidecar yet. In the sidecar nothing but ``qa.method`` changes.
    """
    sidecar = project.images / f"{name}.json"
    data = json.loads(sidecar.read_bytes())
    data["qa"]["method"] = "seeded"
    # Mode "x" fails if the file exists, without a gap between checking and writing.
    with (project.images / f"{name}.svg").open("x", encoding="utf-8") as file:
        file.write(svg)
    sidecar.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_family(project: Project, family: str, laws: list[Law]) -> None:
    """Load ``project.seeders / f"{family}.py"`` and run it for `laws` (SPEC §6 step 4)."""
    path = project.seeders / f"{family}.py"
    if not re.fullmatch(r"[a-z][a-z0-9_]*", family) or not path.is_file():
        raise ConfigError(f"no seed family {family!r} in {project.seeders} (SPEC §6 step 4)")
    spec = importlib.util.spec_from_file_location(f"wetsvg_seed_{family}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up
    sys.path.insert(0, str(project.seeders))  # families share helper modules
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(project.seeders))
    if not callable(getattr(module, "seed", None)):
        raise ConfigError(f"{path} has no function seed(project, laws)")
    module.seed(project, laws)
