import io
import json
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image, ImageFilter
from scipy import ndimage

from wetsvg import score
from wetsvg.cli import main
from wetsvg.lint import lint_file

NAME = "BPR-B7-A01a"
THRESHOLDS = {"blurred_ssim": 0.95, "chamfer": 0.95, "hausdorff95": 0.95, "simplicity": "TODO"}
SIGN = """<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
  <title>T</title>
  <desc>D</desc>
  <rect x="0" y="0" width="100" height="100" fill="#fefefe"/>
  <rect x="5" y="5" width="90" height="90" fill="none" stroke="#aa0000" stroke-width="10"/>
  <circle cx="50" cy="40" r="15" fill="#aa0000"/>
  <rect x="25" y="65" width="50" height="10" fill="#aa0000"/>
</svg>"""


@pytest.fixture
def figure(project):
    """An SVG whose raster is a noisy scan of it, in other shades and off center."""
    budgets = project.root / "config" / "budgets.json"
    data = json.loads(budgets.read_text())
    budgets.write_text(json.dumps({**data, "score_thresholds": THRESHOLDS}))
    svg = project.images / f"{NAME}.svg"
    svg.write_text(SIGN)

    render = np.asarray(score.render_svg(svg, 230).convert("RGB")).astype(int)
    scan = np.full((260, 270, 3), (247, 243, 236))
    red = render[..., 1] < 128
    scan[12:242, 25:255][red] = (240, 60, 45)
    scan += np.random.default_rng(1).integers(-12, 12, scan.shape)
    sidecar = json.loads(svg.with_suffix(".json").read_text())
    path = project.root / sidecar["source"]["sources_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(scan.clip(0, 255).astype(np.uint8)).save(path, format="PNG")
    return svg


def fidelity(project, svg):
    return [issue for issue in lint_file(svg, project) if issue.rule == "fidelity"]


def test_a_faithful_drawing_passes_in_other_shades(project, figure):
    assert min(score.compare(figure, project).values.values()) > 0.97
    assert fidelity(project, figure) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('<circle cx="50" cy="40" r="15" fill="#aa0000"/>', ""),
        ('cy="40" r="15"', 'cy="45" r="15"'),
        ('cx="50" cy="40" r="15"', 'cx="50" cy="40" r="10"'),
        ('r="15" fill="#aa0000"', 'r="15" fill="#000000"'),
        ('stroke-width="10"', 'stroke-width="5"'),
        ('width="50" height="10"', 'width="10" height="10"'),
    ],
)
def test_a_wrong_drawing_is_rejected(project, figure, old, new):
    text = figure.read_text()
    assert old in text
    figure.write_text(text.replace(old, new))
    issues = fidelity(project, figure)
    assert issues and not any(issue.warning for issue in issues)


def test_the_search_ends_at_the_first_acceptable_placement(project, figure):
    seen = []

    def accept(comparison):
        seen.append(comparison)
        return len(seen) == 2

    assert score.compare(figure, project, accept) is seen[1]
    assert len(seen) == 2


def test_a_rejected_drawing_gets_the_full_search(project, figure):
    best = score.compare(figure, project).values["blurred_ssim"]
    rejected = score.compare(figure, project, lambda comparison: False)
    assert rejected.values["blurred_ssim"] >= best


def test_a_large_raster_is_shrunk(project, figure):
    path = (
        project.root / json.loads(figure.with_suffix(".json").read_text())["source"]["sources_path"]
    )
    with Image.open(path) as image:
        image.resize((1620, 1560)).save(path, format="PNG")
    comparison = score.compare(figure, project)
    assert comparison.source.shape == (963, 1000)
    assert min(comparison.values.values()) > 0.97


def test_a_waiver_excuses_a_near_miss_only(project, figure, monkeypatch):
    sidecar = figure.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    data["qa"]["fidelity_waiver"] = "The raster is blurry; bending the drawing would be worse."
    sidecar.write_text(json.dumps(data))
    values = {"blurred_ssim": 0.94, "chamfer": 1.0, "hausdorff95": 1.0}
    monkeypatch.setattr(score.Comparison, "values", property(lambda self: values))
    (issue,) = fidelity(project, figure)
    assert issue.warning and "waived" in issue.message
    values["blurred_ssim"] = score.WAIVER_FLOOR - 0.01
    (issue,) = fidelity(project, figure)
    assert not issue.warning


def test_a_waiver_of_the_user_has_its_own_floor(project, figure, monkeypatch):
    sidecar = figure.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    data["qa"]["user_waiver"] = {"reason": "The lamp is drawn in the center.", "min_score": 0.6}
    sidecar.write_text(json.dumps(data))
    values = {"blurred_ssim": 0.61, "chamfer": 1.0, "hausdorff95": 1.0}
    monkeypatch.setattr(score.Comparison, "values", property(lambda self: values))
    (issue,) = fidelity(project, figure)
    assert issue.warning and "in the center" in issue.message
    values["blurred_ssim"] = 0.59
    (issue,) = fidelity(project, figure)
    assert not issue.warning


def test_grains_of_another_shade_do_not_change_the_color():
    orange, yellow = (0.95, 0.62, 0.1), (0.95, 0.75, 0.1)  # hues of 37 and 46 degrees
    print_ = np.full((40, 40, 3), orange, dtype=np.float32)
    print_[::3, ::3] = (0.95, 0.78, 0.1)
    assert (score.families(print_) == score.ORANGE).all()
    assert (score.families(np.full((40, 40, 3), yellow, np.float32)) == score.YELLOW).all()


def test_a_waiver_does_not_excuse_a_wrong_color(project, figure):
    sidecar = figure.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    data["qa"]["fidelity_waiver"] = "The raster is blurry; bending the drawing would be worse."
    sidecar.write_text(json.dumps(data))
    text = figure.read_text()
    figure.write_text(text.replace('r="15" fill="#aa0000"', 'r="15" fill="#000000"'))
    assert any(not issue.warning for issue in fidelity(project, figure))


def painted(project, svg, paint, fill=None):
    """The scores after the raster of the figure and the fill of its circle are changed."""
    path = project.root / json.loads(svg.with_suffix(".json").read_text())["source"]["sources_path"]
    with Image.open(path) as image:
        scan = np.asarray(image.convert("RGB")).copy()
    y, x = np.mgrid[: scan.shape[0], : scan.shape[1]]
    # The circle of SIGN, where the raster of `figure` has it.
    circle = np.hypot(x + 0.5 - 140, y + 0.5 - 104) < 34.5
    paint(scan, circle, x, y)
    Image.fromarray(scan).save(path, format="PNG")
    if fill:
        svg.write_text(SIGN.replace('r="15" fill="#aa0000"', f'r="15" fill="{fill}"'))
    return score.compare(svg, project)


def solid(color):
    def paint(scan, circle, x, y):
        scan[circle] = color

    return paint


def halftone(paper, dot):
    """Soft dots that cover half of the paper, five pixels apart, as in the scans of old laws."""

    def paint(scan, circle, x, y):
        wave = np.cos(2 * np.pi * x / 5) + np.cos(2 * np.pi * y / 5)
        ink = np.clip(0.5 + wave, 0, 1)[..., None]
        scan[circle] = (np.array(dot) * ink + np.array(paper) * (1 - ink))[circle]

    return paint


GRAY, GREEN, YELLOW, WHITE, BLACK = "#8d948d", "#008351", "#fad201", "#ffffff", "#000000"


@pytest.mark.parametrize(
    ("paint", "fill", "wrong"),
    [
        (solid((135, 135, 135)), GRAY, (WHITE, BLACK)),
        (halftone((248, 246, 240), (70, 64, 66)), GRAY, (WHITE, BLACK)),
        (solid((150, 163, 50)), GREEN, (YELLOW, BLACK)),
        (halftone((245, 215, 20), (60, 70, 90)), GREEN, (YELLOW, BLACK)),
        (solid((245, 215, 20)), YELLOW, (GREEN, WHITE)),
    ],
    ids=["gray", "gray screen", "olive", "green screen", "yellow"],
)
def test_gray_green_and_yellow_are_told_apart(project, figure, paint, fill, wrong):
    good = painted(project, figure, paint, fill)
    assert min(good.values.values()) > 0.95 and not good.wrong_colors
    for other in wrong:
        figure.write_text(SIGN.replace('r="15" fill="#aa0000"', f'r="15" fill="{other}"'))
        assert score.compare(figure, project).wrong_colors


def test_a_blurred_edge_is_not_gray():
    ramp = np.concatenate([np.zeros(20), np.linspace(0, 1, 5), np.ones(20)])
    image = np.repeat(np.tile(ramp, (40, 1))[..., None], 3, axis=2).astype(np.float32)
    assert set(np.unique(score.families(image))) == {score.WHITE, score.BLACK}


def test_a_pale_thin_line_is_black():
    image = np.full((40, 40, 3), 0.97, dtype=np.float32)
    image[:, 20] = 0.62
    assert (score.families(image)[:, 20] == score.BLACK).all()
    image[:, 20] = 0.9  # The other side of the paper shines through.
    assert (score.families(image) == score.WHITE).all()


def test_a_drawing_without_a_screen_is_left_alone(project, figure):
    render = score._rgb(score.render_svg(figure, 300))
    assert score.without_screen(render) is render


def test_ignored_areas_count_as_paper(project, figure):
    sidecar = figure.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    path = project.root / data["source"]["sources_path"]
    with Image.open(path) as image:
        image.paste((0, 0, 0), (100, 170, 180, 220))
        image.save(path, format="PNG")
    before = score.compare(figure, project).source
    data["source"]["ignore"] = [{"x": 100, "y": 170, "width": 80, "height": 50}]
    sidecar.write_text(json.dumps(data))
    after = score.compare(figure, project).source
    assert (before[175:200, 110:170] == score.BLACK).all()
    assert (after[175:200, 110:170] == score.WHITE).all()


def test_ignored_areas_take_the_background_color(project, figure):
    sidecar = figure.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    path = project.root / data["source"]["sources_path"]
    with Image.open(path) as image:
        image.paste((0, 0, 0), (0, 0, 270, 260))
        image.paste((255, 255, 255), (100, 100, 106, 106))
        image.save(path, format="PNG")
    data["source"]["ignore"] = [{"x": 98, "y": 98, "width": 10, "height": 10}]
    sidecar.write_text(json.dumps(data))
    image = score.load_source(data, project)
    assert np.asarray(image.convert("RGB"))[96:110, 96:110].max() == 0


def test_a_missing_raster_is_an_error(project, figure):
    sidecar = json.loads(figure.with_suffix(".json").read_text())
    (project.root / sidecar["source"]["sources_path"]).unlink()
    assert "cannot be compared" in fidelity(project, figure)[0].message


def test_undecided_thresholds_are_not_checked(project):
    assert fidelity(project, project.images / f"{NAME}.svg") == []


def test_score_command_records_the_scores(project, figure, capsys):
    command = ["--root", str(project.root), "score", str(figure)]
    assert main(command) == 0
    last = json.loads(figure.with_suffix(".json").read_text())["qa"]["last_score"]
    assert set(last["values"]) == {"blurred_ssim", "chamfer", "hausdorff95"}
    figure.write_text(SIGN.replace('r="15"', 'r="9"'))
    assert main(command) == 1
    assert "BELOW" in capsys.readouterr().out
    assert lint_file(figure.with_suffix(".json"), project) == []


def test_lint_records_its_result_and_renews_old_scores(project, figure, capsys):
    def lint_qa():
        main(["--root", str(project.root), "lint", str(figure)])
        return json.loads(figure.with_suffix(".json").read_text())["qa"]

    # The same border without a stroke, whose width is not allowed for a real sign.
    stroked = next(line for line in SIGN.splitlines() if "stroke" in line)
    border = (
        '<rect x="0" y="0" width="100" height="100" fill="#aa0000"/>'
        '<rect x="10" y="10" width="80" height="80" fill="#fefefe"/>'
    )
    sign = SIGN.replace(stroked, border)
    figure.write_text(sign)
    qa = lint_qa()
    assert qa["last_lint"]["passed"]
    before = figure.with_suffix(".json").read_bytes()
    assert lint_qa() == qa
    assert figure.with_suffix(".json").read_bytes() == before
    figure.write_text(sign.replace('r="15"', 'r="9"'))
    changed = lint_qa()
    assert not changed["last_lint"]["passed"]
    assert changed["last_score"]["values"] != qa["last_score"]["values"]
    assert lint_file(figure.with_suffix(".json"), project) == []


def test_lowest_leaves_out_waived_drawings(project, figure, capsys):
    def lowest(*options):
        assert main(["--root", str(project.root), "lowest", str(figure), *options]) == 0
        return capsys.readouterr()

    assert "run wetsvg lint first" in lowest().err
    main(["--root", str(project.root), "score", str(figure)])
    capsys.readouterr()
    assert figure.stem in lowest().out
    path = figure.with_suffix(".json")
    for waiver in ({"fidelity_waiver": "Skewed."}, {"user_waiver": {"reason": "Skewed."}}):
        sidecar = json.loads(path.read_text())
        for name in ("fidelity_waiver", "user_waiver"):
            sidecar["qa"].pop(name, None)
        sidecar["qa"].update(waiver)
        path.write_text(json.dumps(sidecar))
        assert figure.stem not in lowest().out
        assert "WAIVED" in lowest("--waived").out


def shapes(project, svg):
    return [issue for issue in lint_file(svg, project) if issue.rule == "shape"]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # A small part is missing, moved, larger or cut off.
        ("</svg>", '<rect x="80" y="20" width="4" height="4" fill="#aa0000"/></svg>'),
        ('cy="40" r="15"', 'cy="42" r="15"'),
        ('r="15"', 'r="16.5"'),
        ('width="50" height="10"', 'width="47" height="10"'),
        ('width="50" height="10"', 'width="50" height="10" rx="5"'),
    ],
)
def test_a_small_difference_in_shape_is_reported(project, figure, old, new):
    text = figure.read_text()
    assert shapes(project, figure) == []
    figure.write_text(text.replace(old, new))
    issues = shapes(project, figure)
    assert issues and not any(issue.warning for issue in issues)


def test_a_difference_is_located_in_the_drawing(project, figure):
    small = '<rect x="80" y="20" width="4" height="4" fill="#aa0000"/></svg>'
    figure.write_text(figure.read_text().replace("</svg>", small))
    (difference,) = score.compare(figure, project).differences
    assert (difference.raster, difference.drawing) == ("white", "red")
    scale = 100 / score.compare(figure, project).source.shape[1]
    assert [scale * edge for edge in difference.box] == pytest.approx([80, 20, 84, 24], abs=1)
    (issue,) = shapes(project, figure)
    assert "white in the raster is red in the drawing" in issue.message


def test_a_waiver_makes_differences_in_shape_warnings(project, figure):
    sidecar = figure.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    data["qa"]["fidelity_waiver"] = "The raster is blurry; bending the drawing would be worse."
    sidecar.write_text(json.dumps(data))
    figure.write_text(figure.read_text().replace('r="15"', 'r="16.5"'))
    issues = shapes(project, figure)
    assert issues and all(issue.warning for issue in issues)


@pytest.mark.parametrize("quality", [40, 75])
def test_scan_and_jpeg_artifacts_are_not_differences(project, figure, quality):
    """Skew, blur, the halo of sharpening, dust and JPEG blocks."""
    path = (
        project.root / json.loads(figure.with_suffix(".json").read_text())["source"]["sources_path"]
    )
    with Image.open(path) as image:
        scan = image.convert("RGB").rotate(0.6, Image.Resampling.BICUBIC, fillcolor=(247, 243, 236))
    scan = scan.filter(ImageFilter.GaussianBlur(0.8)).filter(ImageFilter.UnsharpMask(2, 80, 0))
    for x, y in ((60, 60), (130, 100), (200, 190)):
        scan.paste((60, 60, 60), (x, y, x + 2, y + 2))
    data = io.BytesIO()
    scan.save(data, "JPEG", quality=quality)
    Image.open(data).save(path, format="PNG")
    assert shapes(project, figure) == []


def test_a_dark_rim_is_part_of_the_color_and_an_outline_is_not():
    image = np.full((40, 40, 3), 1.0, dtype=np.float32)
    image[:, 20:] = (0.75, 0.1, 0.1)
    image[:, 20] = (0.34, 0.02, 0.03)
    assert (score.families(image)[:, 20] == score.RED).all()
    image[:, 20] = (0.1, 0.1, 0.1)
    assert (score.families(image)[:, 20] == score.BLACK).all()


@pytest.mark.parametrize("size", [3, 5, 7])
def test_fast_morphology_is_the_same_as_that_of_scipy(size):
    noise = np.random.default_rng(size).random((60, 47))
    mask = ndimage.uniform_filter(noise, 4) > 0.5
    square = np.ones((size, size))
    assert (score._dilated(mask, size) == ndimage.binary_dilation(mask, square)).all()
    assert (score._opened(mask, size) == ndimage.binary_opening(mask, square)).all()


def test_a_dark_drawing_has_no_white_line_along_its_edge():
    render = np.zeros((40, 60, 3), dtype=np.float32)
    figure = np.array([0, 60, 0, 40], dtype=float)
    placement = score._Placement(figure, figure + 0.3)
    assert score._place(render, placement, (40, 60)).max() == 0


def test_registration_finds_the_place_of_the_figure(figure, project):
    # The fixture puts the drawing of 230 pixels at (25, 12) in a raster of 270 pixels wide.
    box = score.compare(figure, project).placement.box
    assert box == pytest.approx([25, 255, 12, 242], abs=0.3)


def test_a_missing_part_does_not_pull_the_rest_out_of_place(figure, project):
    figure.write_text(
        SIGN.replace('<rect x="25" y="65" width="50" height="10" fill="#aa0000"/>', "")
    )
    comparison = score.compare(figure, project, lambda comparison: False)
    assert comparison.placement.box == pytest.approx([25, 255, 12, 242], abs=0.3)
    assert len(comparison.differences) == 1


def test_a_result_that_cannot_be_recorded_is_reported(project, figure, monkeypatch, capsys):
    def locked(*_):
        raise PermissionError("locked")

    monkeypatch.setattr("wetsvg.lint.write_sidecar", locked)
    main(["--root", str(project.root), "lint", str(figure)])
    assert "warning: [record]" in capsys.readouterr().out


def test_a_placement_that_passes_in_score_also_passes_in_lint(project, figure, monkeypatch):
    good = score.compare(figure, project)
    bad = replace(good, render=np.full_like(good.render, score.RED))
    searches = []

    def register(render, target, accept=None):
        searches.append(accept)
        if accept:
            accept(bad)
        return bad if accept else good

    monkeypatch.setattr(score, "register", register)
    assert score.compare(figure, project, lambda c: c is good) is good
    assert score.compare(figure, project, lambda c: False) is bad
    searches.clear()
    score.compare(figure, project, lambda c: True)
    assert len(searches) == 1  # Nothing more to look for.
