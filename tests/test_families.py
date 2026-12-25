import json

import pytest

from wetsvg import families
from wetsvg.cli import main
from wetsvg.lint import lint_file

NAMES = ("BPR-B7-A01a", "RVV-B1-C22a")


def run(project, *args):
    return main(["--root", str(project.root), *args])


def sidecar(project, name):
    return json.loads((project.images / f"{name}.json").read_text(encoding="utf-8"))


def join(project, name, *names):
    data = sidecar(project, name)
    data["relations"]["families"] = [{"name": n} for n in names]
    (project.images / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")


def lint(project, name, suffix="svg"):
    return [i for i in lint_file(project.images / f"{name}.{suffix}", project) if not i.warning]


@pytest.fixture
def ring(project):
    """Two drawings in the confirmed family ``ring``."""
    config = {"families": {"ring": {"element": "The red ring."}}}
    (project.root / "config" / "families.json").write_text(json.dumps(config))
    for name in NAMES:
        join(project, name, "ring")
    assert run(project, "family", "ring", "--confirm") == 0
    return project


def test_confirmed(ring, capsys):
    for name in NAMES:
        assert lint(ring, name) == lint(ring, name, "json") == []
    capsys.readouterr()
    assert run(ring, "family") == 0
    assert "ring (2 drawings): The red ring." in capsys.readouterr().out


def test_changed_member(ring, capsys):
    svg = ring.images / f"{NAMES[0]}.svg"
    text = svg.read_bytes()
    svg.write_bytes(text.replace(b"</desc>", b" </desc>"))
    assert [issue.rule for issue in lint(ring, NAMES[0])] == ["family"]
    assert lint(ring, NAMES[1]) == []
    capsys.readouterr()
    # A drawing leads to its families, also a member that did not change itself.
    assert run(ring, "family", NAMES[1]) == 0
    out = capsys.readouterr().out
    assert "The red ring." in out
    assert f"{NAMES[0]}  CHANGED" in out
    assert f"{NAMES[1]}\n" in out
    assert run(ring, "lint") == 1
    assert run(ring, "family", "ring", "--confirm") == 0
    assert run(ring, "lint") == 0


def test_line_endings_are_not_a_change(ring):
    svg = ring.images / f"{NAMES[0]}.svg"
    lf = svg.read_bytes().replace(b"\r\n", b"\n")
    svg.write_bytes(lf.replace(b"\n", b"\r\n"))
    assert families.changed(svg, sidecar(ring, NAMES[0])) == []


def test_a_new_member_is_not_confirmed(ring):
    join(ring, "TST-H2-A01", "ring")
    assert [issue.rule for issue in lint(ring, "TST-H2-A01")] == ["family"]


def test_member_without_a_drawing(ring):
    (ring.images / f"{NAMES[0]}.svg").unlink()
    assert lint(ring, NAMES[0], "json") == []
    assert run(ring, "family", "ring", "--confirm") == 0


@pytest.mark.parametrize("names", [["nope"], ["ring", "ring"]])
def test_faults_in_the_sidecar(ring, names):
    join(ring, NAMES[0], *names)
    assert [issue.rule for issue in lint(ring, NAMES[0], "json")] == ["sidecar"]


def test_wrong_usage(ring):
    assert run(ring, "family", "nope") == 2
    assert run(ring, "family", "--confirm") == 2
    (ring.root / "config" / "families.json").write_text('{"families": {"ring": {}}}')
    assert run(ring, "family") == 2
