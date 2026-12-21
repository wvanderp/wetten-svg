"""Seed framework: one-shot generators of first drafts (SPEC §6 step 4).

A family is a module ``tools/seed/<family>.py`` with ``seed(project, laws)``. It must write
through `write_seed`, which never overwrites an SVG. Finding and running families is a stub.
"""

from __future__ import annotations

import json

from .config import Law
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
    raise NotImplementedError("seed (SPEC §6 step 4)")
