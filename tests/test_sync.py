import io
import json
from datetime import date

import pytest
from lxml import etree
from PIL import Image

from wetsvg import cli, sync
from wetsvg.bwb import BASE, SourceError
from wetsvg.lint import lint_file
from wetsvg.locations import LocationParser

TODAY = date(2026, 12, 22)


def png(shade: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("L", (4, 3), shade).save(buffer, "PNG")
    return buffer.getvalue()


def row(*cells: str) -> str:
    """A table row. A cell like ``@1.png`` is an image."""
    entries = (
        f'<plaatje><illustratie naam="{cell[1:]}"/></plaatje>' if cell[:1] == "@" else cell
        for cell in cells
    )
    return "<row>" + "".join(f"<entry><al>{entry}</al></entry>" for entry in entries) + "</row>"


def annex(*rows: str, nr: str = "1") -> str:
    return (
        f"<bijlage><kop><label>Bijlage</label><nr>{nr}</nr></kop><divisie><kop><label>B.</label>"
        f"<titel>BORDEN</titel></kop><table>{''.join(rows)}</table></divisie></bijlage>"
    )


class Repository:
    """A fake BWB repository with one law."""

    def __init__(self, bwb_id: str) -> None:
        self.bwb_id = bwb_id
        self.files: dict[str, bytes] = {}
        self.labels: list[str] = []
        self.requests: list[str] = []

    def publish(self, day: str, body: str, images: dict[str, bytes]) -> None:
        label = f"{day}_0"
        self.labels.append(label)
        base = f"{BASE}/{self.bwb_id}"
        expressions = "".join(f'<expression label="{name}"/>' for name in self.labels)
        self.files[f"{base}/manifest.xml"] = f"<work>{expressions}</work>".encode()
        folder = f"{base}/{label}/xml"
        self.files[f"{folder}/{self.bwb_id}_{label}.xml"] = f"<wet>{body}</wet>".encode()
        for name, data in images.items():
            self.files[f"{folder}/{name}"] = data

    def __call__(self, url: str) -> bytes:
        self.requests.append(url)
        try:
            return self.files[url]
        except KeyError:
            raise SourceError(f"cannot download {url}") from None


@pytest.fixture
def empty(project):
    for path in project.images.iterdir():
        path.unlink()
    return project


@pytest.fixture
def rvv(empty):
    return Repository(empty.registry["RVV"].bwb_id)


def run(project, repository):
    return sync.sync_law(project, project.registry["RVV"], repository, TODAY)


def sidecar(project, name):
    return json.loads((project.images / f"{name}.json").read_text())


def snapshot(project):
    return {p: p.read_bytes() for p in project.root.rglob("*") if p.is_file()}


def images(*rows: str) -> list[tuple[str | None, str | None]]:
    parser = LocationParser()
    tree = etree.fromstring(annex(*rows))
    return [(parser.official_id(i), parser.caption(i)) for i in tree.iter("illustratie")]


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([row("A.2", "", "Verboden", "@1.png")], [("A.2", "Verboden")]),
        ([row("A.1.", "a", "Verboden", "@1.png")], [("A.1a", "Verboden")]),
        # A letter continues the ID above it.
        (
            [
                row("D.1", "", "Groep", ""),
                row("", "a", "een", "@1.png"),
                row("", "b", "twee", "@2.png"),
            ],
            [("D.1a", "een"), ("D.1b", "twee")],
        ),
        # A row without text belongs to the image row above.
        ([row("A.1", "tekst", "@1.png"), row("", "", "@2.png")], [("A.1", "tekst")] * 2),
        # An ID above the image, as in RVV; it is not the ID of the second image.
        (
            [
                row("Bord", "Omschrijving", "C22e"),
                row("", "", ""),
                row("@1.png", "Gesloten", ""),
                row("@2.png", "Onderbord", ""),
            ],
            [("C22e", "Gesloten"), (None, "Onderbord")],
        ),
        # The title of a group is not the ID of the first image in it.
        ([row("F.2", "", "Pijlen:"), row("", "Links", "@1.png")], [(None, "Links")]),
        ([row("3.", "Seinen", ""), row("", "@1.png", "Noodsein")], [(None, "Noodsein")]),
        # A number after the caption refers to an article.
        ([row("", "@1.png", "Blijf weg", "4.04")], [(None, "Blijf weg")]),
        # The caption in the row below, shared by 31a and 31b.
        (
            [row("@1.png", "31a", "@2.png"), row(""), row("", "31b", "@3.png"), row("Art. 3")],
            [("31a", "Art. 3"), ("31a", "Art. 3"), ("31b", "Art. 3")],
        ),
        (
            [row("@1.png", "1", ""), row("@2.png", "2", ""), row("Art. 3")],
            [("1", None), ("2", "Art. 3")],
        ),
        # Two images with their own text in one row. "A.1:" only refers to a sign.
        ([row("A.1:", "rood", "@1.png", "groen", "@2.png")], [(None, "rood"), (None, "groen")]),
        # Footnotes are not part of the text, but the 2 of m² is.
        (
            [
                row(
                    "licht<sup>1</sup> van<noot><noot.nr>1</noot.nr>x</noot> 2 m<sup>2</sup>",
                    "@1.png",
                )
            ],
            [(None, "licht van 2 m2")],
        ),
    ],
)
def test_ids_and_captions(rows, expected):
    assert images(*rows) == expected


def test_locations():
    parser = LocationParser()
    tree = etree.fromstring(
        "<wet><artikel><kop><nr>59a</nr></kop><lid><lidnr>2.</lidnr><illustratie/></lid></artikel>"
        "<artikel><kop><nr>3.20</nr></kop><illustratie/></artikel>"
        f"{annex(row('@1.png'), nr='7')}<preambule><illustratie/></preambule></wet>"
    )
    *places, nowhere = [parser.parse(i) for i in tree.iter("illustratie")]
    assert places == [
        {"artikel": "59a", "paragraph": "2"},
        {"artikel": "3.20"},
        {"bijlage": "7", "section": "B. BORDEN"},
    ]
    assert [parser.loc_token(p) for p in places] == ["ART59a", "ART3_20", "B7"]
    with pytest.raises(ValueError, match="LOC token"):
        parser.loc_token(nowhere)


def test_first_sync(empty, rvv):
    body = annex(
        row("L3", "Halte", "@1.png"),
        row("", "", "@2.png"),  # also L3, but that name is taken
        row("", "Los", "@3.png"),
        row("", "Weer de halte", "@4.png"),
    )
    pictures = {"1.png": png(1), "2.png": png(2), "3.png": png(3), "4.png": png(1)}
    rvv.publish("2026-07-01", body, pictures)
    rvv.publish("2027-01-01", annex(), {})  # not in force yet

    result = run(empty, rvv)
    assert result.version_date == "2026-07-01"
    assert result.new == ["RVV-B1-L03", "RVV-B1-N002", "RVV-B1-N003"]
    assert (result.changed, result.removed) == ([], [])
    for path in empty.images.iterdir():
        assert list(lint_file(path, empty)) == []

    data = sidecar(empty, "RVV-B1-L03")
    assert [a["sequence"] for a in data["legal"]["appearances"]] == [1, 4]
    assert data["source"]["pixel_size"] == {"width": 4, "height": 3}
    assert (empty.root / data["source"]["sources_path"]).read_bytes() == png(1)
    assert sidecar(empty, "RVV-B1-N002")["legal"]["official_id"] == "L3"

    manifest = json.loads((empty.sources / "RVV" / "manifest.json").read_text())
    assert manifest["version_date"] == "2026-07-01"
    assert [len(i["appearances"]) for i in manifest["images"].values()] == [2, 1, 1]


def test_second_run_changes_nothing(empty, rvv):
    rvv.publish("2026-07-01", annex(row("L3", "Halte", "@1.png")), {"1.png": png(1)})
    run(empty, rvv)
    before = snapshot(empty)
    rvv.requests.clear()
    result = run(empty, rvv)
    assert (result.new, result.changed, result.removed) == ([], [], [])
    assert snapshot(empty) == before
    assert not any(url.endswith(".png") for url in rvv.requests)

    # A damaged source file is downloaded again.
    source = empty.root / sidecar(empty, "RVV-B1-L03")["source"]["sources_path"]
    source.write_bytes(b"damaged")
    run(empty, rvv)
    assert snapshot(empty) == before


def test_new_consolidation(empty, rvv):
    rvv.publish(
        "2025-01-01",
        annex(
            row("L1", "een", "@1.png"),
            row("L2", "twee", "@2.png"),
            row("", "los", "@3.png"),
            row("L4", "vier", "@4.png"),
        ),
        {f"{n}.png": png(n) for n in range(1, 5)},
    )
    run(empty, rvv)
    svg = empty.images / "RVV-B1-L02.svg"
    svg.write_text("<svg/>")
    edited = sidecar(empty, "RVV-B1-L01")
    edited["legal"]["caption_nl"] = "met de hand"
    edited["qa"]["review_status"] = "reviewed"
    (empty.images / "RVV-B1-L01.json").write_text(json.dumps(edited))

    # New: L9. Same: L1. Changed: L2 and the one without an ID. Removed: L4.
    rvv.publish(
        "2026-07-01",
        annex(
            row("L9", "nieuw", "@9.png"),
            row("L1", "een", "@1.png"),
            row("L2", "twee", "@12.png"),
            row("", "los", "@13.png"),
        ),
        {"9.png": png(9), "1.png": png(1), "12.png": png(12), "13.png": png(13)},
    )
    result = run(empty, rvv)
    assert result.new == ["RVV-B1-L09"]
    assert result.changed == ["RVV-B1-L02", "RVV-B1-N003"]
    assert result.removed == ["RVV-B1-L04"]
    assert svg.read_text() == "<svg/>"

    same = sidecar(empty, "RVV-B1-L01")
    assert same["legal"]["caption_nl"] == "met de hand"
    assert same["qa"] == edited["qa"]
    assert (same["legal"]["version_date"], same["legal"]["sequence"]) == ("2026-07-01", 2)
    assert same["legal"]["first_seen_version"] == "2025-01-01"
    changed = sidecar(empty, "RVV-B1-L02")
    assert changed["qa"]["review_status"] == "stale"
    assert (empty.root / changed["source"]["sources_path"]).read_bytes() == png(12)
    assert sidecar(empty, "RVV-B1-L04")["legal"]["removed_in"] == "2026-07-01"

    manifest = json.loads((empty.sources / "RVV" / "manifest.json").read_text())
    seen = [(i["first_seen_version"], i["last_seen_version"]) for i in manifest["images"].values()]
    assert seen == [
        ("2026-07-01", "2026-07-01"),
        ("2025-01-01", "2026-07-01"),
        ("2026-07-01", "2026-07-01"),
        ("2026-07-01", "2026-07-01"),
        ("2025-01-01", "2025-01-01"),
        ("2025-01-01", "2025-01-01"),
        ("2025-01-01", "2025-01-01"),
    ]


def test_existing_names_are_never_reused(empty, rvv):
    rvv.publish("2025-01-01", annex(row("", "een", "@1.png")), {"1.png": png(1)})
    run(empty, rvv)
    rvv.publish(
        "2026-07-01",
        annex(row("", "nul", "@2.png"), row("", "een", "@1.png")),
        {"1.png": png(1), "2.png": png(2)},
    )
    assert run(empty, rvv).new == ["RVV-B1-N002"]
    assert sidecar(empty, "RVV-B1-N001")["legal"]["sequence"] == 2


def test_removed_image_comes_back(empty, rvv):
    both = annex(row("L1", "een", "@1.png"), row("L2", "twee", "@2.png"))
    pictures = {"1.png": png(1), "2.png": png(2)}
    rvv.publish("2024-01-01", both, pictures)
    run(empty, rvv)
    rvv.publish("2025-01-01", annex(row("L1", "een", "@1.png")), pictures)
    assert run(empty, rvv).removed == ["RVV-B1-L02"]
    assert run(empty, rvv).removed == []
    rvv.publish("2026-01-01", both, pictures)
    assert run(empty, rvv).new == []
    assert sidecar(empty, "RVV-B1-L02")["legal"]["removed_in"] is None


@pytest.mark.parametrize("bad", [None, b"<html>error</html>", png(2)[:-20]])
def test_failed_download_changes_nothing(empty, rvv, bad):
    pictures = {"1.png": png(1)} | ({} if bad is None else {"2.png": bad})
    rvv.publish("2026-07-01", annex(row("L1", "@1.png"), row("L2", "@2.png")), pictures)
    before = snapshot(empty)
    with pytest.raises(SourceError, match="2.png"):
        run(empty, rvv)
    assert snapshot(empty) == before


def test_cli(empty, rvv, monkeypatch, capsys):
    monkeypatch.setattr(sync, "http_fetch", lambda: rvv)
    args = ["--root", str(empty.root), "sync", "--law", "RVV"]
    assert cli.main(args) == 4
    assert "cannot download" in capsys.readouterr().err
    rvv.publish("2026-07-01", annex(row("L3", "Halte", "@1.png")), {"1.png": png(1)})
    assert cli.main(args) == 0
    out = capsys.readouterr().out
    assert "RVV 2026-07-01: 1 new, 0 changed, 0 removed" in out
    assert "new: RVV-B1-L03" in out
