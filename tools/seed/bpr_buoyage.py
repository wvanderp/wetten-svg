"""Drawings of Bijlage 8 of the BPR, the buoyage (SPEC §6 step 4). `bpr_figures` writes them.

One unit is one pixel of the raster. All scans have the same scale, so a buoy, topmark or light that
recurs is the same shape in every figure. Every object is drawn around its own origin: the middle of
its foot, at ground level.
"""

from __future__ import annotations

import math

import strokefont as font
from bpr_signs import Drawing, at, circle, group, n, path, polygon, rect, stroke

LINE = 1.5
ROUND = ' stroke-linejoin="round" stroke-linecap="round"'


def outlined(items: list[str], width: float = LINE) -> list[str]:
    """Shapes with the black outline that everything in this annex has."""
    extra = f'stroke="@black" stroke-width="{width}" stroke-linejoin="round"'
    return [f"<g {extra}>", *(f"  {i}" for i in items), "</g>"]


def line(d: str, width: float = LINE, color="black") -> str:
    return stroke(d, color, width, ROUND)


def ground(half: float) -> str:
    return line(f"M{n(-half)} 0H{n(half)}")


def label(
    content, x, baseline, height, *, anchor="middle", tracking=3.0, weight=2.0, color="black"
):
    """Lettering with a fixed tracking, unlike `bpr_signs.spread`."""
    scale = round(height / font.CAP_HEIGHT, 2)
    width = font.measure(content, tracking) * scale
    left = x - width / 2 if anchor == "middle" else x
    return [
        f'<g transform="translate({n(left)} {n(baseline)}) scale({font.number(scale)})" '
        f'fill="none" stroke="@{color}" stroke-width="{font.number(weight)}">',
        *(f"  {p}" for p in font.paths(content, tracking, f"@{color}")),
        "</g>",
    ]


# --- Bodies in horizontal bands ---------------------------------------------------------------
#
# `bands` are (color, top) from the top down; `top` is the height above the ground. The profile of a
# body is a list of (half width, height), from the top down.


def banded(profile: list[tuple[float, float]], bands: list[tuple[str, float]]) -> list[str]:
    def half_at(height: float, above: bool) -> float:
        pairs = list(zip(profile, profile[1:], strict=False))
        for (w0, h0), (w1, h1) in pairs if above else reversed(pairs):
            if h0 > h1 and h1 <= height <= h0:
                return w0 + (w1 - w0) * (h0 - height) / (h0 - h1)
        return profile[0][0]

    items = []
    for i, (color, top) in enumerate(bands):
        bottom = bands[i + 1][1] if i + 1 < len(bands) else 0
        inner = [(w, h) for w, h in profile if bottom < h < top]
        # A step in the profile (two widths at one height) can be the limit between two bands.
        side = [(half_at(top, above=False), top), *inner, (half_at(bottom, above=True), bottom)]
        right = [(w, -h) for w, h in side]
        left = [(-w, y) for w, y in reversed(right) if w]
        if all(w == right[0][0] for w, _ in right) and len(right) == 2:
            w, y = right[0]
            items.append(rect(-w, y, 2 * w, right[1][1] - y, color))
        else:
            items.append(polygon(right + left, color))
    return outlined(items)


def body(profile, bands, foot=14.0) -> list[str]:
    if isinstance(bands, str):
        bands = [(bands, profile[0][1])]
    return [*banded(profile, bands), ground(profile[-1][0] + foot)]


def even(colors: list[str], top: float, step: float) -> list[tuple[str, float]]:
    return [(c, top - i * step) for i, c in enumerate(colors)]


def ton(bands) -> list[str]:
    """Stompe ton."""
    return body([(48, 97), (66, 0)], bands)


def spar(bands, height=217.0, half=13.5) -> list[str]:
    return body([(half, height), (half, 0)], bands)


def float_beacon(bands, pole: float, hull=49.0) -> list[str]:
    """Drijfbaken with a square hull; `pole` is the height of the top of its pole."""
    return body([(8, pole), (8, hull), (32.5, hull), (32.5, 0)], bands)


def flared_beacon(bands, pole: float) -> list[str]:
    """Drijfbaken with a pointed hull, for the left side."""
    return body([(8, pole), (8, 56), (32.5, 11), (32.5, 0)], bands)


def post(bands, height: float) -> list[str]:
    """Kopbaken."""
    return body([(8, height), (8, 0)], bands)


def pointed_ton(bands=None, color="green") -> list[str]:
    """Spitse ton; `bands` as in `banded`, the last one ends at the ground."""
    curve = [(52.0, -45.0), (58.0, -34.0), (63.0, -18.0), (54.0, 0.0)]
    d = "M0 -142L52 -45C58 -34 63 -18 54 0H-54C-63 -18 -58 -34 -52 -45z"
    if not bands:
        return [*outlined([path(d, color)]), ground(68)]

    def half(height: float) -> float:
        return 52 * (142 - height) / 97

    def cut(height: float) -> tuple[list, list]:
        """The curve above and below a height."""
        low, high = 0.0, 1.0
        for _ in range(30):
            t = (low + high) / 2
            y = 3 * (1 - t) ** 2 * t * -34 + 3 * (1 - t) * t**2 * -18 + (1 - t) ** 3 * -45
            low, high = (t, high) if y < -height else (low, t)
        points, above, below = curve, [curve[0]], [curve[-1]]
        while len(points) > 1:
            points = [
                (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                for p, q in zip(points, points[1:], strict=False)
            ]
            above.append(points[0])
            below.insert(0, points[-1])
        return above, below

    def bend(points: list, side: int) -> str:
        return "C" + " ".join(f"{n(side * x)} {n(y)}" for x, y in points[1:])

    items = []
    for i, (fill, top) in enumerate(bands):
        low = bands[i + 1][1] if i + 1 < len(bands) else 0
        if low >= 45:
            points = [(half(top), -top), (half(low), -low), (-half(low), -low), (-half(top), -top)]
            items.append(polygon(points if i else [(0, -top), *points[1:3]], fill))
            continue
        part = curve if not low else cut(low)[0]
        start = ""
        if top <= 45:
            part = cut(top)[1]
        else:
            start = f"M{n(-half(top))} {n(-top)}H{n(half(top))}L52 -45"
        x, y = part[0]
        end = part[-1]
        d = (start or f"M{n(-x)} {n(y)}H{n(x)}") + bend(part, 1)
        d += f"H{n(-end[0])}" + bend(part[::-1], -1) + "z"
        items.append(path(d, fill))
    return [*outlined(items), ground(68)]


def pointed_spar(bands, height=231.0) -> list[str]:
    """Spitse sparboei: a round tip on a slender cone."""
    top, bottom = 10.0, 21.5

    def half(h: float) -> float:
        return top + (bottom - top) * (height - 11 - h) / (height - 11)

    if isinstance(bands, str):
        bands = [(bands, height)]
    items = []
    for i, (color, high) in enumerate(bands):
        low = bands[i + 1][1] if i + 1 < len(bands) else 0
        b = n(half(low))
        if i:
            a = half(high)
            items.append(
                polygon([(a, -high), (half(low), -low), (-half(low), -low), (-a, -high)], color)
            )
        else:
            shoulder = n(-(height - 11))
            items.append(
                path(
                    f"M-{b} {n(-low)}L-10 {shoulder}C-9 {n(-height + 3)} -5 {n(-height)} 0 "
                    f"{n(-height)}"
                    f"S9 {n(-height + 3)} 10 {shoulder}L{b} {n(-low)}z",
                    color,
                )
            )
    return [*outlined(items), ground(bottom + 14)]


BALL, SINK = 73.0, 57.0
"""Radius of a round buoy, and how far its middle is above the ground."""


def chord(height: float) -> float:
    return math.sqrt(max(BALL**2 - (height - SINK) ** 2, 0))


def ball(bands) -> list[str]:
    """Bolvormige ton."""
    r = n(BALL)
    if isinstance(bands, str):
        bands = [(bands, BALL + SINK)]
    items = []
    for i, (color, high) in enumerate(bands):
        low = bands[i + 1][1] if i + 1 < len(bands) else 0
        a, b = n(chord(high)), n(chord(low))
        large = 1 if high - low > BALL + 1 else 0
        if i:
            d = (
                f"M-{a} {n(-high)}H{a}A{r} {r} 0 0 1 {b} {n(-low)}H-{b}A{r} {r} 0 0 1 -{a} "
                f"{n(-high)}z"
            )
        else:
            d = f"M-{b} {n(-low)}A{r} {r} 0 {large} 1 {b} {n(-low)}z"
        items.append(path(d, color))
    return [*outlined(items), ground(62)]


def shore_beacon(color: str, up: bool) -> list[str]:
    """Walbaken: a triangle on a pole."""
    if up:
        board = [(0, -215), (46, -135), (-46, -135)]
        pole = rect(-7, -135, 14, 135, color)
    else:
        board = [(-46.5, -215), (46.5, -215), (0, -135)]
        pole = rect(-6.5, -145, 13, 145, color)
    return [*outlined([pole, polygon(board, color)]), ground(18)]


# --- Topmarks, each around its own center -------------------------------------------------------


def can(color="red") -> list[str]:
    return outlined([rect(-16, -21, 32, 42, color)])


def cone(color="green") -> list[str]:
    """The origin is halfway its height."""
    return outlined([polygon([(0, -21.5), (25, 21.5), (-25, 21.5)], color)])


def sphere(top: str, bottom: str | None = None) -> list[str]:
    if not bottom:
        return outlined([circle(0, 0, 24, top)])
    halves = [path("M-24 0A24 24 0 0 1 24 0z", top), path("M-24 0A24 24 0 0 0 24 0z", bottom)]
    return outlined(halves)


def cross() -> list[str]:
    """Liggend kruis."""
    arm, half = 20, 7
    d = (
        f"M{-half} "
        f"{-arm}H{half}V{-half}H{arm}V{half}H{half}V{arm}H{-half}V{half}H{-arm}V{-half}H{-half}z"
    )
    return outlined(group([path(d, "yellow")], "rotate(45)"))


def ban() -> list[str]:
    """The prohibition sign A.1 as a topmark."""
    bands = [rect(-25, y, 50, 11, c) for y, c in ((-16.5, "red"), (-5.5, "white"), (5.5, "red"))]
    return outlined(bands)


def parentheses(half: float, height: float) -> str:
    """A pair around the origin."""
    h, b = n(height / 2), n(half - 10)
    bow = n(half + 10)
    return stroke(f"M-{b} -{h}Q-{bow} 0 -{b} {h}M{b} -{h}Q{bow} 0 {b} {h}", "black", 1.5)


def brace(x0: float, x1: float, peak: float, y: float) -> str:
    """A brace over the objects from x0 to x1; its line is at `y` and it points up at `peak`."""
    return line(
        f"M{n(x0)} {n(y + 16)}Q{n(x0)} {n(y)} {n(x0 + 13)} {n(y)}H{n(peak - 10)}"
        f"L{n(peak)} {n(y - 17)}"
        f"L{n(peak + 10)} {n(y)}H{n(x1 - 13)}Q{n(x1)} {n(y)} {n(x1)} {n(y + 16)}",
        1.5,
    )


# --- Withies ------------------------------------------------------------------------------------


def withy() -> list[str]:
    """Los steekbaken: a branch with its twigs."""
    trunk = (
        "M-5 0C-7 -20 -6 -35 -3 -49C-1 -58 6 -74 8 -97L3 -111L6 -112C9 -105 11 -103 13 -103"
        "C17 -104 19 -110 19 -118H22.5C22 -106 19.5 -92 17 -84C15 -73 10 -65 7 -57C2 -44 0 -24 5 0z"
    )
    limbs = {
        5: "M16 -100C22 -122 20 -146 9 -166M0 -54L-3.5 -58",
        3.5: "M9 -166L-11 -195C-16 -206 -18 -218 -14 -228M9 -164C-2 -166 -14 -171 -17 -179"
        "M9 -164C10 -182 10 -194 15 -202C18 -206 19 -210 17 -215"
        "M19 -148C26 -156 34 -170 37 -180C39 -186 37 -190 35 -192"
        "M12 -100C2 -116 -2 -124 -3 -130C-11 -140 -15 -148 -17 -157",
        2.5: "M-14 -202C-22 -202 -25 -210 -27 -216M14 -197C10 -202 7 -207 7 -211"
        "M30 -166C26 -170 25 -175 25 -179M22 -110C29 -114 31 -118 35 -132"
        "M-17 -152C-24 -154 -29 -158 -31 -165M-17 -155V-157M-3 -130C-1 -136 -2 -142 -2 -147",
    }
    return [path(trunk, "black"), *(line(d, w) for w, d in limbs.items()), ground(20)]


def bound_withy() -> list[str]:
    """Bijeengebonden steekbaken: the twigs are tied together at the top."""
    return [
        path(
            "M-15.5 -121V-162C-14 -173 -4 -178 1 -178C6 -175 13 -177 16 -172C19 -164 17 -150 18 "
            "-136L22 -122H-17z",
            "black",
        ),
        path(
            "M-13 -139V-166Q-9 -173 -6 -171C-8 -160 -8 -150 -8 -139Q-10 -135 -13 -139z"
            "M-5 -139C-5 -150 -5 -164 -3 -164C0 -164 0 -150 -1 -139Q-3 -135 -5 -139z"
            "M3 -139C3 -150 2 -164 4 -164C8 -164 8 -150 8 -139Q5 -135 3 -139z"
            "M10 -139C11 -150 10 -157 12 -157C16 -157 15 -146 15 -139Q12 -134 10 -139z",
            "white",
        ),
        line(
            "M-15 -124L-22 -112M-13 -120L-22 -96M-13 -118V-103M-5 -118L-13 -96M-3 -118L-5 -101"
            "M10 -122L9 -107M12 -118L22 -97M21 -124L30 -106",
            3,
        ),
        line("M3 -124C2 -110 3 -94 2 -78C2 -68 9 -64 10 -54M10 -62L16 -68", 4.5),
        path(
            "M7.5 -58H12.5C14 -44 11 -36 7.5 -25C5 -16 4 -8 4.5 0H-4C-4 -8 -2 -17 1 -27C4 -38 7 "
            "-44 7.5 -58z",
            "black",
        ),
        ground(20),
    ]


# --- Light characters ---------------------------------------------------------------------------

BAR_WIDTH, BAR_HEIGHT = 357, 26


def bar(on: list[tuple[float, float]], color: str, width=BAR_WIDTH, height=BAR_HEIGHT) -> list[str]:
    """A light character: colored while the light is on, black while it is off."""
    lit = [
        rect(
            a + (LINE if not a else 0),
            LINE,
            b - a - (LINE if not a else 0) - (LINE if b == width else 0),
            height - 2 * LINE,
            f"signal-{color}",
        )
        for a, b in on
    ]
    return [rect(0, 0, width, height, "black"), *lit]


def flashes(count: int, step: float, base: float, tall: float, height: float, x=0.0) -> str:
    """Path data of quick flashes: `count` triangles, `step` apart."""
    d = ""
    for i in range(count):
        middle = x + (i + 0.5) * step
        d += f"M{n(middle - base / 2)} {n(height)}L{n(middle)} {n(height - tall)}"
        d += f"L{n(middle + base / 2)} {n(height)}z"
    return d


def quick_bar(color: str) -> list[str]:
    """Flikkerlicht."""
    d = flashes(15, 23.6, 20, 18, BAR_HEIGHT - LINE, 1.5)
    return [rect(0, 0, BAR_WIDTH, BAR_HEIGHT, "black"), path(d, f"signal-{color}")]


def alternating(cells: int, width: float, height: float) -> list[str]:
    """Isofaselicht, drawn as equal parts of light and dark."""
    w = width / cells
    return bar([(i * w, (i + 1) * w) for i in range(0, cells, 2)], "white", width, height)


# --- Boards on posts ----------------------------------------------------------------------------


def legs(half: float, top: float, bottom: float) -> list[str]:
    return outlined([rect(-half, top, 2 * half, bottom - top, "white")])


def pole(half: float, height: float) -> str:
    """The two sides of a post, open at the bottom."""
    return line(f"M{n(-half)} 0V{n(-height)}M{n(half)} 0V{n(-height)}")


# --- The figures --------------------------------------------------------------------------------


def scene(box: tuple[float, float, float, float], *placed, **kwargs) -> Drawing:
    """A drawing of the part `box` (x0, y0, x1, y1) of the raster, with (x, y, items) in pixels."""
    x0, y0, x1, y1 = box
    items = [i for x, y, part in placed for i in at(x - x0, y - y0, part)]
    kwargs.setdefault("category", "buoy")
    return Drawing((int(x1 - x0), int(y1 - y0)), items, box=box, **kwargs)


def lateral() -> dict[str, Drawing]:
    r, g, w = "red", "green", "white"
    fig = {}
    g0 = 354.5
    fig["N002"] = scene(
        (19, 24, 630, 406 + 46),
        (143, 56, [*can(), parentheses(38, 64)]),
        (0, 0, [brace(21, 256, 143, 116)]),
        (105, g0, ton(r)),
        (227, g0, spar(r, 219)),
        (316.5, g0, float_beacon(r, 171)),
        (316.5, 162.5, can()),
        (399.5, g0, post(r, 171)),
        (399.5, 162.5, can()),
        (492.5, g0, shore_beacon(r, up=False)),
        (590, g0, withy()),
        (81, 377, bar([(0, 175)], r)),
        (81, 423, bar([(0, 69)], r)),
    )
    g0 = 385
    fig["N003"] = scene(
        (39, 43, 639, 481),
        (161.5, 76, [*cone(), parentheses(48, 62)]),
        (0, 0, [brace(41, 280, 161, 135)]),
        (112, g0, pointed_ton()),
        (236, g0, pointed_spar(g)),
        (334, g0, flared_beacon(g, 173)),
        (334, 192, cone()),
        (419.5, g0, post(g, 173)),
        (419.5, 192, cone()),
        (516, g0, shore_beacon(g, up=True)),
        (605, g0, bound_withy()),
        (92, 407, bar([(0, 177)], g)),
        (92, 453, bar([(0, 71)], g)),
    )
    g0 = 284
    stripes = [r, g] * 3
    tops = even([r, g, r, g], 155, 41.5)
    fig["N004"] = scene(
        (11, 12, 490, 345),
        (85.5, 119, sphere(r, g)),
        (85.5, g0, ball(even([r, g, r, g], 130, 32.5))),
        (227.5, 37, sphere(r, g)),
        (227.5, g0, spar(even(stripes[:5], 207, 41.5), 207)),
        (339, 90, sphere(r, g)),
        (341, g0, float_beacon(tops, 155, 47)),
        (451, 90, sphere(r, g)),
        (451, g0, post(tops, 155)),
        (73, 320, alternating(10, 345, 24)),
    )
    g0 = 382.5
    halves = [(r, 163), (g, 84)]
    fig["N005"] = scene(
        (28, 37, 505, 432),
        (103, 215.5, can()),
        (103, g0, ball([(r, 130), (g, SINK)])),
        (246, 60, can()),
        (246, 123, sphere(r)),
        (247, g0, spar([(r, 216), (g, 108)], 216)),
        (364.5, 112, can()),
        (364.5, 175.5, sphere(r)),
        (365.5, g0, float_beacon(halves, 163)),
        (475, 112, can()),
        (475, 175.5, sphere(r)),
        (477.5, g0, post(halves, 163)),
        (91, 404.5, quick_bar(r)),
    )
    g0 = 377
    halves = [(g, 163), (r, 82)]
    fig["N006"] = scene(
        (46, 16, 522, 428),
        (120.5, 206.5, cone()),
        (121, g0, ball([(g, 130), (r, SINK)])),
        (267.5, 41, cone()),
        (269.5, 104.5, sphere(g)),
        (269, g0, pointed_spar([(g, 231), (r, 116)])),
        (387.5, 110, cone()),
        (387.5, 173, sphere(g)),
        (389.5, g0, flared_beacon(halves, 163)),
        (494, 109.5, cone()),
        (493.5, 172.5, sphere(g)),
        (495, g0, post(halves, 163)),
        (109, 400.5, quick_bar(g)),
    )
    boards = [
        *outlined(
            [
                polygon([(-58, -104), (58, -104), (0, 0)], r),
                polygon([(0, 0), (58, 103), (-58, 103)], g),
            ]
        ),
        line("M-8 103V146M8 103V146"),
    ]
    fig["N007"] = scene(
        (20, 43, 470, 376), (244, 149.5, boards), (21, 343, alternating(10, 448, 32))
    )
    g0 = 361
    seven = even([w, r, w, r, w, r, w], 156, 24)
    fig["N008"] = scene(
        (32, 45, 513, 363),
        (149, 69, [*can(), parentheses(39, 62)]),
        (0, 0, [brace(30 + 3, 269, 150.5, 128)]),
        (116, g0, ton(even([r, w, r, w], 97, 24.5))),
        (241, g0, spar(even([r, w] * 5, 217, 21.7))),
        (330, g0, float_beacon(seven, 156, 53)),
        (328.5, 182.5, can()),
        (415, g0, post(seven, 156)),
        (413.5, 182.5, can()),
        (473, g0, withy()),
    )
    g0 = 380
    eight = [*even([w, g, w, g, w, g, w], 173, 23), (g, 11)]
    hull = [*even([w, g, w, g, w, g, w], 173, 23), (w, 11)]
    fig["N009"] = scene(
        (41, 36, 516, 382),
        (169, 70, [*cone(), parentheses(48, 62)]),
        (0, 0, [brace(43, 281, 169, 129)]),
        (117.5, g0, pointed_ton(even([g, w, g, w, g, w], 142, 24.2))),
        (242.5, g0, pointed_spar(even([g, w] * 5, 233, 23.3), 233)),
        (341.5, g0, flared_beacon(hull, 173)),
        (341.5, 185.5, cone()),
        (425.5, g0, post(eight, 173)),
        (425.5, 185.5, cone()),
        (484, g0, bound_withy()),
    )
    return fig


def special() -> dict[str, Drawing]:
    y = "yellow"
    fig = {}
    fig["N010"] = scene(
        (9, 21, 490, 264),
        (189, 50.5, [*cross(), parentheses(43, 54)]),
        (318, 49.5, [*ban(), parentheses(49, 54)]),
        (0, 0, [brace(11, 486, 249, 105)]),
        (95, 261.5, ton(y)),
        (261, 261.5, pointed_ton(color=y)),
        (412, 261.5, ball(y)),
    )
    fig["N011"] = scene(
        (17, 16, 502, 339),
        (63, 45, [*cross(), parentheses(43, 54)]),
        (164, 46.5, [*ban(), parentheses(45, 54)]),
        (0, 0, [brace(28, 185, 107, 99)]),
        (58, 337, spar(y, 219)),
        (147, 337, pointed_spar(y, 215)),
        (255, 137.5, cross()),
        (255, 337, float_beacon(y, 161)),
        (378, 140, cross()),
        (378.5, 337, flared_beacon(y, 161)),
        (477, 140.5, cross()),
        (476.5, 337, post(y, 161)),
    )
    fig["N012"] = scene(
        (39, 13, 394, 82),
        (39, 13, bar([(0, 25)], y, 177)),
        (39, 56, bar([(0, 25), (71, 95), (142, 166)], y)),
        category="light-configuration",
    )
    skier = [
        rect(0, 0, 100, 100, "black"),
        rect(0.5, 0.5, 99, 99, "white"),
        rect(3, 3, 94, 94, "blue"),
        circle(82, 23, 4.5, "white"),
        path(
            "M52 32.5L83.5 31V35L80.5 48.5C80 52 78 53.5 74.5 54.5L60 57.5L50.5 71.5H46L55.5 52.5"
            "L69 48L71 39.5V36.5H54.5z",
            "white",
        ),
        stroke("M24 33L46 32", "white", 1.5),
        stroke("M22 65.5Q23 69 27 70L70 80.5", "white", 2.5),
    ]
    fig["N013"] = Drawing((100, 100), skier, box=(11, 11, 251, 251), category="information")
    return fig


BOARD, DIAGONAL = 53.0, 75.0


def fairway() -> dict[str, Drawing]:
    fig = {}

    def character(name, x, y, on, color):
        fig[name] = scene(
            (x, y, x + BAR_WIDTH, y + BAR_HEIGHT),
            (x, y, bar(on, color)),
            category="light-configuration",
        )

    occulting = [(0, 266)]
    character("N015", 27, 22, occulting, "red")
    character("N017", 29, 49, occulting, "green")
    character("N019", 31, 28, occulting, "yellow")
    character("N021", 28, 35, occulting, "yellow")
    character("N027", 63, 31, [(0, 25), (71, 95)], "white")

    b = BOARD
    red_board = outlined(
        [
            rect(-b, -b, 2 * b, 17, "white"),
            rect(-b, 17 - b, 2 * b, 72, "red"),
            rect(-b, 36, 2 * b, 17, "white"),
        ],
        2,
    )
    fig["N014"] = scene(
        (15, 9, 123, 151), (69, 63, [*red_board, line("M-6 53V87M6 53V87")]), category="day-mark"
    )

    d = DIAGONAL
    post_line = f"M-6 {n(d - 6)}V{n(d + 36)}M6 {n(d - 6)}V{n(d + 36)}"
    green_board = outlined(
        [
            polygon([(-d, 0), (0, -d), (d, 0)], "green"),
            polygon([(-d, 0), (0, d), (d, 0)], "white"),
        ],
        2,
    )
    fig["N016"] = scene(
        (46, 20, 198, 208), (122, 96, [line(post_line), *green_board]), category="day-mark"
    )
    fig["N018"] = scene(
        (35.5, 29, 143.5, 173),
        (89.5, 83, [*yellow_board(b, 12.5), line("M-6 53V89M6 53V89")]),
        category="day-mark",
    )
    h = 12.5
    bar_d = [(-h, h - d), (0, -d), (h, h - d), (h, d - h), (0, d), (-h, d - h)]
    turned = outlined(
        [polygon([(-d, 0), (0, -d), (d, 0), (0, d)], "yellow"), polygon(bar_d, "black")], 2
    )
    fig["N020"] = scene(
        (31.5, 13, 183.5, 200), (107.5, 89, [line(post_line), *turned]), category="day-mark"
    )

    def leading(height: float) -> list[str]:
        return [pole(6, height), *at(0, -height - 29, yellow_board(29, 9.5))]

    fig["N022"] = scene(
        (33, 44, 427, 475),
        (229, 368, [stroke("M-196 34.5L196 -34.5", "black", 1.5, ' stroke-dasharray="34 25"')]),
        (103, 390.5, leading(188)),
        (346, 347.5, leading(244)),
        (248, 399.5, bar([(0, 142)], "yellow", 178)),
        (33, 448.5, bar([(0, 142)], "yellow", 178)),
        category="day-mark",
    )

    def disc(height: float) -> list[str]:
        r, c = 35.5, 25
        dark = f"M0 0L-{c} -{c}A{r} {r} 0 0 0 -{c} {c}zM0 0L{c} -{c}A{r} {r} 0 0 1 {c} {c}z"
        return [
            pole(6.5, height),
            *at(0, -height - 35.5, [*outlined([circle(0, 0, r, "white")]), path(dark, "black")]),
        ]

    fig["N023"] = scene(
        (2, 23, 398, 396),
        (200, 357.5, [stroke("M-198 36.5L198 -36.5", "black", 1.5, ' stroke-dasharray="35 24.5"')]),
        (70, 381.5, disc(186)),
        (311.5, 337, disc(241.5)),
        category="light-configuration",
    )
    fig["N024"] = sector_light()
    return fig


def yellow_board(half: float, bar_half: float) -> list[str]:
    w = half - bar_half
    return outlined(
        [
            rect(-half, -half, w, 2 * half, "yellow"),
            rect(bar_half, -half, w, 2 * half, "yellow"),
            rect(-bar_half, -half, 2 * bar_half, 2 * half, "black"),
        ],
        2,
    )


def sector_light() -> Drawing:
    outer, inner, reach = 165, 130, 231

    def p(radius, bearing):
        a = math.radians(bearing)
        return f"{n(radius * math.sin(a))} {n(-radius * math.cos(a))}"

    def ring(a, b, color):
        return path(
            f"M{p(outer, a)}A{outer} {outer} 0 0 1 {p(outer, b)}L{p(inner, b)}"
            f"A{inner} {inner} 0 0 0 {p(inner, a)}z",
            color,
        )

    # Bearings from the light, clockwise from the top.
    sectors = [(212, 229.5, "green"), (229.5, 254, "red"), (254, 265.5, "white")]
    sectors += [(265.5, 305.5, "green"), (305.5, 360, "white"), (0, 13.5, "red")]
    rays = "".join(f"M{p(reach, b)}L0 0" for b in (0, 13.5, 212, 229.5, 254, 265.5, 305.5))
    items = [
        circle(0, 0, 22.5, "white", ' stroke="@black" stroke-width="2"'),
        *outlined([ring(a, b, f"signal-{c}") for a, b, c in sectors]),
        stroke(rays, "black", 2, ' stroke-dasharray="17 7.5"'),
    ]
    return scene((5, 9, 294, 439), (239, 241, items), category="light-configuration")


# --- Bijlage 8, 1.3: the table of light characters ----------------------------------------------

SECOND, ROW, COLUMN = 34.5, 51, 43
GRID, NAMES = 690, 878  # where the seconds and the names of the characters end
HEAD, NUMBERS, ROWS = 69, 375, 410  # the top of the headings, of the seconds and of the rows
APPLICATIONS = (
    ("rechter zijde", 146),
    ("linker zijde", 128),
    ("vaarw. gelijk belang", 230),
    ("hoofdvaarw. links", 198),
    ("hoofdvaarw. rechts", 213),
    ("bijzondere markering", 246),
    ("geul rechter oever", 215),
    ("geul linker oever", 197),
    ("cardinaal Noord", 189),
    ("cardinaal Oost", 171),
    ("cardinaal Zuid", 163),
    ("cardinaal West", 173),
    ("afzonderlijk gevaar", 222),
    ("veilig vaarwater", 181),
    ("haveningang bb. zijde", 254),
    ("haveningang sb. zijde", 254),
)
FL = 0.7
CHARACTERS = (
    # name, period, quick flashes (count, per second), light on (from, to), colors per application
    ("VQ", 20, (40, 2), [], {8: "W"}),
    ("Q", 20, (20, 1), [], {3: "R", 4: "G", 8: "W", 14: "R", 15: "G"}),
    ("VQ(3) 5s.", 5, (3, 2), [], {9: "W"}),
    ("Q(3) 10s.", 10, (3, 1), [], {9: "W"}),
    ("VQ(6)LFl 10s.", 10, (6, 2), [(3, 5)], {10: "W"}),
    ("Q(6)LFl 15s.", 15, (6, 1), [(6, 8)], {10: "W"}),
    ("VQ(9) 10s.", 10, (9, 2), [], {11: "W"}),
    ("Q(9) 15s.", 15, (9, 1), [], {11: "W"}),
    ("Fl 5s.", 5, None, [(0, FL)], {5: "Y"}),
    ("Fl 10s.", 10, None, [(0, FL)], {5: "Y"}),
    ("LFl 5s.", 5, None, [(0, 2)], {0: "R", 1: "G"}),
    ("LFl 8s.", 8, None, [(0, 3.5)], {0: "R", 1: "G"}),
    ("LFl 10s.", 10, None, [(0, 2)], {0: "R", 1: "G", 13: "W"}),
    ("Fl(2) 10s.", 10, None, [(t, t + FL) for t in (0, 2)], {12: "W"}),
    ("Fl(3) 10s.", 10, None, [(t, t + FL) for t in (0, 2, 4)], {5: "Y"}),
    ("Fl(4) 15s.", 15, None, [(t, t + FL) for t in (0, 2, 4, 6)], {5: "Y"}),
    ("Fl(5) 20s.", 20, None, [(t, t + FL) for t in (0, 2, 4, 6, 8)], {5: "Y"}),
    ("Iso 2s.", 2, None, [(0, 1)], {0: "R*", 1: "G*", 2: "W"}),
    ("Iso 4s.", 4, None, [(0, 2)], {0: "R", 1: "G"}),
    ("Iso 6s.", 6, None, [(0, 3)], {0: "R", 1: "G", 13: "W"}),
    ("Iso 8s.", 8, None, [(0, 4)], {0: "R", 1: "G", 13: "W"}),
    ("Oc 4s.", 4, None, [(0, 3)], {6: "R", 7: "G"}),
    ("Oc 6s.", 6, None, [(0, 4.5)], {6: "R", 7: "G", 13: "W"}),
    ("Mo A 8s.", 8, None, [(0, FL), (2, 4.5)], {13: "W"}),
    ("F", 20, None, [(0, 20)], {14: "R", 15: "G"}),
)


def character_table() -> Drawing:
    right = NAMES + COLUMN * len(APPLICATIONS)
    bottom = ROWS + ROW * len(CHARACTERS)
    strip = 15
    items = [
        f'<rect x="1.5" y="1.5" width="{right}" height="{bottom}" fill="none" '
        f'stroke="@black" stroke-width="3"/>'
    ]
    lines = (
        f"M0 {HEAD}H{right}M0 {NUMBERS}H{GRID}M0 {ROWS}H{right}M{GRID} "
        f"{HEAD}V{bottom}M{NAMES} 0V{bottom}"
    )
    split = NAMES + 2 * COLUMN
    lines += f"M{split} 110H{split + 3 * COLUMN}"
    for i in range(1, len(APPLICATIONS)):
        lines += f"M{NAMES + i * COLUMN} {110 if i in (3, 4) else HEAD}V{bottom}"
    lines += "".join(f"M0 {ROWS + i * ROW}H{right}" for i in range(1, len(CHARACTERS)))
    lines += "".join(f"M{n(i * SECOND)} {NUMBERS}V{ROWS}" for i in range(1, 20))
    dark, light, texts = [], [], []
    for i, (name, period, quick, on, marks) in enumerate(CHARACTERS):
        y = ROWS + i * ROW
        for s in range(1, 20):
            lines += f"M{n(s * SECOND)} {y}V{y + (strip if s < period or name == 'F' else ROW)}"
        if period < 20:
            lines += f"M{n(period * SECOND)} {y}V{y + ROW}"
        dark.append(rect(0, y + strip, period * SECOND, ROW - strip, "black"))
        for a, b in on:
            light.append(
                rect(
                    a * SECOND + 1.5,
                    y + strip + 1.5,
                    (b - a) * SECOND - 3,
                    ROW - strip - 3,
                    "white",
                )
            )
        if quick:
            count, rate = quick
            base, tall = (28, 26) if rate == 1 else (13, 23)
            light.append(path(flashes(count, SECOND / rate, base, tall, y + ROW - 1.5), "white"))
        texts += label(name, GRID + 8.5, y + 34, 15, anchor="start", tracking=4.6, weight=2.4)
        for column, mark in marks.items():
            x = NAMES + (column + 0.5) * COLUMN
            texts += label(mark[0], x, y + 35, 20, weight=2.4)
            if mark.endswith("*"):
                texts += label("*", x + 14, y + 19, 14)
    grid = [stroke(lines, "black", 3)]
    numbers = [
        i
        for s in range(20)
        for i in label(str(s + 1), (s + 0.5) * SECOND, NUMBERS + 26, 17, tracking=2, weight=2.4)
    ]

    def spaced(content, x0, x1, baseline, height, weight=2.2):
        units = (x1 - x0) / (height / font.CAP_HEIGHT)
        tracking = (units - font.measure(content, 0)) / (len(content) - 1)
        return label(content, (x0 + x1) / 2, baseline, height, tracking=tracking, weight=weight)

    heads = [
        *spaced("lichtkarakter", 231, 382, 41, 16),
        *spaced("toepassing / kleur", 1108, 1315, 40, 16),
        *spaced("periode (seconden)", 187, 414, 197, 16),
        *spaced("internat.", 738, 832, 198, 15),
        *spaced("aanduiding", 724, 850, 232, 15),
        *spaced("splitsing", 974, 1070, 100, 15),
    ]
    for i, (name, length) in enumerate(APPLICATIONS):
        x = NAMES + i * COLUMN + 33
        turned = spaced(name, 0, length, 0, 14.5)
        heads += group(turned, f"translate({n(x)} 379) rotate(-90)")
    foot = [
        *label("*", 8, bottom + 33, 18),
        *spaced("bij uitzondering, op markante punten", 23, 478, bottom + 45, 15),
    ]
    items += at(1.5, 1.5, [*dark, *grid, *light, *numbers, *heads, *texts, *foot])
    words = ["lichtkarakter", "toepassing / kleur", "periode (seconden)", "internat. aanduiding"]
    words += ["splitsing", *(name for name, _ in APPLICATIONS)]
    words += [
        f"{c[0]}: " + ", ".join(f"{APPLICATIONS[k][0]} {v}" for k, v in c[4].items())
        for c in CHARACTERS
    ]
    words += ["* bij uitzondering, op markante punten"]
    return Drawing(
        (right + 3, bottom + 54),
        items,
        category="light-configuration",
        text="; ".join(words),
        box=(25, 13, 1590, 1742),
        notes="De twee vlekken bij R en G in de regel Iso 2s. zijn de sterretjes van de voetnoot. "
        "De bron schrijft FL 5s. en FL 10s.; de afkorting is Fl, zoals in de tekst van de wet.",
    )


# --- Bijlage 8, 6.1: cardinal marks -------------------------------------------------------------


def cardinal() -> Drawing:
    k, y = "black", "yellow"
    looks = {
        "north": ([k, y], (62, 34, 59, 42, 42)),
        "south": ([y, k], (62, 34, 59, 42, 42)),
        "west": ([y, k, y], (73, 45, 79, 57, 57), (28, 22, 39, 28, 28)),
        "east": ([k, y, k], (73, 45, 79, 57, 57), (28, 22, 39, 28, 28)),
    }
    profiles = [
        (-186, [(12, 124), (22.5, 39), (57, 28), (57, 0)], 73),
        (-30.5, [(31.5, 67), (42, 0)], 58),
        (76.5, [(9, 118), (9, 0)], 25),
        (158.5, [(6, 84), (6, 28), (17, 28), (17, 0)], 33),
        (238, [(6, 84), (6, 0)], 21),
    ]

    def marks(side: str, cones: str) -> list[str]:
        colors, *limits = looks[side]
        items = []
        for i, (x, profile, foot) in enumerate(profiles):
            tops = [profile[0][1], *(limit[i] for limit in limits)]
            part = [*banded(profile, list(zip(colors, tops, strict=True))), ground(foot)]
            items += at(x, 0, part)
        items.append(brace(-261, 261, 0, -152))
        for direction, top in zip(cones, (-296, -240), strict=True):
            up = [(0, top), (22.5, top + 39), (-22.5, top + 39)]
            down = [(-22.5, top), (22.5, top), (0, top + 39)]
            items.append(polygon(up if direction == "u" else down, k))
        return items

    second, high = 28.3, 27

    def light(x, name, period, count, rate, lowest, long=None) -> list[str]:
        """The name of a light character, with its bar below; `x` is the middle of the bar."""
        width = period * second
        base, tall = (26, 23) if rate == 1 else (12.5, 21)
        items = [rect(0, 0, width, high, k)]
        items.append(path(flashes(count, second / rate, base, tall, high - 1.5), "signal-white"))
        if long:
            a, b = long
            items.append(rect(a * second, 1.5, (b - a) * second, high - 3, "signal-white"))
        return [
            *label(name, x[0], lowest - 11.5, 21, tracking=3, weight=1.9),
            *at(x[1] - width / 2, lowest, items),
        ]

    C, R = 710.0, 709.0
    q, vq = 57, 140.5
    north = [
        *marks("north", "uu"),
        *light((0, 0), "Q", 10, 10, 1, q),
        *light((0, 0), "VQ", 10, 20, 2, vq),
    ]
    east = [
        *marks("east", "ud"),
        *light((-8, 1), "Q(3)10s.", 10, 3, 1, q),
        *light((-4, -1), "VQ(3)5s.", 5, 3, 2, vq),
    ]
    south = [
        *marks("south", "dd"),
        *light((-14, 0), "Q(6)LFl.15s.", 15, 6, 1, q, (6, 8)),
        *light((-4, 0), "VQ(6)LFl.10s.", 10, 6, 2, vq, (3, 5)),
    ]
    west = [
        *marks("west", "du"),
        *light((-6, -8), "Q(9)15s.", 15, 9, 1, q),
        *light((-8, -22), "VQ(9)10s.", 10, 9, 2, vq),
    ]
    a, b = 78 / math.sqrt(2), 651 / math.sqrt(2)
    rays = "".join(
        f"M{n(sx * a)} {n(sy * a)}L{n(sx * b)} {n(sy * b)}" for sx in (-1, 1) for sy in (-1, 1)
    )
    rings = [circle(0, 0, r, "white", ' stroke="@black" stroke-width="2"') for r in (R, 651)]
    inner = [
        circle(0, 0, 78, "white", ' stroke="@black" stroke-width="2"'),
        *label("TE", 0, -15, 13, tracking=4),
        *label("MARKEREN", 0, 7, 13, tracking=4),
        *label("PUNT", 0, 29, 13, tracking=4),
    ]

    def around(content, angle) -> list[str]:
        """A name along the ring, with its foot towards the middle."""
        return group(label(content, 0, -671, 19), f"rotate({angle})")

    def outward(content, side, angle) -> list[str]:
        """A name along the ray between two quadrants, on the right (1) or the left (-1)."""
        return group(label(content, side * 680, 9, 19), f"rotate({angle})")

    names = [
        *label("NOORD", 0, -671, 19),
        *around("OOST", 90),
        *label("ZUID", 0, 690, 19),
        *around("WEST", 270),
        *outward("NO", 1, -45),
        *outward("ZO", 1, 45),
        *outward("ZW", -1, -45),
        *outward("NW", -1, 45),
    ]
    items = [
        *rings,
        stroke(rays, "black", 2),
        *inner,
        *names,
        *at(0, -319, north),
        *at(355.5, 57, east),
        *at(0, 433, south),
        *at(-357, 57, west),
    ]
    text = (
        "NOORD, NO, OOST, ZO, ZUID, ZW, WEST, NW; TE MARKEREN PUNT; Q, VQ; Q(3)10s., VQ(3)5s.; "
        "Q(6)LFl.15s., VQ(6)LFl.10s.; Q(9)15s., VQ(9)10s."
    )
    return Drawing(
        (int(2 * C), int(2 * C)),
        at(C, C, items),
        category="buoy",
        text=text,
        box=(25, 18, 1451, 1431),
        notes="De bron schrijft bij het zuidkwadrant Q(6)LFl.10s.; de wet zegt 15 s. en de balk "
        "is ook "
        "15 seconden lang, dus de tekening heeft 15s.",
    )


# --- Bijlage 8, 6.2 to 7.2 ----------------------------------------------------------------------


def other_marks() -> dict[str, Drawing]:
    k, r, g, w = "black", "red", "green", "white"
    fig = {}
    ground_y = 368.5
    pillar = [(19.5, 215), (35.5, 80), (96, 46), (96, 0)]
    balls = [circle(0, y, 25.5, k) for y in (-326, -259)]
    fig["N026"] = scene(
        (17, 16, 507, 371),
        (127, ground_y, [*body(pillar, [(k, 215), (r, 131), (k, 46)]), *balls]),
        (283.5, ground_y, [*spar([(k, 217), (r, 145), (k, 72)]), *balls]),
        (384.5, ground_y, [*float_beacon([(k, 162), (r, 107), (k, 54)], 162), *balls]),
        (480.5, ground_y, [*post([(k, 162), (r, 107), (k, 54)], 162), *balls]),
    )

    foot = n(chord(0))
    edge = n(BALL)
    top = n(-(BALL + SINK))

    def meridian(bulge: float) -> tuple[str, float]:
        """Radius of the arc from pole to pole, and where it meets the ground."""
        radius = (BALL**2 + bulge**2) / (2 * bulge)
        return n(radius), bulge - radius + math.sqrt(radius**2 - SINK**2)

    def stripe(outer: float, inner: float, side: int) -> str:
        sweep = 1 if side > 0 else 0
        (r0, x0), (r1, x1) = meridian(outer), meridian(inner)
        return path(
            f"M0 {top}A{r0} {r0} 0 0 {sweep} {n(side * x0)} 0H{n(side * x1)}"
            f"A{r1} {r1} 0 0 {1 - sweep} 0 {top}z",
            r,
        )

    white_ball = path(f"M-{foot} 0A{edge} {edge} 0 1 1 {foot} 0z", w)
    melon = [white_ball, *(stripe(*p, s) for s in (-1, 1) for p in ((BALL, 54.5), (36, 17)))]
    knob = path("M-12 -127Q0 -134 12 -127Q0 -121 -12 -127z", k)
    halves = [rect(-16.5, -215, 16.5, 215, r), rect(0, -215, 16.5, 215, w)]
    fig["N028"] = scene(
        (93, 30, 334, 248),
        (168.5, 246, [*outlined([*melon, knob]), ground(60)]),
        (301.5, 246, [*outlined(halves), ground(31)]),
    )
    rhythms = ([(0, 177.5)], [(0, 71)], [(0, 266)], [(0, 25), (71, 177.5)])
    fig["N029"] = scene(
        (37, 32, 392, 267),
        *((37, y, bar(on, "white")) for y, on in zip((32, 106, 173.5, 241), rhythms, strict=True)),
        category="light-configuration",
    )

    def light_tower(color: str, top_half: float, foot_half: float) -> list[str]:
        step, high = 35.5, 142
        tower = banded([(top_half, high), (foot_half, 0)], even([color, w, color, w], high, step))
        lantern = [
            rect(-65.5, -high - 35, 131, 35, w),
            path(
                f"M-48.5 {-high}V{-high - 35}M0 {-high}V{-high - 35}M48.5 {-high}V{-high - 35}", w
            ),
        ]
        signal = outlined([circle(0, -high - 74, 27, color)])
        return [*tower, *outlined(lantern), *signal, ground(48)]

    fig["N030"] = scene(
        (133, 37, 267, 284), (200, 282, light_tower(r, 30, 30)), category="day-mark"
    )
    fig["N032"] = scene(
        (131, 39, 265, 286), (198, 284, light_tower(g, 20, 34.5)), category="day-mark"
    )
    for name, x, y, color in (("N031", 21, 16, r), ("N033", 23, 16.5, g)):
        gap = 62.5 if name == "N031" else 60.5
        fig[name] = scene(
            (x, y, x + BAR_WIDTH, y + int(gap) + BAR_HEIGHT),
            (x, y, bar([(0, BAR_WIDTH)], color)),
            (x, y + int(gap), quick_bar(color)),
            category="light-configuration",
        )

    def harbor_post(color: str, mark: str) -> list[str]:
        step = 29.4
        return [
            *body([(15, 6 * step), (15, 0)], even([w, color] * 3, 6 * step, step), 17),
            *outlined([mark]),
        ]

    square = rect(-27, -234.5, 54, 58, r)
    fig["N034"] = scene(
        (83, 30, 149, 268), (115.5, 266.5, harbor_post(r, square)), category="day-mark"
    )
    triangle = polygon([(0, -234.5), (33, -176.5), (-33, -176.5)], g)
    fig["N035"] = scene(
        (83, 34, 151, 272), (116.5, 270.5, harbor_post(g, triangle)), category="day-mark"
    )
    return fig


def figures() -> dict[str, Drawing]:
    return {
        "N001": character_table(),
        **lateral(),
        **special(),
        **fairway(),
        "N025": cardinal(),
        **other_marks(),
    }


# --- Titles and meanings ------------------------------------------------------------------------

TITLES = {
    "N001": "Lichtkarakters en hun toepassing",
    "N022": "Geleidelijnen",
    "N023": "Lichtenlijnen (geleidelichten)",
    "N024": "Sectorlichten",
    "N025": "Cardinale markering",
    "N027": "Licht van de markering van een afzonderlijk gevaar",
    "N029": "Lichten van de markering van veilig vaarwater",
}
MEANINGS = {
    "N001": "Overzicht van de lichtkarakters: de periode in seconden, de internationale "
    "aanduiding en de "
    "toepassing met de kleur van het licht (R rood, G groen, W wit, Y geel)",
    "N002": "Hoofdmarkering van de rechterzijde van het vaarwater: rode stompe boei of ton, "
    "sparboei, "
    "drijfbaken, kopbaken, walbaken of los steekbaken, met rood isofaselicht of lang schitterlicht",
    "N003": "Hoofdmarkering van de linkerzijde van het vaarwater: groene spitse boei of ton, "
    "sparboei, "
    "drijfbaken, kopbaken, walbaken of bijeengebonden steekbaken, met groen isofaselicht of lang "
    "schitterlicht",
    "N004": "Splitsing of kruising van vaarwaters van gelijk belang: rood-groen horizontaal "
    "gestreept, met "
    "een rood-groene bol als topteken en een wit snel isofaselicht",
    "N005": "Splitsing of kruising, hoofdvaarwater links: rood boven en groen onder, met een "
    "rode cilinder "
    "(en een rode bol) als topteken en een rood flikkerlicht",
    "N006": "Splitsing of kruising, hoofdvaarwater rechts: groen boven en rood onder, met een "
    "groene kegel "
    "(en een groene bol) als topteken en een groen flikkerlicht",
    "N007": "Splitsingspunt: walbaken met een rode driehoek met de punt naar beneden boven een "
    "groene "
    "driehoek met de punt naar boven, met een wit snel isofaselicht",
    "N008": "Aanvullende markering van de rechterzijde van het vaarwater: stomp, rood-wit "
    "horizontaal gestreept",
    "N009": "Aanvullende markering van de linkerzijde van het vaarwater: spits, groen-wit "
    "horizontaal gestreept",
    "N010": "Bijzondere markering: gele stompe, spitse of bolvormige boei of ton",
    "N011": "Bijzondere markering: gele sparboei, drijfbaken of kopbaken, met een geel liggend "
    "kruis of, bij "
    "een verboden gebied, het verbodsteken A.1 als topteken",
    "N012": "Bijzondere markering: geel schitterlicht of groepschitterlicht",
    "N013": "Bijzondere markering: voorbeeld van een pictogram dat de betekenis van het gebied "
    "aangeeft, "
    "hier waterskiën",
    "N014": "Ligging van de vaargeul langs de rechteroever: vierkant rood teken met een witte "
    "band boven en onder",
    "N015": "Ligging van de vaargeul langs de rechteroever: rood onderbroken licht",
    "N016": "Ligging van de vaargeul langs de linkeroever: vierkant teken op de punt, groen "
    "boven en wit onder",
    "N017": "Ligging van de vaargeul langs de linkeroever: groen onderbroken licht",
    "N018": "Overgang van de vaargeul vanaf de rechteroever: vierkant geel teken met een "
    "verticale zwarte balk",
    "N019": "Overgang van de vaargeul vanaf de rechteroever: geel onderbroken licht",
    "N020": "Overgang van de vaargeul vanaf de linkeroever: vierkant geel teken op de punt met "
    "een verticale "
    "zwarte balk",
    "N021": "Overgang van de vaargeul vanaf de linkeroever: geel onderbroken licht",
    "N022": "Geleidelijn: twee tekens die, verticaal boven elkaar gezien, de as van een overgang "
    "van de "
    "vaargeul aangeven",
    "N023": "Lichtenlijn: twee lichten die, boven elkaar gezien, de as van een aanlooproute of "
    "het diepste "
    "gedeelte van een vaargeul aangeven",
    "N024": "Sectorlicht: de witte sector geeft de ligging van het vaarwater aan, de rode en "
    "groene sectoren "
    "dekken ondiepten en oevers",
    "N025": "Cardinale markering: de tekens en lichten van het noord-, oost-, zuid- en "
    "westkwadrant rond een "
    "te markeren punt",
    "N026": "Markering van een afzonderlijk gevaar: zwart met een brede rode horizontale band, "
    "met twee zwarte "
    "bollen boven elkaar als topteken",
    "N027": "Markering van een afzonderlijk gevaar: wit groepschitterlicht met twee "
    "schitteringen, Fl(2)",
    "N028": "Markering van veilig vaarwater: rood-wit verticaal gestreepte bolvormige boei of "
    "ton, of sparboei",
    "N029": "Markering van veilig vaarwater: wit licht met een langzaam karakter, van boven naar "
    "beneden Iso, "
    "LFl, Oc en Mo A",
    "N030": "Bakboordszijde van de ingang van een haven of aftakking: rood-wit horizontaal "
    "gestreepte "
    "cilindervormige lichtopstand",
    "N031": "Bakboordszijde van de ingang van een haven of aftakking: rood vast licht of rood "
    "flikkerlicht",
    "N032": "Stuurboordszijde van de ingang van een haven of aftakking: groen-wit horizontaal "
    "gestreepte "
    "kegelvormige lichtopstand",
    "N033": "Stuurboordszijde van de ingang van een haven of aftakking: groen vast licht of "
    "groen flikkerlicht",
    "N034": "Bakboordszijde van de ingang van een haven of aftakking zonder lichten: rood-wit "
    "horizontaal "
    "gestreepte paal met een rood cilindervormig topteken",
    "N035": "Stuurboordszijde van de ingang van een haven of aftakking zonder lichten: groen-wit "
    "horizontaal "
    "gestreepte paal met een groen kegelvormig topteken",
}
