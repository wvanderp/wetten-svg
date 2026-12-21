"""Match figures with existing Wikimedia Commons files (SPEC §6 step 2). Stub."""

from __future__ import annotations

from .config import Law
from .project import Project


def match_law(project: Project, law: Law) -> None:
    """Search ``law.commons_categories`` and record candidates in ``commons.existing_files``.

    Must refuse to run while the categories are still ``TODO``. Records the license of each
    candidate, because only PD and CC0 files may be imported (SPEC §6 step 3).
    """
    raise NotImplementedError("commons-match (SPEC §6 step 2)")
