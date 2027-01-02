import json

import pytest

from wetsvg.lint import lint_file, lint_svg
from wetsvg.pathdata import path_coordinates, path_outlines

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
        ('height="95"', 'height="95" rx="2.25"', "grid"),
        ('x="2.5"', 'x="2.5px"', "grid"),
        ("translate(10 10.5)", "translate(10 10.1)", "grid"),
        ("rotate(45 20 20)", "rotate(45 20.2 20)", "grid"),
        ("rotate(45 20 20)", "matrix(1 0 0 1 0 0)", "transform"),
        ("h20.5", "h20.3", "grid"),
        ("<path", '<path stroke-width="3"', "stroke-width"),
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


def test_path_outlines():
    (square,) = path_outlines("m1 1h2v2h-2z")
    assert square.points == [(1, 1), (3, 1), (3, 3), (1, 3)]
    assert square.closed
    first, second = path_outlines("M0 0L1 0zl0 5")
    assert (first.closed, second.closed, second.points) == (True, False, [(0, 0), (0, 5)])
    (half,) = path_outlines("M0 5A5 5 0 0 1 10 5")  # over the top
    assert min(y for _, y in half.points) == pytest.approx(0)
    (half,) = path_outlines("M0 5A5 5 0 0 0 10 5")
    assert max(y for _, y in half.points) == pytest.approx(10)
    (wave,) = path_outlines("M0 0Q5 10 10 0T20 0")
    assert min(y for _, y in wave.points) == pytest.approx(-5)
    assert wave.points[-1] == (20, 0)
    with pytest.raises(ValueError):
        path_outlines("L1 1")


FRAME = (
    '<rect class="white" x="2.5" y="2.5" width="95" height="95" stroke="#aa0000" stroke-width="5"/>'
)


@pytest.mark.parametrize(
    "drawing",
    [
        '<rect width="100" height="100" fill="#aa0000"/>',
        '<rect width="100" height="100" rx="8" fill="#aa0000"/>',
        # The frame is what surrounds the rest: a line inside the sign is free.
        '<rect width="100" height="100" fill="#aa0000"/>'
        '<path d="M5 5H95V95H5z" fill="none" stroke="#fefefe" stroke-width="5"/>',
        '<polygon points="50,0 100,50 50,100 0,50" fill="#aa0000"/>',
        '<g transform="translate(-10 -10)"><path d="M10 10h100v100h-100z" fill="#aa0000"/></g>',
        '<path d="M45 5Q50 -5 55 5L95 45Q105 50 95 55L55 95Q50 105 45 95L5 55Q-5 50 5 45z" '
        'fill="#aa0000"/>',
        # Not frames: a round sign, a triangle, a sharp diamond, a diamond of lines, a small part.
        '<circle cx="50" cy="50" r="45" fill="#aa0000"/>',
        '<polygon points="50,5 95,95 5,95" fill="#aa0000"/>',
        '<polygon points="50,5 80,50 50,95 20,50" fill="#aa0000"/>',
        '<path d="M50 5L95 50L50 95L5 50z" fill="none" stroke="#aa0000" stroke-width="5"/>',
        '<rect x="10" y="10" width="20" height="20" fill="#aa0000"/>'
        '<circle cx="50" cy="50" r="5" fill="#aa0000"/>',
        # A buoy that is wider at its foot.
        '<polygon points="10,5 90,5 95,95 5,95" fill="#aa0000"/>',
        # The flagpole sticks out, so the flag does not surround the drawing.
        '<rect x="5" width="95" height="90" fill="#aa0000"/>'
        '<rect width="5" height="100" fill="#aa0000"/>',
    ],
)
def test_good_frame(lint_with, drawing):
    assert lint_with(FRAME, drawing) == []


@pytest.mark.parametrize(
    ("drawing", "message"),
    [
        ('<rect width="100" height="99.5" fill="#aa0000"/>', "0.5 from the bottom edge"),
        ('<rect x="2" width="98" height="100" rx="8" fill="#aa0000"/>', "2 from the left edge"),
        # White paper is not a frame.
        (
            '<rect class="white" width="100" height="100"/>'
            '<rect y="3" width="100" height="97" fill="#aa0000"/>',
            "3 from the top edge",
        ),
        # A small sign that holds everything else.
        ('<rect x="5" width="95" height="50" fill="#aa0000"/>', "from the left edge"),
        ('<polygon points="0,0 100,1 100,100 0,100" fill="#aa0000"/>', "90 degrees, not"),
        # Wider at the foot, but not the same on the left and the right; wider at the top.
        ('<polygon points="10,0 100,0 100,100 0,100" fill="#aa0000"/>', "90 degrees, not"),
        ('<polygon points="0,0 100,0 95,100 5,100" fill="#aa0000"/>', "90 degrees, not"),
        # Rounded corners: the straight sides count.
        (
            '<path d="M10 0H92A8 8 0 0 1 100 8V92A8 8 0 0 1 92 100H8A8 8 0 0 1 0 92L2 8A8 8 0 0 1 '
            '10 0z" fill="#aa0000"/>',
            "90 degrees, not",
        ),
        (
            '<polygon class="white" points="50,1 99,48 50,99 1,48" stroke="#aa0000"/>',
            "90 degrees, not",
        ),
        # Turned signs: on the edge, square, and also when there are two of them.
        ('<polygon points="50,2 98,50 50,98 2,50" fill="#aa0000"/>', "2 from the left edge"),
        ('<polygon points="50,0 100,48 50,100 0,48" fill="#aa0000"/>', "90 degrees, not"),
        (
            '<polygon points="25,0 50,24 25,48 0,24" fill="#aa0000"/>'
            '<polygon points="75,0 100,24 75,48 50,24" fill="#aa0000"/>',
            "90 degrees, not",
        ),
        (
            '<g transform="translate(1 0)"><path d="M0 0h99v100h-99z" fill="#aa0000"/></g>',
            "1 from the left edge",
        ),
    ],
)
def test_bad_frame(lint_with, drawing, message):
    issues = lint_with(FRAME, drawing)
    assert rules(issues) == {"frame"}
    assert any(message in issue.message for issue in issues)


@pytest.mark.parametrize(
    "border",
    [
        '<rect width="100" height="100" fill="none" stroke="#aa0000" stroke-width="5"/>',
        '<rect x="2.5" y="2.5" width="95" height="95" rx="8" fill="#fefefe" '
        'stroke="#000000" stroke-width="5"/>',
        '<g transform="translate(0.5 0.5)" fill="none" stroke="#aa0000">'
        '<path d="M0 0H99V99H0z"/></g>',
        '<path d="M0 1H100M99 0V100" fill="none" stroke="#000000"/>',
        '<rect width="100" height="100" fill="#000000"/>'
        '<rect x="2" y="2" width="96" height="96" fill="#fefefe"/>',
        '<path d="M0 0H100V100H0ZM2 2H98V98H2Z" fill="#aa0000" fill-rule="evenodd"/>',
        '<path d="M0 0H100V100H0ZM2 2V98H98V2Z" fill="#aa0000"/>',
    ],
)
def test_canvas_border(project, lint_with, border):
    project.registry.config("BPR").colors["black"] = "#000000"
    drawing = border + '<circle cx="50" cy="50" r="20" fill="#aa0000"/>'
    assert rules(lint_with(FRAME, drawing)) == {"canvas-border"}


def test_own_border(project, lint_with):
    project.registry.config("BPR").colors["black"] = "#000000"
    sidecar = project.images / "BPR-B7-A01a.json"
    data = json.loads(sidecar.read_text())
    data["semantics"]["own_border"] = "The black edge of the sign."
    sidecar.write_text(json.dumps(data))
    drawing = (
        '<rect x="2.5" y="2.5" width="95" height="95" rx="8" fill="#fefefe" '
        'stroke="#000000" stroke-width="5"/>'
    )
    assert lint_with(FRAME, drawing) == []
    assert lint_file(sidecar, project) == []


def test_sign_keyline(lint_with):
    sign = (
        '<rect width="100" height="100" rx="10" fill="#aa0000"/>'
        '<rect x="4" y="4" width="92" height="92" rx="6" fill="none" '
        'stroke="#fefefe" stroke-width="5"/>'
    )
    assert lint_with(FRAME, sign) == []


def test_table_grid(project, lint_with):
    project.registry.config("BPR").colors["black"] = "#000000"
    table = (
        '<rect x="2.5" y="2.5" width="95" height="95" fill="none" '
        'stroke="#000000" stroke-width="5"/>'
        '<path d="M2.5 50H97.5M50 2.5V97.5" fill="none" stroke="#000000" stroke-width="5"/>'
    )
    assert lint_with(FRAME, table) == []
