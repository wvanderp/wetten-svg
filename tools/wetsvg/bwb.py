"""Client for the BWB repository, the official open-data source of wetten.overheid.nl.

``<BASE>/<BWB ID>/manifest.xml`` lists the consolidations of a law. Each one is a folder with
the text as XML and, next to it, the images that the text refers to.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

import requests
from lxml import etree
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

BASE = "https://repository.officiele-overheidspublicaties.nl/bwb"

Fetch = Callable[[str], bytes]

_LABEL = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})_([0-9]+)")


class SourceError(Exception):
    """The repository cannot be reached or returned something unexpected."""


@dataclass(frozen=True)
class Consolidation:
    bwb_id: str
    label: str
    """Date and serial number, e.g. ``2026-07-01_0``."""

    @property
    def date(self) -> str:
        return self.label.partition("_")[0]

    @property
    def xml_url(self) -> str:
        return self.file_url(f"{self.bwb_id}_{self.label}.xml")

    def file_url(self, name: str) -> str:
        return f"{BASE}/{self.bwb_id}/{self.label}/xml/{name}"


def http_fetch() -> Fetch:
    """A function that downloads a URL, with retries for errors that may pass."""
    retry = Retry(total=4, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))

    def fetch(url: str) -> bytes:
        try:
            response = session.get(url, timeout=60)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise SourceError(f"cannot download {url}: {exc}") from exc
        return response.content

    return fetch


def parse_xml(data: bytes, url: str) -> etree._Element:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    try:
        return etree.fromstring(data, parser)
    except etree.XMLSyntaxError as exc:
        raise SourceError(f"{url} is not valid XML: {exc}") from exc


def latest_consolidation(bwb_id: str, fetch: Fetch, today: date) -> Consolidation:
    """The newest consolidation that is in force on `today`; later ones are ignored."""
    url = f"{BASE}/{bwb_id}/manifest.xml"
    found = []
    for expression in parse_xml(fetch(url), url).iter("expression"):
        match = _LABEL.fullmatch(expression.get("label", ""))
        if match and date.fromisoformat(match[1]) <= today:
            found.append((match[1], int(match[2]), match[0]))
    if not found:
        raise SourceError(f"{url} lists no consolidation in force on {today}")
    return Consolidation(bwb_id, max(found)[2])
