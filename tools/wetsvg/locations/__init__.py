"""Location parsers: where an image is in a law, what the law calls it, and its filename tokens.

The default covers the shared annex/article model of SPEC §4.1. A law it cannot describe
gets a subclass in its own module in this package, named in its ``config/laws.json`` entry:

    "location_parser": "wetsvg.locations.my_law:MyLawParser"

No other code has to change.
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Iterator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lxml import etree

_LEVEL = r"(?:0[1-9]|[1-9][0-9])"
_UNIT = re.compile(r"\b[a-z]?m$")


class LocationParser:
    """The shared default. Override only what differs for a law.

    It reads the consolidation XML of the BWB repository, where an image is an
    ``<illustratie>`` and the heading of an annex, section or article is its ``<kop>``.
    """

    loc_pattern = re.compile(r"B[1-9][0-9]*|ART[1-9][0-9]*[a-z]?(?:_[0-9]+[a-z]?)?")
    """Valid ``LOC`` tokens."""

    id_pattern = re.compile(rf"[A-Z]{_LEVEL}(?:_{_LEVEL})*[a-z]?|N(?!000)[0-9]{{3}}")
    """Valid ``ID`` tokens: a padded official ID, or ``N`` + order of appearance."""

    _official_id = re.compile(r"([A-Z])\.?([1-9][0-9]?)((?:[.-]0?[1-9][0-9]?)*)([a-z]?)")
    _id_cell = re.compile(r"((?:[A-Z]\.?)?[1-9][0-9]*(?:[.-][0-9]+)*[a-z]?)\.?")
    """A table cell that holds an official ID and nothing else."""
    _suffix_cell = re.compile(r"[a-z]")
    """A table cell that holds the letter of an ID like ``B.1 | a``."""

    def id_token(self, official_id: str) -> str:
        """The ``ID`` token for an official ID, e.g. ``A.1a`` -> ``A01a``, ``E.5.1`` -> ``E05_01``.

        Raises ValueError for a form that SPEC §4.1 does not define, such as ``7``.
        """
        match = self._official_id.fullmatch(official_id)
        if not match:
            raise ValueError(f"SPEC §4.1 does not define an ID token for {official_id!r}")
        letter, number, levels, suffix = match.groups()
        numbers = [number, *re.findall(r"[0-9]+", levels)]
        return letter + "_".join(f"{int(n):02}" for n in numbers) + suffix

    def parse(self, image: etree._Element) -> dict[str, str | None]:
        """Return the sidecar's ``legal.location`` for an ``<illustratie>``."""
        location: dict[str, str | None] = {}
        for tag in ("artikel", "bijlage"):
            element = next(image.iterancestors(tag), None)
            if element is not None:
                location[tag] = _heading(element, "nr")
        # Outermost first: section, then paragraph.
        divisions = [_heading(d, "label", "nr", "titel") for d in image.iterancestors("divisie")]
        location.update(zip(("section", "paragraph"), reversed(divisions), strict=False))
        lid = next(image.iterancestors("lid"), None)
        if lid is not None:
            location["paragraph"] = lid.findtext("lidnr", "").strip().rstrip(".") or None
        return {key: value for key, value in location.items() if value}

    def loc_token(self, location: dict[str, str | None]) -> str:
        """Return the ``LOC`` token for what `parse` returned. It matches `loc_pattern`."""
        if location.get("bijlage"):
            token = f"B{location['bijlage']}"
        elif location.get("artikel"):
            token = f"ART{location['artikel']}".replace(".", "_")
        else:
            token = ""
        if not self.loc_pattern.fullmatch(token):
            raise ValueError(f"SPEC §4.1 does not define a LOC token for {location}")
        return token

    def official_id(self, image: etree._Element) -> str | None:
        """The ID the law gives the image, as written there, or None.

        In a table that is the first text in the image's row, possibly with a letter in the
        next cell. A letter on its own continues the ID above it. A row without any text
        shows one more image for the row above it. A row directly below a heading row (one
        without images) takes the ID in the last cell of that heading, as in ``Bord |
        Omschrijving | C1``. An ID in its first cell is the title of a group of images.
        """
        row = next(image.iterancestors("row"), None)
        return None if row is None else self._row_id(row)

    def caption(self, image: etree._Element) -> str | None:
        """The law's description of the image, or None.

        That is the nearest text to the left in its table row, else to the right. A row that
        has no description takes it from a text-only row below, or, when the row is entirely
        without text, from the image row above.
        """
        row = next(image.iterancestors("row"), None)
        return None if row is None else self._row_caption(row, image)

    def _own_id(self, row: etree._Element) -> tuple[str | None, str | None, int]:
        """The ID and letter in the row itself, and how many text cells they take up."""
        texts = _texts(row)
        match = self._id_cell.fullmatch(texts[0]) if texts else None
        rest = texts[1:] if match else texts
        letter = rest[0] if rest and self._suffix_cell.fullmatch(rest[0]) else None
        return match and match[1], letter, bool(match) + bool(letter)

    def _row_id(self, row: etree._Element) -> str | None:
        own, letter, _ = self._own_id(row)
        if own:
            return own + (letter or "")
        if letter:
            for above in row.itersiblings("row", preceding=True):
                base = self._own_id(above)[0]
                if base:
                    return base + letter
            return None
        above = _row_above(row)
        if above is None:
            return None
        if not _has_image(above):
            texts = _texts(above)
            match = self._id_cell.fullmatch(texts[-1]) if len(texts) > 1 else None
            return match and match[1]
        return None if _texts(row) else self._row_id(above)

    def _caption_below(self, row: etree._Element, own: str) -> str | None:
        """The text-only row below. Rows ``31a`` and ``31b`` can share the one below ``31b``."""
        for below in row.itersiblings("row"):
            texts = _texts(below)
            if _has_image(below):
                if len(texts) == 1 and self._is_variant(own, texts[0]):
                    continue
                return None
            if texts:
                return texts[0] if len(texts) == 1 else None
        return None

    def _is_variant(self, first: str, second: str) -> bool:
        """Whether two IDs differ only in their letter."""
        match = self._id_cell.fullmatch(second)
        letters = "abcdefghijklmnopqrstuvwxyz"
        return (
            bool(match)
            and first != match[1]
            and first[-1] in letters
            and (first.rstrip(letters) == match[1].rstrip(letters))
        )

    def _row_caption(self, row: etree._Element, image: etree._Element | None) -> str | None:
        skip = self._own_id(row)[2]
        before: list[str] = []
        after: list[str] = []
        side = before
        for cell in row:
            if image is not None and image in cell.iter("illustratie"):
                side = after
            elif text := _text(cell):
                if skip and not _has_image(cell):
                    skip -= 1
                elif not _has_image(cell):
                    side.append(text)
        if before or after:
            return before[-1] if before else after[0]
        if own := self._own_id(row)[0]:
            return self._caption_below(row, own)
        above = _row_above(row)
        if above is None or not _has_image(above):
            return None
        return self._row_caption(above, next(above.iter("illustratie")))


def _text(element: etree._Element) -> str:
    """The text of an element on one line, without footnotes and references to them."""

    def parts(node: etree._Element) -> Iterator[str]:
        yield node.text or ""
        before = node.text or ""
        for child in node:
            if isinstance(child.tag, str) and not _is_footnote(child, before):
                yield from parts(child)
            before = child.tail or ""
            if child.tag == "al":
                yield " "
            yield child.tail or ""

    return " ".join("".join(parts(element)).split())


def _is_footnote(element: etree._Element, before: str) -> bool:
    """A note, or a superscript number that refers to one (but not the 2 of ``m²``)."""
    if element.tag != "sup":
        return element.tag == "noot"
    return (element.text or "").strip().isdigit() and not _UNIT.search(before)


def _heading(element: etree._Element, *tags: str) -> str | None:
    """The given parts of the element's ``<kop>``, or None."""
    parts = (element.find(f"kop/{tag}") for tag in tags)
    return " ".join(text for part in parts if part is not None and (text := _text(part))) or None


def _has_image(element: etree._Element) -> bool:
    return next(element.iter("illustratie"), None) is not None


def _texts(row: etree._Element) -> list[str]:
    """The text of the cells that have text and no image."""
    return [text for cell in row if not _has_image(cell) and (text := _text(cell))]


def _row_above(row: etree._Element) -> etree._Element | None:
    """The nearest row above that is not empty."""
    rows = row.itersiblings("row", preceding=True)
    return next((r for r in rows if _has_image(r) or _texts(r)), None)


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
