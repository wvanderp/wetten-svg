"""First drafts of every figure in Bijlage 7 of the BPR, the signs (SPEC §6 step 4).

Units: a square sign is 100 wide in every figure, so composites and their parts match.
Coordinates were measured in the rasters, then made symmetrical and put on the 0.5 grid.
In the drawings ``@red`` stands for a palette color; `Drawing.svg` fills in the hex.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from xml.sax.saxutils import escape

import strokefont as font

from wetsvg.config import Law
from wetsvg.naming import parse_name
from wetsvg.project import Project
from wetsvg.seed import write_seed

PREFIX = "BPR-B7-"
_COLOR = re.compile(r"@([a-z][a-z-]*)")
Point = tuple[float, float]


def n(value: float) -> str:
    """A coordinate, rounded to the 0.5 grid."""
    return font.number(round(value * 2) / 2)


def points(pairs: Iterable[Point]) -> str:
    return " ".join(f"{n(x)},{n(y)}" for x, y in pairs)


# --- Primitives ---------------------------------------------------------------------------


def rect(x, y, w, h, fill, extra="") -> str:
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="@{fill}"{extra}/>'


def frame(x, y, w, h, color, width, fill="none") -> str:
    """A rectangle with a border of `width` inside the given box."""
    half = width / 2
    paint = fill if fill == "none" else f"@{fill}"
    return (
        f'<rect x="{n(x + half)}" y="{n(y + half)}" width="{n(w - width)}" '
        f'height="{n(h - width)}" fill="{paint}" stroke="@{color}" stroke-width="{n(width)}"/>'
    )


def circle(x, y, r, fill, extra="") -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="@{fill}"{extra}/>'


def polygon(pairs: Iterable[Point], fill, extra="") -> str:
    return f'<polygon points="{points(pairs)}" fill="@{fill}"{extra}/>'


def path(d, fill, extra="") -> str:
    return f'<path d="{d}" fill="@{fill}"{extra}/>'


def stroke(d, color, width, extra="") -> str:
    return f'<path d="{d}" fill="none" stroke="@{color}" stroke-width="{n(width)}"{extra}/>'


def group(items: Iterable[str], transform: str) -> list[str]:
    return [f'<g transform="{transform}">', *(f"  {i}" for i in items), "</g>"]


def at(x: float, y: float, items: Iterable[str]) -> list[str]:
    return group(items, f"translate({n(x)} {n(y)})") if x or y else list(items)


def text(content, cx, baseline, color, *, width=None, height=None, tracking=2.0, weight=2.0):
    """Lettering centered on `cx`; the size follows from the total width or the cap height."""
    units = font.measure(content, tracking)
    scale = round(width / units if width else height / font.CAP_HEIGHT, 2)
    x = n(cx - units * scale / 2)
    return [
        f'<g transform="translate({x} {n(baseline)}) scale({font.number(scale)})" fill="none" '
        f'stroke="@{color}" stroke-width="{font.number(weight)}">',
        *(f"  {p}" for p in font.paths(content, tracking, f"@{color}")),
        "</g>",
    ]


def mirrored(pairs: Iterable[Point], width: float = 100) -> list[Point]:
    return [(width - x, y) for x, y in pairs]


def symmetric(half: list[Point]) -> list[Point]:
    """Right half of an arrow around x=0, completed with its mirror image."""
    return half + [(-x, y) for x, y in reversed(half) if x]


def placed(shape: Iterable[Point], x: float, y: float, direction: str = "up") -> list[Point]:
    """Put a shape that points up from (0, 0) at (x, y) in another direction."""
    turn = {
        "up": lambda a, b: (a, b),
        "down": lambda a, b: (a, -b),
        "right": lambda a, b: (-b, a),
        "left": lambda a, b: (b, a),
    }[direction]
    return [(x + dx, y + dy) for dx, dy in (turn(a, b) for a, b in shape)]


def arrow(x, y, length, color, direction="up", size=1.0, shaft=5.5) -> str:
    """The standard arrow: swept barbs, with the tip at (x, y)."""
    s = size
    half = [(0, 0), (15 * s, 20 * s), (15 * s, 24.5 * s), (shaft, 22 * s), (shaft, length)]
    return polygon(placed(symmetric(half), x, y, direction), color)


# --- Sign faces ---------------------------------------------------------------------------


def red_sign(w=100, h=100, *symbol: str, slash=False) -> list[str]:
    """Red border on white; the slash runs from the top left corner to the bottom right one."""
    items = [rect(0, 0, w, h, "white")]
    if slash:
        items.append(stroke(f"M5 5L{n(w - 5)} {n(h - 5)}", "red", 10))
    return [*items, frame(0, 0, w, h, "red", 10), *symbol]


def panel(w, h, color, *symbol: str) -> list[str]:
    """A colored board with a white line just inside its edge."""
    return [rect(0, 0, w, h, color), frame(1, 1, w - 2, h - 2, "white", 2), *symbol]


def blue_sign(*symbol: str, w=100, h=100) -> list[str]:
    return panel(w, h, "blue", *symbol)


def plate(y, w, h, *content: str) -> list[str]:
    """A white plate with a black border above or below a sign."""
    return [frame(0, y, w, h, "black", 1.5, "white"), *content]


def box(w, h, *lights: str) -> list[str]:
    return [frame(0, 0, w, h, "black", 1, "white"), *lights]


# --- Lights -------------------------------------------------------------------------------


def light(x, y, color, r=17.0, outline=0.0) -> str:
    extra = f' stroke="@black" stroke-width="{n(outline)}"' if outline else ""
    return circle(x, y, r, f"signal-{color}", extra)


def white_light(x, y, r=16.0) -> str:
    return light(x, y, "white", r, 2)


def _sector(x, y, r, start, end) -> str:
    a, b = (math.radians(d) for d in (start, end))
    p = [n(v) for v in (x + r * math.cos(a), y + r * math.sin(a))]
    q = [n(v) for v in (x + r * math.cos(b), y + r * math.sin(b))]
    return f"M{n(x)} {n(y)}L{p[0]} {p[1]}A{n(r)} {n(r)} 0 0 1 {q[0]} {q[1]}z"


def flicker(x, y, color, r=17.0) -> list[str]:
    """A flickering light: four narrow blades on a black disc."""
    d = "".join(_sector(x, y, r * 0.85, s, s + 40) for s in (-40, 50, 140, 230))
    return [circle(x, y, r, "black"), path(d, f"signal-{color}")]


def isophase(x, y, r=17.0) -> list[str]:
    """An isophase light: equal halves of light and dark."""
    d = _sector(x, y, r - 1, 225, 315) + _sector(x, y, r - 1, 45, 135)
    return [circle(x, y, r, "black"), path(d, "signal-white")]


# --- Boards and flags -----------------------------------------------------------------------


def diamond(x, y, r, fill, outline="black", width=1.0) -> str:
    pairs = [(x, y - r), (x + r, y), (x, y + r), (x - r, y)]
    return polygon(pairs, fill, f' stroke="@{outline}" stroke-width="{n(width)}"')


def half_diamond(x, y, r, color, side, outline=None) -> list[str]:
    """A white diamond with a colored left (-1) or right (1) half."""
    half = [(x, y - r), (x + side * r, y), (x, y + r)]
    return [diamond(x, y, r, "white", outline or color), polygon(half, color)]


def striped_board(w, h, color, upright=False) -> list[str]:
    """The A.1 and E.1 boards: three bands with a thin colored line around them."""
    items = [frame(0, 0, w, h, color, 1, "white")]
    if upright:
        band = round(w * 0.38)
        return [*items, *(rect(x, 3, band, h - 6, color) for x in (3, w - 3 - band))]
    band = round(h * 0.34)
    return [*items, *(rect(3, y, w - 6, band, color) for y in (3, h - 3 - band))]


def small_board(x, y, w, h, color, upright=False, line=1.0) -> list[str]:
    """The A.1 or E.1 board as a small symbol: three equal bands with black lines."""
    third = (w if upright else h) / 3
    if upright:
        bands = [rect(x + i * third, y, third, h, color) for i in (0, 2)]
        lines = "".join(f"M{n(x + i * third)} {n(y)}V{n(y + h)}" for i in (1, 2))
    else:
        bands = [rect(x, y + i * third, w, third, color) for i in (0, 2)]
        lines = "".join(f"M{n(x)} {n(y + i * third)}H{n(x + w)}" for i in (1, 2))
    outline = frame(x - line / 2, y - line / 2, w + line, h + line, "black", line)
    return [rect(x, y, w, h, "white"), *bands, stroke(lines, "black", line), outline]


def flag_part(double=False) -> list[str]:
    first = [(38, 5), (78, 20), (66, 50.5), (26, 35.5)]
    second = [(23, 43), (63, 58), (51, 88.5), (11, 73.5)]
    flags = [polygon(first, "red")] + ([polygon(second, "red")] if double else [])
    return [*flags, stroke("M39.5 2L2 97", "black", 1)]


def sluice_flag(kind: str) -> list[str]:
    pole = [rect(4, 1, 12, 3, "black"), stroke("M10 4V78", "black", 1)]
    if kind == "spuien":
        cloth = rect(10, 6, 84, 32, "blue")
        return [cloth, *text("spuien", 52, 28, "white", width=68), *pole]
    cloth = polygon([(10, 5), (118, 23), (10, 41)], "blue")
    return [cloth, *text("inlaten", 48, 28, "white", width=64), *pole]


# --- Symbols: black on red signs, white on blue signs -----------------------------------------

DOUBLE_ARROW = symmetric(
    [(0, 0), (14.5, 20), (14.5, 24), (5.5, 22), (5.5, 33), (14.5, 47), (14.5, 51), (5.5, 49)]
    + [(5.5, 64)]
)
CONVOY_ARROW = symmetric(
    [(0, 0), (10, 17), (6, 17.5), (6, 43.5), (10, 51), (6, 51), (6, 102)],
)


def parking(c) -> str:
    return stroke("M27.5 81.5V21.5H57a17 17 0 0 1 0 34H27.5", c, 12)


def anchor(c, hole) -> list[str]:
    return [
        path(
            "M45 26H55V66C55 70 57 72 60 71.5L73 67Q76.5 66.5 76 69.5C70 78 61 82 50 82"
            "S30 78 24 69.5Q23.5 66.5 27 67L40 71.5C43 72 45 70 45 66z",
            c,
        ),
        rect(37, 27, 26, 6.5, c),
        circle(50, 23.5, 6, c),
        circle(50, 23, 3, hole),
    ]


def bollard(c) -> str:
    return path(
        "M15 88.5V81H27.5C34 77 37.5 69 37.5 60.5H33a4.5 4.5 0 0 1 0-9H37.5C37.5 43 29 39 29 31"
        "C29 23 40 20 50 20S71 23 71 31C71 39 62.5 43 62.5 51.5H67a4.5 4.5 0 0 1 0 9H62.5"
        "C62.5 69 66 77 72.5 81H85V88.5z",
        c,
    )


def turning(c) -> list[str]:
    return [
        stroke("M57.5 84.5A35.5 35.5 0 1 1 75 25", c, 8.5),
        polygon([(81, 13.5), (84, 17), (87, 37), (65.5, 33.5), (63.5, 31), (76.5, 20.5)], c),
        stroke("M47 63.5A13.5 13.5 0 1 0 39.5 41", c, 8),
        polygon([(28.5, 52), (31.5, 30.5), (34.5, 29), (39.5, 37), (52, 47), (49.5, 49.5)], c),
    ]


def propeller(c) -> list[str]:
    blade = path("M43.5 48C44 38 32.5 37 32.5 29C32.5 24 36.5 20 41.5 20C49 20 56 30 54.5 46z", c)
    turned = [item for a in (120, 240) for item in group([blade], f"rotate({a} 49.5 50)")]
    return [blade, *turned, circle(49.5, 50, 6.5, c)]


def skier(c) -> list[str]:
    return [
        circle(82, 26.5, 4.5, c),
        path(
            "M52 33.5L83.5 32V36L80.5 49C80 52.5 78 54 74.5 55L59.5 58L51 72H46L55.5 53L69 48.5"
            "L71 40V37.5H56.5z",
            c,
        ),
        stroke("M16 35.5L48 34", c, 1.5),
        stroke("M26.5 62Q28 68 32 69L70 78.5", c, 2.5),
    ]


def sailboat(c) -> list[str]:
    hull = [(15.5, 72.5), (86, 72.5), (69.5, 85), (21.5, 85), (15.5, 78.5)]
    return [polygon([(59, 17), (59, 67.5), (20.5, 67.5)], c), polygon(hull, c)]


def rower(c, gap=None) -> list[str]:
    body = [(37.5, 36), (72, 36), (72, 40), (49.5, 40), (49.5, 49), (39, 49)]
    oar = "M74.5 37L44 70"
    return [
        circle(40.5, 28, 5.5, c),
        polygon(body, c),
        polygon([(15.5, 48), (86, 48), (83, 61.5), (25.5, 61.5)], c),
        *([stroke(oar, gap, 7)] if gap else []),
        stroke(oar, c, 3.5, ' stroke-linecap="round"'),
        polygon([(44.5, 66.5), (48, 70), (31, 86.5), (27.5, 83)], c),
    ]


def windsurfer(c) -> list[str]:
    return [
        path("M58.5 16C69 25 78.5 44 79 60L47 77L49 54z", c),
        circle(22.5, 44.5, 4, c),
        path(
            "M21 50Q21 48.5 23 49L46 51.5V54.5L29 53.5L31 64.5L41 69L47 81.5H42.5L38 72.5"
            "L25.5 69.5Q23.5 69 23 67z",
            c,
        ),
        rect(36, 82, 19, 2.5, c, ' rx="1"'),
    ]


def speedboat(c) -> list[str]:
    return [
        circle(52, 34.5, 3, c),
        path(
            "M15.5 60L39 51L47 38.5L57 40.5L62 38L67 41.5L89 35.5C88 45 80 52 63.5 56.5"
            "C56 51 48 50.5 43 54L26 65C21 67 18 66 15.5 60zM48 46.5L55 42L51 41.5z",
            c,
            ' fill-rule="evenodd"',
        ),
        polygon([(12, 57), (17.5, 54.5), (18.5, 56.5), (13, 58.5)], c),
        stroke("M13 68.5C25 73 35 59 47 55.5C55 53 58 57 63 60.5C71 56 77 63 88 61.5", c, 2.5),
    ]


def jetski(c) -> list[str]:
    return [
        circle(27.5, 19, 3.5, c),
        path(
            "M16.5 65.5C14 63 14 58 17.5 56.5L34 50.5L32.5 47.5L23.5 44.5C21.5 43.5 21 42 21 40"
            "L24 24L39 26L41.5 29L52 37.5H85.5L77.5 43.5L62.5 49.5z"
            "M37.5 32.5L39.5 29L38.5 27.5H31L30.5 30z"
            "M41 48L52 44.5L54 43L41.5 31L38 35L30 32.5L29 40.5L37 43.5z",
            c,
            ' fill-rule="evenodd"',
        ),
        path(
            "M17.5 72.5L14.5 68.5L74.5 46.5L87 39C85 51 75 58 56 64C46 58 42 61 28 70"
            "C24 72.5 21 73 17.5 72.5z",
            c,
        ),
        stroke("M14.5 78.5C28 82 34 69 45 67.5C50 67 52 69 56 71.5C65 67 72 74 84 72.5", c, 3),
    ]


def slipway(c) -> list[str]:
    """Launching a boat, as on A.19."""
    return [
        path("M22.5 50.5L84.5 29C84.5 38 79 44 66 49L45 55L27 56.5z", c),
        stroke("M31 63.5L84 45", c, 3),
        circle(58.5, 58, 5, c),
        polygon([(90, 50.5), (90, 74), (37, 74), (37, 69.5)], c),
        stroke("M12 71C16 73.5 20 72.5 22.5 70.5C26 73 30 73 33 70L38 71.5", c, 2.5),
    ]


def trailer_ramp(c) -> list[str]:
    """Launching a boat, as on E.22."""
    return [
        path("M15 46.5C40 38 60 30 75 19.5C76 31 72 38 61 43.5L45 51C38 53 30 54 22.5 54z", c),
        stroke("M28 60.5L79 39.5", c, 5),
        circle(55, 54.5, 5.5, c),
        polygon([(93, 44), (93, 52), (22, 81), (24, 73), (31, 70.5)], c),
        stroke("M7 71C12 66 16 67 19 70S25 72.5 29 70", c, 4),
        stroke("M7 78.5C12 73.5 16 74.5 19 77.5S22 79 25 78", c, 4),
    ]


def crane_and_car(c, hole) -> list[str]:
    return [
        polygon([(46.5, 10.5), (84, 56), (85.5, 82), (80.5, 82), (79, 58.5)], c),
        stroke("M46.5 12V43.5C49.5 46 49 50 46.5 50Q45 50 44.5 49", c, 1),
        path(
            "M26 69L29 67L33.5 57.5Q48 54 62.5 57.5L67 67L70 69L68.5 77C56 81 40 81 27.5 77z"
            "M31 66.5Q48 63.5 65 66.5L61 58.5Q48 55.5 35 58.5z",
            c,
            ' fill-rule="evenodd"',
        ),
        *(circle(x, 71, 2.5, hole) for x in (31, 65)),
        *(rect(x, 77, 2.5, 6, c) for x in (30.5, 63)),
    ]


def tap(c) -> str:
    return path(
        "M43 21Q42.5 18 46 18.5Q62 21.5 78 18.5Q81.5 18 81 21V23.5Q81 26 78 25.5L64.5 24V32H66"
        "Q68 32 68 34V46.5Q72 47 72 50V56.5Q72 59.5 75 59.5H84.5V69.5H75C70 69.5 72.5 78 65 78H59"
        "C51.5 78 54 69.5 49 69.5H36C28 69.5 25 75 25 81.5H15C15 68 23 59.5 36 59.5H49"
        "Q52 59.5 52 56.5V50Q52 47 56 46.5V34Q56 32 58 32H59.5V24L46 25.5Q43 26 43 23.5z",
        c,
    )


def telephone(c) -> str:
    return path(
        "M24.5 24.5L25 20.5L28.5 19.5Q30 19.5 31 21L40 34L36.5 38.5H33Q30.5 39.5 31.5 42"
        "C33 48 40 50 45 55C51 61 52 66 59.5 66.5Q61 65 61.5 62L66.5 57.5L79 67Q80 68 79.5 69.5"
        "L77.5 73.5L74 74C68 79 63 79.5 54.5 77C33 70 19.5 52 19.5 35.5Q20 29 24.5 24.5z",
        c,
    )


def ferry(c) -> str:
    return polygon(
        [(12.5, 50.5), (40.5, 50.5), (40.5, 36), (59.5, 36), (59.5, 50.5), (87.5, 50.5)]
        + [(79, 64.5), (21, 64.5)],
        c,
    )


def spud_barge(c) -> list[str]:
    hull = [(17.5, 51.5), (29.5, 51.5), (29.5, 39.5), (45, 39.5), (45, 51.5), (83.5, 51.5)]
    return [
        polygon([*hull, (76, 65.5), (21.5, 65.5)], c),
        rect(66.5, 48, 4, 36.5, c, ' rx="1.5"'),
        rect(1, 79.5, 98, 1.5, c),
        stroke(
            "M1 59C6 60 7 55 12 55.5S16 57 20 58.5M80 58.5C86 60 87 54.5 92 55S96 57 99 57", c, 1.5
        ),
    ]


def plug(c) -> list[str]:
    trapezoid = [(50.5, 31), (74, 33), (74, 67), (50.5, 69)]
    return [
        rect(11.5, 34, 18.5, 8, c),
        rect(11.5, 58, 18.5, 8, c),
        rect(32, 29, 16, 42, c),
        polygon(trapezoid, c),
        rect(76, 44, 15.5, 12, c),
    ]


def solid_plug(c) -> str:
    top = [(25, 38.5), (36.5, 38.5), (39, 35), (49, 35), (51, 37), (64.5, 39), (65.5, 45.5)]
    prong = [(36.5, 55.5), (25, 55.5), (25, 61.5), (36.5, 61.5), (39, 65), (49, 65), (51, 63)]
    pairs = [*top, (75.5, 45.5), (75.5, 54.5), (65.5, 54.5), (64.5, 61), *reversed(prong)]
    return polygon([*pairs, (36.5, 44.5), (25, 44.5)], c)


def lightning(c) -> str:
    return polygon(
        [(64, 16), (73, 20.5), (46, 43.5), (67, 44), (39, 75.5), (43, 77.5), (28.5, 83)]
        + [(33, 67.5), (35.5, 72), (52.5, 50), (32, 49.5)],
        c,
    )


def berth(shape: str, tops: list[float], half: float = 9.5, height: float = 16.5) -> list[str]:
    """E.5.4 to E.5.15: a triangle, an inverted triangle or a diamond with blue cones."""
    outline = {
        "up": [(50, 20.5), (83.5, 80), (16.5, 80)],
        "down": [(16.5, 20.5), (83.5, 20.5), (50, 80)],
        "diamond": [(50, 17), (83, 50), (50, 83), (17, 50)],
    }[shape]
    inner = [polygon([(50 - half, y), (50 + half, y), (50, y + height)], "blue") for y in tops]
    return blue_sign(polygon(outline, "white"), *inner)


def bend_arrow(c, mirror=False) -> list[str]:
    """B.2: from one side of the fairway to the other."""
    xs = (24.5, 64.5) if mirror else (75.5, 35.5)
    d = f"M{n(xs[0])} 129V86L{n(xs[1])} 58V38"
    return [
        stroke(d, c, 10.5, ' stroke-linejoin="round"'),
        polygon(placed(symmetric([(0, 0), (15, 20), (15, 24.5), (5, 22)]), xs[1], 18), c),
    ]


def opposite_track(c, mirror=False) -> list[str]:
    """B.3: the arrow of one's own side and the dashed arrow of the other side."""
    own, other = (64.5, 35.5) if mirror else (35.5, 64.5)
    dashes = [rect(other - 5.5, y, 11, 13.5, c) for y in (18.5, 43, 67.5)]
    return [arrow(own, 18.5, 110, c), *dashes, arrow(other, 128.5, 36.5, c, "down")]


def crossing_track(c, mirror=False) -> list[str]:
    """B.4: like B.2, crossing the dashed track of the other direction."""

    def side(pairs: list[Point]) -> list[Point]:
        return mirrored(pairs) if mirror else pairs

    (a, b) = (26.5, 66) if mirror else (73.5, 34)
    upper = [(68, 51), (78.5, 51), (78, 63), (72, 70.5), (61.5, 64), (67, 59)]
    lower = [(28.5, 93), (30.5, 85), (36, 80), (45.5, 86), (40.5, 90), (39.5, 93)]
    return [
        stroke(f"M{n(a)} 129V89L{n(b)} 62V42", c, 10.5, ' stroke-linejoin="round"'),
        polygon(placed(symmetric([(0, 0), (15, 20), (15, 24.5), (5, 22)]), b, 22), c),
        rect(a - 5.5, 22, 11, 19.5, c),
        polygon(side(upper), c),
        polygon(side(lower), c),
        arrow(b, 128.5, 27.5, c, "down"),
    ]


def waterways(*channels: tuple[float, float, float, float]) -> list[str]:
    """E.9 and E.10: white channels (x0, y0, x1, y1) on blue, up to the white edge line."""
    return blue_sign(*(rect(x0, y0, x1 - x0, y1 - y0, "white") for x0, y0, x1, y1 in channels))


# Channels of E.9 and E.10. They overlap, so that no seam shows where they meet.
# The figures of the other side are their mirror image.
FAIRWAYS = {
    "E09a": [(35.5, 1, 64.5, 99), (1, 43, 99, 57)],
    "E09b": [(32.5, 1, 59.5, 99), (50, 43, 99, 57)],
    "E09d": [(32.5, 32.5, 59.5, 99), (32.5, 32.5, 99, 59.5), (38, 1, 52.5, 50)],
    "E09f": [(32.5, 32.5, 59.5, 99), (32.5, 32.5, 99, 59.5), (1, 38, 50, 52.5)],
    "E09h": [(32.5, 38, 59.5, 99), (38, 32.5, 99, 59.5), (38, 1, 52.5, 50)] + [(1, 38, 50, 52.5)],
    "E10a": [(1, 35.5, 99, 64.5), (43, 1, 57, 99)],
    "E10b": [(1, 32, 99, 59), (43, 50, 57, 99)],
    "E10c": [(32.5, 1, 59.5, 67.5), (32.5, 40.5, 99, 67.5), (38, 50, 52.5, 99)],
    "E10e": [(32.5, 1, 59.5, 62), (38, 40.5, 99, 67.5), (38, 50, 52.5, 99)] + [(1, 47.5, 50, 62)],
}
MIRRORED = {"E09c": "E09b", "E09e": "E09d", "E09g": "E09f", "E09i": "E09h"} | {
    "E10d": "E10c",
    "E10f": "E10e",
}


# --- Scenes: bridges, weirs and locks -----------------------------------------------------------


def water(x0: int, x1: int, bottom: float) -> list[str]:
    """Four waves above the bottom line. The width must be a multiple of 8."""
    waves = (int(x1) - int(x0)) // 8
    lines = [f"M{n(x0)} {n(bottom - y)}q4-3 8 0" + "t8 0" * (waves - 1) for y in (5, 10, 15, 20)]
    return [stroke("".join(lines), "black", 1)]


def lines(*paths: str, width=1.5) -> list[str]:
    return [stroke("".join(paths), "black", width, ' stroke-linejoin="round"')]


def lamp(x, y, color) -> list[str]:
    if color == "flicker":
        return flicker(x, y, "green", 8)
    return [light(x, y, color, 7.5, 1)]


def lamps(xs, colors: str, y, step=21.0) -> list[str]:
    """The same column of lights at every x."""
    return [i for x in xs for k, c in enumerate(colors.split()) for i in lamp(x, y + k * step, c)]


def fixed_bridge(*signs: str) -> list[str]:
    pillars = "M22 38L18 98H40L37 38M218 38L222 98H200L203 38M40 98H200"
    return [*lines("M4 4H236M4 38H236", pillars), *water(40, 200, 98), *signs]


def closed_bridge(side: str, middle: int = 0) -> list[str]:
    deck = "M5 9H232V24L60 43H5"
    walls = "M33 43V117H232V24M60 43V117M204 27V117"
    centers = {0: (), 1: (132,), 2: (122, 142)}[middle]
    yellow = [i for x in centers for i in lamp(x, 44, "yellow")]
    return [*lines(deck, walls), *water(60, 204, 117), *lamps((46.5, 218), side, 56), *yellow]


def open_bridge(side: str) -> list[str]:
    leaf = "M33 224L6 211L96 4L107 9L60 165"
    walls = "M33 237V165H60V237M204 237V165H231V237zM33 237H204"
    return [*lines(leaf, walls), *water(60, 204, 237), *lamps((46.5, 217.5), side, 182)]


def weir(side: str, y=18.0) -> list[str]:
    walls = "M4 4H44V76H4zM196 4H236V76H196zM44 76H196"
    return [*lines(walls), *water(44, 196, 76), *lamps((24, 216), side, y, 26)]


def weir_bridge(*signs: str) -> list[str]:
    walls = "M4 5H236M7 40H233V112H7zM48 40V112M192 40V112"
    return [*lines(walls), *water(48, 192, 112), *signs]


def lock(side: str, y=25.0, step=21.0) -> list[str]:
    walls = "M10 8H36V112H212V8H238"
    return [*lines(walls), *water(36, 212, 112), *lamps((22, 226), side, y, step)]


def lock_with_bridge(side: str, y, middle=()) -> list[str]:
    walls = "M36 45V152H212V31"
    deck = "M8 10H228V29L36 45H8"
    yellow = [i for x in middle for i in lamp(x, 46, "yellow")]
    return [*lines(deck, walls), *water(36, 212, 152), *lamps((22, 226), side, y), *yellow]


def lock_with_open_bridge(side: str) -> list[str]:
    leaf = "M56 168L109 10L97 4L6 209L33 221L39 209"
    walls = "M33 168H56V262H208V168H231"
    return [*lines(leaf, walls), *water(56, 208, 262), *lamps((43, 221), side, 190)]


def limits(color, inner: bool) -> list[str]:
    """A.10 and D.2: two half colored diamonds and the distance between them."""
    left = 1 if inner else -1
    marks = "M32 67V113M208 67V113M34 113H206"
    return [
        *half_diamond(32, 32, 30, color, left),
        *half_diamond(208, 32, 30, color, -left),
        stroke(marks, "black", 1, ' stroke-dasharray="6 3"'),
        stroke("M38 109L32 113L38 117M202 109L208 113L202 117", "black", 1),
    ]


def reference_marks(color, inner: bool) -> list[str]:
    left = 1 if inner else -1
    return [
        *half_diamond(52, 60, 36, color, left),
        *half_diamond(188, 60, 36, color, -left),
    ]


def between(sign: list[str], label: bool) -> list[str]:
    """Two signs with arrow plates that point at each other."""
    pairs = [(101, 1), (147, 1), (187, 50), (147, 99), (101, 99)]
    extra = ' stroke="@black" stroke-width="1"'
    items = [polygon(pairs, "white", extra), polygon(mirrored(pairs, 380), "white", extra)]
    if label:
        for x in (133, 247):
            items += text("2", x, 45, "black", height=17) + text("km", x, 72, "black", height=17)
    return [*sign, *at(280, 0, sign), *items]


def height_scale() -> list[str]:
    items = []
    for i, label in enumerate(("7", "8", "9", "10", "11")):
        y = i * 50
        ground, ink = ("black", "yellow") if i % 2 == 0 else ("yellow", "black")
        items.append(rect(0, y, 100, 50, ground))
        # Black over the first five decimeters and yellow over the last five, in every meter.
        items.append(rect(0, y + (25 if ground == "black" else 0), 25, 25, ink))
        items += text(label, 62.5, y + 42.5, ink, height=35, tracking=3)
    for i in range(5):
        for half, ink in ((0, "yellow"), (25, "black")):
            y = i * 50 + half
            ticks = "".join(f"M0 {n(y + 2.5 + 5 * k)}H12" for k in range(5))
            items.append(stroke(ticks, ink, 2))
    return items


def clearance_mark(label: str) -> list[str]:
    outer = [(0, 0), (100, 0), (100, 61), (50, 110), (0, 61)]
    inner = [(6.5, 41), (93.5, 41), (93.5, 57.5), (50, 100), (6.5, 57.5)]
    letters = text(label, 49, 27, "black", width=73)
    return [polygon(outer, "yellow"), polygon(inner, "black"), *letters]


def route_arrow(x, y, direction) -> str:
    half = [(0, 0), (10.5, 12), (10.5, 17), (0, 10)]
    return polygon(placed(symmetric(half), x, y, direction), "white")


def pointed_board(ground, inner, letters, label, width, line=None) -> list[str]:
    pairs = [(5, 5), (213, 5), (234, 30), (213, 55), (5, 55)]
    edge = [frame(1, 1, 238, 58, line, 1)] if line else []
    lettering = text(label, 108, 39.5, letters, width=width, tracking=3.5)
    return [rect(0, 0, 240, 60, ground), *edge, polygon(pairs, inner), *lettering]


# --- The figures ------------------------------------------------------------------------------


@dataclass
class Drawing:
    size: tuple[int, int]
    items: list[str]
    category: str | None = None
    """Default: follows from the first letter of the official ID."""
    text: str | None = None
    notes: str | None = None
    crop: tuple[float, float, float, float] | None = None
    """For a part: x0, y0, x1, y1 as fractions of the source raster."""
    parts: list[Drawing] = field(default_factory=list)

    def svg(self, title: str, desc: str, colors: dict[str, str]) -> str:
        w, h = self.size
        body = "\n".join(f"  {item}" for item in self.items)
        body = _COLOR.sub(lambda m: colors[m[1]], body)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}">\n'
            f"  <title>{escape(title)}</title>\n  <desc>{escape(desc)}</desc>\n{body}\n</svg>\n"
        )

    @property
    def colors(self) -> list[str]:
        return sorted({m for item in self.items for m in _COLOR.findall(item)})


def composite(size, *placed_parts: tuple[float, float, Drawing], extra=(), **kwargs) -> Drawing:
    items = [i for x, y, part in placed_parts for i in at(x, y, part.items)] + list(extra)
    return Drawing(size, items, parts=[part for _, _, part in placed_parts], **kwargs)


def of(x, y, label="of") -> list[str]:
    return text(label, x, y, "black", height=14, weight=1.5)


SQUARE, PORTRAIT, LANDSCAPE = (100, 100), (100, 150), (150, 100)
SINGLE, DOUBLE, WIDE = (50, 50), (50, 100), (100, 50)
SCENE, FLAG = (240, 120), (120, 80)
LIGHTS = "light-configuration"
OVERPRINT = "In de bron schijnt de rode baan door het zwarte symbool heen; dat is een drukeffect."


def _signs() -> dict[str, Drawing]:
    k, w = "black", "white"
    no = {"slash": True}
    fig: dict[str, Drawing] = {}

    def square(name, items, **kwargs):
        fig[name] = Drawing(SQUARE, items, **kwargs)

    # A: prohibitions
    fig["A01"] = Drawing(LANDSCAPE, striped_board(150, 100, "red"))
    one = Drawing(SINGLE, box(50, 50, light(25, 25, "red")), LIGHTS, crop=(0, 0, 0.4, 1))
    two = Drawing(
        DOUBLE,
        box(50, 100, light(25, 27, "red"), light(25, 73, "red")),
        LIGHTS,
        crop=(0.65, 0, 1, 1),
    )
    fig["N002"] = composite(
        (240, 100), (10, 25, one), (180, 0, two), extra=of(120, 56), category=LIGHTS, text="of"
    )
    fig["N003"] = composite(
        (240, 100),
        (0, 0, Drawing((80, 100), flag_part(), "day-mark", crop=(0, 0, 0.42, 1))),
        (160, 0, Drawing((80, 100), flag_part(True), "day-mark", crop=(0.58, 0, 0.98, 1))),
        extra=of(120, 56),
        category="day-mark",
        text="of",
        notes="De verwijzing naar een voetnoot in de bron is weggelaten.",
    )
    bar = "M4 40A47 47 0 0 0 4 60H96A47 47 0 0 0 96 40z"
    square("A01a", [circle(50, 50, 50, "red"), path(bar, w)])
    arrows = [arrow(66, 21, 49, k), arrow(36, 80.5, 49, k)]
    fig["A02"] = Drawing(PORTRAIT, red_sign(100, 150, *arrows, **no))
    convoys = [polygon(placed(DOUBLE_ARROW, *xy), k) for xy in ((70.5, 15.5), (31, 66))]
    fig["A03"] = Drawing(PORTRAIT, red_sign(100, 150, *convoys, **no))
    arrows = [arrow(34, 129.5, 109, k, "down"), arrow(65, 20.5, 109, k)]
    fig["A04"] = Drawing(PORTRAIT, red_sign(100, 150, *arrows, **no), notes=OVERPRINT)
    convoys = [polygon(placed(CONVOY_ARROW, *a), k) for a in ((34, 126, "down"), (67, 24, "up"))]
    fig["A04_01"] = Drawing(PORTRAIT, red_sign(100, 150, *convoys, **no))
    square("A05", red_sign(100, 100, parking(k), **no), text="P", notes=OVERPRINT)
    digits = text("20", 50.5, 69, k, width=67, tracking=2.5)
    square("A05_01", red_sign(100, 100, *digits, **no), text="20", notes=OVERPRINT)
    upside_down = group(anchor(k, w), "rotate(180 50 49)")
    square("A06", red_sign(100, 100, *upside_down, **no), notes=OVERPRINT)
    square("A07", red_sign(100, 100, *at(0, -1, [bollard(k)]), **no), notes=OVERPRINT)
    turn = group(turning(k), "translate(4.5 2.5) scale(0.91)")
    square("A08", red_sign(100, 100, *turn, **no), notes=OVERPRINT)
    waves = "M13 44C28 44 30 32 50 32S72 44 87 44M13 67C28 67 30 55 50 55S72 67 87 67"
    wash = Drawing(
        SQUARE,
        red_sign(100, 100, stroke(waves, k, 10), **no),
        notes=OVERPRINT,
        crop=(0, 0, 0.6, 1),
    )
    pair = box(50, 100, light(25, 25, "red"), white_light(25, 75))
    fig["A09"] = composite(
        (240, 100),
        (0, 0, wash),
        (190, 0, Drawing(DOUBLE, pair, LIGHTS, crop=(0.75, 0, 1, 1))),
        extra=of(145, 56),
        text="of",
    )
    fig["A10"] = Drawing(SCENE, limits("red", inner=False))
    pair = box(50, 100, light(25, 27, "red"), light(25, 73, "green"))
    fig["A11"] = Drawing(DOUBLE, pair, LIGHTS)
    pair = box(50, 100, light(25, 27, "red"), *flicker(25, 73, "green"))
    fig["A11_01"] = Drawing(DOUBLE, pair, LIGHTS)
    square("A12", red_sign(100, 100, *propeller(k), **no), notes=OVERPRINT)
    sport = text("sport", 50, 57, k, width=68, tracking=4)
    square("A13", red_sign(100, 100, *sport, **no), text="sport", notes=OVERPRINT)
    square("A14", red_sign(100, 100, *skier(k), **no), notes=OVERPRINT)
    square("A15", red_sign(100, 100, *sailboat(k), **no), notes=OVERPRINT)
    square("A16", red_sign(100, 100, *rower(k), **no), notes=OVERPRINT)
    square("A17", red_sign(100, 100, *windsurfer(k), **no), notes=OVERPRINT)
    square("A18", red_sign(100, 100, *speedboat(k), **no))
    square("A19", red_sign(100, 100, *slipway(k), **no))
    square("A20", red_sign(100, 100, *jetski(k), **no), notes=OVERPRINT)

    # B: obligations
    right = arrow(130, 50, 109, k, "right")
    fig["B01a"] = Drawing(LANDSCAPE, red_sign(150, 100, right))
    fig["B01b"] = Drawing(PORTRAIT, red_sign(100, 150, arrow(50, 20, 109, k)))
    for number, draw in (("B02", bend_arrow), ("B03", opposite_track), ("B04", crossing_track)):
        for side, mirror in (("a", False), ("b", True)):
            fig[number + side] = Drawing(PORTRAIT, red_sign(100, 150, *draw(k, mirror)))
    lying = rect(19.5, 41.5, 61, 17, k, ' rx="8.5"')
    standing = rect(41.5, 19.5, 17, 61, k, ' rx="8.5"')
    seven = text("7", 50, 75, k, height=50, weight=2.5)
    square("B05", red_sign(100, 100, lying))
    square("B06", red_sign(100, 100, *seven), text="7")
    square("B07", red_sign(100, 100, circle(50, 50, 25.5, k)))
    square("B08", red_sign(100, 100, standing))
    through = rect(10, 37, 80, 26, k)
    square("B09a", red_sign(100, 100, through, rect(41.5, 50, 17, 40, k)))
    square("B09b", red_sign(100, 100, through, rect(41.5, 10, 17, 80, k)))
    pair = box(50, 100, *flicker(25, 27, "yellow"), *flicker(25, 73, "yellow"))
    fig["B10"] = Drawing(DOUBLE, pair, LIGHTS)
    vhf = red_sign(100, 100, *text("VHF", 52, 60, k, width=62, tracking=4))
    square("B11a", vhf, text="VHF")
    channel = text("VHF", 50, 42, k, width=62, tracking=4) + text(
        "11", 49, 76, k, height=21, tracking=5
    )
    square("B11b", red_sign(100, 100, *channel), text="VHF 11")
    square("B12", red_sign(100, 100, solid_plug(k)))

    # C: restrictions
    def signs(name, *pair_of: tuple[list[str], str | None]):
        a, b = (
            Drawing(SQUARE, items, text=label, crop=(i / 2, 0, (i + 1) / 2, 1))
            for i, (items, label) in enumerate(pair_of)
        )
        fig[name] = composite((220, 100), (0, 0, a), (120, 0, b), text=b.text)

    depth = polygon([(50, 63), (74.5, 88), (25.5, 88)], k)
    height = polygon([(25.5, 12), (74.5, 12), (50, 37)], k)
    depth_220 = red_sign(100, 100, depth, *text("220", 50, 56, k, width=73))
    signs("C01", (red_sign(100, 100, depth), None), (depth_220, "220"))
    white_220 = text("220", 50, 49.5, w, width=62)
    black_plate = rect(14, 21, 72, 33, k)
    square("N046", red_sign(100, 100, black_plate, *white_220, depth), text="220")
    height_7 = red_sign(100, 100, height, *text("7", 50, 79, k, height=30))
    signs("C02", (red_sign(100, 100, height), None), (height_7, "7"))
    tip = polygon([(25.5, 15.5), (74.5, 15.5), (50, 40.5)], k)
    white_7 = text("7", 50, 80, w, height=25)
    square("N048", red_sign(100, 100, tip, rect(15, 50, 70, 34, k), *white_7), text="7")

    def narrows(y) -> list[str]:
        left = [(12, y - 23), (34.5, y), (12, y + 23)]
        return [polygon(left, k), polygon(mirrored(left), k)]

    narrow_12 = red_sign(100, 100, *narrows(65), *text("12", 47, 51, k, height=32, tracking=3))
    signs("C03", (red_sign(100, 100, *narrows(50)), None), (narrow_12, "12"))
    square("C04", red_sign())
    point = polygon([(88, 12), (88, 88), (49, 88), (21, 50), (49, 12)], k)
    distance = text("12", 59.5, 63, w, height=28, tracking=6)
    square("C05", red_sign(100, 100, point, *distance), text="12")

    # D: recommendations
    def one_light(x, y):
        return light(x, y, "yellow", 12)

    def boards(name, x, y, size, centers):
        crops = ((0, 0, 0.53, 1), (0.7, 0, 1, 1))
        a = Drawing(size, [diamond(*c, 23.5, "yellow") for c in centers], crop=crops[0])
        b = Drawing(size, [one_light(*c) for c in centers], LIGHTS, crop=crops[1])
        left, right = 60 - size[0] / 2, 190 - size[0] / 2
        fig[name] = composite((240, 100), (left, y, a), (right, y, b), extra=of(x, 56), text="of")

    boards("D01a", 130, 25, SINGLE, [(25, 25)])
    boards("D01b", 125, 25, WIDE, [(25, 25), (75, 25)])
    boards("N054", 130, 0, DOUBLE, [(25, 25), (25, 75)])
    fig["D02"] = Drawing(SCENE, limits("green", inner=True))
    pointer = symmetric([(0, 0), (21, 27.5), (21, 35), (6.5, 30.5), (6.5, 116.5)])
    white_arrow = polygon(placed(pointer, 133, 50, "right"), w)
    fig["D03a"] = Drawing(LANDSCAPE, blue_sign(white_arrow, w=150))
    fig["D03b"] = Drawing(PORTRAIT, blue_sign(polygon(placed(pointer, 50, 17), w), h=150))
    fig["D03c"] = Drawing(WIDE, box(100, 50, white_light(25, 25), *isophase(75, 25)), LIGHTS)

    # E: information
    board = Drawing(LANDSCAPE, striped_board(150, 100, "green", True), crop=(0, 0, 1, 0.56))
    one = Drawing(SINGLE, box(50, 50, light(25, 25, "green")), LIGHTS, crop=(0, 0.58, 0.4, 1))
    pair = box(50, 100, light(25, 27, "green"), light(25, 73, "green"))
    two = Drawing(DOUBLE, pair, LIGHTS, crop=(0.63, 0.58, 1, 1))
    fig["E01"] = composite(
        (150, 210), (0, 0, board), (5, 135, one), (95, 110, two), extra=of(75, 166), text="of"
    )
    square("E02", blue_sign(lightning(w)))
    gate = "M1 25.5H22V37.5H78V25.5H99V82.5H1z"
    piers = [rect(x, 45, 8, 29.5, "blue") for x in (22, 38, 54, 70)]
    square("E03", blue_sign(path(gate, w), *piers))
    cable_ferry = blue_sign(ferry(w), rect(1, 70, 98, 2, w))
    square("E04a", cable_ferry)
    square("E04b", blue_sign(ferry(w)))
    square("E05", blue_sign(parking(w)), text="P")
    square("E05_01", blue_sign(*text("20", 50, 73, w, width=76, tracking=3)), text="20")
    fig["E05_02"] = Drawing(
        (225, 100),
        blue_sign(*text("30-60", 112.5, 70, w, width=168, tracking=2.5), w=225),
        text="30-60",
    )
    five = [(38.5, 20), (48.5, 20), (60.5, 66), (72.5, 20), (82.5, 20), (67.5, 80), (53.5, 80)]
    square("E05_03", blue_sign(rect(18, 20, 9.5, 60, w), polygon(five, w)), text="IV")
    small = {"half": 7, "height": 12.5}
    square("E05_04", berth("up", []))
    square("E05_05", berth("up", [50]))
    square("E05_06", berth("up", [41, 60.5]))
    square("E05_07", berth("up", [35, 50, 65], **small))
    square("E05_08", berth("down", []))
    square("E05_09", berth("down", [35.5]))
    square("E05_10", berth("down", [25, 44.5]))
    square("E05_11", berth("down", [26, 41, 56], **small))
    square("E05_12", berth("diamond", []))
    square("E05_13", berth("diamond", [44]))
    square("E05_14", berth("diamond", [34.5, 53.5]))
    square("E05_15", berth("diamond", [31.5, 46, 60.5], **small))
    square("E06", blue_sign(*anchor(w, "blue")))
    square("E06_01", blue_sign(*spud_barge(w)))
    square("E07", blue_sign(bollard(w)))
    square("E07_01", blue_sign(*crane_and_car(w, "blue")))
    square("E08", blue_sign(*turning(w)))
    for name, channels in FAIRWAYS.items():
        square(name, waterways(*channels))
    for name, other in MIRRORED.items():
        flipped = [(100 - x1, y0, 100 - x0, y1) for x0, y0, x1, y1 in FAIRWAYS[other]]
        square(name, waterways(*flipped))

    def ending(w_, h_, x, y, crop) -> Drawing:
        band = [(2, 2), (2 + x, 2), (w_ - 2, h_ - 2 - y), (w_ - 2, h_ - 2), (w_ - 2 - x, h_ - 2)]
        slash = polygon([*band, (2, 2 + y)], "white")
        return Drawing((w_, h_), panel(w_, h_, "blue", slash), crop=crop)

    fig["E11"] = composite(
        (220, 150),
        (0, 0, ending(100, 150, 7, 10.5, (0, 0, 0.5, 1))),
        (120, 25, ending(100, 100, 8, 8, (0.5, 0, 1, 1))),
    )
    fig["E12a"] = Drawing(WIDE, box(100, 50, white_light(25, 25), white_light(75, 25)), LIGHTS)
    fig["E12b"] = Drawing(WIDE, box(100, 50, *isophase(25, 25), *isophase(75, 25)), LIGHTS)
    fig["E12_01"] = Drawing(SINGLE, box(50, 50, *flicker(25, 25, "yellow")), LIGHTS)
    square("E13", blue_sign(tap(w)))
    square("E14", blue_sign(telephone(w)))
    square("E15", blue_sign(*propeller(w)))
    square("E16", blue_sign(*text("sport", 50, 55, w, width=68, tracking=4)), text="sport")
    square("E17", blue_sign(*skier(w)))
    square("E18", blue_sign(*sailboat(w)))
    square("E19", blue_sign(*rower(w, "blue")))
    square("E20", blue_sign(*windsurfer(w)))
    square("E21", blue_sign(*speedboat(w)))
    square("E22", blue_sign(*trailer_ramp(w)))
    channel = text("VHF", 50, 41, w, width=60, tracking=4) + text(
        "18", 49, 79, w, height=21, tracking=3
    )
    square("E23", blue_sign(*channel), text="VHF 18")
    square("E24", blue_sign(*at(0, 2, jetski(w))))
    square("E25", blue_sign(*plug(w)))

    # Examples: signs with extra plates, and arrow boards with lights
    plated, tall = (100, 125), (100, 140)

    def with_plate(name, size, sign, content, category, label=None, above=False):
        rest = size[1] - 100
        items = at(0, rest if above else 0, sign) + plate(0 if above else 100, 100, rest, *content)
        fig[name] = Drawing(size, items, category, label)

    speed = text("800", 50, 19.5, k, height=14, tracking=3.5)
    with_plate("N117", plated, red_sign(100, 100, *seven), speed, "mandatory", "800 7", True)
    away = text("600", 50, 19.5, k, height=14, tracking=3.5)
    with_plate("N118", plated, cable_ferry, away, "information", "600", True)
    fig["N119"] = Drawing((380, 100), between(blue_sign(parking(w)), False), "information", "P P")
    no_berth = red_sign(100, 100, parking(k), **no)
    fig["N120"] = Drawing((380, 100), between(no_berth, True), "prohibition", "P 2 km 2 km P")
    chevron = ' stroke-linecap="round" stroke-linejoin="round"'

    def arrow_board(name, d, lights, category):
        square(
            name, [rect(0, 0, 100, 100, k), stroke(d, w, 9, chevron), *lights], category=category
        )

    arrow_board("N121", "M14 60L50 22L86 60", [light(50, 66, "red", 11)], "prohibition")
    both = [light(29, 32, "red", 11), light(29, 68, "green", 11)]
    arrow_board("N122", "M51 14L88 50L51 86", both, "prohibition")
    arrow_board("N123", "M61 14L24 50L61 86", [light(67, 50, "green", 11)], "information")
    building = text("brugbouw", 50, 116, k, width=70, tracking=2.5)
    narrow = red_sign(100, 100, *narrows(50))
    with_plate("N124", plated, narrow, building, "restriction", "brugbouw")
    long_blast = [rect(32, 107.5, 36, 10, k)]
    with_plate("N125", plated, red_sign(100, 100, circle(50, 50, 25.5, k)), long_blast, "mandatory")
    less = text("1,80", 50, 119.5, k, height=14)
    with_plate("N126", plated, red_sign(100, 100, height), less, "restriction", "1,80")
    fig["N127"] = Drawing(
        tall,
        [
            *red_sign(100, 100, polygon([(50, 55), (74.5, 80), (25.5, 80)], k)),
            rect(0, 101, 100, 39, k),
            *text("220", 50, 134, w, width=84),
        ],
        "restriction",
        "220",
    )
    rules = text("regeling", 50, 115, k, width=58, tracking=2.5) + text(
        "scheepvaart", 50, 131, k, width=88, tracking=2.5
    )
    with_plate(
        "N128", tall, red_sign(100, 100, standing), rules, "mandatory", "regeling scheepvaart"
    )
    volts = text("400 V~", 50, 118, k, width=48)
    with_plate("N129", plated, blue_sign(*plug(w)), volts, "information", "400 V~")
    small_propeller = group(propeller(k), "translate(57.5 102.5) scale(0.35)")
    fig["N130"] = Drawing(
        (150, 140), red_sign(150, 100, right) + plate(100, 150, 40, *small_propeller), "mandatory"
    )
    fig["N131"] = Drawing(
        (150, 140),
        blue_sign(white_arrow, w=150)
        + plate(100, 150, 40, *text("sport", 75, 127, k, width=92, tracking=2.5)),
        "recommendation",
        "sport",
    )

    # The symbols of the legend
    for name, color in (("N132", "red"), ("N134", "green"), ("N136", "yellow")):
        fig[name] = Drawing(SINGLE, [light(25, 25, color, 20, 3)], LIGHTS)
    fig["N138"] = Drawing(SINGLE, flicker(25, 25, "green", 21.5), LIGHTS)
    fig["N133"] = Drawing((75, 50), small_board(4.5, 4, 66, 42, "red", line=3), "prohibition")
    fig["N135"] = Drawing((75, 50), small_board(4.5, 4, 66, 42, "green", True, 3), "information")
    fig["N137"] = Drawing(SINGLE, [diamond(25, 25, 21, "yellow", width=3)], "recommendation")

    # Signs on bridges, weirs and locks
    def scene(name, size, items, category=LIGHTS):
        fig[name] = Drawing(size, items, category)

    def on_bridge(color, inner):
        left = 1 if inner else -1
        return half_diamond(50, 21, 11.5, color, left, "black") + half_diamond(
            190, 21, 11.5, color, -left, "black"
        )

    def yellow(*xs, y=21):
        return [diamond(x, y, 11.5, "yellow") for x in xs]

    scene("N139", SCENE, fixed_bridge(*on_bridge("red", False)), "prohibition")
    scene("N140", SCENE, fixed_bridge(*on_bridge("green", True)), "recommendation")
    scene("N141", SCENE, fixed_bridge(*small_board(104, 9, 32, 24, "red")), "prohibition")
    scene("N142", SCENE, fixed_bridge(*yellow(120)), "recommendation")
    scene("N143", SCENE, fixed_bridge(*yellow(106, 134)), "recommendation")
    for name, side, middle in (
        ("N144", "red", 0),
        ("N145", "red", 1),
        ("N146", "red", 2),
        ("N147", "red green", 0),
        ("N150", "red red", 0),
        ("N151", "red red", 1),
        ("N152", "red red", 2),
    ):
        scene(name, SCENE, closed_bridge(side, middle))
    for name, side in (("N148", "green"), ("N149", "red flicker"), ("N153", "green green")):
        scene(name, (240, 250), open_bridge(side))
    scene("N154", (240, 80), weir("red red"))
    scene("N155", (240, 80), weir("red"))
    scene("N156", (240, 80), weir("green", 29))
    scene("N157", SCENE, weir_bridge(*small_board(100, 9, 40, 27, "red")), "prohibition")
    scene("N158", SCENE, weir_bridge(*yellow(120, y=22.5)), "recommendation")
    scene("N159", SCENE, weir_bridge(*yellow(104, 136, y=22.5)), "recommendation")
    scene("N160", SCENE, lock("red"))
    scene("N161", SCENE, lock("red green"))
    scene("N162", SCENE, lock("green", 40))
    scene("N163", SCENE, lock("red red", 38, 25))
    scene("N164", SCENE, lock("green green"))
    scene("N165", (240, 160), lock_with_bridge("red green", 58))
    scene("N166", (240, 160), lock_with_bridge("green", 77, (108, 129)))
    scene("N167", (240, 270), lock_with_open_bridge("green"))

    # Height scales and height boards
    fig["N168"] = Drawing((100, 250), height_scale(), "information", "7 8 9 10 11")
    bands = [rect(5, 50, 90, 50, "yellow"), rect(5, 150, 90, 45, "yellow")]
    fig["N169"] = Drawing((100, 200), [rect(0, 0, 100, 200, k), *bands], "information")
    fig["N170"] = Drawing(SCENE, reference_marks("red", False), "information")
    fig["N171"] = Drawing(SCENE, reference_marks("green", True), "information")
    more, less_ = (
        Drawing((100, 110), clearance_mark(label), "information", label, crop=crop)
        for label, crop in (("+0,40", (0, 0, 1, 0.5)), ("-0,25", (0, 0.5, 1, 1)))
    )
    fig["N172"] = composite(
        (100, 240), (0, 0, more), (0, 130, less_), category="information", text="+0,40 -0,25"
    )

    def height_board(name, triangle, label, baseline, width):
        ground = [rect(0, 0, 100, 100, "yellow"), rect(4, 4, 92, 92, k)]
        letters = text(label, 50, baseline, "yellow", width=width)
        square(name, [*ground, polygon(triangle, "yellow"), *letters], text=label)
        fig[name].category = "information"

    height_board("N173", [(26, 11), (74, 11), (50, 36)], "3,75", 80, 72)
    height_board("N174", [(50, 66), (75, 91), (25, 91)], "2,40", 43, 80)

    # H: other signs
    board = [frame(0, 0, 120, 90, k, 2, w), *text("20", 60, 70, k, width=86, tracking=2.5)]
    fig["H01a"] = Drawing((120, 90), board, text="20")
    board = [frame(0, 0, 60, 100, k, 2, w), *text("4", 30, 57, k, width=36)]
    fig["H01b"] = Drawing((60, 100), board, text="4")

    def route(*items: str) -> list[str]:
        return panel(240, 150, "green", *items)

    fig["N177"] = Drawing(
        (240, 150),
        route(
            stroke("M110 138V88M110 102H186M142.5 102V64", w, 6),
            route_arrow(193, 102, "right"),
            route_arrow(142.5, 54, "up"),
            rect(103, 80, 14, 9, "red"),
            *text("Tilburg", 164, 27.5, w, height=13),
            *text("Eindhoven", 178, 47, w, height=13),
            *text("Oosterhout", 66, 71, w, height=13),
            *text("Breda", 175, 131.5, w, height=13),
        ),
        "information",
        "Tilburg Eindhoven Oosterhout Breda",
    )
    fig["N179"] = Drawing(
        (240, 150),
        route(
            stroke("M50.5 137V62M50.5 100H94", w, 6),
            route_arrow(50.5, 52, "up"),
            route_arrow(101, 100, "right"),
            rect(66, 111, 138, 23, w),
            *text("'s-Hertogenbosch", 120, 43, w, width=158),
            *text("Rietveldhaven", 135, 127.5, k, width=122),
        ),
        "information",
        "'s-Hertogenbosch Rietveldhaven",
    )
    for name, colors, label, width in (
        ("N178", (w, "green", w), "Eindhoven", 182),
        ("N180", (k, w, k), "Rietveldhaven", 192),
        ("N181", (k, "orange", k), "Amsterdam", 180),
    ):
        line = {"N178": "green", "N181": w}.get(name)
        items = pointed_board(*colors, label, width, line)
        fig[name] = Drawing((240, 60), items, "information", label)
    fig["N182"] = Drawing(
        (240, 35),
        [
            rect(0, 0, 240, 35, w),
            frame(1, 1, 238, 33, "blue", 1.5),
            *text("Beneden-Merwede", 120, 24, "blue", width=208, tracking=3.5),
        ],
        "information",
        "Beneden-Merwede",
    )

    def sluicing(name, centers, kind, lights_end, flag_start):
        dots = [light(x, y, "red", 11, 1) for x, y in centers]
        fig[name] = composite(
            (300, 80),
            (0, 0, Drawing(FLAG, dots, LIGHTS, crop=(0, 0, lights_end, 1))),
            (
                180,
                0,
                Drawing(FLAG, sluice_flag(kind), "day-mark", kind, crop=(flag_start, 0, 1, 1)),
            ),
            extra=text("en/of", 146, 45, k, height=12, weight=1.5),
            category=LIGHTS,
            text=f"en/of {kind}",
        )

    sluicing("H03a", [(60, 25), (40, 55), (80, 55)], "spuien", 0.3, 0.5)
    sluicing("H03b", [(40, 25), (80, 25), (60, 55)], "inlaten", 0.27, 0.5)
    sluicing("H03c", [(28, 40), (60, 40), (92, 40)], "spuien", 0.37, 0.56)
    fig["N186"] = Drawing(
        FLAG,
        sluice_flag("inlaten"),
        "day-mark",
        "inlaten",
        "Het woord 'of' boven de wimpel hoort bij de vorige afbeelding en is weggelaten.",
    )
    return fig


# --- Writing the files --------------------------------------------------------------------------

CATEGORIES = {
    "A": "prohibition",
    "B": "mandatory",
    "C": "restriction",
    "D": "recommendation",
    "E": "information",
    "H": "information",
}
MEANINGS = {
    "D03a": "Aanbeveling te varen in de richting aangegeven door de pijl",
    "D03b": "Aanbeveling te varen in de richting aangegeven door de pijl",
    "D03c": "Aanbeveling te varen in de richting aangegeven door het isofase licht",
    "N170": "Referentietekens bij een hoogteschaal: tekens A.10 die de vaargeulbreedte begrenzen",
    "N171": "Referentietekens bij een hoogteschaal: tekens D.2 die de vaargeulbreedte begrenzen",
}
_REFERENCES = re.compile(r"\s*(\({1,2}artikel(en)? .*|\(geen verwijzing\))$")


def _meaning(caption: str) -> str:
    """The caption without its references to articles."""
    return _REFERENCES.sub("", caption).strip()


def _content_box(path, crop) -> dict[str, int]:
    """The bounding box of what is drawn inside `crop`."""
    from PIL import Image

    with Image.open(path) as image:
        gray = image.convert("RGB")
        w, h = gray.size
        x0, y0, x1, y1 = (round(f * s) for f, s in zip(crop, (w, h, w, h), strict=True))
        # A pixel belongs to the drawing if one of its channels is clearly below the paper's.
        channels = gray.crop((x0, y0, x1, y1)).split()
        boxes = [c.point(lambda v: 255 if v < 150 else 0).getbbox() for c in channels]
    left, top = min(b[0] for b in boxes if b), min(b[1] for b in boxes if b)
    right, bottom = max(b[2] for b in boxes if b), max(b[3] for b in boxes if b)
    return {"x": x0 + left, "y": y0 + top, "width": right - left, "height": bottom - top}


def _finish(data: dict, drawing: Drawing, meaning: str) -> None:
    code = data["legal"]["official_id"] or ""
    data["semantics"] = {
        "meaning_nl": meaning,
        "category": drawing.category or CATEGORIES[code[0]],
        "colors": drawing.colors,
        "text_content": drawing.text,
        "notes": drawing.notes,
    }
    data["qa"]["review_status"] = "needs-review"
    data["qa"]["updated"] = date.today().isoformat()


def seed(project: Project, laws: list[Law]) -> None:
    law = next((law for law in laws if law.prefix == "BPR"), None)
    if law is None:
        return
    colors = project.registry.config("BPR").colors
    previous = ""
    drawings = _signs()
    sidecars = {}
    for file in project.images.glob(f"{PREFIX}*.json"):
        if len(file.stem.split("-")) == 3:
            sidecars[file.stem.removeprefix(PREFIX)] = json.loads(file.read_bytes())
    for name in sidecars.keys() - drawings.keys():
        print(f"no drawing for {PREFIX}{name}")

    def write(name: str, data: dict, drawing: Drawing, meaning: str, part: str = "") -> None:
        if (project.images / f"{name}.svg").exists():
            print(f"skipped {name}: it exists")
            return
        _finish(data, drawing, meaning)
        code, caption = data["legal"]["official_id"], data["legal"]["caption_nl"]
        title = f"{code}: {caption}" if code else caption
        file = project.images / f"{name}.json"
        file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        shown = f" Tekst: {drawing.text}." if drawing.text else ""
        svg = drawing.svg(title + part, meaning.rstrip(".") + "." + shown, colors)
        write_seed(project, parse_name(name, project.registry), svg)

    for short, data in sorted(sidecars.items(), key=lambda i: i[1]["legal"]["sequence"]):
        if short not in drawings:
            continue
        name, drawing = PREFIX + short, drawings[short]
        caption = data["legal"]["caption_nl"]
        meaning = previous if caption == "idem" else _meaning(caption)
        previous = meaning
        meaning = MEANINGS.get(short, meaning)
        names = [f"{name}-{i}" for i in range(1, len(drawing.parts) + 1)]
        for i, (part_name, part) in enumerate(zip(names, drawing.parts, strict=True), 1):
            copy = json.loads(json.dumps(data))
            source = project.root / copy["source"]["sources_path"]
            copy["source"]["crop"] = _content_box(source, part.crop)
            copy["commons"]["existing_files"] = []
            copy["relations"] = {"composite_parent": name, "composite_parts": []}
            write(part_name, copy, part, meaning, f" (deel {i} van {len(names)})")
        data["relations"]["composite_parts"] = names
        write(name, data, drawing, meaning)
