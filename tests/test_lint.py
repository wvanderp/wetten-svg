import pytest

from wetsvg.lint import lint_file, lint_svg
from wetsvg.pathdata import path_coordinates

VALID = ["BPR-B7-A01a", "RVV-B1-C22a", "TST-H2-A01"]


def rules(issues):
    return {issue.rule for issue in issues}


@pytest.fixture
def lint_with(project):
    """Lint the valid BPR figure after replacing some text in it."""

    def run(old, new, law="BPR"):
        path = project.images / "BPR-B7-A01a.svg"
        text = path.read_text()
        assert old in text
        path.write_text(text.replace(old, new, 1))
        return lint_svg(path, project.registry.config(law))

    return run


@pytest.mark.parametrize("name", VALID)
@pytest.mark.parametrize("extension", ["svg", "json"])
def test_valid(project, name, extension):
    assert lint_file(project.images / f"{name}.{extension}", project) == []


def test_invalid(project):
    directory = project.root / "invalid"
    issues = lint_file(directory / "BPR-B7-A02.svg", project)
    assert rules(issues) == {
        "title",
        "desc",
        "viewbox",
        "external-reference",
        "editor-namespace",
        "comment",
        "forbidden-element",
        "script",
        "kebab-case",
        "transform",
        "style",
        "color",
        "grid",
    }
    forbidden = [i.message for i in issues if i.rule == "forbidden-element"]
    assert forbidden == [f"<{tag}> is not allowed" for tag in ("image", "text", "script")]
    assert rules(lint_file(directory / "BPR-B7-A02.json", project)) == {"sidecar"}


def test_colors_are_checked_against_the_palette_of_the_law(lint_with):
    issues = lint_with("Testfiguur", "Testfiguur", law="RVV")
    assert rules(issues) == {"color"}
    assert all("#aa0000" in i.message and "RVV" in i.message for i in issues)


@pytest.mark.parametrize(
    ("old", "new", "rule"),
    [
        ('fill="#aa0000"', 'fill="#AA0000"', "color"),
        ('fill="#aa0000"', 'fill="url(#a) red"', "color"),
        (".white {", ".red {", "color"),
        (".white {", "rect {", "color"),
        ("fill: #fefefe;", "fill: #123456;", "color"),
        ("</style>", "@import 'x.css';</style>", "style"),
        ("#fefefe;", "#fefefe; filter: url(https://example.org/a#b);", "external-reference"),
        ("</style>", "</style><style/>", "style"),
        ('x="2.5"', 'x="2.25"', "grid"),
        ('x="2.5"', 'x="2.5px"', "grid"),
        ("translate(10 10.5)", "translate(10 10.1)", "grid"),
        ("rotate(45 20 20)", "rotate(45 20.2 20)", "grid"),
        ("rotate(45 20 20)", "matrix(1 0 0 1 0 0)", "transform"),
        ("h20.5", "h20.3", "grid"),
        ('stroke-width="5"', 'stroke-width="3"', "stroke-width"),
        ('width="100"', 'width="50"', "viewbox"),
        ("<svg", "<!DOCTYPE svg><svg", "external-reference"),
        ("</svg>", "<g></svg>", "xml"),
        (' xmlns="http://www.w3.org/2000/svg"', "", "root"),
    ],
)
def test_single_fault(lint_with, old, new, rule):
    assert rules(lint_with(old, new)) == {rule}


@pytest.mark.parametrize("angle", ["45", "12.3"])
def test_rotation_angle_is_free(lint_with, angle):
    assert lint_with("rotate(45", f"rotate({angle}") == []


def test_preserve_aspect_ratio_is_a_warning(lint_with):
    (issue,) = lint_with("<svg", '<svg preserveAspectRatio="none"')
    assert issue.warning


def test_undecided_config_is_named(lint_with):
    issues = lint_with('viewBox="0 0 100 100"', 'viewBox="0 0 200 100"')
    assert "still TODO: light-diagram" in next(i.message for i in issues if "grid" in i.message)


def test_files_that_do_not_belong(project):
    (project.images / "photo.png").touch()
    assert rules(lint_file(project.images / "photo.png", project)) == {"filename"}
    svg = project.images / "BPR-B7-A01a.svg"
    svg.with_suffix(".json").unlink()
    assert rules(lint_file(svg, project)) == {"sidecar"}
    unknown = svg.rename(project.images / "XXX-B7-A01.svg")
    assert rules(lint_file(unknown, project)) == {"filename", "sidecar"}


def test_path_coordinates():
    assert list(path_coordinates("M1-2.5.5 3")) == ["1", "-2.5", ".5", "3"]
    assert list(path_coordinates("M0,0a5 6 12.3 01 7 8z")) == ["0", "0", "5", "6", "7", "8"]
    for malformed in ("10 10", "M10", "M1 1 L2 2 3", "M0 0 A5 5 0 2 1 9 9", "M0 0 X"):
        with pytest.raises(ValueError):
            list(path_coordinates(malformed))
