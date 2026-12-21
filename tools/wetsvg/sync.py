"""Follow the latest consolidation of a law (SPEC §6 step 1, §8). Stub."""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import Law
from .project import Project


@dataclass
class SyncResult:
    """Basenames affected by one sync, for the PR description."""

    law: Law
    new: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


def sync_law(project: Project, law: Law) -> SyncResult:
    """Fetch the latest consolidation of `law` and update sources/, its manifest and sidecars.

    - Find every ``<img>``; location and filename tokens come from
      ``project.registry.location_parser(law.prefix)``.
    - Store each raster once by hash in ``sources/<PREFIX>/`` and record all appearances.
    - New image: write a draft sidecar. Changed hash: set ``qa.review_status`` to ``stale``.
      Unchanged: only update ``legal.version_date``. Removed: set ``legal.removed_in``.
    - Never delete or touch an SVG.
    """
    raise NotImplementedError("sync (SPEC §6 step 1, §8)")
