"""Fidelity scores, 0-1, higher is better: how close an SVG is to its raster (SPEC §7.2).

Both images are first reduced to color families (red, blue, black, ...), because the palette
is idealized: the exact shade in a scan must not count, but a wrong color must. Then the
render is registered on the source and compared.

The simplicity score is not implemented: it needs the complexity budgets, which are TODO.
"""

from __future__ import annotations

import io
import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image
from scipy import ndimage

from . import __version__
from .config import TODO, LawConfig
from .project import Project

BLUR = 0.01
"""Sigma of the blur before SSIM, as a share of the diagonal of the source figure."""
MIN_BLUR = 2.0
"""The least sigma, in pixels: anti-aliasing is as wide in a small raster as in a large one."""
MAX_SHIFT = 0.05
"""How far registration may move an edge of the render, as a share of the figure's size."""
MAX_STRETCH = 0.03
"""How much more registration may scale one direction than the other: a circle stays round."""
MAX_SKEW = 2.0
"""How many degrees registration may turn the render: scans are often a little skewed."""
MIN_SPECK = 6
"""Areas of one color with fewer pixels than this are print or JPEG noise."""

MIN_COLOR = 0.02
"""A color family with at least this share of a figure must be in the other image as well."""
WAIVER_FLOOR = 0.90
"""Below this score a ``qa.fidelity_waiver`` does not help."""

# The color families, with a color that stands for each of them in the comparison.
WHITE, BLACK, RED, ORANGE, YELLOW, GREEN, BLUE = range(7)
_FAMILY_COLORS = np.array(
    [[1, 1, 1], [0, 0, 0], [1, 0, 0], [1, 0.5, 0], [1, 1, 0], [0, 0.6, 0], [0, 0, 1]],
    dtype=np.float32,
)
_FAMILY_NAMES = ("white", "black", "red", "orange", "yellow", "green", "blue")
_HUES = ((20, RED), (48, ORANGE), (75, YELLOW), (180, GREEN), (270, BLUE), (361, RED))


@dataclass(frozen=True)
class Comparison:
    """A source and the registered render, as maps of color families."""

    source: np.ndarray
    render: np.ndarray

    @cached_property
    def values(self) -> dict[str, float]:
        """The scores under the keys of ``qa.last_score.values`` in the sidecar schema."""
        chamfer, hausdorff = shape_distance(self.render, self.source)
        ssim = blurred_ssim(self.render, self.source)
        return {"blurred_ssim": ssim, "chamfer": chamfer, "hausdorff95": hausdorff}

    @cached_property
    def wrong_colors(self) -> list[str]:
        """The color families that only one of both images has: the scores hardly notice them."""
        source, render = (
            np.bincount(image.ravel(), minlength=len(_FAMILY_NAMES))
            / max(1, (image != WHITE).sum())
            for image in (self.source, self.render)
        )
        return [
            f"{name} is only in the {'raster' if a > b else 'drawing'}"
            for name, a, b in list(zip(_FAMILY_NAMES, source, render, strict=True))[1:]
            if max(a, b) >= MIN_COLOR and min(a, b) < max(a, b) / 4
        ]


def families(rgb: np.ndarray) -> np.ndarray:
    """The color family of every pixel of an RGB image with values 0-1."""
    high, low = rgb.max(axis=2), rgb.min(axis=2)
    chroma = high - low
    r, g, b = np.moveaxis(rgb, 2, 0)
    safe = np.where(chroma > 0, chroma, 1)
    hue = np.select(
        [high == r, high == g], [((g - b) / safe) % 6, (b - r) / safe + 2], (r - g) / safe + 4
    )
    hue = hue * 60
    result = np.select([hue < limit for limit, _ in _HUES], [family for _, family in _HUES])
    # Greens and blues are less saturated than the warm colors, in print and in the palettes.
    # Dark blue is still blue; other dark colors are black with another ink over or under it.
    pale = np.select(
        [result == GREEN, result == BLUE], [0.25, np.where(high < 0.45, 0.18, 0.25)], 0.4
    )
    gray = (chroma < pale) | ((high < 0.35) & (result != BLUE))
    return np.where(gray, np.where((high + low) / 2 < 0.55, BLACK, WHITE), result).astype(np.uint8)


def without_specks(image: np.ndarray) -> np.ndarray:
    """Replace areas smaller than MIN_SPECK by the nearest other color."""
    noise = np.zeros(image.shape, dtype=bool)
    for family in np.unique(image):
        areas, _ = ndimage.label(image == family, np.ones((3, 3)))
        sizes = np.bincount(areas.ravel())
        noise |= (areas > 0) & (sizes[areas] < MIN_SPECK)
    if not noise.any() or noise.all():
        return image
    nearest = ndimage.distance_transform_edt(noise, return_distances=False, return_indices=True)
    return image[tuple(nearest)]


def _bounds(image: np.ndarray) -> np.ndarray:
    """Left, right, top and bottom of everything that is not background."""
    ink = np.argwhere(image != WHITE)
    if not len(ink):
        return np.array([0, image.shape[1], 0, image.shape[0]], dtype=float)
    (top, left), (bottom, right) = ink.min(axis=0), ink.max(axis=0) + 1
    return np.array([left, right, top, bottom], dtype=float)


@dataclass(frozen=True)
class _Placement:
    """Where the part `figure` of a render goes in the source: in `box`, turned by `skew`."""

    figure: np.ndarray
    box: np.ndarray
    skew: float = 0.0


def _place(render: np.ndarray, placement: _Placement, shape, step=1) -> np.ndarray:
    """An RGB image on a canvas of `shape`; with a `step`, only every step-th row and column."""
    figure, box = placement.figure, placement.box
    fx = (figure[1] - figure[0]) / (box[1] - box[0])
    fy = (figure[3] - figure[2]) / (box[3] - box[2])
    angle = np.radians(placement.skew)
    turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
    matrix = np.diag([fy, fx]) @ turn
    center = np.array([box[2] + box[3], box[0] + box[1]]) / 2
    middle = np.array([figure[2] + figure[3], figure[0] + figure[1]]) / 2
    # Pixel centers are at +0.5.
    offset = middle - 0.5 - matrix @ (center - 0.5)
    # Bilinear, all channels at once: several times faster than ndimage.affine_transform.
    rows = np.arange(0, shape[0], step)[:, None]
    columns = np.arange(0, shape[1], step)[None, :]
    y, x = (
        row * rows + column * columns + first
        for (row, column), first in zip(matrix, offset, strict=True)
    )
    height, width, _ = render.shape
    inside = (y >= 0) & (y <= height - 1) & (x >= 0) & (x <= width - 1)
    y, x = y[inside], x[inside]
    top, left = np.minimum(y.astype(np.intp), height - 2), np.minimum(x.astype(np.intp), width - 2)
    down, right = ((v - w).astype(np.float32)[:, None] for v, w in ((y, top), (x, left)))
    corner = top * width + left
    pixels = render.reshape(height * width, -1)
    upper = pixels[corner] * (1 - right) + pixels[corner + 1] * right
    corner += width
    lower = pixels[corner] * (1 - right) + pixels[corner + 1] * right
    placed = np.ones((*inside.shape, 3), dtype=np.float32)  # Outside the render is paper.
    placed[inside] = upper * (1 - down) + lower * down
    return placed


def register(render: np.ndarray, source: np.ndarray) -> np.ndarray:
    """Fit the RGB render onto the figure in the source (SPEC §7.2), as color families.

    Thin lines give the search many good placements that are not the best one, so the scores
    decide between them.
    """
    images = [families(_place(render, fit, source.shape)) for fit in _fits(render, source)]
    return max(images, key=lambda image: blurred_ssim(image, source))


def _fits(render: np.ndarray, source: np.ndarray) -> Iterator[_Placement]:
    """Find placements of the render that are close to the source, each finer than the last.

    Scale, translation and a little skew. It starts with the bounding boxes and then moves each edge
    by at most MAX_SHIFT, because one stray pixel can change a bounding box.
    """
    flat = without_specks(families(render))
    figure, start = _bounds(flat), _bounds(source)
    start = _unstretched(figure, start)
    size = np.repeat([start[1] - start[0], start[3] - start[2]], 2)
    limit = np.maximum(MAX_SHIFT * size, 1)
    # The four edges, both shifts, the size and the skew. The last one moves the ends of the
    # figure by about as much as the others do.
    edges = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1], [1, 1, 0, 0]])
    edges = np.vstack([edges, [[0, 0, 1, 1]], [[-1, 1, -1, 1]], [[0, 0, 0, 0]]])
    turns = [0, 0, 0, 0, 0, 0, 0, np.degrees(2 / size.max())]
    moves = [(sign * e, sign * t) for e, t in zip(edges, turns, strict=True) for sign in (1, -1)]
    best = _Placement(figure, start)
    step = max(1.0, 0.02 * size.max())
    # First coarse, to find the place, then sharper: a strong blur hides the thin lines.
    for factor in (2, 1, 0.5):
        blur = factor * _sigma(source)
        # Blurred images change slowly, so comparing some of the pixels will do.
        skip = max(1, round(blur / 1.8))
        ours, theirs = _blur(flat, blur), _blur(source, blur)[::skip, ::skip]

        def error(placement: _Placement, ours=ours, theirs=theirs, skip=skip) -> float:
            placed = _place(ours, placement, source.shape, skip)
            return float(np.square(placed - theirs).mean())

        def allowed(box: np.ndarray, skew: float) -> bool:
            moved, stretch = np.abs(box - start), _stretch(figure, box)
            return (moved <= limit).all() and abs(stretch) <= MAX_STRETCH and abs(skew) <= MAX_SKEW

        lowest = error(best)
        while step >= 0.25:
            before = best
            for edge, turn in moves:
                box, skew = best.box + step * edge, best.skew + step * turn
                if not allowed(box, skew):
                    continue
                candidate = _Placement(figure, box, skew)
                if (value := error(candidate)) < lowest:
                    best, lowest = candidate, value
            if best is before:
                step /= 2
                continue
            # What helped once in all these directions together often helps again.
            drift, twist = best.box - before.box, best.skew - before.skew
            while allowed(box := best.box + drift, skew := best.skew + twist):
                candidate = _Placement(figure, box, skew)
                if (value := error(candidate)) >= lowest:
                    break
                best, lowest = candidate, value
        yield best
        step = 1.0


def _stretch(figure: np.ndarray, box: np.ndarray) -> float:
    """Horizontal over vertical scale, as a logarithm: 0 if both are the same."""
    (left, right, top, bottom), (x0, x1, y0, y1) = figure, box
    return float(np.log((x1 - x0) / (right - left) * (bottom - top) / (y1 - y0)))


def _unstretched(figure: np.ndarray, box: np.ndarray) -> np.ndarray:
    """The box with the same center and area that stretches the figure no more than allowed."""
    excess = _stretch(figure, box)
    excess -= np.clip(excess, -MAX_STRETCH, MAX_STRETCH) * 0.999
    x, y = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
    w, h = (box[1] - box[0]) / 2 * np.exp(-excess / 2), (box[3] - box[2]) / 2 * np.exp(excess / 2)
    return np.array([x - w, x + w, y - h, y + h])


def _diagonal(source: np.ndarray) -> float:
    left, right, top, bottom = _bounds(source)
    return float(np.hypot(right - left, bottom - top))


def _sigma(source: np.ndarray) -> float:
    return max(BLUR * _diagonal(source), MIN_BLUR)


def _blur(image: np.ndarray, sigma: float) -> np.ndarray:
    window = (sigma, sigma, 0)
    return ndimage.gaussian_filter(_FAMILY_COLORS[image], window, mode="nearest", truncate=3)


def blurred_ssim(registered: np.ndarray, source: np.ndarray) -> float:
    """SSIM after a Gaussian blur that hides anti-aliasing and JPEG noise (SPEC §7.2).

    Only the figure counts, not the empty paper around it: otherwise a small figure on a
    large canvas would always score well.
    """
    sigma = _sigma(source)
    # Blurred images change slowly, so some of the pixels will do.
    skip = max(1, int(sigma / 2))
    a, b = (_blur(image, sigma)[::skip, ::skip] for image in (registered, source))
    # The window is as wide as the blur: a narrower one would only see the blurred slopes.
    similarity = _similarity(a, b, sigma / skip)
    ink = (registered != WHITE) | (source != WHITE)
    if not ink.any():
        return 1.0
    figure = ndimage.distance_transform_edt(~ink) <= 3 * sigma
    return float(np.clip(similarity[figure[::skip, ::skip]].mean(), 0, 1))


def _similarity(a: np.ndarray, b: np.ndarray, sigma: float) -> np.ndarray:
    """The structural similarity (SSIM) around every pixel, in Gaussian windows."""

    def mean(values: np.ndarray) -> np.ndarray:
        return ndimage.gaussian_filter(values, (sigma, sigma, 0), mode="nearest", truncate=3)

    mean_a, mean_b = mean(a), mean(b)
    var_a, var_b = mean(a * a) - mean_a**2, mean(b * b) - mean_b**2
    covariance = mean(a * b) - mean_a * mean_b
    c1, c2 = 0.01**2, 0.03**2  # the usual constants, for values 0-1
    similarity = (2 * mean_a * mean_b + c1) * (2 * covariance + c2)
    similarity /= (mean_a**2 + mean_b**2 + c1) * (var_a + var_b + c2)
    return similarity.mean(axis=2)


def _edges(image: np.ndarray) -> np.ndarray:
    edges = np.zeros(image.shape, dtype=bool)
    edges[:, 1:] |= image[:, 1:] != image[:, :-1]
    edges[1:] |= image[1:] != image[:-1]
    return edges


def shape_distance(registered: np.ndarray, source: np.ndarray) -> tuple[float, float]:
    """Scores from the symmetric chamfer and 95th-percentile Hausdorff distance (SPEC §7.2).

    Measured between edges and normalized to the diagonal.
    """
    ours, theirs = _edges(registered), _edges(source)
    if not ours.any() or not theirs.any():
        same = float(ours.any() == theirs.any())
        return same, same
    to_theirs = ndimage.distance_transform_edt(~theirs)[ours]
    to_ours = ndimage.distance_transform_edt(~ours)[theirs]
    chamfer = (to_theirs.mean() + to_ours.mean()) / 2
    hausdorff = max(np.percentile(to_theirs, 95), np.percentile(to_ours, 95))
    diagonal = _diagonal(source)
    return max(0.0, 1 - chamfer / diagonal), max(0.0, 1 - float(hausdorff) / diagonal)


def _rgb(image: Image.Image) -> np.ndarray:
    """An image on white paper, as values 0-1."""
    image = image.convert("RGBA")
    paper = Image.new("RGBA", image.size, "white")
    return np.asarray(Image.alpha_composite(paper, image).convert("RGB"), dtype=np.float32) / 255


def load_source(sidecar: dict, project: Project) -> Image.Image:
    """The raster of a sidecar, without what the SVG leaves out: ``crop`` and ``ignore``."""
    source = sidecar["source"]
    with Image.open(project.root / source["sources_path"]) as file:
        image = file.convert("RGBA")
    for area in source.get("ignore", []):
        x, y = area["x"], area["y"]
        image.paste("white", (x, y, x + area["width"], y + area["height"]))
    if crop := source.get("crop"):
        x, y = crop["x"], crop["y"]
        image = image.crop((x, y, x + crop["width"], y + crop["height"]))
    return image


def render_svg(svg: Path, width: int) -> Image.Image:
    """Render with resvg, the reference renderer."""
    png = resvg_py.svg_to_bytes(svg_path=str(svg), width=width, skip_system_fonts=True)
    return Image.open(io.BytesIO(bytes(png)))


def compare(svg: Path, project: Project) -> Comparison:
    """Register the render of an SVG on the raster its sidecar names."""
    sidecar = json.loads(svg.with_suffix(".json").read_bytes())
    image = load_source(sidecar, project)
    source = without_specks(families(_rgb(image)))
    # A render of about the size of the source keeps the anti-aliasing the same.
    render = _rgb(render_svg(svg, image.width))
    return Comparison(source, without_specks(register(render, source)))


def fidelity_thresholds(config: LawConfig) -> dict[str, float]:
    """The thresholds in budgets.json that are decided, without the one for simplicity."""
    thresholds = config.budgets.get("score_thresholds", {})
    return {n: t for n, t in thresholds.items() if t != TODO and n != "simplicity"}


def failures(values: dict[str, float], config: LawConfig) -> dict[str, tuple[float, float]]:
    """The scores below their threshold in budgets.json: name -> (score, threshold)."""
    thresholds = fidelity_thresholds(config)
    return {name: (values[name], t) for name, t in thresholds.items() if values[name] < t}


def waiver(svg: Path) -> str | None:
    """Why this drawing may score a little too low: ``qa.fidelity_waiver`` in its sidecar."""
    return json.loads(svg.with_suffix(".json").read_bytes())["qa"].get("fidelity_waiver")


def shown(value: float) -> float:
    """A score in three decimals, rounded down so that it never seems to meet a threshold."""
    return math.floor(value * 1000) / 1000


def score_file(svg: Path, project: Project) -> dict[str, float]:
    """Compute the fidelity scores of one SVG and write them to ``qa.last_score`` (SPEC §7.2)."""
    values = {name: shown(v) for name, v in compare(svg, project).values.items()}
    path = svg.with_suffix(".json")
    sidecar = json.loads(path.read_bytes())
    last = sidecar["qa"].get("last_score") or {}
    if last.get("values") != values or last.get("tool_version") != __version__:
        today = date.today().isoformat()
        sidecar["qa"]["last_score"] = {"values": values, "tool_version": __version__, "date": today}
        path.write_text(json.dumps(sidecar, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return values
