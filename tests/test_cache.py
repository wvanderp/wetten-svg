import json

import pytest

from wetsvg.cache import LintCache
from wetsvg.lint import lint_file, record

NAME = "BPR-B7-A01a"


@pytest.fixture
def lint(project, tmp_path):
    """Lint one drawing; returns its issues and whether it was really linted."""
    svg = project.images / f"{NAME}.svg"
    source = json.loads(svg.with_suffix(".json").read_text())["source"]["sources_path"]
    raster = project.root / source
    raster.parent.mkdir(parents=True, exist_ok=True)
    raster.write_bytes(b"raster")

    def run():
        linted = []

        def work(files, project):
            linted.extend(files)
            return [lint_file(file, project) for file in files]

        (issues,) = LintCache(project, tmp_path / "cache").lint([svg], work)
        return issues, bool(linted)

    run.svg, run.raster = svg, raster
    return run


def test_an_unchanged_drawing_is_not_linted_again(lint):
    lint.svg.write_text(lint.svg.read_text().replace('x="2.5"', 'x="2.25"'))
    issues, linted = lint()
    assert issues and linted
    assert lint() == (issues, False)


@pytest.mark.parametrize("changed", ["svg", "sidecar", "raster", "config"])
def test_every_change_counts(project, lint, changed):
    lint()
    path = {
        "svg": lint.svg,
        "sidecar": lint.svg.with_suffix(".json"),
        "raster": lint.raster,
        "config": project.root / "config" / "budgets.json",
    }[changed]
    if changed == "sidecar":
        sidecar = json.loads(path.read_text())
        sidecar["qa"]["fidelity_waiver"] = "The print is skewed."
        path.write_text(json.dumps(sidecar))
    else:
        path.write_bytes(path.read_bytes() + b"\n")
    assert lint()[1]
    assert not lint()[1]


def test_recording_a_result_is_not_a_change(project, lint):
    issues, _ = lint()
    record(lint.svg, project, passed=True)
    assert "last_lint" in lint.svg.with_suffix(".json").read_text()
    assert lint() == (issues, False)


def test_a_damaged_result_is_ignored(lint, tmp_path):
    issues, _ = lint()
    for stored in (tmp_path / "cache").iterdir():
        stored.write_text("[{")
    assert lint() == (issues, True)
