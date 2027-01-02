"""Geometry checks for sign edges and decorative canvas borders (SPEC §5.2)."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import pairwise

from lxml import etree

from .pathdata import Point, Subpath, path_outlines

SPAN = 0.8
"""A frame is at least this part of the width and of the height of the viewBox, unless everything
else in the drawing is inside it."""
SIGN_SIZE = 0.2
"""A sign that shares the image with others is at least this part of the viewBox. A smaller shape is
a detail, such as a letter."""
SQUARISH = 15.0
"""A corner of a frame is at most this many degrees from square. A diamond with sharper corners,
such as the day-mark of a vessel, is a symbol and not a frame."""
SHORT_SIDE = 0.1
"""Straight pieces below this part of the diagonal are part of a (rounded or cut) corner."""
EPSILON = 0.01
"""Rounding of the calculation, in degrees and in units of the viewBox."""
EDGE_TOLERANCE = 0.1
"""How far a frame may be from the edge, in units of the viewBox. The tip of a rounded corner cannot
always end exactly on it; any other shape on the coordinate grid is either right or further off."""
PERIMETER_MARGIN = 0.05
"""How far a decorative border may be inset, as a fraction of the shorter canvas dimension."""

BORDER_MESSAGE = (
    "leave decorative borders around the image to the consumer; if the border is part of the "
    "drawing, say why in semantics.own_border"
)

_TRANSFORM = re.compile(r"([A-Za-z]+)\s*\(([^()]*)\)")

Box = tuple[float, float, float, float]
Matrix = tuple[float, float, float, float, float, float]
Style = Callable[[etree._Element, str], str | None]
"""The value of a presentation property on an element, or None if it is not set there."""


@dataclass(frozen=True)
class Shape:
    """One painted outline, and the box around everything it paints."""

    element: etree._Element
    box: Box
    corners: tuple[float, ...] | None
    """The four angles in degrees between the straight sides, if this is a squarish shape. The
    corners themselves may be rounded, and the shape may be turned (a diamond)."""
    closed: bool
    upright: bool
    fill: str
    stroke: str
    lines: tuple[tuple[Point, Point], ...]
    visible_on_paper: bool
    winding: int
    even_odd: bool


def frame_faults(
    root: etree._Element,
    elements: list[etree._Element],
    style: Style,
    white: str | None,
    *,
    own_border: bool = False,
) -> Iterator[tuple[str, str, etree._Element]]:
    """Report canvas borders and geometry errors in sign edges.

    With ``own_border`` the border is part of the drawing, such as the black edge of a sign.
    """
    try:
        left, top, width, height = (float(n) for n in root.get("viewBox", "").split())
        shapes = [s for e in elements for s in _shapes(e, style, white)]
    except (ValueError, TypeError):
        return  # malformed numbers have an issue of their own
    canvas = (left, top, left + width, top + height)
    if not shapes:
        return
    borders = {} if own_border else _canvas_borders(shapes, canvas, white)
    for element in borders:
        yield "canvas-border", BORDER_MESSAGE, element
    has_white_ground = any(
        shape.fill == white and shape.stroke == "none" and shape.box == canvas for shape in shapes
    )
    shapes = [shape for shape in shapes if shape.visible_on_paper and shape.element not in borders]
    if not shapes:
        return
    outer = _union([s.box for s in shapes])

    def surrounds(box: Box) -> bool:
        spans = box[2] - box[0] >= SPAN * width and box[3] - box[1] >= SPAN * height
        return spans or max(abs(a - b) for a, b in zip(box, outer, strict=True)) <= EPSILON

    for shape in shapes:
        if shape.corners and any(abs(angle - 90) > EPSILON for angle in shape.corners):
            size = min(shape.box[2] - shape.box[0], shape.box[3] - shape.box[1])
            if surrounds(shape.box) or (
                size >= SIGN_SIZE * min(width, height)
                and not any(o.closed and _inside(shape.box, o.box) for o in shapes)
            ):
                angles = ", ".join(f"{angle:.1f}" for angle in shape.corners)
                message = f"the sides of a frame must be at 90 degrees, not {angles}"
                yield "frame", message, shape.element
    frames = [
        s
        for s in shapes
        if s.corners
        and surrounds(s.box)
        and not (has_white_ground and s.fill == "none" and _inside(s.box, canvas))
    ]
    if not frames:
        return
    frame = max(frames, key=lambda s: (s.box[2] - s.box[0]) * (s.box[3] - s.box[1]))
    for index, side in enumerate(("left", "top", "right", "bottom")):
        sign = 1 if index < 2 else -1
        gap = sign * (frame.box[index] - canvas[index])
        beside = sign * (frame.box[index] - outer[index])  # what sticks out of the frame
        if gap > EDGE_TOLERANCE and beside <= EPSILON:
            yield (
                "frame",
                f"the frame is {gap:.4g} from the {side} edge of the viewBox",
                frame.element,
            )
        elif gap < -EDGE_TOLERANCE:
            message = f"the frame is cut off: {-gap:.4g} past the {side} edge"
            yield "frame", message, frame.element


def _canvas_borders(
    shapes: list[Shape], canvas: Box, white: str | None
) -> dict[etree._Element, None]:
    left, top, right, bottom = canvas
    margin = min(right - left, bottom - top) * PERIMETER_MARGIN
    borders: dict[etree._Element, None] = {}
    edge_lines: dict[etree._Element, list[int | None]] = {}
    for index, shape in enumerate(shapes):
        if shape.stroke == "none" or shape.fill not in {"none", white}:
            continue
        if shape.fill == white and shape.stroke not in {"#000000", white}:
            continue  # colored edge of a sign
        if shape.stroke == white and any(
            other.closed and other.fill not in {"none", white} and _inside(shape.box, other.box)
            for other in shapes[:index]
        ):
            continue  # white keyline inside a painted sign face
        if shape.upright and all(
            abs(a - b) <= margin / 2 for a, b in zip(shape.box, canvas, strict=True)
        ):
            if not _joins_dividers(shape, shapes):
                borders[shape.element] = None
        if shape.lines:
            edge_lines.setdefault(shape.element, []).extend(
                _perimeter_side(line, canvas, margin) for line in shape.lines
            )
    # A single long edge may be a waterline or another part of the figure.
    perimeter = {element: set(sides) for element, sides in edge_lines.items() if None not in sides}
    all_sides = set().union(*perimeter.values())
    for element, sides in perimeter.items():
        if len(all_sides) == 4 or (sides & {0, 1} and sides & {2, 3}):
            borders[element] = None
    for index, (outside, inside) in enumerate(pairwise(shapes)):
        painted_band = (
            outside.element is not inside.element
            and outside.fill in {"#000000", "#8d948d"}
            and inside.fill not in {"none", outside.fill}
        )
        cutout = (
            outside.element is inside.element
            and outside.fill != "none"
            and (outside.even_odd or outside.winding != inside.winding)
            and not (
                outside.fill == white
                and any(
                    other.closed
                    and other.fill not in {"none", white}
                    and _inside(outside.box, other.box)
                    for other in shapes[:index]
                )
            )
        )
        if (
            (painted_band or cutout)
            and outside.stroke == inside.stroke == "none"
            and outside.upright
            and inside.upright
            and _inside(inside.box, outside.box)
            and max(abs(a - b) for a, b in zip(outside.box, canvas, strict=True)) <= margin
            and max(abs(a - b) for a, b in zip(outside.box, inside.box, strict=True))
            <= 1.5 * margin
        ):
            borders[outside.element] = None
    return borders


def _perimeter_side(line: tuple[Point, Point], canvas: Box, margin: float) -> int | None:
    (x1, y1), (x2, y2) = line
    left, top, right, bottom = canvas
    if abs(y2 - y1) <= EPSILON and abs(x2 - x1) >= right - left - 2 * margin:
        return next(
            (side for side, edge in ((0, top), (1, bottom)) if abs(y1 - edge) <= margin), None
        )
    if abs(x2 - x1) <= EPSILON and abs(y2 - y1) >= bottom - top - 2 * margin:
        return next(
            (side for side, edge in ((2, left), (3, right)) if abs(x1 - edge) <= margin), None
        )
    return None


def _joins_dividers(frame: Shape, shapes: list[Shape]) -> bool:
    """A table or diagram border can connect dividing lines on opposite sides."""
    for divider in shapes:
        if divider.stroke != frame.stroke:
            continue
        for start, end in divider.lines:
            for axis in (0, 1):
                normal = 1 - axis
                if abs(start[normal] - end[normal]) > EPSILON:
                    continue
                fixed = start[normal]
                if (
                    not frame.box[normal] + EDGE_TOLERANCE
                    < fixed
                    < frame.box[normal + 2] - EDGE_TOLERANCE
                ):
                    continue
                if all(
                    abs(divider.box[edge] - frame.box[edge]) <= EDGE_TOLERANCE
                    for edge in (axis, axis + 2)
                ):
                    return True
    return False


def _shapes(element: etree._Element, style: Style, white: str | None) -> Iterator[Shape]:
    """The outlines of an element that can be seen on white paper."""
    outlines = _outlines(element)
    if not outlines:
        return
    chain = [element, *element.iterancestors()]
    if any(_is(a, "defs", "clipPath", "mask", "symbol", "pattern", "marker") for a in chain):
        return
    if any(style(a, "clip-path") or style(a, "mask") for a in chain):
        return  # only a part of it can be seen, so its outline is not what is painted

    def inherited(name: str, default: str) -> str:
        return next((v.strip() for a in chain if (v := style(a, name)) is not None), default)

    unseen = {"none", white}
    fill = inherited("fill", "#000000")
    filled = fill not in unseen
    stroke = inherited("stroke", "none")
    if inherited("stroke-opacity", "1") == "0":
        stroke = "none"
    stroked = stroke not in unseen
    if fill == "none" and stroke == "none":
        return
    if any(style(a, "display") == "none" or style(a, "opacity") == "0" for a in chain):
        return
    if inherited("visibility", "visible") in {"hidden", "collapse"}:
        return
    matrix = _matrix(chain)
    scale = math.sqrt(abs(matrix[0] * matrix[3] - matrix[1] * matrix[2]))
    half = float(inherited("stroke-width", "1")) * scale / 2 if stroke != "none" else 0.0
    mitered = inherited("stroke-linejoin", "miter") == "miter"
    even_odd = inherited("fill-rule", "nonzero") == "evenodd"
    for outline in outlines:
        outline.points = [_apply(matrix, p) for p in outline.points]
        sides = _sides(outline) if outline.closed or filled else None
        if sides and fill == "none" and not _upright(sides[0]):
            sides = None  # a diamond of lines is a symbol; a diamond-shaped sign has a fill
        if sides and _tapered(sides):
            sides = None
        reach = half
        if sides and mitered and not any(outline.curved):  # the tip of a turned corner
            dx, dy = _direction(sides[0])
            reach *= abs(dx) + abs(dy)
        box = _union([(x, y, x, y) for x, y in outline.points])
        box = (box[0] - reach, box[1] - reach, box[2] + reach, box[3] + reach)
        lines = ()
        if fill == "none" and not outline.closed and not any(outline.curved):
            lines = tuple(zip(outline.points, outline.points[1:], strict=False))
        upright = bool(sides and _upright(sides[0]))
        winding = 0
        if upright:
            closed = [*outline.points, outline.points[0]]
            winding = 1 if sum(x * v - y * u for (x, y), (u, v) in pairwise(closed)) > 0 else -1
        yield Shape(
            element,
            box,
            _corners(sides) if sides else None,
            outline.closed or filled,
            upright,
            fill,
            stroke,
            lines,
            filled or stroked,
            winding,
            even_odd,
        )


def _is(element: etree._Element, *names: str) -> bool:
    return isinstance(element.tag, str) and etree.QName(element).localname in names


def _outlines(element: etree._Element) -> list[Subpath]:
    def number(name: str) -> float:
        return float(element.get(name, 0))

    if _is(element, "path"):
        outlines = path_outlines(element.get("d", ""))
        for outline in outlines:  # closed by hand, without Z
            outline.closed |= math.dist(outline.points[0], outline.points[-1]) < EPSILON
        return outlines
    if _is(element, "polygon", "polyline"):
        numbers = [float(n) for n in element.get("points", "").replace(",", " ").split()]
        points = list(zip(numbers[::2], numbers[1::2], strict=True))
        closed = _is(element, "polygon") or (points and points[0] == points[-1])
        return [Subpath(points, [False] * len(points), bool(closed))] if points else []
    if _is(element, "line"):
        ends = [(number("x1"), number("y1")), (number("x2"), number("y2"))]
        return [Subpath(ends, [False, False])]
    if _is(element, "rect"):
        x, y, w, h = (number(name) for name in ("x", "y", "width", "height"))
        rx = float(element.get("rx", element.get("ry", 0)))
        ry = float(element.get("ry", element.get("rx", 0)))
        rx, ry = min(rx, w / 2), min(ry, h / 2)
        if not rx or not ry:
            return path_outlines(f"M{x} {y}H{x + w}V{y + h}H{x}Z")
        arc = f"A{rx} {ry} 0 0 1"
        return path_outlines(
            f"M{x + rx} {y}H{x + w - rx}{arc} {x + w} {y + ry}"
            f"V{y + h - ry}{arc} {x + w - rx} {y + h}"
            f"H{x + rx}{arc} {x} {y + h - ry}V{y + ry}{arc} {x + rx} {y}Z"
        )
    if _is(element, "circle", "ellipse"):
        cx, cy = number("cx"), number("cy")
        rx, ry = (number("r"),) * 2 if _is(element, "circle") else (number("rx"), number("ry"))
        arc = f"A{rx} {ry} 0 0 1"
        return path_outlines(
            f"M{cx - rx} {cy}{arc} {cx} {cy - ry}{arc} {cx + rx} {cy}"
            f"{arc} {cx} {cy + ry}{arc} {cx - rx} {cy}Z"
        )
    return []


def _sides(outline: Subpath) -> list[tuple[Point, Point]] | None:
    """The four straight sides of a squarish shape, which may have rounded or cut corners."""
    points = outline.points
    pieces = [
        (a, b)
        for a, b, curved in zip(points, points[1:], outline.curved[1:], strict=False)
        if not curved and math.dist(a, b) > EPSILON
    ]
    if math.dist(points[-1], points[0]) > EPSILON:
        pieces.append((points[-1], points[0]))
    sides: list[tuple[Point, Point]] = []
    for piece in pieces:
        # A side can be drawn in several pieces.
        if sides and sides[-1][1] == piece[0] and _turn(sides[-1], piece) < EPSILON:
            sides[-1] = (sides[-1][0], piece[1])
        else:
            sides.append(piece)
    if len(sides) > 1 and sides[-1][1] == sides[0][0] and _turn(sides[-1], sides[0]) < EPSILON:
        sides[0] = (sides.pop()[0], sides[0][1])
    box = _union([(x, y, x, y) for x, y in points])
    diagonal = math.dist(box[:2], box[2:])
    sides = [side for side in sides if math.dist(*side) >= SHORT_SIDE * diagonal]
    if len(sides) != 4 or any(abs(angle - 90) > SQUARISH for angle in _corners(sides)):
        return None
    return sides


def _tapered(sides: list[tuple[Point, Point]]) -> bool:
    """Whether this is a body that is wider at its foot, such as a buoy or a light tower.

    It is level and exactly the same on the left and the right, so it is not a sign that was drawn
    skewed.
    """
    level = [side for side in sides if abs(_direction(side)[1]) < EPSILON]
    if len(level) != 2:
        return False
    top, foot = sorted(level, key=lambda side: side[0][1])
    middles = [(side[0][0] + side[1][0]) / 2 for side in (top, foot)]
    narrower = math.dist(*top) < math.dist(*foot) - EPSILON
    return narrower and abs(middles[0] - middles[1]) < EPSILON


def _upright(side: tuple[Point, Point]) -> bool:
    return max(map(abs, _direction(side))) >= math.cos(math.radians(SQUARISH))


def _corners(sides: list[tuple[Point, Point]]) -> tuple[float, ...]:
    return tuple(180 - _turn(sides[i - 1], side) for i, side in enumerate(sides))


def _direction(side: tuple[Point, Point]) -> Point:
    (ax, ay), (bx, by) = side
    length = math.dist(*side)
    return (bx - ax) / length, (by - ay) / length


def _turn(one: tuple[Point, Point], two: tuple[Point, Point]) -> float:
    """The angle in degrees between the directions of two sides, 0 to 180."""
    (ax, ay), (bx, by) = _direction(one), _direction(two)
    return abs(math.degrees(math.atan2(ax * by - ay * bx, ax * bx + ay * by)))


def _union(boxes: list[Box]) -> Box:
    lefts, tops, rights, bottoms = zip(*boxes, strict=True)
    return min(lefts), min(tops), max(rights), max(bottoms)


def _inside(box: Box, other: Box) -> bool:
    """Whether a box is inside a larger one."""
    return box != other and _union([box, other]) == other


def _matrix(chain: list[etree._Element]) -> Matrix:
    """From the coordinates of the first element to those of the root."""
    matrix: Matrix = (1, 0, 0, 1, 0, 0)
    for element in chain:
        for name, arguments in reversed(_TRANSFORM.findall(element.get("transform", ""))):
            numbers = [float(n) for n in arguments.replace(",", " ").split()]
            matrix = _multiply(_function(name, numbers), matrix)
    return matrix


def _function(name: str, n: list[float]) -> Matrix:
    if name == "translate":
        return (1, 0, 0, 1, n[0], n[1] if len(n) > 1 else 0)
    if name == "scale":
        return (n[0], 0, 0, n[-1], 0, 0)
    if name == "rotate":
        cos, sin = math.cos(math.radians(n[0])), math.sin(math.radians(n[0]))
        x, y = n[1:] or (0, 0)
        return (cos, sin, -sin, cos, x - cos * x + sin * y, y - sin * x - cos * y)
    raise ValueError(f"{name}() is not allowed")


def _multiply(m: Matrix, n: Matrix) -> Matrix:
    a, b, c, d, e, f = m
    x, y = _apply(m, (n[4], n[5]))
    return (
        a * n[0] + c * n[1],
        b * n[0] + d * n[1],
        a * n[2] + c * n[3],
        b * n[2] + d * n[3],
        x,
        y,
    )


def _apply(m: Matrix, point: Point) -> Point:
    x, y = point
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]
