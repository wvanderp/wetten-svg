import shutil
from pathlib import Path

import pytest

from wetsvg.project import Project

REPO = Path(__file__).parents[1]


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """A writable copy of the fixture project, with the real sidecar schema."""
    root = tmp_path / "project"
    shutil.copytree(REPO / "tests" / "fixtures" / "project", root)
    shutil.copytree(REPO / "schema", root / "schema")
    return Project(root)


@pytest.fixture
def repo() -> Project:
    """This repository itself, with the real config."""
    return Project(REPO)
