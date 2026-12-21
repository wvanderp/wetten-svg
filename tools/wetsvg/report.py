"""Static HTML gallery and diff report (SPEC §7.3). Stub."""

from __future__ import annotations

from pathlib import Path

from .config import Law
from .project import Project


def build_report(project: Project, laws: list[Law]) -> Path:
    """Write the gallery for `laws` to ``reports/`` and return its index page (SPEC §7.3).

    Images are in the order of the law (``legal.sequence``), each with the source, both
    renders, a difference image, scores, lint and review status, and Commons matches.
    """
    raise NotImplementedError("report (SPEC §7.3)")
