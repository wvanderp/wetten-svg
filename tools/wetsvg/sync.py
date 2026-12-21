"""Follow the latest consolidation of a law (SPEC §6 step 1, §8)."""

from __future__ import annotations

import hashlib
import io
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image

from .bwb import Consolidation, Fetch, SourceError, http_fetch, latest_consolidation, parse_xml
from .config import TODO, ConfigError, Law
from .locations import LocationParser
from .naming import FigureName, parse_name
from .project import Project

HASH_PREFIX = 12
DOWNLOADS = 4
"""How many images are downloaded at the same time."""

_FILENAME = re.compile(r"[A-Za-z0-9_-]+\.([A-Za-z0-9]+)")


@dataclass
class SyncResult:
    """Basenames affected by one sync, for the PR description."""

    law: Law
    version_date: str
    new: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Appearance:
    """One place in the law that shows an image."""

    url: str
    sequence: int
    """Order in the whole document."""
    loc: str
    loc_sequence: int
    """Order within `loc`."""
    location: dict[str, str | None]
    official_id: str | None
    caption: str | None


@dataclass
class Figure:
    """One raster and every place it appears in, in the order of the law."""

    sha256: str
    path: str
    """Relative to the project root."""
    size: dict[str, int]
    appearances: list[Appearance]

    @property
    def main(self) -> Appearance:
        return self.appearances[0]


@dataclass
class Sidecar:
    path: Path
    data: dict[str, Any]
    before: str = ""

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def sha256(self) -> str:
        return self.data["source"]["sha256"]

    def save(self) -> None:
        """Write the file, but only if the data changed."""
        text = _dump(self.data)
        if text != self.before:
            self.path.write_text(text, encoding="utf-8")


def sync_law(
    project: Project, law: Law, fetch: Fetch | None = None, today: date | None = None
) -> SyncResult:
    """Fetch the latest consolidation of `law` and update sources/, its manifest and sidecars.

    - Each raster is stored once by hash in ``sources/<PREFIX>/``, with all its appearances.
    - New image: write a draft sidecar. Changed hash: set ``qa.review_status`` to ``stale``.
      Unchanged: only refresh the version and the place in the law. Removed: set
      ``legal.removed_in``.
    - Never delete or touch an SVG.

    Everything is downloaded before the first file is written, so a failed download changes
    nothing. A second run on the same consolidation changes nothing either.
    """
    fetch = fetch or http_fetch()
    today = today or date.today()
    parser = project.registry.location_parser(law.prefix)
    version = latest_consolidation(law.bwb_id, fetch, today)
    text = parse_xml(fetch(version.xml_url), version.xml_url)
    appearances = _appearances(text, version, parser)
    if not appearances:
        raise SourceError(f"{version.xml_url} has no images")

    manifest_path = project.sources / law.prefix / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes()) if manifest_path.exists() else {}
    rasters = _rasters(project, manifest, (a.url for a in appearances), fetch)
    figures = _figures(law, appearances, rasters)
    sidecars = _load_sidecars(project, law)
    result = _update_sidecars(project, law, version.date, figures, sidecars, today)

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    for url, raster in rasters.items():
        path = project.root / _source_path(law, url, _sha256(raster))
        if not path.exists() or path.read_bytes() != raster:
            path.write_bytes(raster)
    for sidecar in sidecars:
        sidecar.save()
    # Last, because it says that the files above are there.
    manifest_path.write_text(
        _dump(_manifest(law, version.date, figures, manifest)), encoding="utf-8"
    )
    return result


def _dump(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _source_path(law: Law, url: str, sha256: str) -> str:
    suffix = url.rpartition(".")[2].lower()
    return f"sources/{law.prefix}/{sha256[:HASH_PREFIX]}.{suffix}"


def _appearances(
    text: etree._Element, version: Consolidation, parser: LocationParser
) -> list[Appearance]:
    result = []
    counts: dict[str, int] = defaultdict(int)
    for sequence, image in enumerate(text.iter("illustratie"), 1):
        name = image.get("naam", "")
        if not _FILENAME.fullmatch(name):
            raise SourceError(f"{version.xml_url}: image {sequence} has the name {name!r}")
        location = parser.parse(image)
        try:
            loc = parser.loc_token(location)
        except ValueError as exc:
            raise ConfigError(f"{version.bwb_id}, image {name}: {exc}") from exc
        counts[loc] += 1
        result.append(
            Appearance(
                url=version.file_url(name),
                sequence=sequence,
                loc=loc,
                loc_sequence=counts[loc],
                location=location,
                official_id=parser.official_id(image),
                caption=parser.caption(image),
            )
        )
    return result


def _rasters(
    project: Project, manifest: dict[str, Any], urls: Iterable[str], fetch: Fetch
) -> dict[str, bytes]:
    """The image at each URL, from sources/ when an earlier sync got it from the same URL."""
    known = {
        appearance["url"]: (project.root / image["path"], sha256)
        for sha256, image in manifest.get("images", {}).items()
        for appearance in image["appearances"]
    }

    def get(url: str) -> bytes:
        if url in known:
            path, sha256 = known[url]
            if path.exists() and _sha256(data := path.read_bytes()) == sha256:
                return data
        return fetch(url)

    unique = list(dict.fromkeys(urls))
    with ThreadPoolExecutor(DOWNLOADS) as pool:
        return dict(zip(unique, pool.map(get, unique), strict=True))


def _figures(
    law: Law, appearances: list[Appearance], rasters: dict[str, bytes]
) -> dict[str, Figure]:
    figures: dict[str, Figure] = {}
    for appearance in appearances:
        raster = rasters[appearance.url]
        sha256 = _sha256(raster)
        if sha256 in figures:
            figures[sha256].appearances.append(appearance)
            continue
        try:
            with Image.open(io.BytesIO(raster)) as image:
                width, height = image.size
                image.verify()
        except (OSError, SyntaxError, ValueError) as exc:
            raise SourceError(f"{appearance.url} is not a valid image: {exc}") from exc
        path = _source_path(law, appearance.url, sha256)
        if any(f.path == path for f in figures.values()):
            raise SourceError(f"two images have the same hash prefix: {path}")
        figures[sha256] = Figure(sha256, path, {"width": width, "height": height}, [appearance])
    return figures


def _load_sidecars(project: Project, law: Law) -> list[Sidecar]:
    result = []
    for path in sorted(project.images.glob(f"{law.prefix}-*.json")):
        text = path.read_text(encoding="utf-8")
        try:
            data = json.loads(text)
            data["source"]["sha256"], data["legal"]["location"], data["qa"]  # noqa: B018
        except (ValueError, KeyError, TypeError) as exc:
            raise ConfigError(f"{path} is not a valid sidecar; run wetsvg lint") from exc
        result.append(Sidecar(path, data, text))
    return result


def _update_sidecars(
    project: Project,
    law: Law,
    version_date: str,
    figures: dict[str, Figure],
    sidecars: list[Sidecar],
    today: date,
) -> SyncResult:
    """Bring `sidecars` up to date with `figures` and append those for new images."""
    parser = project.registry.location_parser(law.prefix)
    result = SyncResult(law, version_date)
    gone: dict[str, list[Sidecar]] = defaultdict(list)
    known = set()
    for sidecar in sidecars:
        if sidecar.sha256 in figures:
            known.add(sidecar.sha256)
            _refresh(sidecar, figures[sidecar.sha256], version_date)
        elif not sidecar.data["legal"].get("removed_in"):
            gone[sidecar.sha256].append(sidecar)

    fresh = [figure for sha256, figure in figures.items() if sha256 not in known]
    replaced = _match_changed(gone, fresh, parser)
    for sha256, group in gone.items():
        figure = replaced.get(sha256)
        for sidecar in group:
            sidecar.data["qa"]["updated"] = today.isoformat()
            if figure is None:
                sidecar.data["legal"]["removed_in"] = version_date
                result.removed.append(sidecar.name)
            else:
                sidecar.data["source"].update(_source(figure))
                sidecar.data["qa"]["review_status"] = "stale"
                _refresh(sidecar, figure, version_date)
                result.changed.append(sidecar.name)

    changed = {figure.sha256 for figure in replaced.values()}
    fresh = [figure for figure in fresh if figure.sha256 not in changed]
    names = {sidecar.name for sidecar in sidecars}
    names |= {path.stem for path in project.images.glob(f"{law.prefix}-*.svg")}
    for figure, name in _new_names(project, law, parser, fresh, names):
        data = _draft(law, figure, version_date, today)
        sidecars.append(Sidecar(project.images / f"{name}.json", data))
        result.new.append(name)
    return result


def _refresh(sidecar: Sidecar, figure: Figure, version_date: str) -> None:
    """Update what follows from the law alone. The ID and caption may have been edited by hand."""
    legal = sidecar.data["legal"]
    legal["version_date"] = version_date
    legal["location"] = figure.main.location
    legal["sequence"] = figure.main.sequence
    legal["appearances"] = _sidecar_appearances(figure)
    if legal.get("removed_in"):
        legal["removed_in"] = None


def _match_changed(
    gone: dict[str, list[Sidecar]], fresh: list[Figure], parser: LocationParser
) -> dict[str, Figure]:
    """Find the new raster for images whose raster is gone: old hash -> new figure.

    An image counts as the same one when its place in the law and its ID are the same, or,
    failing that, its place and caption. When several images share those, they are paired in
    order, but only if there are equally many; otherwise it is a guess and they are left.
    """
    result: dict[str, Figure] = {}
    for key in ("official_id", "caption_nl"):
        old: dict[tuple[str, str], list[str]] = defaultdict(list)
        new: dict[tuple[str, str], list[Figure]] = defaultdict(list)
        for sha256, group in gone.items():
            main = min(group, key=lambda s: len(s.name)).data["legal"]
            if sha256 not in result and main.get(key):
                old[parser.loc_token(main["location"]), main[key]].append(sha256)
        taken = {figure.sha256 for figure in result.values()}
        for figure in fresh:
            value = figure.main.official_id if key == "official_id" else figure.main.caption
            if figure.sha256 not in taken and value:
                new[figure.main.loc, value].append(figure)
        for place, hashes in old.items():
            if len(hashes) == len(new[place]):
                hashes.sort(key=lambda h: gone[h][0].data["legal"]["sequence"])
                result.update(zip(hashes, new[place], strict=True))
    return result


def _new_names(
    project: Project, law: Law, parser: LocationParser, figures: list[Figure], taken: set[str]
) -> list[tuple[Figure, str]]:
    """Choose a basename for each new figure (SPEC §4.1). Existing names never change."""
    result = []
    for figure in figures:
        main = figure.main
        name = None
        if main.official_id:
            try:
                name = str(FigureName(law.prefix, main.loc, parser.id_token(main.official_id)))
            except ValueError:
                pass  # an ID without a token, such as "7"
        number = main.loc_sequence
        while name is None or name in taken:
            name = str(FigureName(law.prefix, main.loc, f"N{number:03}"))
            number += 1
        parse_name(name, project.registry)
        taken.add(name)
        result.append((figure, name))
    return result


def _sidecar_appearances(figure: Figure) -> list[dict[str, Any]]:
    return [
        {"location": a.location, "sequence": a.sequence, "caption_nl": a.caption}
        for a in figure.appearances
    ]


def _source(figure: Figure) -> dict[str, Any]:
    return {
        "url": figure.main.url,
        "sha256": figure.sha256,
        "sources_path": figure.path,
        "pixel_size": figure.size,
    }


def _draft(law: Law, figure: Figure, version_date: str, today: date) -> dict[str, Any]:
    main = figure.main
    template = law.license_template
    return {
        "legal": {
            "law": law.prefix,
            "bwb_id": law.bwb_id,
            "version_date": version_date,
            "first_seen_version": version_date,
            "removed_in": None,
            "location": main.location,
            "official_id": main.official_id,
            "caption_nl": main.caption,
            "sequence": main.sequence,
            "appearances": _sidecar_appearances(figure),
        },
        "source": _source(figure),
        "semantics": {"colors": []},
        "commons": {
            "categories": [],
            "license_template": None if template == TODO else template,
            "existing_files": [],
        },
        "qa": {"authors": [], "review_status": "draft", "updated": today.isoformat()},
        "relations": {"composite_parent": None, "composite_parts": []},
    }


def _manifest(
    law: Law, version_date: str, figures: dict[str, Figure], old: dict[str, Any]
) -> dict[str, Any]:
    """The images in the law now, in its order, followed by those that were removed from it."""
    old_images = old.get("images", {})
    images = {}
    for sha256, figure in figures.items():
        images[sha256] = {
            "path": figure.path,
            "url": figure.main.url,
            "pixel_size": figure.size,
            "first_seen_version": old_images.get(sha256, {}).get(
                "first_seen_version", version_date
            ),
            "last_seen_version": version_date,
            "appearances": [
                {
                    "sequence": a.sequence,
                    "url": a.url,
                    "location": a.location,
                    "official_id": a.official_id,
                    "caption_nl": a.caption,
                }
                for a in figure.appearances
            ],
        }
    images.update({sha256: image for sha256, image in old_images.items() if sha256 not in images})
    return {
        "law": law.prefix,
        "bwb_id": law.bwb_id,
        "version_date": version_date,
        "images": images,
    }
