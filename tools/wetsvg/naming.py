"""The filename grammar ``<LAW>-<LOC>-<ID>[-<PART>]`` (SPEC §4.1)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .config import Registry

_CHARSET = re.compile(r"[A-Za-z0-9_-]+")
_PART = re.compile(r"[1-9][0-9]*")


class InvalidName(ValueError):
    """A basename does not follow the filename grammar."""


@dataclass(frozen=True)
class FigureName:
    law: str
    loc: str
    id: str
    part: int | None = None

    def __str__(self) -> str:
        base = f"{self.law}-{self.loc}-{self.id}"
        return base if self.part is None else f"{base}-{self.part}"


def parse_name(basename: str, registry: Registry) -> FigureName:
    """Parse and validate a basename without extension.

    Which prefixes exist comes from the registry, and which LOC and ID tokens are valid
    from the law's location parser.
    """
    if not _CHARSET.fullmatch(basename):
        raise InvalidName(f"{basename!r}: only ASCII letters, digits, '_' and '-' are allowed")
    tokens = basename.split("-")
    if len(tokens) not in (3, 4):
        raise InvalidName(f"{basename!r}: expected <LAW>-<LOC>-<ID>[-<PART>]")
    law, loc, figure_id, *rest = tokens
    if law not in registry:
        raise InvalidName(f"{basename!r}: law {law!r} is not in config/laws.json")
    parser = registry.location_parser(law)
    if not parser.loc_pattern.fullmatch(loc):
        raise InvalidName(f"{basename!r}: invalid location {loc!r}")
    if not parser.id_pattern.fullmatch(figure_id):
        raise InvalidName(f"{basename!r}: invalid figure ID {figure_id!r}")
    if rest and not _PART.fullmatch(rest[0]):
        raise InvalidName(f"{basename!r}: invalid part {rest[0]!r}")
    return FigureName(law, loc, figure_id, int(rest[0]) if rest else None)
