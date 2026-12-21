import json

import pytest

from wetsvg.cli import main
from wetsvg.naming import parse_name
from wetsvg.seed import write_seed


def run(project, *args):
    return main(["--root", str(project.root), *args])


def test_lint(project, capsys):
    assert run(project, "lint") == 0
    assert "6 files, 0 errors" in capsys.readouterr().out
    assert run(project, "lint", str(project.root / "invalid")) == 1


def test_lint_one_law(project, capsys):
    (project.images / "RVV-B1-C22a.svg").write_text("<broken")
    assert run(project, "lint", "--law", "BPR") == 0
    assert "2 files" in capsys.readouterr().out
    assert run(project, "lint", "--law", "RVV") == 1


def test_wrong_usage(project, tmp_path):
    assert run(project, "lint", "--law", "NOPE") == 2
    assert run(project, "lint", str(tmp_path / "missing.svg")) == 2


@pytest.mark.parametrize(
    "command", [["sync"], ["commons-match"], ["score"], ["report"], ["seed", "frame"]]
)
def test_stubs_fail_and_accept_law(project, command, capsys):
    assert run(project, *command, "--law", "RVV") == 3
    assert "SPEC §" in capsys.readouterr().err


def test_seed_never_overwrites_an_svg(project):
    name = parse_name("RVV-B1-C22a", project.registry)
    svg = project.images / f"{name}.svg"
    sidecar = project.images / f"{name}.json"
    before = svg.read_bytes(), sidecar.read_bytes()
    with pytest.raises(FileExistsError):
        write_seed(project, name, "<svg/>")
    assert (svg.read_bytes(), sidecar.read_bytes()) == before

    svg.unlink()
    write_seed(project, name, "<svg/>")
    assert svg.read_text() == "<svg/>"
    expected = json.loads(before[1])
    expected["qa"]["method"] = "seeded"
    assert json.loads(sidecar.read_text()) == expected
