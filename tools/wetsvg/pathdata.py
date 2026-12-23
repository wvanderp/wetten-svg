"""A parser for SVG path data, just enough to lint coordinates and outlines."""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

NUMBER = r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"

_SEPARATOR = re.compile(r"[\s,]*")
_COMMAND = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")
_NUMBER = re.compile(NUMBER)
_FLAG = re.compile(r"[01]")
_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_ARC_NON_COORDINATES = (2, 3, 4)  # x-axis-rotation, large-arc-flag, sweep-flag


def path_segments(data: str) -> Iterator[tuple[str, list[str]]]:
    """Yield every segment in `data` as its command letter and its arguments, as written.

    Raise ValueError if it is malformed. Arc flags may be written without separators
    (``a5 5 0 01 5 5``), so they need their own pattern.
    """
    pos = _SEPARATOR.match(data).end()
    while pos < len(data):
        command = _COMMAND.match(data, pos)
        if not command:
            raise ValueError(f"expected a command at {data[pos : pos + 10]!r}")
        letter = command[0]
        pos = _SEPARATOR.match(data, command.end()).end()
        arity = _ARITY[letter.upper()]
        first = True
        while first or (arity and _NUMBER.match(data, pos)):
            first = False
            arguments = []
            for index in range(arity):
                is_flag = letter in "Aa" and index in (3, 4)
                token = (_FLAG if is_flag else _NUMBER).match(data, pos)
                if not token:
                    raise ValueError(f"{command[0]} needs {arity} numbers per segment")
                arguments.append(token[0])
                pos = _SEPARATOR.match(data, token.end()).end()
            yield letter, arguments
            letter = {"M": "L", "m": "l"}.get(letter, letter)


def path_coordinates(data: str) -> Iterator[str]:
    """Yield every coordinate and radius in `data`; raise ValueError if it is malformed.

    Relative coordinates are yielded as written: if they are all on the grid, so are the
    absolute positions.
    """
    for letter, arguments in path_segments(data):
        for index, argument in enumerate(arguments):
            if letter not in "Aa" or index not in _ARC_NON_COORDINATES:
                yield argument


Point = tuple[float, float]


@dataclass
class Subpath:
    """An outline as points. ``curved[i]`` tells if the piece that ends in point i is a curve."""

    points: list[Point]
    curved: list[bool] = field(default_factory=lambda: [False])
    closed: bool = False

    def add(self, points: list[Point], curved: bool) -> None:
        self.points += points
        self.curved += [curved] * len(points)


_CURVE_STEPS = 16


def path_outlines(data: str) -> list[Subpath]:
    """The subpaths of `data` in absolute coordinates, with every curve cut into short lines."""
    subpaths: list[Subpath] = []
    x = y = 0.0
    previous, control = "", (0.0, 0.0)
    for letter, arguments in path_segments(data):
        numbers = [float(n) for n in arguments]
        kind = letter.upper()
        dx, dy = (x, y) if letter.islower() else (0.0, 0.0)
        if kind == "Z":
            if subpaths:
                subpaths[-1].closed = True
                x, y = subpaths[-1].points[0]
            previous = kind
            continue
        if kind == "M":
            x, y = numbers[0] + dx, numbers[1] + dy
            subpaths.append(Subpath([(x, y)]))
            previous = kind
            continue
        if not subpaths:
            raise ValueError("path data must start with M")
        if previous == "Z":
            subpaths.append(Subpath([(x, y)]))
        start = (x, y)
        if kind == "H":
            end = (numbers[0] + dx, y)
        elif kind == "V":
            end = (x, numbers[0] + dy)
        else:
            end = (numbers[-2] + dx, numbers[-1] + dy)
        if kind in "LHV":
            subpaths[-1].add([end], curved=False)
        elif kind == "A":
            rx, ry, angle, large, sweep = numbers[:5]
            subpaths[-1].add(_arc(start, rx, ry, angle, large != sweep, bool(sweep), end), True)
        else:
            inner = [(numbers[i] + dx, numbers[i + 1] + dy) for i in range(0, len(numbers) - 2, 2)]
            if kind in "ST":  # the first control point mirrors the last one
                mirrors = previous in ("CS" if kind == "S" else "QT")
                mirrored = (2 * x - control[0], 2 * y - control[1]) if mirrors else start
                inner.insert(0, mirrored)
            control = inner[-1]
            subpaths[-1].add(_bezier([start, *inner, end]), True)
        x, y = end
        previous = kind
    return subpaths


def _bezier(controls: list[Point]) -> list[Point]:
    degree = len(controls) - 1
    points = []
    for step in range(1, _CURVE_STEPS + 1):
        t = step / _CURVE_STEPS
        weights = [math.comb(degree, i) * t**i * (1 - t) ** (degree - i) for i in range(degree + 1)]
        points.append(
            (
                sum(w * c[0] for w, c in zip(weights, controls, strict=True)),
                sum(w * c[1] for w, c in zip(weights, controls, strict=True)),
            )
        )
    return points


def _arc(
    start: Point, rx: float, ry: float, angle: float, positive: bool, sweep: bool, end: Point
) -> list[Point]:
    """SVG 1.1, appendix F.6: from the end points to the center, then around it."""
    rx, ry = abs(rx), abs(ry)
    if not rx or not ry or start == end:
        return [end]
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    hx, hy = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    # The unit circle: half the chord, and the center relative to the middle of the chord.
    ux, uy = (cos * hx + sin * hy) / rx, (cos * hy - sin * hx) / ry
    square = ux * ux + uy * uy
    if square > 1:  # the radii are too small to reach
        grow = math.sqrt(square)
        rx, ry, ux, uy, square = rx * grow, ry * grow, ux / grow, uy / grow, 1.0
    factor = math.sqrt((1 - square) / square) * (1 if positive else -1)
    cx, cy = factor * uy, -factor * ux
    first = math.atan2(uy - cy, ux - cx)
    turn = (math.atan2(-uy - cy, -ux - cx) - first) % math.tau
    if not sweep:
        turn -= math.tau
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    points = []
    for step in range(1, _CURVE_STEPS):
        theta = first + turn * step / _CURVE_STEPS
        px, py = rx * (cx + math.cos(theta)), ry * (cy + math.sin(theta))
        points.append((middle[0] + cos * px - sin * py, middle[1] + sin * px + cos * py))
    return [*points, end]
