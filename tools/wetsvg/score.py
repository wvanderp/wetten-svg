"""Fidelity scores, 0-1, higher is better: how close an SVG is to its raster (SPEC §7.2).

Both images are first reduced to color families (red, blue, black, ...), because the palette
is idealized: the exact shade in a scan must not count, but a wrong color must. Then the
render is registered on the source and compared.

The simplicity score is not implemented: it needs the complexity budgets, which are TODO.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from functools import cached_property, partial
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image
from scipy import ndimage

from . import __version__
from .config import TODO, LawConfig
from .project import Project
from .sidecar import record, write_sidecar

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
MAX_SIDE = 1000
"""A larger raster is shrunk to this many pixels first: the blur hides the difference."""
SAMPLES = 1.8
"""How many pixels per sigma of the blur registration compares, in each direction."""
NEAR_MISS = 16
"""With at most this many wrong pixels, a placement a fraction of a pixel away may be right.
With more it would only hide a mistake in the drawing."""
NUDGES = (1.0, 0.5, 0.25)
"""How far those placements are apart, in pixels: first large steps, then smaller ones."""
REFITS = 2
"""How many times the drawing is fitted again without the places that differ."""
MIN_SPECK = 6
"""Areas of one color with fewer pixels than this are print or JPEG noise."""

GRAY_RANGE = (0.4, 0.7)
"""The lightness of gray: darker is black, lighter is white."""
OLIVE = 0.8
"""The green ink of some laws has the hue of yellow, but is darker than this."""
MIN_AREA = 3
"""Gray and olive are also what the blurred edge of a black shape on white or yellow looks
like. They count only where they are at least this many pixels wide."""
SCREEN_DOTS = 100
"""A raster with this many dots close together is printed with a halftone screen."""

MIN_COLOR = 0.02
"""A color family with at least this share of a figure must be in the other image as well."""
EDGE_SHIFT = 0.003
"""How far an edge may be off, as a share of the diagonal, before it is another shape: paper
stretches and a scanner is not exact."""
MIN_EDGE_SHIFT = 2.0
"""The least of that, in pixels: an edge in a scan is hardly more exact than its pixels."""
FAINT = 0.15
"""The least contrast, 0-1, of a line that is too thin or too pale to have a color family."""
SHADE = 0.25
"""How far a color must be from every color around it in the other image, 0-1, after the inks of
the scan are fitted to those of the drawing. Less is another shade, not another shape."""
MIN_DIFFERENCE = 8
"""A smaller difference in shape, in pixels, is noise."""
WAIVER_FLOOR = 0.86
"""Below this score a ``qa.fidelity_waiver`` does not help. It is just under the lowest score of a
clean drawing without a user waiver: 0.874 in the linter, for BPR-B7-N002, whose lamps are printed
off center."""

# The color families, with a color that stands for each of them in the comparison.
WHITE, BLACK, RED, ORANGE, YELLOW, GREEN, BLUE, GRAY = range(8)
_FAMILY_COLORS = np.array(
    [
        *([1, 1, 1], [0, 0, 0], [1, 0, 0], [1, 0.5, 0]),
        *([1, 1, 0], [0, 0.6, 0], [0, 0, 1], [0.5, 0.5, 0.5]),
    ],
    dtype=np.float32,
)
_FAMILY_NAMES = ("white", "black", "red", "orange", "yellow", "green", "blue", "gray")
# Traffic yellow is 46 degrees in some prints, and traffic orange is at most 40.
_HUES = ((20, RED), (43, ORANGE), (75, YELLOW), (180, GREEN), (270, BLUE), (361, RED))


@dataclass(frozen=True)
class _Target:
    """A source as color families, with what every comparison with it needs."""

    image: np.ndarray
    rgb: np.ndarray

    @cached_property
    def diagonal(self) -> float:
        left, right, top, bottom = _bounds(self.image)
        return float(np.hypot(right - left, bottom - top))

    @cached_property
    def sigma(self) -> float:
        return max(BLUR * self.diagonal, MIN_BLUR)

    @cached_property
    def blurred(self) -> np.ndarray:
        return _blur(self.image, self.sigma, max(1, int(self.sigma / 2)))

    @cached_property
    def on_paper(self) -> _OnPaper:
        return _OnPaper(self.image)


@dataclass(frozen=True)
class _OnPaper:
    """Color families with paper around them, blurred for registration.

    A figure can fill its canvas: only with paper around it does its outline have a slope.
    """

    image: np.ndarray

    @cached_property
    def _soft(self) -> dict[float, tuple[np.ndarray, int, int]]:
        return {}

    def soft(self, sigma: float) -> tuple[np.ndarray, int, int]:
        """The blurred colors in blocks of pixels, the size of a block and the blocks of margin.

        A blurred image changes slowly, so it can do with fewer pixels. To shrink it first makes
        the blur many times faster.
        """
        if sigma not in self._soft:
            block = max(1, round(sigma / SAMPLES))
            margin = math.ceil(3 * sigma / block) + 2
            height, width = self.image.shape
            pad = [(margin * block, margin * block + -n % block) for n in (height, width)]
            colors = _FAMILY_COLORS[np.pad(self.image, pad)]
            if block > 1:
                rows, columns = colors.shape[0] // block, colors.shape[1] // block
                colors = np.add.reduceat(colors, np.arange(rows) * block, axis=0)
                colors = np.add.reduceat(colors, np.arange(columns) * block, axis=1) / block**2
            window = (sigma / block, sigma / block, 0)
            blurred = ndimage.gaussian_filter(colors, window, mode="nearest", truncate=3)
            self._soft[sigma] = blurred, block, margin
        return self._soft[sigma]


@dataclass(frozen=True)
class Difference:
    """A place where the drawing has another shape than the raster."""

    raster: str
    drawing: str
    area: int
    """In pixels of the raster."""
    box: tuple[float, float, float, float]
    """Left, top, right and bottom, in pixels of the render."""


@dataclass(frozen=True)
class Comparison:
    """A source and the registered render, as maps of color families."""

    target: _Target
    render: np.ndarray
    rgb: np.ndarray
    """The registered render in its own colors."""
    placement: _Placement

    @property
    def source(self) -> np.ndarray:
        return self.target.image

    @cached_property
    def values(self) -> dict[str, float]:
        """The scores under the keys of ``qa.last_score.values`` in the sidecar schema."""
        chamfer, hausdorff = shape_distance(self.render, self.target)
        ssim = blurred_ssim(self.render, self.target)
        return {"blurred_ssim": ssim, "chamfer": chamfer, "hausdorff95": hausdorff}

    @cached_property
    def differences(self) -> list[Difference]:
        """Every place where the shapes differ, the largest first (SPEC §7.2)."""
        return shape_differences(self)

    @cached_property
    def _areas(self) -> np.ndarray:
        return _different_areas(self)

    @property
    def wrong(self) -> np.ndarray:
        """The pixels of all `differences`."""
        return self._areas > 0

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
    """The color family of every pixel of an RGB image with values 0-1.

    Gray and olive green are areas, and not the blurred edges between other colors.
    """
    r, g, b = np.moveaxis(rgb, 2, 0).copy()
    high, low = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    chroma = high - low
    safe = np.where(chroma > 0, chroma, 1)
    hue = np.select(
        [high == r, high == g], [((g - b) / safe) % 6, (b - r) / safe + 2], (r - g) / safe + 4
    )
    hue = hue * 60
    hues = np.select([hue < limit for limit, _ in _HUES], [family for _, family in _HUES])
    # The ink of a scan is grainy, and orange and yellow lie close together: single grains of an
    # orange print are yellow. The average of the ink around a pixel tells which of the two it is.
    warm = (chroma >= 0.4) & (hue >= _HUES[0][0]) & (hue < _HUES[2][0])
    if warm.any():
        share = ndimage.uniform_filter(warm.astype(np.float32), 5)
        ink = ndimage.uniform_filter(np.where(warm, hue, 0).astype(np.float32), 5)
        mean = ink[warm] / np.maximum(share[warm], 1e-6)
        hues[warm] = np.where(mean < _HUES[1][0], ORANGE, YELLOW)
    result = hues
    # Greens and blues are less saturated than the warm colors, in print and in the palettes.
    # Dark blue is still blue; other dark colors are black with another ink over or under it.
    pale = np.select(
        [result == GREEN, result == BLUE], [0.25, np.where(high < 0.45, 0.18, 0.25)], 0.4
    )
    neutral = (chroma < pale) | ((high < 0.35) & (result != BLUE))
    lightness = (high + low) / 2
    gray = neutral & (chroma < 0.15) & (lightness > GRAY_RANGE[0]) & (lightness < GRAY_RANGE[1])
    area = _wide(gray)
    # A line of less than a pixel is pale in a raster. It counts when it stands out from the paper
    # around it. The blurred edge of a black or gray shape is not a line, and a pale line with a
    # hue is the edge of that color.
    darkest = ndimage.minimum_filter(lightness, 5)
    contrast = ndimage.maximum_filter(lightness, 5) - darkest
    shapes = area | _wide(lightness < 0.55)
    line = (chroma < 0.15) & (contrast > 0.2)
    line &= ~_dilated(shapes, 5)
    limit = np.where(line, np.maximum(darkest + contrast / 2, 0.55), 0.55)
    result = np.where(neutral, np.where(lightness < limit, BLACK, WHITE), result)
    # The ink is grainy in some scans: a pixel that is only a little blue belongs to the blue
    # around it. Real black has no hue.
    faint = (result == BLACK) & (chroma > 0.1) & (hue >= 180) & (hue < 300)
    around = ndimage.uniform_filter((result == BLUE).astype(np.float32), 5)
    result[faint & (around > 0.3)] = BLUE
    # Resampling and JPEG leave a dark rim along the edge of red. It is still a little red; a real
    # black outline has black without a hue in it.
    black = result == BLACK
    rim = black & (hues == RED) & (chroma > 0.3)
    rim &= ~_dilated(black & ~rim, 5)
    result[rim & _dilated(result == RED, 3)] = RED
    # In the same way a thin white line on blue is light blue in a raster. But the edge of a white
    # shape is not a line, and a larger area of light blue is water.
    light = (result == BLUE) & (lightness > 0.5)
    light &= ~_opened(light, 7)
    light &= ~_dilated(_wide(result == WHITE), 5)
    result[light & (contrast > 0.2) & (lightness > darkest + contrast / 2)] = WHITE
    olive = (chroma > 0.25) & (hue >= 45) & (hue < 100) & (high < OLIVE) & (high >= 0.35)
    result[_wide(olive)] = GREEN
    result[gray & _dilated(area, 3)] = GRAY
    return result.astype(np.uint8)


def _wide(mask: np.ndarray) -> np.ndarray:
    """The parts of a mask that are at least MIN_AREA pixels wide."""
    return _opened(mask, MIN_AREA)


def _dilated(mask: np.ndarray, size: int) -> np.ndarray:
    """``ndimage.binary_dilation`` with a square of an odd size, but many times faster."""
    for _ in range(size // 2):
        wider = mask.copy()
        wider[1:] |= mask[:-1]
        wider[:-1] |= mask[1:]
        mask = wider.copy()
        mask[:, 1:] |= wider[:, :-1]
        mask[:, :-1] |= wider[:, 1:]
    return mask


def _opened(mask: np.ndarray, size: int) -> np.ndarray:
    """``ndimage.binary_opening`` with a square of an odd size, but many times faster."""
    # Outside the image is nothing, so a shape is not wide there.
    outside = np.pad(~mask, size // 2, constant_values=True)
    margin = slice(size // 2, -(size // 2))
    return _dilated(~_dilated(outside, size)[margin, margin], size)


def _disk(radius: int) -> np.ndarray:
    y, x = np.mgrid[-radius : radius + 1, -radius : radius + 1]
    return x * x + y * y <= radius * radius + 0.5


def _dots(tone: np.ndarray) -> np.ndarray:
    """The centers of dark dots: every direction gets lighter within three pixels.

    In a line, and at the edge of a larger shape, at least one direction does not.
    """
    dots = tone <= ndimage.minimum_filter(tone, 3)
    padded = np.pad(tone, 3, mode="edge")
    rows, columns = tone.shape

    def moved(dy: int, dx: int) -> np.ndarray:
        return padded[3 + dy : 3 + dy + rows, 3 + dx : 3 + dx + columns]

    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        one, other = (
            np.max([moved(sign * k * dy, sign * k * dx) for k in (1, 2, 3)], axis=0)
            for sign in (1, -1)
        )
        dots &= np.minimum(one, other) - tone > 0.12
    areas, count = ndimage.label(dots, np.ones((3, 3)))
    centers = np.zeros_like(dots)
    if count:
        middle = np.array(ndimage.center_of_mass(dots, areas, range(1, count + 1)))
        centers[tuple(middle.round().astype(int).T)] = True
    return centers


def _screened(dots: np.ndarray, neighbors: int, least: int) -> np.ndarray:
    """The areas between dots that have enough other dots around them."""
    around = ndimage.convolve(dots.astype(int), _disk(5).astype(int), mode="constant")
    dots = dots & (around > neighbors)
    # Dots of one screen are at most six pixels apart.
    parts, count = ndimage.label(ndimage.binary_dilation(dots, _disk(3)), np.ones((3, 3)))
    sizes = np.bincount(parts[dots], minlength=count + 1)
    return _closed(dots & (sizes[parts] >= least), 3)


def _closed(mask: np.ndarray, radius: int) -> np.ndarray:
    padded = ndimage.binary_closing(np.pad(mask, 2 * radius), _disk(radius))
    return padded[2 * radius : -2 * radius, 2 * radius : -2 * radius]


def without_screen(rgb: np.ndarray) -> np.ndarray:
    """Mix the inks of a halftone screen, as the eye does, in an RGB image with values 0-1.

    The scans print gray as black dots on white, and green as blue dots on yellow.
    """
    tone = rgb.mean(axis=2)
    dark, light = _dots(tone), _dots(1 - tone)
    area = _screened(dark, 3, 20) | _screened(light, 3, 20)
    if (dark & area).sum() < SCREEN_DOTS:
        return rgb
    # Now that there is a screen, a few dots are enough: thin letters are only one dot wide.
    area |= _screened(dark, 1, 4) | _screened(light, 1, 4)
    # The outermost dots stick out of the area by half a dot. What is larger than a dot is not
    # part of the screen: a black shape, or white lettering.
    solid = _opened(tone < 0.45, 5)
    solid |= _opened(rgb.min(axis=2) > 0.8, 3)
    area = ndimage.binary_dilation(area, _disk(2)) & ~solid
    weight = ndimage.gaussian_filter(area.astype(np.float32), 3)[..., None]
    ink = ndimage.gaussian_filter(rgb * area[..., None], (3, 3, 0)) / np.maximum(weight, 1e-6)
    # The paper shows through a gray screen, but in a colored one white can only be lettering.
    colored = ink.max(axis=2) - ink.min(axis=2) > 0.25
    area &= ~(colored & (rgb.min(axis=2) > 0.5))
    return np.where(area[..., None], ink, rgb)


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

    @cached_property
    def transform(self) -> tuple[np.ndarray, np.ndarray]:
        """The matrix and offset that take a (row, column) of the source to one of the render."""
        figure, box = self.figure, self.box
        fx = (figure[1] - figure[0]) / (box[1] - box[0])
        fy = (figure[3] - figure[2]) / (box[3] - box[2])
        angle = np.radians(self.skew)
        turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
        matrix = np.diag([fy, fx]) @ turn
        center = np.array([box[2] + box[3], box[0] + box[1]]) / 2
        middle = np.array([figure[2] + figure[3], figure[0] + figure[1]]) / 2
        # Pixel centers are at +0.5.
        return matrix, middle - 0.5 - matrix @ (center - 0.5)


def _sampled(
    image: np.ndarray, matrix: np.ndarray, offset: np.ndarray, grid: tuple, outside: np.ndarray
) -> np.ndarray:
    """The values of an image at ``matrix @ (row, column) + offset``, for the rows and columns of
    `grid`: bilinear, all channels at once, which is much faster than ndimage.affine_transform."""
    rows, columns = grid
    y, x = (
        row * rows + column * columns + first
        for (row, column), first in zip(matrix, offset, strict=True)
    )
    height, width, channels = image.shape
    # The outermost pixels reach half a pixel beyond their centers.
    inside = (y >= -0.5) & (y <= height - 0.5) & (x >= -0.5) & (x <= width - 0.5)
    y, x = y[inside].clip(0, height - 1), x[inside].clip(0, width - 1)
    top, left = np.minimum(y.astype(np.intp), height - 2), np.minimum(x.astype(np.intp), width - 2)
    down, right = ((v - w).astype(np.float32)[:, None] for v, w in ((y, top), (x, left)))
    corner = top * width + left
    pixels = image.reshape(height * width, channels)
    # The same as pixels[corner], but faster.
    upper = pixels.take(corner, axis=0) * (1 - right) + pixels.take(corner + 1, axis=0) * right
    corner += width
    lower = pixels.take(corner, axis=0) * (1 - right) + pixels.take(corner + 1, axis=0) * right
    result = np.empty((*inside.shape, channels), dtype=np.float32)
    result[:] = outside
    result[inside] = upper * (1 - down) + lower * down
    return result


def _grid(shape: tuple[int, int], step: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Every step-th row and column."""
    return np.arange(0, shape[0], step)[:, None], np.arange(0, shape[1], step)[None, :]


def _place(render: np.ndarray, placement: _Placement, shape: tuple[int, int]) -> np.ndarray:
    """An RGB image on a canvas of `shape`. Outside the render is paper."""
    return _sampled(render, *placement.transform, _grid(shape), np.ones(3, dtype=np.float32))


def register(
    render: np.ndarray, target: _Target, accept: Callable[[Comparison], bool] | None = None
) -> Comparison:
    """Fit the RGB render onto the figure in the source (SPEC §7.2).

    Thin lines give the search several good placements, so the scores decide between them. With
    `accept` the search ends at the first placement that is good enough. If there is none, the one
    with the least difference in shape counts.
    """
    flat = _OnPaper(without_specks(families(render)))
    best, highest = None, (-math.inf, -math.inf)

    def better(fit: _Placement) -> bool:
        """Try a placement, and tell whether it is the best one so far."""
        nonlocal best, highest
        placed = _place(render, fit, target.image.shape)
        comparison = Comparison(target, without_specks(families(placed)), placed, fit)
        if accept and accept(comparison):
            raise _Accepted(comparison)
        wrong = int(comparison.wrong.sum()) if accept else 0
        value = (-wrong, comparison.values["blurred_ssim"])
        if value <= highest:
            return False
        best, highest = comparison, value
        return True

    try:
        rest = []
        for start, (*coarser, finest) in _searches(flat, target):
            rest += coarser[::-1]
            fit, refits = finest, REFITS
            while better(fit) and highest[0] and refits:
                # A part that is wrong pulls the drawing out of place, and then the parts that are
                # right differ too. So fit it again on the places that do agree.
                refits -= 1
                sigma = 0.5 * target.sigma
                ignore = ndimage.distance_transform_edt(~best.wrong) <= 4 * sigma
                fit = _fit(flat, fit, start, target, sigma, ignore)
        if highest[0] < -NEAR_MISS or highest[1] < WAIVER_FLOOR - 0.05:
            return best
        for fit in rest:
            better(fit)
        # A pixel more or less decides now, and a line of one pixel wide depends on where exactly
        # it is on the grid.
        for nudge in NUDGES:
            for x, y, w, h in _NUDGES:
                step = nudge * np.array([x - w, x + w, y - h, y + h])
                while better(replace(best.placement, box=best.placement.box + step)):
                    pass  # What helped once often helps again.
    except _Accepted as accepted:
        return accepted.comparison
    return best


_NUDGES = [tuple(sign * n for n in axis) for axis in np.eye(4, dtype=int) for sign in (1, -1)]
"""Right, left, down, up, wider, narrower, higher and lower."""


class _Accepted(Exception):
    """A placement is good enough, so the search can end."""

    def __init__(self, comparison: Comparison) -> None:
        self.comparison = comparison


def _starts(flat: np.ndarray, source: np.ndarray) -> list[np.ndarray]:
    """Boxes in the source where the figure of the render may be."""
    figure, box = _bounds(flat), _bounds(source)
    # A pale frame can be missing from the bounding box of the source. Then the place of the figure
    # on its canvas is the better start.
    scale = np.repeat([source.shape[1] / flat.shape[1], source.shape[0] / flat.shape[0]], 2)
    canvas = figure * scale
    far = np.abs(canvas - box).max() > 0.01 * max(source.shape)
    return [_unstretched(figure, start) for start in ([box, canvas] if far else [box])]


def _searches(flat: _OnPaper, target: _Target) -> Iterator[tuple[np.ndarray, list[_Placement]]]:
    """From every start: placements of the render that are close to the source, each finer than the
    last. Scale, translation and a little skew.

    First with a strong blur, to find the place, then sharper: a strong blur hides the thin lines.
    """
    figure = _bounds(flat.image)
    searches: list[list[_Placement]] = []
    for start in _starts(flat.image, target.image):
        found: list[_Placement] = []
        for factor in (2, 1, 0.5):
            first = found[-1] if found else _Placement(figure, start)
            found.append(_fit(flat, first, start, target, factor * target.sigma))
            if any(_near(found[-1], other[len(found) - 1]) for other in searches):
                break  # Another start already led here.
        else:
            searches.append(found)
            yield start, found


def _near(one: _Placement, other: _Placement) -> bool:
    return np.abs(one.box - other.box).max() < 0.1 and abs(one.skew - other.skew) < 0.05


def _fit(
    flat: _OnPaper,
    first: _Placement,
    start: np.ndarray,
    target: _Target,
    sigma: float,
    ignore: np.ndarray | None = None,
) -> _Placement:
    """The placement near `first` with the least squared error between the blurred images.

    This is the Levenberg-Marquardt method: the slopes of the image tell in which direction, and
    about how far, every edge has to move, so a few steps are enough. An edge moves at most
    MAX_SHIFT from `start`, because one stray pixel can change a bounding box. The pixels in the
    mask `ignore` do not count.
    """
    figure = first.figure
    size = np.repeat([start[1] - start[0], start[3] - start[2]], 2)
    limit = np.maximum(MAX_SHIFT * size, 1)
    # A step of one in each of the four edges and the skew moves the figure by about a pixel.
    unit = np.array([1, 1, 1, 1, np.degrees(2 / size.max())])
    ours, block, margin = flat.soft(sigma)
    theirs, _, edge = target.on_paper.soft(sigma)
    # Only the blocks that are completely in the source.
    height, width = (n // block for n in target.image.shape)
    theirs = theirs[edge : edge + height, edge : edge + width]
    stack = np.concatenate([ours, *np.gradient(ours, axis=(0, 1))], axis=2)
    outside = np.repeat(np.array([1, 0, 0], dtype=np.float32), 3)
    center = (block - 1) / 2
    grid = _grid(theirs.shape[:2])
    ignored = None
    if ignore is not None:
        ignored = ignore[int(center) :: block, int(center) :: block][:height, :width]
    # The row and column of every block in pixels, over its size: the slopes are per block.
    where = [(np.broadcast_to(v, (height, width)) + center / block) for v in grid]
    where = [v.astype(np.float32) for v in (*where, np.full((height, width), 1 / block))]

    def placement(values: np.ndarray) -> _Placement:
        return _Placement(figure, values[:4], float(values[4]))

    def flattened(values: np.ndarray) -> np.ndarray:
        matrix, offset = placement(values).transform
        return np.column_stack([matrix, offset]).ravel()

    def error(values: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
        """The error, and the slopes and the difference of every pixel."""
        matrix, offset = placement(values).transform
        # From pixels to blocks, of which the first ones are margin.
        offset = (matrix @ [center, center] + offset - center) / block + margin
        placed = _sampled(stack, matrix, offset, grid, outside)
        difference = placed[..., :3] - theirs
        if ignore is not None:
            placed[ignored] = 0
            difference[ignored] = 0
        return float(np.square(difference).sum()), placed[..., 3:], difference

    def allowed(values: np.ndarray) -> np.ndarray:
        box = _unstretched(figure, values[:4].clip(start - limit, start + limit))
        return np.append(box, values[4].clip(-MAX_SKEW, MAX_SKEW))

    values = np.append(first.box, first.skew)
    lowest, slopes, difference = error(values)
    damping = 1e-3
    for _ in range(20):
        # How the error changes with the six numbers of the transform, and with those the five
        # values that they depend on.
        parts = np.stack(
            [(slopes[..., i : i + 3] * w[..., None]).ravel() for i in (0, 3) for w in where]
        )
        nudges = np.diag(unit * 0.01)
        chain = np.stack(
            [(flattened(values + n) - flattened(values - n)) / (2 * n.sum()) for n in nudges],
            axis=1,
        )
        slope = chain.T @ (parts @ difference.ravel())
        curve = chain.T @ (parts @ parts.T) @ chain
        step = 0.0
        for _ in range(4):
            damped = curve + np.diag(damping * np.diag(curve) + 1e-9)
            candidate = allowed(values - np.linalg.solve(damped, slope))
            step = np.abs((candidate - values) / unit).max()
            if step < 0.02:
                break
            tried = error(candidate)
            if tried[0] < lowest:
                values = candidate
                lowest, slopes, difference = tried
                damping = max(damping / 10, 1e-6)
                break
            step, damping = 0.0, max(damping * 10, 1e-2)
        if step < 0.05:
            break
    return placement(values)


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


def _blur(image: np.ndarray, sigma: float, skip: int = 1) -> np.ndarray:
    """Every skip-th row and column of the blurred colors."""
    blur = partial(ndimage.gaussian_filter1d, sigma=sigma, mode="nearest", truncate=3)
    return blur(blur(_FAMILY_COLORS[image], axis=0)[::skip], axis=1)[:, ::skip]


def blurred_ssim(registered: np.ndarray, target: _Target) -> float:
    """SSIM after a Gaussian blur that hides anti-aliasing and JPEG noise (SPEC §7.2).

    Only the figure counts, not the empty paper around it: otherwise a small figure on a
    large canvas would always score well.
    """
    sigma = target.sigma
    # Blurred images change slowly, so some of the pixels will do.
    skip = max(1, int(sigma / 2))
    a, b = _blur(registered, sigma, skip), target.blurred
    # The window is as wide as the blur: a narrower one would only see the blurred slopes.
    similarity = _similarity(a, b, sigma / skip)
    ink = (registered != WHITE) | (target.image != WHITE)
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


def shape_distance(registered: np.ndarray, target: _Target) -> tuple[float, float]:
    """Scores from the symmetric chamfer and 95th-percentile Hausdorff distance (SPEC §7.2).

    Measured between edges and normalized to the diagonal.
    """
    ours, theirs = _edges(registered), _edges(target.image)
    if not ours.any() or not theirs.any():
        same = float(ours.any() == theirs.any())
        return same, same
    to_theirs = ndimage.distance_transform_edt(~theirs)[ours]
    to_ours = ndimage.distance_transform_edt(~ours)[theirs]
    chamfer = (to_theirs.mean() + to_ours.mean()) / 2
    hausdorff = max(np.percentile(to_theirs, 95), np.percentile(to_ours, 95))
    diagonal = target.diagonal
    return max(0.0, 1 - chamfer / diagonal), max(0.0, 1 - float(hausdorff) / diagonal)


@dataclass(frozen=True)
class _Layer:
    """One of the two images, as color families and in its own colors."""

    image: np.ndarray
    rgb: np.ndarray

    @cached_property
    def thin(self) -> np.ndarray:
        """The pixels of lines and tips that are less than MIN_AREA wide."""
        return ~np.any([_wide(self.image == f) for f in np.unique(self.image)], axis=0)


def _fitted(target: _Target, render: np.ndarray, rgb: np.ndarray) -> np.ndarray:
    """The scan with its paper and inks as close as possible to the colors of the drawing.

    Only the places where both have the same color family count. Otherwise the fit would paint over
    what is missing in the drawing.
    """
    same = target.image == render
    inks = np.concatenate([target.rgb, np.ones_like(rgb[..., :1])], axis=2)
    family = np.where(same, render, len(_FAMILY_NAMES))
    # Most of an image is paper: without weights the fit would only be good there.
    count = np.bincount(family.ravel(), minlength=len(_FAMILY_NAMES) + 1).astype(np.float32)
    weights = 1 / np.maximum(count, 1)
    weights[-1] = 0
    known = inks.reshape(-1, 4)
    wanted = (rgb - target.rgb).reshape(-1, 3)
    weighted = (known * weights[family.ravel()][:, None]).T
    # A little ridge keeps the inks that both do not share as they are.
    change = np.linalg.solve(weighted @ known + 0.01 * np.eye(4), weighted @ wanted)
    return (target.rgb + inks @ change.astype(np.float32)).clip(0, 1)


def _unexplained(ours: _Layer, theirs: _Layer, reach: float) -> np.ndarray:
    """The pixels of one image that nothing within `reach` in the other explains.

    A color counts as explained when it lies between the colors around the same place in the other
    image: that is what a shifted or blurred edge looks like. Both the color families and the
    colors themselves have to be unexplained: the families alone make a large difference of a
    small one in shade, near the limit between two of them.
    """
    result = ours.image != theirs.image
    # At the edge of the raster half of the evidence is cut off.
    radius, edge = int(reach), math.ceil(reach)
    inside = np.zeros_like(result)
    inside[edge:-edge, edge:-edge] = True
    # Where both have the same color nothing is wrong: only look around the other pixels.
    places = np.flatnonzero(result & inside)
    y, x = np.mgrid[-radius : radius + 1, -radius : radius + 1]
    near = (y * result.shape[1] + x)[x * x + y * y <= reach * reach]

    def around(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        colors = image.reshape(-1, 3)
        low = high = colors[places]
        for step in near:
            color = colors[places + step]
            low, high = np.minimum(low, color), np.maximum(high, color)
        return low, high

    low, high = around(_FAMILY_COLORS[theirs.image])
    family = _FAMILY_COLORS[ours.image.ravel()[places]]
    even = (low == high).all(axis=1)
    wrong = ((family < low) | (family > high)).any(axis=1)
    places, even = places[wrong], even[wrong]
    low, high = around(theirs.rgb)
    color = ours.rgb.reshape(-1, 3)[places]
    wrong = ((color < low - SHADE) | (color > high + SHADE)).any(axis=1)
    places, even = places[wrong], even[wrong]
    # A very thin line is pale, and can be missing from the color families. It is there if the
    # colors vary.
    low, high = around(ndimage.gaussian_filter(theirs.rgb, (0.5, 0.5, 0)))
    pale = (even | ours.thin.ravel()[places]) & ((high - low).max(axis=1) > FAINT)
    result[:] = False
    result.flat[places[~pale]] = True
    return result


def _different_areas(comparison: Comparison) -> np.ndarray:
    """The pixels that differ in shape, with a number for each place, and 0 elsewhere."""
    target, render = comparison.target, comparison.render
    reach = max(EDGE_SHIFT * target.diagonal, MIN_EDGE_SHIFT)
    scan = _Layer(target.image, _fitted(target, render, comparison.rgb))
    drawing = _Layer(render, comparison.rgb)
    wrong = _unexplained(scan, drawing, reach) | _unexplained(drawing, scan, reach)
    # The remains of one wrong shape lie close together: report them once.
    areas, _ = ndimage.label(ndimage.binary_dilation(wrong, _disk(math.ceil(reach))))
    areas[~wrong] = 0
    noise = np.bincount(areas.ravel()) < MIN_DIFFERENCE
    areas[noise[areas]] = 0
    return areas


def shape_differences(comparison: Comparison) -> list[Difference]:
    """Where one image has a shape that the other does not have, the largest first (SPEC §7.2).

    The scores are averages: in a large drawing a small wrong shape hardly changes them. Here each
    place counts for itself.
    """
    target, render, areas = comparison.target, comparison.render, comparison._areas
    matrix, offset = comparison.placement.transform
    result = []
    for index, where in enumerate(ndimage.find_objects(areas), 1):
        if where is None:
            continue
        part = areas[where] == index
        pairs = target.image[where][part] * len(_FAMILY_NAMES) + render[where][part]
        theirs, ours = divmod(int(np.bincount(pairs).argmax()), len(_FAMILY_NAMES))
        rows, columns = where
        ends = np.array(
            [[r, c] for r in (rows.start, rows.stop) for c in (columns.start, columns.stop)]
        )
        corners = (ends - 0.5) @ matrix.T + offset + 0.5
        (top, left), (bottom, right) = corners.min(axis=0), corners.max(axis=0)
        box = (float(left), float(top), float(right), float(bottom))
        result.append(Difference(_FAMILY_NAMES[theirs], _FAMILY_NAMES[ours], int(part.sum()), box))
    return sorted(result, key=lambda difference: -difference.area)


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
    # What is ignored becomes background: paper, or the dark of a night scene.
    background = _background(image) if source.get("ignore") else None
    for area in source.get("ignore", []):
        x, y = area["x"], area["y"]
        image.paste(background, (x, y, x + area["width"], y + area["height"]))
    if crop := source.get("crop"):
        x, y = crop["x"], crop["y"]
        image = image.crop((x, y, x + crop["width"], y + crop["height"]))
    return image


def _background(image: Image.Image) -> tuple[int, ...]:
    """The most common color of a raster: the paper, or the dark of a night scene."""
    pixels = np.asarray(image).reshape(-1, len(image.getbands()))
    bins = pixels[:, :3].astype(np.int32) // 32
    keys = bins[:, 0] * 64 + bins[:, 1] * 8 + bins[:, 2]
    common = np.bincount(keys).argmax()
    return tuple(int(v) for v in np.median(pixels[keys == common], axis=0))


def render_svg(svg: Path, width: int) -> Image.Image:
    """Render with resvg, the reference renderer."""
    png = resvg_py.svg_to_bytes(svg_path=str(svg), width=width, skip_system_fonts=True)
    return Image.open(io.BytesIO(bytes(png)))


def compare(
    svg: Path, project: Project, accept: Callable[[Comparison], bool] | None = None
) -> Comparison:
    """Register the render of an SVG on the raster its sidecar names.

    The best placement counts, or the first one that `accept` is happy with.
    """
    sidecar = json.loads(svg.with_suffix(".json").read_bytes())
    # The dots of a halftone screen are gone when the raster is shrunk, so mix them before.
    rgb = _shrunk(without_screen(_rgb(load_source(sidecar, project))))
    target = _Target(without_specks(families(rgb)), rgb)
    # A render of about the size of the source keeps the anti-aliasing the same.
    render = _rgb(render_svg(svg, rgb.shape[1]))
    if not accept:
        return register(render, target)
    accepted = False

    def check(comparison: Comparison) -> bool:
        nonlocal accepted
        accepted = accept(comparison)
        return accepted

    found = register(render, target, check)
    if not accepted:
        # The search for the least difference in shape can miss a placement that passes, and that
        # the search for the best scores does find.
        best = register(render, target)
        if accept(best):
            return best
    return found


def _shrunk(rgb: np.ndarray) -> np.ndarray:
    """An RGB image with values 0-1, at most MAX_SIDE pixels high and wide."""
    scale = MAX_SIDE / max(rgb.shape)
    if scale >= 1:
        return rgb
    size = (round(rgb.shape[1] * scale), round(rgb.shape[0] * scale))
    image = Image.fromarray((rgb * 255).round().astype(np.uint8))
    return np.asarray(image.resize(size, Image.Resampling.BOX), dtype=np.float32) / 255


def fidelity_thresholds(config: LawConfig) -> dict[str, float]:
    """The thresholds in budgets.json that are decided, without the one for simplicity."""
    thresholds = config.budgets.get("score_thresholds", {})
    return {n: t for n, t in thresholds.items() if t != TODO and n != "simplicity"}


def failures(values: dict[str, float], config: LawConfig) -> dict[str, tuple[float, float]]:
    """The scores below their threshold in budgets.json: name -> (score, threshold)."""
    thresholds = fidelity_thresholds(config)
    return {name: (values[name], t) for name, t in thresholds.items() if values[name] < t}


def waiver(svg: Path) -> str | None:
    """Why this drawing may score too low: a waiver of the user, or ``qa.fidelity_waiver``."""
    qa = json.loads(svg.with_suffix(".json").read_bytes())["qa"]
    if user := qa.get("user_waiver"):
        return user["reason"]
    return qa.get("fidelity_waiver")


def waiver_floor(svg: Path) -> float:
    """Below this score the waiver of this drawing does not help."""
    qa = json.loads(svg.with_suffix(".json").read_bytes())["qa"]
    return qa.get("user_waiver", {}).get("min_score", WAIVER_FLOOR)


def shown(value: float) -> float:
    """A score in three decimals, rounded down so that it never seems to meet a threshold."""
    return math.floor(value * 1000) / 1000


def score_file(svg: Path, project: Project) -> dict[str, float]:
    """Compute the fidelity scores of one SVG and write them to ``qa.last_score`` (SPEC §7.2)."""
    path = svg.with_suffix(".json")
    sidecar = json.loads(path.read_bytes())
    if rate(svg, project, sidecar):
        write_sidecar(path, sidecar)
    return sidecar["qa"]["last_score"]["values"]


def rate(svg: Path, project: Project, sidecar: dict) -> bool:
    """Put the fidelity scores of one SVG in its loaded sidecar. False if they are the same."""
    values = {name: shown(v) for name, v in compare(svg, project).values.items()}
    result = {"values": values, "svg_sha256": drawing_hash(svg), "tool_version": __version__}
    return record(sidecar, "last_score", result)


def drawing_hash(svg: Path) -> str:
    """The same for every line ending, because git changes those."""
    return hashlib.sha256(svg.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def is_current(svg: Path) -> bool:
    """Whether ``qa.last_score`` is about the drawing as it is now."""
    last = json.loads(svg.with_suffix(".json").read_bytes())["qa"].get("last_score") or {}
    return last.get("svg_sha256") == drawing_hash(svg) and last["tool_version"] == __version__


def lowest(files: list[Path], waived: bool = False) -> list[tuple[Path, float]]:
    """The drawings with their lowest recorded score, worst first.

    Drawings with a waiver are left out, unless `waived`: their low score is already accepted.
    """
    found = []
    for svg in files:
        last = json.loads(svg.with_suffix(".json").read_bytes())["qa"].get("last_score")
        if last and (waived or not waiver(svg)):
            found.append((svg, min(last["values"].values())))
    return sorted(found, key=lambda item: (item[1], item[0].name))
