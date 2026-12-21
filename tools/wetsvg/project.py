"""Paths in a project checkout (SPEC §4)."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

from .config import ConfigError, Registry


class Project:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.images = root / "images"
        self.sources = root / "sources"
        self.reports = root / "reports"
        self.seeders = root / "tools" / "seed"
        self.sidecar_schema = root / "schema" / "sidecar.schema.json"

    @classmethod
    def find(cls, start: Path) -> Project:
        """The project that contains `start`: the nearest parent with config/laws.json."""
        start = start.resolve()
        for directory in (start, *start.parents):
            if (directory / "config" / "laws.json").is_file():
                return cls(directory)
        raise ConfigError(f"no config/laws.json in {start} or its parents; use --root")

    @cached_property
    def registry(self) -> Registry:
        return Registry(self.root / "config")
