import pytest

from wetsvg.locations import LocationParser
from wetsvg.naming import FigureName, InvalidName, parse_name


@pytest.mark.parametrize(
    ("basename", "expected"),
    [
        ("BPR-B7-A01", FigureName("BPR", "B7", "A01")),
        ("BPR-B7-A01a", FigureName("BPR", "B7", "A01a")),
        ("RVV-B1-C22a", FigureName("RVV", "B1", "C22a")),
        ("BPR-ART3_20-N001", FigureName("BPR", "ART3_20", "N001")),
        ("BPR-B3-N012-2", FigureName("BPR", "B3", "N012", 2)),
        ("BPR-B7-E05_01", FigureName("BPR", "B7", "E05_01")),
        ("RVV-ART59a-N001", FigureName("RVV", "ART59a", "N001")),
        ("TST-H2-A01", FigureName("TST", "H2", "A01")),
    ],
)
def test_valid(project, basename, expected):
    name = parse_name(basename, project.registry)
    assert name == expected
    assert str(name) == basename


@pytest.mark.parametrize(
    "basename",
    [
        "XXX-B7-A01",  # law not in the registry
        "bpr-B7-A01",
        "BPR-B7",
        "BPR-B7-A01-1-2",
        "BPR-B7-A1",  # not padded
        "BPR-B7-A.1",
        "BPR-B7-A00",
        "BPR-B7-N000",
        "BPR-B7-A01-0",
        "BPR-B7-A01-01",
        "BPR-B0-A01",
        "BPR-H2-A01",  # only valid with the plugin of TST
        "TST-B7-A01",
        "BPR-B7-Á01",
        "BPR-B7-A01\n",
    ],
)
def test_invalid(project, basename):
    with pytest.raises(InvalidName):
        parse_name(basename, project.registry)


@pytest.mark.parametrize(
    ("official_id", "token"),
    [
        ("A.1", "A01"),
        ("A.1a", "A01a"),
        ("C22a", "C22a"),
        ("L1", "L01"),
        ("E.5.1", "E05_01"),
        ("C23-01", "C23_01"),
    ],
)
def test_id_token(official_id, token):
    parser = LocationParser()
    assert parser.id_token(official_id) == token
    assert parser.id_pattern.fullmatch(token)


@pytest.mark.parametrize("official_id", ["A.0", "A.1.0", "7", ""])
def test_undefined_id_is_refused(official_id):
    with pytest.raises(ValueError, match="does not define"):
        LocationParser().id_token(official_id)
