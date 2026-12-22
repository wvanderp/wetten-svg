"""First drafts of the traffic signs in Bijlage 1 of the RVV 1990 (SPEC §6 step 4).

Units: a round, square or triangular sign is 400 wide in every figure; wider boards are 500, 600
or 1000 wide. Coordinates were measured in the rasters, then made regular and put on the 0.5 grid.
In the drawings ``@red`` stands for a palette color; `Drawing.svg` fills in the hex.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

import rvv_symbols as sym
import strokefont as font
from bpr_signs import Drawing
from rvv_symbols import circle, group, line, n, path, polygon, rect, ring

K, W, R, B, Y, G = "black", "white", "red", "blue", "yellow", "green"
ROUND = ' stroke-linecap="round"'

# --- Frames -------------------------------------------------------------------------------------


def prohibition(*symbol: str, ground: str = W) -> list[str]:
    """The round sign with a red ring on white, inside a thin red outline."""
    return [
        circle(200, 200, 200, R),
        circle(200, 200, 197, W),
        circle(200, 200, 186.5, R),
        circle(200, 200, 148, W),
        *([circle(200, 200, 139.5, ground)] if ground != W else []),
        *symbol,
    ]


def disc(*symbol: str, edge: float = 6) -> list[str]:
    """The round blue sign, with a white line near its edge."""
    return [circle(200, 200, 200, B), ring(200, 200, 200 - edge - 4.5, W, 9), *symbol]


def disc_slash(red: float, white: float) -> list[str]:
    """The slash over a round sign that ends something."""
    return [line("M65 335L335 65", W, white), line("M71 329L329 71", R, red)]


def ends(*symbol: str) -> list[str]:
    """The round white sign with three black stripes, over a gray symbol."""
    stripes = line("M-28.5-175V175M0-179V179M28.5-175V175", K, 16.5)
    return [
        circle(200, 200, 200, K),
        circle(200, 200, 198.5, W),
        *symbol,
        *group([stripes], "translate(199 200) rotate(29.5)"),
    ]


def triangle(*symbol: str, down: bool = False) -> list[str]:
    """The triangle with a red border on white, inside a thin red outline."""
    outer, inner = "200,12 388,338 12,338", "200,85 326,302.5 74,302.5"
    if down:
        outer, inner = "200,338 388,12 12,12", "200,264 326,47 74,47"
    around = 'stroke-linejoin="round"'
    return [
        f'<polygon points="{outer}" fill="@red" stroke="@red" stroke-width="24" {around}/>',
        f'<polygon points="{outer}" fill="@red" stroke="@white" stroke-width="15" {around}/>',
        polygon(outer, R),
        polygon(inner, W),
        *symbol,
    ]


def white_line(w, h, edge=6.0, width=10.0, r=16.0, x=0.0, y=0.0, color=W) -> str:
    """The line just inside the edge of a board; `r` is the outer radius of its corners."""
    inset = edge + width / 2
    return (
        f'<rect x="{n(x + inset)}" y="{n(y + inset)}" width="{n(w - 2 * inset)}" '
        f'height="{n(h - 2 * inset)}" rx="{n(r - width / 2)}" fill="none" stroke="@{color}" '
        f'stroke-width="{n(width)}"/>'
    )


def board(w, h, *symbol: str, edge=6.0, width=10.0, r=16.0, color=B, corner=0.0) -> list[str]:
    """A blue board with a white line near its edge."""
    return [rect(0, 0, w, h, color, corner), white_line(w, h, edge, width, r), *symbol]


def board_slash(w, h, red=33.0, white=53.0, edge=16.0, r=11.0) -> list[str]:
    """The slash from the bottom left to the top right corner, inside the white line."""
    dx, dy = w - 2 * edge, h - 2 * edge
    length = math.hypot(dx, dy)

    def band(width: float, r: float) -> str:
        # How far the band reaches along the horizontal and the vertical edges.
        a, b = width / 2 * length / dy, width / 2 * length / dx
        x0, x1, y0, y1 = edge, w - edge, edge, h - edge
        return (
            f"M{n(x0)} {n(y1 - b)}L{n(x1 - a)} {n(y0)}H{n(x1 - r)}A{n(r)} {n(r)} 0 0 1 {n(x1)} "
            f"{n(y0 + r)}V{n(y0 + b)}L{n(x0 + a)} {n(y1)}H{n(x0 + r)}A{n(r)} {n(r)} 0 0 1 {n(x0)} "
            f"{n(y1 - r)}z"
        )

    return [path(band(white, r), W), path(band(red, r), R)]


# --- Arrows ---------------------------------------------------------------------------------------

_TURNS = {"up": 0, "right": 90, "down": 180, "left": 270}


def head(width: float) -> tuple[list[tuple[float, float]], float]:
    """Core points and stroke width of the standard arrow head with its tip at (0, 0)."""
    s = width / 248
    return [(0, 12 * s), (112 * s, 175 * s), (0, 148 * s), (-112 * s, 175 * s)], 24 * s


def arrow(x, y, width, shaft=0.0, length=0.0, to="up", color=W, extra: str = "") -> list[str]:
    """The standard arrow with its tip at (x, y), `length` long and `width` over its barbs.

    `to` is a direction or an angle in degrees, clockwise from up. The tip and the barbs are round.
    """
    points, stroke = head(width)
    turn = _TURNS.get(to, to)
    if turn % 90:
        items = _arrow(points, stroke, (0, 150 * width / 248), (0, length), shaft, color)
        return group(items, f"translate({n(x)} {n(y)}) rotate({font.number(turn)})")
    sin, cos = round(math.sin(math.radians(turn))), round(math.cos(math.radians(turn)))

    def move(p):
        return x + p[0] * cos - p[1] * sin, y + p[0] * sin + p[1] * cos

    ends = move((0, 150 * width / 248)), move((0, length))
    return _arrow([move(p) for p in points], stroke, *ends, shaft, color)


def _arrow(points, stroke, start, end, shaft, color) -> list[str]:
    pairs = " ".join(f"{n(px)},{n(py)}" for px, py in points)
    items = [
        f'<polygon points="{pairs}" fill="@{color}" stroke="@{color}" '
        f'stroke-width="{n(stroke)}" stroke-linejoin="round"/>'
    ]
    if shaft:
        d = f"M{n(start[0])} {n(start[1])}"
        d += f"V{n(end[1])}" if start[0] == end[0] else f"H{n(end[0])}"
        items.append(line(d, color, shaft))
    return items


def bent_arrow(x, bottom, kink, tip, width, shaft, side=1) -> list[str]:
    """An arrow that goes up and then turns 45 degrees, to the right (1) or the left (-1)."""
    tx, ty = tip
    along = 0.42 * width
    stem = f"M{n(x)} {n(bottom)}V{n(kink)}L{n(tx - side * along)} {n(ty + along)}"
    return [line(stem, W, shaft), *arrow(tx, ty, width, to=45 * side)]


def squat_arrow(x, y, scale=1.0) -> list[str]:
    """The wide, low arrow that points down at a lane; (x, y) is its tip."""
    s = scale
    points = [(-3, -2), (-103, -101), (-101, -107), (-95, -109), (-19, -93), (-19, -136)]
    points = [*points, *((-px, py) for px, py in reversed(points))]
    return [polygon(" ".join(f"{n(x + a * s)},{n(y + b * s)}" for a, b in points), W)]


def roundabout(x, y, scale, color) -> list[str]:
    """Three equal arrows, counterclockwise around (x, y)."""
    one = [
        line("M-39-103.5A110.5 110.5 0 0 0-110-14", color, 40),
        *arrow(-117, 48, 101, to=184, color=color),
    ]
    turned = [i for a in (0, 120, 240) for i in group(one, f"rotate({a})")]
    size = f" scale({font.number(scale)})" if scale != 1 else ""
    return group(turned, f"translate({n(x)} {n(y)}){size}")


# --- Lettering ------------------------------------------------------------------------------------


def text(content, x0, x1, baseline, height, color, weight=2.2) -> list[str]:
    """Lettering of a given cap height that runs from `x0` to `x1`.

    The space between the letters follows from the width; if that gets too narrow or too wide,
    the letters are stretched as well.
    """
    scale = round(height / font.CAP_HEIGHT, 3)
    gaps = len(content) - 1
    natural = font.measure(content, 0)
    tracking, stretch = 0.0, scale
    if gaps:
        tracking = ((x1 - x0) / scale - natural) / gaps
        if not 1 <= tracking <= 4.5:
            tracking = min(max(tracking, 1), 4.5)
            stretch = round((x1 - x0) / (natural + tracking * gaps), 3)
    size = font.number(scale) if stretch == scale else f"{font.number(stretch)} {scale}"
    # The two factors are apart by a space, as in the other files.
    return [
        f'<g transform="translate({n(x0)} {n(baseline)}) scale({size})" fill="none" '
        f'stroke="@{color}" stroke-width="{font.number(weight)}">',
        *(f"  {p}" for p in font.paths(content, tracking, f"@{color}")),
        "</g>",
    ]


def parking(x, top, height, bowl, color=W, stroke=46.0) -> str:
    """The letter P; `x` and `top` are its outer corner and `bowl` is how high the bowl is."""
    half = stroke / 2
    r = (bowl - stroke) / 2
    right = x + 200 * height / 280 - half - r
    return line(
        f"M{n(x + half)} {n(top + height)}V{n(top + half)}H{n(right)}"
        f"a{n(r)} {n(r)} 0 0 1 0 {n(2 * r)}H{n(x + half)}",
        color,
        stroke,
    )


BIG_P = parking(99.5, 59.5, 277, 171, stroke=46)


def comma(x, y, r, color) -> str:
    """A comma: a dot around (x, y) with a tail."""
    return path(
        f"M{n(x - r)} {n(y)}a{n(r)} {n(r)} 0 1 1 {n(2 * r)} 0c0 {n(1.1 * r)}{n(-0.6 * r)} "
        f"{n(1.7 * r)}{n(-1.5 * r)} {n(2 * r)}l{n(-0.2 * r)}{n(-0.5 * r)}"
        f"c{n(0.4 * r)}{n(-0.2 * r)} {n(0.6 * r)}{n(-0.4 * r)} {n(0.7 * r)}{n(-0.6 * r)}"
        f"a{n(r)} {n(r)} 0 0 1{n(-r)}{n(-0.9 * r)}z",
        color,
    )


def fifty(x, baseline, scale, color) -> list[str]:
    """The number 50 in wide digits, as on the speed limits."""
    digits = [
        line(
            "M97-129H16.5V-77.5C32-85 44-85 57-85C82-85 100-68 100-47.5C100-26 82-11 60-11"
            "C40-11 22-15.5 5.5-23",
            color,
            22,
        ),
        f'<ellipse cx="185" cy="-70" rx="48" ry="60.5" fill="none" stroke="@{color}" '
        'stroke-width="22"/>',
    ]
    return group(digits, f"translate({n(x)} {n(baseline)}) scale({font.number(scale)})")


FOUR = "M60.5 0H47V-23.5H0V-39L47-103.5H60.5V-37.5H73.5V-23.5H60.5zM47-76.5L18-37.5H47z"


def four(x, baseline, color, scale=1.0) -> list[str]:
    return group(
        [path(FOUR, color)], f"translate({n(x)} {n(baseline)}) scale({font.number(scale)})"
    )


def two(x, baseline, color, scale=1.0) -> list[str]:
    """The narrow 2 of the width limits, 135 high."""
    d = "M9-108Q22-126 43-126C63-126 73.5-114 73.5-99C73.5-84 66-76 53-67C30-52 14-39 10-8.5H85"
    return group(
        [line(d, color, 17)], f"translate({n(x)} {n(baseline)}) scale({font.number(scale)})"
    )


def three(x, baseline, color, scale=1.0) -> list[str]:
    """The narrow 3, 103 high."""
    d = (
        "M12.5-83Q20-95.5 33-95.5C46-95.5 54-87.5 54-77C54-63 45-54 31-54"
        "C48-54 56.5-45 56.5-31.5C56.5-15 47-6 33-6C20-6 10-13 6.5-26.5"
    )
    return group(
        [line(d, color, 14.5, ' stroke-linejoin="bevel"')],
        f"translate({n(x)} {n(baseline)}) scale({font.number(scale)})",
    )


def one(x, baseline, scale=1.0) -> list[str]:
    """The narrow 1, 101 high; `x` is the right side."""
    d = "M0 0H-15V-78.5H-27.5V-89Q-17-89-13-100.5H0z"
    return group([path(d, K)], f"translate({n(x)} {n(baseline)}) scale({font.number(scale)})")


def tonne(x, baseline, scale=1.0) -> list[str]:
    d = (
        "M8-73L20.5-78.5V-59.5H31.5V-48.5H20.5V-17Q20.5-10 25-12.5L30-20.5V-9Q27 0 18.5 0"
        "Q8 0 8-14V-48.5H0V-59.5H8z"
    )
    return group([path(d, K)], f"translate({n(x)} {n(baseline)}) scale({font.number(scale)})")


def plate(x, y, w, h, color, border=0.0, r=4.0) -> list[str]:
    """A route number or a white name plate on a board."""
    if not border:
        return [rect(x, y, w, h, color, r)]
    return [
        rect(x, y, w, h, W, r + border),
        rect(x + border, y + border, w - 2 * border, h - 2 * border, color, r),
    ]


# --- The signs ------------------------------------------------------------------------------------

DOTTED = ' stroke-dasharray="1.5 2.5"'


def dots(points: Iterable[tuple[float, float]], r=5.5) -> list[str]:
    return [circle(x, y, r, W) for x, y in points]


def fourfold(cx, cy, quarter) -> list[tuple[float, float]]:
    """Mirror points in both axes through (cx, cy)."""
    points = {}
    for dx, dy in quarter:
        for a in (1, -1):
            for b in (1, -1):
                points[(cx + a * dx, cy + b * dy)] = None
    return sorted(points, key=lambda p: (p[1], p[0]))


def matrix_sign(*lights: list[tuple[float, float]]) -> list[str]:
    """An electronic sign over the motorway: white dots on black, in a dotted line."""
    edge = (
        '<rect x="28.5" y="21.5" width="450" height="355" rx="15" fill="none" stroke="@white" '
        'stroke-width="1.5" stroke-dasharray="2 2"/>'
    )
    return [rect(0, 0, 500, 400, K), edge, *(i for points in lights for i in dots(points))]


def _seven() -> list[tuple[float, float]]:
    top = [(62 + 21 * i, 54) for i in range(8)] + [(67 + 23 * i, 75) for i in range(7)]
    stem = [(174.5 - 7.25 * i + side, 102 + 26.5 * i) for i in range(10) for side in (0, 21.5)]
    return top + stem


_ZERO = [
    *((0, 143), (34.5, 143), (59, 131), (76, 111), (87, 91), (94.5, 64), (94.5, 32), (94.5, 0)),
    *((16.5, 124), (39.5, 113.5), (59, 98.5), (71, 76), (78, 47), (78, 15.5)),
]
_LOOP = [
    *((0, 147), (30, 147), (60, 147), (89.5, 144), (116, 128.5), (133, 109), (142.5, 87.5)),
    *((146.5, 64.5), (146.5, 32.5), (146.5, 0)),
    *((14.5, 128), (43.5, 128), (73, 121), (98, 111), (116, 96), (128, 74), (129, 48), (129, 16)),
]


def _diagonal() -> list[tuple[float, float]]:
    upper = [(320.5 - 19.5 * i, 104 + 19.5 * i) for i in range(10)]
    lower = [(339 - 19.5 * i, 119.5 + 19.5 * i) for i in range(11)]
    return upper + lower


def _speed(fig: dict[str, Drawing]) -> None:
    square = (400, 400)
    fig["A01"] = Drawing(square, prohibition(*fifty(81, 263.5, 1, K)), "prohibition", "50")
    gray = "gray"
    fig["A02"] = Drawing(square, ends(*fifty(76, 270, 1.02, gray)), "information", "50")
    fig["A03"] = Drawing(
        (500, 400),
        matrix_sign(_seven(), fourfold(337.5, 199, _ZERO)),
        "prohibition",
        "70",
        "De cijfers bestaan uit lichtpunten.",
    )
    advice = [*fifty(50.5, 222, 1.21, W), *text("km/h", 55.5, 346.5, 347.5, 75, W, 2.7)]
    fig["A04"] = Drawing(square, board(400, 400, *advice), "recommendation", "50 km/h")
    fig["A05"] = Drawing(
        square, board(400, 400, *advice, *board_slash(400, 400)), "information", "50 km/h"
    )


def _priority(fig: dict[str, Drawing]) -> None:
    square, wide = (400, 400), (400, 350)

    def diamond(*stripes: str) -> list[str]:
        squares = [
            rect(59.5, 59.5, 281, 281, K, 7),
            rect(70, 70, 260, 260, W),
            rect(112.5, 112.5, 175, 175, K),
            rect(119.5, 119.5, 161, 161, Y),
        ]
        return group([*squares, *stripes], "rotate(45 200 200)")

    fig["B01"] = Drawing(square, diamond(), "information")
    stripes = line("M176.5 70V330M200 70V330M223.5 70V330", K, 14.5)
    fig["B02"] = Drawing(square, diamond(stripes), "information")
    road = polygon("200,119 220.5,155 220.5,293 200,273 179.5,293 179.5,155", K)
    fig["B03"] = Drawing(wide, triangle(road, line("M140 206.5H260", K, 17.5)), "information")
    fig["B04"] = Drawing(wide, triangle(road, line("M140 206.5H200", K, 17.5)), "information")
    fig["B05"] = Drawing(wide, triangle(road, line("M200 206.5H260", K, 17.5)), "information")
    fig["B06"] = Drawing(wide, triangle(down=True), "mandatory")
    letters = [
        "M97 156C89 146 80 140 65 140C46 140 34 150 34 165C34 199 97 188 97 227"
        "C97 245 84 255 66 255C50 255 38 250 28 238",
        "M107 140.5H183M145 140V264",
        "M299.5 264V140.5H331C351 140.5 365 152 365 172C365 193 351 204 331 204H299.5",
    ]
    fig["B07"] = Drawing(
        square,
        [
            polygon("117,0 283,0 400,117 400,283 283,400 117,400 0,283 0,117", R),
            polygon(
                "117.5,1.5 282.5,1.5 398.5,117.5 398.5,282.5 282.5,398.5 117.5,398.5 1.5,282.5"
                " 1.5,117.5",
                W,
            ),
            polygon(
                "121.5,11.5 278.5,11.5 388.5,121.5 388.5,278.5 278.5,388.5 121.5,388.5"
                " 11.5,278.5 11.5,121.5",
                R,
            ),
            *(line(d, W, 18) for d in letters),
            '<ellipse cx="231" cy="197.5" rx="34" ry="57.5" fill="none" stroke="@white" '
            'stroke-width="18"/>',
        ],
        "mandatory",
        "STOP",
    )


def _closed(fig: dict[str, Drawing]) -> None:
    square = (400, 400)

    def no(name, *symbol, **kwargs):
        fig[name] = Drawing(square, prohibition(*symbol), "prohibition", **kwargs)

    no("C01")
    fig["C02"] = Drawing(
        square,
        [*prohibition()[:3], rect(20.5, 162, 359, 75.5, W)],
        "prohibition",
    )
    fig["C03"] = Drawing(square, board(400, 400, *arrow(200, 59, 248, 62, 279)), "information")
    fig["C04"] = Drawing(
        (600, 400), board(600, 400, *arrow(523, 200, 226, 56, 450, "right")), "information"
    )
    both = [*arrow(119, 339, 142, 36, 280, "down"), *arrow(281, 58, 142, 36, 280)]
    fig["C05"] = Drawing(square, board(400, 400, *both), "information")
    no("C06", *sym.car_front(K, W))
    no("C07", *sym.truck(K, W))
    no("C07a", *sym.bus(K, W))
    no("C07b", *sym.truck.at(105, 114, 186, K, W), *sym.bus.at(103, 212, 190.5, K, W))
    no("C08", *sym.tractor(K, W))
    no(
        "C09",
        *sym.tractor.at(136, 73, 118.5, K, W),
        *sym.moped.at(136.5, 176, 119, K, W),
        *sym.bicycle.at(136, 253, 121, K, W),
    )
    no("C10", *sym.trailer(K, W))
    no("C11", *sym.motorcycle(K, W))
    no("C12", *sym.car_front.at(130, 82, 143, K, W), *sym.motorcycle.at(132, 195, 139, K, W))
    no("C13", *sym.moped(K, W))
    no("C14", *sym.bicycle(K, W))
    no("C15", *sym.moped.at(108, 72, 185, K, W), *sym.bicycle.at(108, 198, 187, K, W))
    no("C16", *sym.pedestrian(K, W))
    no(
        "C17",
        *one(151, 202),
        '<ellipse cx="201" cy="151.5" rx="26.5" ry="44.5" fill="none" stroke="@black" '
        'stroke-width="15"/>',
        *text("m", 249.5, 304, 202, 63, K, 2.0),
        *arrow(97, 263, 62, color=K, to="left"),
        *arrow(310.5, 263, 62, color=K, to="right"),
        line("M133 263H274", K, 15),
        text="10 m",
    )
    left = path("M60 168.5L94.5 197L60 225.5Q55 197 60 168.5z", K)
    right = path("M340 168.5L305.5 197L340 225.5Q345 197 340 168.5z", K)
    no(
        "C18",
        left,
        right,
        *two(82, 266, K),
        comma(182.5, 257, 10.5, K),
        *three(197.5, 268, K),
        *text("m", 271, 326, 266, 63, K, 2.0),
        text="2,3 m",
    )
    no(
        "C19",
        path("M172 62L200 97L228 62Q200 57 172 62z", K),
        path("M172 340L200 305L228 340Q200 345 172 340z", K),
        *three(79, 271, K, 1.34),
        comma(190.5, 260, 10.5, K),
        *one(239, 268),
        *text("m", 268, 323, 268, 63, K, 2.0),
        text="3,1 m",
    )
    small_eight = line(
        "M228 117.5a16.5 15 0 1 0 0 30a16.5 15 0 1 0 0-30zM228 147a19 18 0 1 0 0 36"
        "a19 18 0 1 0 0-36z",
        K,
        10.5,
    )
    no(
        "C20",
        *four(105.5, 188.5, K),
        comma(191.5, 180, 8, K),
        small_eight,
        *tonne(262.5, 188, 0.82),
        polygon("169.5,207 226.5,207 198,239", K),
        *sym.axle(K, W),
        text="4,8 t",
    )
    no(
        "C21",
        line(
            "M156.5 140H95.5V205C101 190 110 183.5 122 183.5C143 183.5 154 199 154 220"
            "C154 242 142 257.5 122 257.5C107 257.5 95 249 89 235.5",
            K,
            19,
        ),
        comma(178.5, 258, 10, K),
        *four(199, 269, K),
        *tonne(288.5, 269),
        text="5,4 t",
    )
    no(
        "C22",
        rect(132.5, 104.5, 136, 133.5, K, 14),
        rect(132.5, 180, 136, 58, K),
        rect(145, 116.5, 112, 109.5, R, 2),
        rect(133.5, 245.5, 135.5, 11, K),
        *sym.axle.at(135, 264, 132, K, W),
    )
    exhaust = [*sym.car_front.at(90, 164.5, 146, K, W), *sym.smoke(K, W)]
    no("C22e", *exhaust)
    gray = [*sym.car_front.at(61, 164.5, 180, "gray", W), *sym.smoke.at(245, 103, 93, "gray", W)]
    fig["C22f"] = Drawing(square, ends(*gray), "information")

    def lanes(*third: str) -> list[str]:
        two_lanes = [i for x in (109.5, 212.5) for i in arrow(x, 55.5, 80, 21, 289)]
        return [
            rect(0, 0, 500, 400, B),
            *two_lanes,
            line("M310 40V360", W, 8),
            *third,
            white_line(500, 400, 6, 10, 45),
        ]

    open_lane = arrow(399, 55.5, 80, 21, 289)
    fig["C23_01"] = Drawing((500, 400), lanes(*open_lane), "information")
    merge = bent_arrow(424, 344.5, 249, (347, 174), 80, 21, -1)
    fig["C23_02"] = Drawing((500, 400), lanes(*merge), "mandatory")
    fig["C23_03"] = Drawing(
        (500, 400), lanes(*open_lane, line("M330 391L472 23", R, 18)), "information"
    )


def _directions(fig: dict[str, Drawing]) -> None:
    square = (400, 400)

    def follow(name, *symbol):
        fig[name] = Drawing(square, disc(*symbol), "mandatory")

    follow("D01", *roundabout(200, 202, 1, W))
    follow("D02", *arrow(303, 303, 248, 62, 286, 135))
    follow("D03", *arrow(66, 285, 137, 34, 209, 210), *arrow(334, 285, 137, 34, 209, 150))
    follow("D04", *arrow(200, 55, 146, 38, 290))
    follow(
        "D05",
        line("M144 341V190.5A53 53 0 0 1 197 137.5H260", W, 37),
        *arrow(342, 137.5, 146, to="right"),
    )
    follow(
        "D06",
        *arrow(155, 46, 120, 29.5, 301),
        line("M155 277A45 45 0 0 1 200 232H285", W, 29.5),
        *arrow(353, 232, 120, to="right"),
    )
    follow(
        "D07",
        line("M200 357V216C200 194 190 182 172 176L115 159", W, 29.5),
        line("M200 216C200 194 210 182 228 176L285 159", W, 29.5),
        *arrow(49, 143, 120, to=284),
        *arrow(351, 143, 120, to=76),
    )


def _parking(fig: dict[str, Drawing]) -> None:
    square, tall = (400, 400), (400, 600)
    bars = {
        "E01": "M95 95L305 305",
        "E02": "M95 95L305 305M305 95L95 305",
    }
    for name, d in bars.items():
        slash = [line(d, W, 43), line(d, R, 25)]
        fig[name] = Drawing(square, prohibition(*slash, ground=B), "prohibition")
    slash = [line(bars["E01"], W, 43), line(bars["E01"], R, 25)]
    fig["E03"] = Drawing(
        square,
        prohibition(
            *slash,
            *sym.moped.at(199, 104, 120, W, B),
            *sym.bicycle.at(79, 201, 121, W, B),
            ground=B,
        ),
        "prohibition",
    )
    letter = parking(99, 59.5, 281, 172, stroke=46)
    fig["E04"] = Drawing(square, board(400, 400, letter), "information", "P")

    def space(name, *symbol, text_content="P", **kwargs):
        fig[name] = Drawing(tall, board(400, 600, BIG_P, *symbol), "information", text_content)

    space("E05", *text("taxi", 58, 338, 538, 112, W, 2.9), text_content="P taxi")
    space("E06", *sym.wheelchair(W, B))
    space("E07", *sym.delivery(W, B))
    space("E08", *sym.car_side(W, B))
    space("E08a", *sym.camper(W, B))
    space(
        "E08b",
        *sym.car_rear.at(83, 388, 222, W, B, -8.5),
        path("M16 554H197V533H384V556H16z", W),
    )
    charger = [
        '<rect x="119.5" y="358.5" width="83" height="60" rx="4" fill="none" stroke="@white" '
        'stroke-width="10"/>',
        rect(114.5, 435, 93, 113, W, 3),
        polygon(
            "165,443 190,443 166,474 186.5,472 146,521 160,523.5 132.5,536.5 128,507 138,518"
            " 153.5,491.5 139.5,491.5",
            B,
        ),
        rect(222, 470.5, 27, 4.5, W),
        rect(222, 497.5, 27, 4.5, W),
        rect(247, 463, 6.5, 45.5, W),
        polygon("258,464.5 286.5,473.5 286.5,499 258,507.5", W),
        line("M286.5 486H295Q310 488 310 502V547.5", W, 5.5),
    ]
    space("E08c", *charger)
    permit = [
        *text("vergunning-", 44, 335.5, 480, 34, W, 2.3),
        *text("houders", 163, 363, 538, 33, W, 2.3),
    ]
    space("E09", *permit, text_content="P vergunninghouders")

    def zone(ground: str, ink: str, *over: str) -> list[str]:
        disk = [
            rect(83, 491, 61, 79, ground),
            path("M95 536Q113 548 132 536L128 530Q113 540 99 530z", W),
            polygon("108,517 119,517 113.5,528", W),
            *text("P", 109.5, 118, 564, 11, W, 2.4),
        ]
        letters = [
            *text("ZONE", 154, 346, 100, 48.5, ink, 2.4),
            *text("max 2h", 168, 421.5, 550.5, 50, ink, 2.6),
        ]
        return [
            rect(0, 0, 500, 622, K),
            rect(1.5, 1.5, 497, 619, W),
            *letters,
            rect(83, 125, 341, 340, ground, 15),
            parking(167.5, 169, 251, 156, stroke=42),
            *disk,
            *over,
            white_line(472, 595, 0, 12, 32, 14, 13, K),
        ]

    label = "ZONE P max 2h"
    fig["E10"] = Drawing((500, 622), zone(B, K), "information", label)
    stripes = [line("M48 612L486 60M14 588L462 24M30 602L474 42", K, 14)]
    fig["E11"] = Drawing((500, 622), zone("gray", "gray", *stripes), "information", label)
    ride = [
        rect(60, 60, 280, 275, W, 18),
        path("M81 110V109Q83 82 110 82H302Q329 82 331 109V110z", K),
        path("M81 282.5V284Q83 311 110 311H302Q329 311 331 284V282.5z", K),
        parking(81, 137, 119, 73, K, 21),
        line("M255.5 256V147.5H289A26.5 26.5 0 0 1 289 200.5H255.5M282 200L321 256", K, 21),
        line("M168 201H228.5M198 171V231", K, 20),
    ]
    fig["E12"] = Drawing((400, 595), board(400, 595, *ride), "information", "P+R")
    space("E13", *text("carpool", 33, 367, 488, 68, W, 2.7), text_content="P carpool")


def _traffic(fig: dict[str, Drawing]) -> None:
    square = (400, 400)

    def no(name, *symbol):
        fig[name] = Drawing(square, prohibition(*symbol), "prohibition")

    no("F01", *sym.car_rear.at(76, 161, 108, R, W), *sym.car_rear.at(215.5, 161, 108, K, W))
    gray = [*sym.car_rear.at(42, 142, 156, "gray", W), *sym.car_rear.at(203, 142, 156, "gray", W)]
    fig["F02"] = Drawing(square, ends(*gray), "information")

    def lorry(c: str) -> list[str]:
        """The back of a lorry, 100 wide."""
        return [
            rect(90, 127, 99, 96, c, 3),
            rect(89, 230, 101, 8.5, c),
            *sym.axle.at(90, 244, 99, c, W),
        ]

    no("F03", *lorry(R), *sym.car_rear.at(205, 195, 113, K, W))
    gray = [
        *group(lorry("gray"), "translate(-60 -87) scale(1.4)"),
        *sym.car_rear.at(228, 185, 132, "gray", W),
    ]
    fig["F04"] = Drawing(square, ends(*gray), "information")
    up, down = (255.5, 104.5, 102, 24, 195), (142, 293.5, 102, 24, 194.5, "down")
    no("F05", *arrow(*down, color=K), *arrow(*up, color=R))
    points, stroke = head(148)
    outline = " ".join(f"{n(119 + x)},{n(344 - y)}" for x, y in points)
    way = [
        rect(92.5, 52, 53, 185, W, 6),
        f'<polygon points="{outline}" fill="@white" stroke="@white" stroke-width="29.5" '
        'stroke-linejoin="round"/>',
        *arrow(119, 344, 148, 35, 283.5, "down", R),
        *arrow(281, 58.5, 148, 35, 284),
    ]
    fig["F06"] = Drawing(square, board(400, 400, *way), "information")
    no(
        "F07",
        line("M260 289.5V153a56.5 56.5 0 0 0-113 0V195", K, 30),
        *arrow(147, 268.5, 124, color=K, to="down"),
    )
    fig["F08"] = Drawing(square, ends(), "information")
    fig["F09"] = Drawing(
        (500, 400),
        matrix_sign(fourfold(243, 197.5, _LOOP), _diagonal()),
        "information",
        None,
        "Het teken bestaat uit lichtpunten.",
    )
    no("F10", rect(84, 179.5, 233, 41.5, K, 20))
    lane = {
        "F11": sym.tractor.at(83, 92, 239, W, B),
        "F13": sym.bus.at(62, 139.5, 274, W, B),
        "F15": sym.tram.at(62.5, 119, 275, W, B),
        "F17": [*sym.tram.at(75.5, 50, 255, W, B), *sym.bus.at(76, 215, 254, W, B)],
        "F19": [*sym.truck.at(80, 87, 237, W, B), *sym.bus.at(80, 223, 236, W, B)],
        "F21": sym.truck.at(64, 136, 273, W, B),
    }
    for name, symbol in lane.items():
        fig[name] = Drawing(square, disc(*symbol, edge=9.5), "mandatory")
        end = f"F{int(name[1:]) + 1}"
        slash = disc_slash(41, 54)
        fig[end] = Drawing(square, disc(*symbol, *slash, edge=9.5), "information")


def _roads(fig: dict[str, Drawing]) -> None:
    square, tall, wide = (400, 400), (400, 600), (600, 400)
    motorway = [
        polygon("187.5,50 197.5,50 188,185 147,185", W),
        polygon("212.5,50 202.5,50 212,185 253,185", W),
        path("M39.5 202H360.5V220H332V254.5H303.5V220H96.5V254.5H68V220H39.5z", W),
        polygon("125,254.5 183,254.5 165.5,538.5 39.5,538.5", W),
        polygon("275,254.5 217,254.5 234.5,538.5 360.5,538.5", W),
    ]
    fig["G01"] = Drawing(tall, board(400, 600, *motorway), "information")
    fig["G02"] = Drawing(
        (400, 610), board(400, 610, *motorway, *board_slash(400, 610)), "information"
    )
    car = sym.car_front.at(65, 95.5, 271, W, B)
    fig["G03"] = Drawing(square, board(400, 400, *car), "information")
    car = sym.car_front.at(65, 97, 271, W, B)
    fig["G04"] = Drawing(square, board(400, 400, *car, *board_slash(400, 400), r=22), "information")
    home = [
        circle(128, 101, 22, W),
        path(
            "M117 128.5H140Q147 130 152 137L208.5 197L200 206L150 167.5L144 211.5L185 352H169.5"
            "L122.5 246.5L104 293L68 352L55.5 343L86.5 277.5L100.5 208V167.5L89 176.5L83 216H69.5"
            "L75 170.5L104 137Q110 130 117 128.5z",
            W,
        ),
        *sym.car_front.at(214.5, 50, 119, W, B),
        path(
            "M387.5 135L408 118.5V95H428V104.5L468.5 76L552 135.5L550 236.5H530.5V155H489.5V236.5"
            "H387.5zM408 155V215.5H469V155z",
            W,
        ),
        circle(310, 205.5, 16, W),
        path(
            "M301 225Q310 222 318.5 223.5L349.5 239L360 258L352 263L333.5 243.5L338 273.5L347.5 304"
            "L377 316.5L374.5 329.5L339.5 318L324 297L307 352H294.5L308 273.5L302.5 252.5"
            "L277.5 275L270.5 269z",
            W,
        ),
        circle(254, 335, 17.5, W),
    ]
    fig["G05"] = Drawing(wide, board(600, 400, *home), "information")
    fig["G06"] = Drawing(
        (600, 405), board(600, 405, *home, *board_slash(600, 405), r=20), "information"
    )
    paths = {
        "G07": sym.parent_and_child(W, B),
        "G09": sym.horse(W, B),
        "G11": sym.bicycle.at(54, 100, 293, W, B),
    }
    for name, symbol in paths.items():
        end = f"G{int(name[1:]) + 1:02}"
        fig[name] = Drawing(square, disc(*symbol), "mandatory")
        fig[end] = Drawing(square, disc(*symbol, *disc_slash(33.5, 54)), "information")
    pair = [*sym.moped.at(98, 57, 207, W, B), *sym.bicycle.at(95, 199, 207, W, B)]
    fig["G12a"] = Drawing(square, disc(*pair, edge=8), "mandatory")
    fig["G12b"] = Drawing(square, disc(*pair, *disc_slash(33.5, 54)), "information")
    name = text("fietspad", 44, 554, 143, 81, W, 2.8)
    fig["G13"] = Drawing((600, 203), board(600, 203, *name, r=22), "information", "fietspad")
    fig["G14"] = Drawing(
        (600, 203),
        board(600, 203, *name, *board_slash(600, 203, 30, 50), r=22),
        "information",
        "fietspad",
    )
    name = text("Helmond", 44, 552, 125.5, 78, W, 2.7)
    fig["H01"] = Drawing((600, 174), board(600, 174, *name, r=22), "information", "Helmond")
    fig["H02"] = Drawing(
        (600, 174),
        board(600, 174, *name, *board_slash(600, 174, 26, 42), r=22),
        "information",
        "Helmond",
    )


def waves(x0, x1, y, width=4.5) -> str:
    """Two lines of water between x0 and x1."""
    step, d = 7.75, ""
    for top in (y, y + 14.5):
        d += f"M{n(x0)} {n(top + 2.5)}q{n(step)}-8.5 {n(2 * step)} 0"
        d += "t15.5 0" * (round((x1 - x0) / 15.5) - 1)
    return line(d, K, width)


def _warnings(fig: dict[str, Drawing]) -> None:
    def warn(name, *symbol, **kwargs):
        fig[name] = Drawing((400, 350), triangle(*symbol), "information", **kwargs)

    warn(
        "J01",
        path(
            "M116.5 276.5V256H122C139 256 143 230.5 158 230.5S182 256 199.5 256"
            "S224 230.5 239 230.5S261 256 276 256H281V276.5z",
            K,
        ),
    )
    bend = "M137 296.5V240C137 200 160 175 196.5 158H232.5L215 188.5C190 199 172.5 218 172.5 242"
    warn("J02", path(bend + "V296.5L155 279.5z", K))
    warn(
        "J03",
        path(
            "M263 296.5V240C263 200 240 175 203.5 158H167.5L185 188.5C210 199 227.5 218 227.5 242"
            "V296.5L245 279.5z",
            K,
        ),
    )
    warn(
        "J04",
        path(
            "M126 297V244C126 224 142 212 163 212C180 212 189 217 197 223"
            "C205 229 210.5 227 210.5 219"
            "V192L229 162L245.5 191V230C245.5 250 231 261 207 261C192 261 185 257 177 252"
            "C168 245 160.5 246 160.5 253V297L143.5 285.5z",
            K,
        ),
    )
    warn(
        "J05",
        path(
            "M274 297V244C274 224 258 212 237 212C220 212 211 217 203 223"
            "C195 229 189.5 227 189.5 219"
            "V192L171 162L154.5 191V230C154.5 250 169 261 193 261C208 261 215 257 223 252"
            "C232 245 239.5 246 239.5 253V297L256.5 285.5z",
            K,
        ),
    )

    def ten(x, y, turn, sign: list[str]) -> list[str]:
        """The number 10, 42 high, and the percent sign."""
        number = [
            path("M0-42H9V0H0V-32H-7.5V-37Q-2-37 0-42z", K),
            '<ellipse cx="30.5" cy="-21" rx="13.5" ry="17.5" fill="none" stroke="@black" '
            'stroke-width="9.5"/>',
            *sign,
        ]
        return group(number, f"translate({n(x)} {n(y)}) rotate({turn})")

    def nought(x, y) -> str:
        return (
            f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="6.5" ry="9" fill="none" stroke="@black" '
            'stroke-width="5"/>'
        )

    up = [nought(64.5, -37), nought(84.5, -11), line("M62-3L89-44.5", K, 5.5)]
    warn(
        "J06",
        polygon("82.5,296.5 260,198.5 318.5,296.5", K),
        *ten(171, 242, -28, up),
        text="10%",
    )
    down = [nought(56, -29), nought(72.5, -6), line("M52 0L78-46", K, 5.5)]
    warn(
        "J07",
        polygon("317.5,296.5 140,198.5 81.5,296.5", K),
        *ten(155, 200, 28, down),
        text="10%",
    )
    warn("J08", line("M154.5 190L245.5 281M245.5 190L154.5 281", K, 28))
    warn("J09", *roundabout(201.5, 231, 0.443, K))
    pickets = "".join(
        f"M{n(x)} 295.5V200.5L{n(x + 7)} 188L{n(x + 14)} 200.5V295.5z"
        for x in (148.5, 172, 195.5, 219, 242.5)
    )
    warn(
        "J10",
        path(pickets, K).replace(' fill-rule="evenodd"', ""),
        rect(138, 215.5, 128.5, 14.5, K),
        rect(138, 266.5, 128.5, 15, K),
    )
    warn("J11", *sym.locomotive(K, W))
    post, hazard = _crossings()
    fig["J12"], fig["J13"] = post, hazard
    warn("J14", *sym.tram.at(114, 204, 169.5, K, W))
    warn(
        "J15",
        polygon("82.5,297 121.5,229.5 157,229.5 157,297", K),
        polygon("317.5,297 278.5,229.5 243,229.5 243,297", K),
        polygon("158,230 223.5,167 236,179 170.5,242", K),
        waves(157, 243, 273.5),
    )
    warn("J16", *sym.worker(K, W))
    narrow = "V202L{}231.5V294.5"
    warn(
        "J17",
        line(f"M184 141{narrow.format('154.5 ')}M216 141{narrow.format('245.5 ')}", K, 15),
    )
    warn("J18", line(f"M183 141V294.5M220 141{narrow.format('249.5 ')}", K, 15))
    warn("J19", line(f"M217 141V294.5M180 141{narrow.format('150.5 ')}", K, 15))
    warn("J20", *sym.skid_marks(K, W), *sym.car_rear.at(180, 143, 78, K, W, 17))
    warn("J21", *sym.children(K, W))
    warn("J22", *_zebra_crossing(121.5, 242, 0))
    warn("J23", *sym.pedestrian.at(151, 124.5, 94, K, W))
    warn("J24", *sym.bicycle.at(115, 188, 170, K, W))
    rays = "M180 272.5L238 190.5M183.5 276L259.5 216M185 280.5L279 249M185 285.5H284.5"
    chips = (
        "215,190 222,190 220,199 215,198", "246,195 252,194 250,200 246,199",
        "241,218 246,215.5 248,218", "215,232 222,227 221,234 216,236",
        "240,240 245,236.5 250,240", "265,241 269,237.5 274,242 269,245.5",
        "240,277 247,272 253,274 246,277.5", "281,275 287,270.5 295,274",
    )  # fmt: skip
    warn(
        "J25",
        path(
            "M139 190.5L142 184Q152 184 160 185.5L172.5 216L181.5 224V252.5L172.5 262V285H154.5V262"
            "H97.5L124 215.5L163.5 216L154.5 191z"
            "M150 226H171Q174.5 226 174.5 229V240Q174.5 243 171 243H146z",
            K,
        ),
        line(rays, K, 1.5),
        *(polygon(chip, K) for chip in chips),
    )
    warn(
        "J26",
        polygon("84,295.5 124,227 199,227 199,295.5", K),
        waves(199, 304, 270.5),
        *sym.car_side.at(179, 171.5, 97, K, W, 30.7),
    )
    warn("J27", *sym.deer(K, W))
    warn("J28", *sym.cow(K, W))
    warn(
        "J29",
        *arrow(169, 291, 64, 15.5, 121, "down", K),
        *arrow(229, 168, 64, 15.5, 122, color=K),
    )
    warn("J30", *sym.plane(K, W))
    warn("J31", *sym.windsock(K, W))
    lamps = [circle(201, y, 20.5, c) for y, c in ((164.5, R), (211.5, Y), (258.5, G))]
    warn("J32", rect(173.5, 135, 55.5, 152.5, K, 27.5), *lamps)

    def jam(x, y, width) -> list[str]:
        """A car in the queue; the white shape keeps it apart from the one behind it."""
        s = width / 196
        gap = path("M125 125H275L295 172L306 185V252H94V185L105 172z", W)
        move = f"translate({n(x - 102 * s)} {n(y - 126.5 * s)}) scale({font.number(round(s, 3))})"
        return group([gap, *sym.car_rear(K, W)], move)

    warn("J33", *jam(156.5, 180.5, 56), *jam(178.5, 202, 65), *jam(200.5, 228, 80.5))
    warn(
        "J34",
        rect(118.5, 281, 166.5, 6.5, K),
        *sym.car_front.at(160, 285, 108, K, W, -70),
    )
    rain = [(186, 141.5), (225.5, 140.5), (170, 178), (216, 179), (134, 213.5), (243.5, 203.5)]
    rain = [*rain, (114, 258.5), (278.5, 248.5)]
    drops = [circle(x + 4.75 * i, y + 8.75 * i, 2.5, K) for x, y in rain for i in range(3)]
    warn("J35", *drops, *sym.car_front.at(144, 209, 107.5, K, W))
    warn("J36", *sym.snowflake(K, W))
    warn(
        "J37",
        rect(185.5, 139, 28, 114, K, 14),
        circle(199.5, 277.5, 13.5, K),
        text="!",
    )
    warn(
        "J38",
        path("M118.5 278V257.5C160 257 165 222 200 222S240 257 281.5 257.5V278z", K),
    )
    warn(
        "J39",
        *sym.car_side.at(141, 196, 163, K, W, 12.3),
        path("M173 288V262Q173 257 179 257H190Q196 257 196 262V288z", K),
        rect(113, 288, 176, 2, K),
    )


def _zebra_crossing(left, top, dy) -> list[str]:
    stripes = (
        "122,242 141,242 121,291 94,291", "155.5,242 175.5,242 167,291 140,291",
        "190.5,242 209.5,242 213.5,291 186.5,291", "224.5,242 244.5,242 260,291 233,291",
        "259,242 278,242 306,291 279,291",
    )  # fmt: skip
    walker = sym.pedestrian.at(162, 130, 72.5, K, W)
    edge = [walker[0].replace(">", ' stroke="@white" stroke-width="12">'), *walker[1:]]
    return [*(polygon(s, K) for s in stripes), *edge, *walker]


def _crossings() -> tuple[Drawing, Drawing]:
    """The crosses of St. Andrew at a railway crossing, on a striped post."""

    def cross(y: float) -> list[str]:
        def arm(turn: float) -> list[str]:
            items = [
                polygon("-196,-10 -188,-20 188,-20 196,-10 196,10 188,20 -188,20 -196,10", W),
                polygon("-196,-10 -188,-20 -105,-20 -105,20 -188,20 -196,10", R),
                polygon("196,-10 188,-20 105,-20 105,20 188,20 196,10", R),
                '<polygon points="-196,-10 -188,-20 188,-20 196,-10 196,10 188,20 -188,20 -196,10" '
                'fill="none" stroke="@black" stroke-width="3"/>',
            ]
            return group(items, f"translate(200 {n(y)}) rotate({font.number(turn)})")

        return [*arm(-20.5), *arm(20.5)]

    def post(bottom: float, first: float, step: float) -> list[str]:
        top, stripes = first, []
        while top < bottom:
            low = min(top + 82, bottom)
            stripes.append(
                f"181,{n(top + 26)} 218,{n(top)} 218,{n(low)} 181,{n(min(low + 26, bottom))}"
            )
            top += step
        return [
            rect(181, 1.5, 37, bottom - 1.5, W),
            *(polygon(s, R) for s in stripes),
            f'<rect x="181" y="1.5" width="37" height="{n(bottom - 3)}" fill="none" '
            'stroke="@black" stroke-width="3"/>',
        ]

    single = Drawing(
        (400, 840), [*post(840, 142, 202), polygon("181,1.5 218,1.5 218,38 181,67", R), *cross(107)]
    )
    double = Drawing((400, 910), [*post(910, 12, 201), *cross(183), *cross(97)])
    for sign in (single, double):
        sign.category = "information"
    return single, double


def _information(fig: dict[str, Drawing]) -> None:
    square, tall = (400, 400), (400, 600)

    def info(name, size, items, text_content=None, notes=None, category="information"):
        fig[name] = Drawing(size, items, category, text_content, notes)

    height = [
        polygon("123.5,30 272.5,30 198,105", W),
        polygon("123.5,367.5 272.5,367.5 198,293", W),
        path(
            "M139.5 260H117.5V233H35.5V211L111 125H139.5V212H161V233H139.5z"
            "M117.5 155L67 212H117.5z",
            W,
        ),
        comma(173, 251, 11, W),
        line(
            "M205 181Q218 168 236 168C256 168 266 178 266 190C266 210 212 206 209 248.5H279.5",
            W,
            23,
        ),
        *text("m", 303.5, 369, 260, 62, W, 2.3),
    ]
    info("L01", square, board(400, 400, *height), "4,2 m")
    walkers = [
        i.replace("@black", "@@").replace("@white", "@white").replace("@@", "@black")
        for i in _zebra_crossing(0, 0, 0)
    ]
    crossing = [
        polygon("199,39 361,319 37,319", W),
        *group(walkers, "translate(-44.5-59) scale(1.219 1.254)"),
    ]
    info("L02", square, board(400, 400, *crossing))

    def stop(*symbol: str) -> list[str]:
        return [*board(400, 396, edge=10, corner=12, r=18), rect(61, 60, 278, 276, W), *symbol]

    both = [*sym.tram.at(83, 73, 233, K, W), *sym.bus.at(83, 221, 233, K, W)]
    info("L03", (400, 396), stop(*both))
    info("N171", (400, 396), stop(*sym.bus.at(84, 147.5, 233, K, W)))
    info("N172", (400, 396), stop(*sym.tram.at(83, 139, 234, K, W)))
    branch = [line("M426.5 255L503 178.5", W, 21), *arrow(535, 146, 83.5, to=45)]
    info(
        "L04",
        (600, 403),
        board(
            600,
            403,
            *bent_arrow(167.5, 351, 193, (62, 89), 83.5, 21, -1),
            *arrow(296.5, 47.5, 83.5, 21, 303.5),
            *arrow(426.5, 47.5, 83.5, 21, 303.5),
            *branch,
            width=8,
            r=32,
        ),
        category="mandatory",
    )
    info(
        "L05",
        (400, 367),
        board(
            400,
            367,
            *bent_arrow(76.5, 313, 230, (152, 151.5), 72.5, 18),
            *(i for x in (188, 301.5) for i in arrow(x, 47.5, 72.5, 18, 265.5)),
            width=9,
            r=45,
        ),
    )
    info(
        "L06",
        (600, 375),
        board(
            600,
            375,
            *(i for x in (110.5, 223.5, 336) for i in arrow(x, 50, 75, 19.5, 268)),
            *bent_arrow(450, 317, 181, (545, 86), 75, 19.5),
            width=9,
            r=52,
        ),
    )
    info(
        "L07",
        (500, 404),
        board(
            500,
            404,
            *(i for x in (122, 249.5, 377) for i in arrow(x, 54.5, 82, 21, 293)),
            edge=5,
            width=10,
            r=55,
        ),
    )
    dead_end = [line("M202.5 149V521", W, 38), rect(129, 77, 145, 72, R)]
    info("L08", tall, board(400, 600, *dead_end))
    turn = [
        *arrow(120.5, 77.5, 143, 38, 441),
        line("M120 345H281", W, 36),
        rect(281, 272, 72.5, 144, R),
    ]
    info("L09", tall, board(400, 600, *turn, r=20))

    def small_ring(x, y, r, hole, *symbol: str) -> list[str]:
        return [circle(x, y, r, R), circle(x, y, hole, W), *symbol]

    lorry = [
        *arrow(107.5, 39, 62, 16.5, 280),
        rect(107, 194, 22, 16, W),
        *small_ring(201, 201, 61.5, 44, *sym.truck.at(162, 186, 76, K, W)),
        *arrow(349, 202, 62, 16, 77, "right"),
    ]
    info("L10", (400, 367), board(400, 367, *lorry, r=38))
    narrow = [
        *arrow(95.5, 39, 64, 16.5, 92),
        rect(87, 283, 17, 40, W),
        *small_ring(
            95.5,
            207.5,
            65.5,
            46.5,
            *two(73.5, 228.5, K, 0.32),
            *text("m", 108.5, 124.5, 228.5, 21, K, 2.0),
            polygon("52,198 61,207.5 52,217", K),
            polygon("139,198 130,207.5 139,217", K),
        ),
        *(i for x in (198, 301.5) for i in arrow(x, 39, 64, 16.5, 284)),
    ]
    info("L11", (400, 372), board(400, 372, *narrow, r=42), "2 m")
    width = [
        *small_ring(
            201.5,
            197,
            151,
            108.5,
            *two(148.5, 245, K, 0.75),
            *text("m", 228.5, 267.5, 245, 48, K, 2.0),
            polygon("97.5,175 120,195 97.5,216", K),
            polygon("305.5,175 283,195 305.5,216", K),
        ),
        *squat_arrow(202, 519, 1),
    ]
    info("L12", tall, board(400, 600, *width, r=20), "2 m")
    portal = [
        rect(55, 55, 286, 274, W),
        *sym.tunnel.at(91, 103, 214, K, W),
        *text("17", 69, 170, 483, 95, W, 1.8),
        *text("km", 188, 324, 483, 95, W, 1.7),
    ]
    info("L13", (400, 535), [rect(0, 0, 400, 535, B), *portal], "17 km")

    def framed(h, *items: str) -> list[str]:
        """The signs of which the raster shows the white edge."""
        return [rect(0, 0, 400, h, "gray", 28), rect(2.5, 2.5, 395, h - 5, W, 26), *items]

    haven = [
        rect(20.5, 25, 353, 343, B, 4),
        line("M126 35V96M126 123V182M126 208V269M126 297V360", W, 35),
        path("M170 35H206V81L316 121V274L206 312V365H170V289L283 250V144L170 105z", W),
    ]
    info("L14", (400, 397), framed(397, *haven))
    marks = "M196 121V170M196 199V248M196 276V323M196 354V400M196 431V477"
    lay_by = [
        rect(0, 0, 400, 600, B),
        polygon("57,0 193,0 193,98 335,190 335,411 193,497 193,600 57,600", W),
        line(marks, K, 20),
        *(
            i
            for letter, base in (("S", 261), ("O", 335), ("S", 408))
            for i in text(letter * 1, 255, 299, base, 73, K, 3.4)
        ),
    ]
    info("L15", tall, lay_by, "SOS")

    def panel(*items: str) -> list[str]:
        return framed(398, rect(21, 25, 356, 350, B, 6), rect(56, 58, 285, 281, W), *items)

    sos = text("S.O.S.", 74, 235, 314, 56, K, 3.4)
    info("L16", (400, 398), panel(*sym.handset(K, W), *sos), "S.O.S.")
    red_bottle = [rect(0, 0, 400, 396, B, 14), rect(39, 39, 322, 317, W)]
    info("L17", (400, 396), [*red_bottle, *sym.extinguisher(R, W)])
    info(
        "L18",
        (600, 286),
        [
            rect(0, 0, 600, 286, "gray", 28),
            rect(0, 0, 585, 276, W, 28),
            *sym.extinguisher.at(0, 6, 105, R, W),
            *text("S.O.S.", 124, 469, 248, 111, K, 3.4),
            *sym.handset.at(327, 0, 244, K, W),
        ],
        "S.O.S.",
    )
    bay = [
        *arrow(163.5, 263, 108, 26, 222, "down"),
        line(
            "M163.5 356V342C163.5 318 176 304 198 296L246 278C266 270 275 255 275 239V140"
            "C275 124 268 114 254 106L235 100",
            W,
            26,
        ),
        *arrow(193, 94, 108, to=289),
    ]
    info("L20", square, board(400, 400, *bay, edge=10, corner=12, r=18))
    other_side = group(bay, "rotate(180 200 200)")
    info("L21", square, board(400, 400, *other_side, edge=10, corner=12, r=18))


def _emission_plates(fig: dict[str, Drawing]) -> None:
    fig["N038"] = Drawing(
        (600, 216),
        [
            rect(0, 0, 600, 216, K, 28),
            rect(15, 15, 570, 186, W, 14),
            *sym.van.at(53, 61, 220, K, W),
            *sym.truck.at(319, 61, 235, K, W),
        ],
        "information",
    )
    classes = [(W, K), ("gray", W), (R, W), ("orange", K), (G, W), (B, W)]
    digit = {
        "0": '<ellipse cx="61.5" cy="317" rx="9.5" ry="14" fill="none" stroke="@black" '
        'stroke-width="7"/>'
    }

    def diesel(name, count: int, *vehicles: str) -> None:
        discs = []
        for i, (ground, ink) in enumerate(classes[:count]):
            x = 61.5 + 75.25 * i
            discs += [
                circle(x, 317, 33, K),
                circle(x, 317, 28, ground),
                *(
                    [digit["0"]]
                    if i == 0
                    else text(str(i), x - (9 if i == 1 else 14.5), x + 14, 335, 36, ink, 3.4)
                ),
            ]
        words = text("diesel", 141, 358, 78, 51, W, 2.6)
        shown = "diesel " + " ".join(str(i) for i in range(count))
        fig[name] = Drawing(
            (500, 393),
            [
                rect(0, 0, 500, 393, K, 28),
                path("M13 101H487V368Q487 380 475 380H25Q13 380 13 368z", W),
                *words,
                *vehicles,
                *discs,
            ],
            "information",
            shown,
        )

    diesel("N039", 4, *sym.car_side.at(174, 181, 152, K, W))
    diesel("N040", 5, *sym.car_side.at(174, 181, 152, K, W))
    pair = [*sym.car_side.at(58, 176, 150, K, W), *sym.van.at(260, 150, 179, K, W)]
    diesel("N041", 4, *pair)
    diesel("N042", 5, *pair)
    diesel("N043", 6, *sym.truck.at(155, 155, 192, K, W))
    diesel("N044", 6, *sym.bus.at(150, 153, 200, K, W))
    diesel("N045", 6, *sym.truck.at(41, 151, 192, K, W), *sym.bus.at(256, 151, 200, K, W))


def _drawings() -> dict[str, Drawing]:
    fig: dict[str, Drawing] = {}
    for part in (_speed, _priority, _closed, _directions, _parking, _traffic, _roads, _warnings):
        part(fig)
    _information(fig)
    _emission_plates(fig)
    return fig
