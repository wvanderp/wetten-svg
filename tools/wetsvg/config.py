"""Law registry and per-law config resolution (SPEC §1.2, §5.1, §5.2, §7).

Nothing here knows about a specific law: laws come from ``config/laws.json``, and each
law's palette, grids and budgets are the shared file with ``config/<PREFIX>/<file>``
merged over it.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cache, cached_property
from pathlib import Path
from typing import Any

from .locations import LocationParser, load_location_parser

TODO = "TODO"
"""Marks a config value that has not been decided yet."""

PREFIX_RE = re.compile(r"[A-Z0-9]+")
BWB_ID_RE = re.compile(r"BWB[A-Z][0-9]{7}")
HEX_RE = re.compile(r"#[0-9a-f]{6}")
KEBAB_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


class ConfigError(Exception):
    """The configuration is missing, malformed or does not know the requested law."""


@dataclass(frozen=True)
class Law:
    """One entry of ``config/laws.json``."""

    prefix: str
    name: str
    bwb_id: str
    baseline_date: date
    url: str
    commons_categories: tuple[str, ...]
    license_template: str
    location_parser: str | None = None
    """``module:Class`` of a plugin, or None for the shared default."""

    @classmethod
    def from_entry(cls, entry: dict[str, Any]) -> Law:
        entry = {k: v for k, v in entry.items() if k != "$comment"}
        label = entry.get("prefix", "?")
        try:
            law = cls(
                **{
                    **entry,
                    "baseline_date": date.fromisoformat(entry["baseline_date"]),
                    "commons_categories": tuple(entry["commons_categories"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigError(f"laws.json, entry {label}: {exc}") from exc
        if not PREFIX_RE.fullmatch(law.prefix):
            raise ConfigError(f"laws.json: prefix {law.prefix!r} must be uppercase letters/digits")
        if not BWB_ID_RE.fullmatch(law.bwb_id):
            raise ConfigError(f"laws.json, entry {label}: invalid BWB ID {law.bwb_id!r}")
        return law


@dataclass(frozen=True)
class LawConfig:
    """The palette, grids and budgets that apply to one law, after overrides."""

    law: Law
    palette: dict[str, Any]
    grids: dict[str, Any]
    budgets: dict[str, Any]

    @cached_property
    def colors(self) -> dict[str, str]:
        """Palette name -> hex, without the colors that are still TODO."""
        result = {}
        for name, entry in self.palette["colors"].items():
            if not KEBAB_RE.fullmatch(name):
                raise ConfigError(f"palette for {self.law.prefix}: {name!r} is not kebab-case")
            hex_value = entry.get("hex", TODO)
            if hex_value == TODO:
                continue
            if not HEX_RE.fullmatch(hex_value):
                raise ConfigError(
                    f"palette for {self.law.prefix}: {name} has {hex_value!r}, "
                    "expected lowercase #rrggbb"
                )
            result[name] = hex_value
        return result

    @property
    def undecided_colors(self) -> list[str]:
        return [name for name in self.palette["colors"] if name not in self.colors]

    @property
    def coordinate_step(self) -> Decimal:
        return Decimal(str(self.grids["coordinate_step"]))

    @property
    def undecided_classes(self) -> list[str]:
        return [n for n, c in self.grids["classes"].items() if c.get("viewBox", TODO) == TODO]

    def classes_for_viewbox(self, viewbox: str) -> dict[str, dict[str, Any]]:
        """The image classes whose fixed viewBox is `viewbox`."""
        return {n: c for n, c in self.grids["classes"].items() if c.get("viewBox") == viewbox}


def merge(base: Any, override: Any) -> Any:
    """Merge `override` over `base` as a JSON merge patch (RFC 7396).

    Objects merge key by key, anything else is replaced, and null removes a key.
    """
    if not isinstance(override, dict):
        return override
    result = dict(base) if isinstance(base, dict) else {}
    for key, value in override.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = merge(result.get(key), value)
    return result


def _read_object(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a JSON object")
    data.pop("$comment", None)
    return data


class Registry:
    """The laws in ``config/laws.json``, and the config that applies to each."""

    def __init__(self, config_dir: Path) -> None:
        self.config_dir = config_dir
        entries = _read_object(config_dir / "laws.json").get("laws")
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            raise ConfigError('laws.json: expected a "laws" list of objects')
        self._laws: dict[str, Law] = {}
        for entry in entries:
            law = Law.from_entry(entry)
            if law.prefix in self._laws:
                raise ConfigError(f"laws.json: duplicate prefix {law.prefix}")
            self._laws[law.prefix] = law
        self.config = cache(self._resolve)
        self.location_parser = cache(self._load_parser)

    def __iter__(self) -> Iterator[Law]:
        return iter(self._laws.values())

    def __contains__(self, prefix: object) -> bool:
        return prefix in self._laws

    def __getitem__(self, prefix: str) -> Law:
        try:
            return self._laws[prefix]
        except KeyError:
            known = ", ".join(self._laws)
            raise ConfigError(f"unknown law {prefix!r} (config/laws.json has: {known})") from None

    def select(self, prefix: str | None) -> list[Law]:
        """The law with this prefix, or all laws when it is None (the ``--law`` option)."""
        return list(self) if prefix is None else [self[prefix]]

    def _resolve(self, prefix: str) -> LawConfig:
        """Implementation of ``registry.config(prefix)``."""
        law = self[prefix]
        resolved = {}
        for name, key in (("palette", "colors"), ("grids", "classes"), ("budgets", "classes")):
            data = _read_object(self.config_dir / f"{name}.json")
            override = self.config_dir / prefix / f"{name}.json"
            if override.exists():
                data = merge(data, _read_object(override))
            entries = data.get(key)
            if not isinstance(entries, dict) or not all(
                isinstance(e, dict) for e in entries.values()
            ):
                raise ConfigError(f'{name}.json for {prefix}: "{key}" must map names to objects')
            resolved[name] = data
        if "coordinate_step" not in resolved["grids"]:
            raise ConfigError(f'grids.json for {prefix}: missing "coordinate_step"')
        return LawConfig(law=law, **resolved)

    def _load_parser(self, prefix: str) -> LocationParser:
        """Implementation of ``registry.location_parser(prefix)``."""
        try:
            return load_location_parser(self[prefix].location_parser)
        except (ImportError, AttributeError, TypeError, ValueError) as exc:
            raise ConfigError(f"location parser for {prefix}: {exc}") from exc
