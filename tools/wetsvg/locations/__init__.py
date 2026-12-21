"""Location parsers: where an image is in a law, and how that becomes a filename token.

The default covers the shared annex/article model of SPEC §4.1. A law it cannot describe
gets a subclass in its own module in this package, named in its ``config/laws.json`` entry:

    "location_parser": "wetsvg.locations.my_law:MyLawParser"

No other code has to change.
"""

from __future__ import annotations

import importlib
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lxml import etree


class LocationParser:
    """The shared default. Override only what differs for a law."""

    loc_pattern = re.compile(r"B[1-9][0-9]*|ART[1-9][0-9]*_[1-9][0-9]*")
    """Valid ``LOC`` tokens."""

    id_pattern = re.compile(r"[A-Z](?:0[1-9]|[1-9][0-9])[a-z]?|N(?!000)[0-9]{3}")
    """Valid ``ID`` tokens: a padded official ID, or ``N`` + order of appearance."""

    _official_id = re.compile(r"([A-Z])\.?([1-9][0-9]?)([a-z]?)")

    def id_token(self, official_id: str) -> str:
        """The ``ID`` token for an official ID, e.g. ``A.1a`` -> ``A01a``.

        Raises ValueError for a form that SPEC §4.1 does not define, such as ``E.5.1``.
        """
        match = self._official_id.fullmatch(official_id)
        if not match:
            raise ValueError(f"SPEC §4.1 does not define an ID token for {official_id!r}")
        letter, number, suffix = match.groups()
        return f"{letter}{int(number):02}{suffix}"

    def parse(self, image: etree._Element) -> dict[str, str | None]:
        """Return the sidecar's ``legal.location`` for an ``<img>`` in the law's page.

        Stub: needs the structure of the wetten.overheid.nl pages (SPEC §6 step 1).
        """
        raise NotImplementedError("reading locations from a law (SPEC §6 step 1)")

    def loc_token(self, location: dict[str, str | None]) -> str:
        """Return the ``LOC`` token for what `parse` returned.

        The result must match `loc_pattern`. Stub, together with `parse`.
        """
        raise NotImplementedError("turning a location into a LOC token (SPEC §4.1)")


def load_location_parser(spec: str | None) -> LocationParser:
    """Instantiate the parser named ``module:Class``, or the default for None."""
    if spec is None:
        return LocationParser()
    module, _, name = spec.partition(":")
    if not name:
        raise ValueError(f"{spec!r} is not of the form 'module:Class'")
    parser = getattr(importlib.import_module(module), name)()
    if not isinstance(parser, LocationParser):
        raise TypeError(f"{spec} is not a LocationParser")
    return parser
