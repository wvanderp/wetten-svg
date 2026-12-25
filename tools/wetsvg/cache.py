"""The lint results of drawings that did not change since the last run.

Comparing a drawing with its raster takes much longer than reading both. A result is stored under a
hash of everything that it depends on: the drawing, its sidecar and raster, the config, this package
and the libraries. So a result is never out of date, and there is nothing to clear by hand.

The files are in the folder for temporary files, not in the project: they are of no use to others.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import tempfile
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict
from functools import cached_property
from importlib.metadata import version
from pathlib import Path

from .lint import Issue
from .project import Project

LIBRARIES = ("lxml", "numpy", "pillow", "resvg-py", "scipy")


class LintCache:
    def __init__(self, project: Project, directory: Path | None = None) -> None:
        self.project = project
        self.directory = directory or Path(tempfile.gettempdir()) / "wetsvg-lint"

    def lint(
        self, files: list[Path], run: Callable[[list[Path], Project], list[list[Issue]]]
    ) -> list[list[Issue]]:
        """The issues of every file; `run` finds those of the files that are not stored yet."""
        keys = {file: key for file in files if (key := self._key(file))}
        found = {file: issues for file, key in keys.items() if (issues := self._load(file, key))}
        found = {file: issues[0] for file, issues in found.items()}
        missing = [file for file in files if file not in found]
        for file, issues in zip(missing, run(missing, self.project), strict=True):
            found[file] = issues
            # A file that was saved during the run may have been read before or after that.
            if file in keys and self._key(file) == keys[file]:
                self._store(keys[file], issues)
        return [found[file] for file in files]

    @cached_property
    def _tool(self) -> bytes:
        """A hash of what the results of all drawings depend on."""
        digest = hashlib.sha256(platform.python_version().encode())
        for library in LIBRARIES:
            digest.update(f"{library} {version(library)}\n".encode())
        package = Path(__file__).parent
        config = self.project.root / "config"
        for folder, pattern in ((package, "*.py"), (config, "*.json")):
            for path in sorted(folder.rglob(pattern)):
                digest.update(f"{path.relative_to(folder).as_posix()}\n".encode())
                digest.update(hashlib.sha256(path.read_bytes()).digest())
        return digest.digest()

    def _key(self, file: Path) -> str | None:
        """None for what is not a complete drawing: those are quick to lint."""
        if file.suffix != ".svg":
            return None
        try:
            sidecar = json.loads(file.with_suffix(".json").read_bytes())
            source = self.project.root / sidecar["source"]["sources_path"]
            # The linter writes these itself, and no result depends on them.
            for name in ("last_lint", "last_score"):
                sidecar["qa"].pop(name, None)
            parts = [self._tool, file.name.encode(), file.read_bytes()]
            parts.append(json.dumps(sidecar).encode())
            parts.append(source.read_bytes())
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        return hashlib.sha256(b"".join(hashlib.sha256(part).digest() for part in parts)).hexdigest()

    def _load(self, file: Path, key: str) -> tuple[list[Issue]] | None:
        """The stored issues, in a tuple because there can be none of them."""
        try:
            stored = json.loads((self.directory / f"{key}.json").read_bytes())
            return ([Issue(path=file, **issue) for issue in stored],)
        except (OSError, ValueError, TypeError):
            return None

    def _store(self, key: str, issues: list[Issue]) -> None:
        stored = [{k: v for k, v in asdict(issue).items() if k != "path"} for issue in issues]
        # Without a cache everything still works, only slower.
        with suppress(OSError):
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / f"{key}.json"
            temporary = path.with_suffix(f".{os.getpid()}")
            temporary.write_text(json.dumps(stored), encoding="utf-8")
            temporary.replace(path)
