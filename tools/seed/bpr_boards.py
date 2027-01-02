"""Drawings of the boards in Bijlage 3 of the BPR and of the diagrams in Bijlage 3 and 4 that are
not a vessel in a scene (SPEC §6 step 4). `bpr_figures` writes them.
"""

from __future__ import annotations

import math

from bpr_buoyage import label
from bpr_signs import Drawing, at, circle, group, n, path, polygon, rect, stroke

ROUND = ' stroke-linejoin="round" stroke-linecap="round"'


def frame(w: float, h: float, width: float) -> str:
    half = width / 2
    return (
        f'<rect x="{n(half)}" y="{n(half)}" width="{n(w - width)}" height="{n(h - width)}" '
        f'fill="@white" stroke="@black" stroke-width="{n(width)}"/>'
    )


# --- Bijlage 3 ----------------------------------------------------------------------------------


def horizon() -> Drawing:
    """Sketch 1: the arcs of the horizon over which the lights shine. The bow is on the right."""
    w = "white"
    axis = 223.5

    def ray(cx, cy, bearing, r0, r1) -> str:
        a = math.radians(bearing)
        c, s = math.cos(a), math.sin(a)
        return f"M{n(cx + r0 * c)} {n(cy + r0 * s)}L{n(cx + r1 * c)} {n(cy + r1 * s)}"

    def arc(cx, cy, r, a, b) -> str:
        """From `a` to `b` degrees, clockwise if b > a (0 = right, 90 = down)."""
        x0, y0 = cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
        x1, y1 = cx + r * math.cos(math.radians(b)), cy + r * math.sin(math.radians(b))
        large, sweep = int(abs(b - a) > 180), int(b > a)
        return f"M{n(x0)} {n(y0)}A{r} {r} 0 {large} {sweep} {n(x1)} {n(y1)}"

    def head(cx, cy, r, at_angle, clockwise) -> str:
        """The head of an arrow at the end of an arc."""
        sign = 1 if clockwise else -1
        a = math.radians(at_angle)
        back = a - sign * 14 / r
        tip = (cx + r * math.cos(a), cy + r * math.sin(a))
        sides = [(cx + q * math.cos(back), cy + q * math.sin(back)) for q in (r - 5.5, r + 5.5)]
        return polygon([tip, *sides], w)

    def burst(cx, cy, start, end, r, teeth, core, color) -> list[str]:
        """A light with its rays over a sector."""
        step = (end - start) / teeth
        points = [(cx, cy)]
        for i in range(teeth + 1):
            a = math.radians(start + i * step)
            points.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            if i < teeth:
                b = math.radians(start + (i + 0.5) * step)
                points.append((cx + (r - 6) * math.cos(b), cy + (r - 6) * math.sin(b)))
        return [polygon(points, color), circle(cx, cy, core, color)]

    top, bottom = axis - 55.5, axis + 55.5
    port, starboard = (228, 164), (228, 283)
    stern, mast = (142, axis), (425, axis)
    hull = (
        f"M143 {top}H290C380 {top} 440 {axis - 32} 503.5 {axis}C440 {axis + 32} 380 {bottom} 290 "
        f"{bottom}"
        f"H143zM172 {top}V{bottom}M180 {axis - 46}H231.5V{axis + 46}H180z"
        f"M239 {axis - 46}V{axis + 46}"
    )
    lines = [
        hull,
        ray(*stern, 180 - 67.5, 10, 97) + ray(*stern, 180 + 67.5, 10, 97),
        ray(*mast, 112.5, 10, 91) + ray(*mast, -112.5, 10, 91),
        ray(*port, -112.5, 30, 93) + ray(*starboard, 112.5, 30, 93),
    ]
    arcs = [
        arc(*stern, 79, 192, 247.5) + arc(*stern, 79, 163, 112.5),
        arc(*mast, 79, 22, -112.5) + arc(*mast, 79, 54, 112.5),
        arc(*port, 78, -65, -112.5) + arc(*port, 78, -31, 4),
        arc(*starboard, 74, 82, 112.5) + arc(*starboard, 74, 36, -3),
    ]
    items = [
        rect(0, 0, 606, 470, "black"),
        stroke("".join(lines), w, 3, ROUND),
        stroke("".join(arcs), w, 3, ROUND),
        head(*stern, 79, 247.5, True),
        head(*stern, 79, 112.5, False),
        head(*mast, 79, -112.5, False),
        head(*mast, 79, 112.5, True),
        head(*port, 78, -112.5, False),
        head(*port, 78, 4, True),
        head(*starboard, 74, 112.5, True),
        head(*starboard, 74, -3, False),
        *burst(*stern, 112.5, 247.5, 33, 9, 9.5, "signal-white"),
        *burst(*mast, -112.5, 112.5, 30, 15, 9.5, "signal-white"),
        *burst(*port, -112.5, 0, 32, 9, 12.5, "signal-red"),
        *burst(*starboard, 0, 112.5, 32, 9, 12.5, "signal-green"),
        *label("135°", 59, 240, 22, weight=2.4, tracking=2.5, color=w),
        *label("112°30'", 274, 119, 22, weight=2.4, tracking=3.2, color=w),
        *label("112°30'", 276.5, 351, 22, weight=2.4, tracking=2.6, color=w),
        *label("225°", 497, 281, 22, weight=2.4, tracking=2.6, color=w),
    ]
    return Drawing(
        (606, 470),
        items,
        category="light-configuration",
        text="135°; 112°30'; 225°; 112°30'",
        box=(0, 0, 606, 470),
        bleeds=True,
        notes="De stralen staan op de hoeken die de tekst noemt; in de bron wijken ze enkele "
        "graden af.",
    )


def lng() -> Drawing:
    letters = [
        path("M44 56H57V109H89V120H44z", "white"),
        path("M99 56H112L139.5 98V56H152V120H139L111 78V120H99z", "white"),
        stroke("M217 74A26 26 0 1 0 217 103V92H196", "white", 12),
    ]
    return Drawing(
        (265, 181),
        [frame(265, 181, 2), rect(7, 6.5, 251, 168, "red"), *letters],
        category="information",
        text="LNG",
        box=(49, 2, 314, 183),
        notes="De bron toont hetzelfde bord twee keer, voor de kolommen Lichten en Dagtekens, "
        "met het "
        "nummer 64a en het bijschrift. Het bord is één keer getekend.",
    )


def prohibition(*symbol: str, over: tuple[str, ...] = ()) -> list[str]:
    """Prohibition signs of articles 3.31 and 3.32: the slash is over `symbol`, below `over`."""
    return [
        frame(300, 300, 4),
        circle(150, 150, 127, "white", ' stroke="@black" stroke-width="2"'),
        *symbol,
        circle(150, 150, 107.5, "none", ' stroke="@red" stroke-width="24"').replace(
            '"@none"', '"none"'
        ),
        stroke("M74 74L226 226", "red", 20.5),
        *over,
    ]


def no_entry() -> Drawing:
    k = "black"
    face = [
        "M68 151V141C70 126 82 129 90 129C101 129 107 138 109 145L115 146L113 151L79 153",
        "M69 151C65 156 65 160 67 164C68 170 71 174 75 175C78 179 78 181 78 182L61 184.5",
        "M108 152L103 186L100 189H86M105 178L128 175",
        "M137 206L121 204L98 231",
        "M91.5 163C96 163 97 167 97 173.5S96 184 91.5 184S86 180 86 173.5S87 163 91.5 163z",
    ]
    hand = (
        "M148 149L162 148L179 150L192 160L203 166C198 178 198 184 197 190C196 198 194 207 189 "
        "214C182 222 152 222 137 204"
        "C132 192 135 182 128 174C124 167 118 163 116 160C117 154 132 156 137 161"
        "C142 167 143 177 146 177C147 168 148 158 148 149z"
    )
    fingers = [
        stroke("M160 108L154.5 160", k, 12.5, ROUND),
        stroke("M182.5 100L170 160", k, 12.5, ROUND),
        stroke("M202.5 112L184 160", k, 12.5, ROUND),
        stroke("M217.5 141L195 172", k, 8, ROUND),
    ]
    items = prohibition(stroke("".join(face), k, 3.5, ROUND), over=(path(hand, k), *fingers))
    return Drawing((300, 300), items, category="prohibition", box=(12, 9, 313, 309))


def no_fire() -> Drawing:
    k = "black"
    flame = (
        "M129 77C112 82 102 90 101 104C97 112 93 113 90 111L84 104C81 115 77 135 82 155L72 150"
        "C70 170 81 180 93 184L112 194C116 197 117 201 117 202L122 202C131 190 135 172 139 160"
        "C140 152 137 148 136 146C140 130 120 115 118 105C120 92 126 86 129 77z"
        "M95 134L103 140C104 138 103 137 102 134L123 152C126 156 122 163 118 170"
        "C125 166 127 160 125 151L130 154C131 165 118 185 117 191C108 184 95 182 91 172L90 164"
        "L104 172C102 160 92 155 95 134z"
    )
    match = [
        path("M131 196L205 104L216 106L218 119L142 199z", "white"),
        stroke("M131 196L205 104L216 107L218 119L142 199M136 198L216 107", k, 3, ROUND),
        path(
            "M129 196L140 193L142 200C132 206 130 212 127 216C122 226 102 224 102 210C102 201 "
            "112 197 120 198z",
            k,
        ),
    ]
    return Drawing(
        (300, 300),
        prohibition(*match, path(flame, k, ' fill-rule="evenodd"')),
        category="prohibition",
        box=(2, 4, 335, 363),
        notes="Het bord is in de bron 7% in de hoogte uitgerekt. Het is getekend als het bord van "
        "artikel 3.31: met een ronde schijf in een vierkant kader.",
    )


def no_parallel_mooring(x: int, y: int) -> Drawing:
    """Sketch 67; (x, y) is where its frame is in the raster."""
    k = "black"
    sign = [
        rect(0, 0, 255, 255, "red", ' stroke="@black" stroke-width="2"'),
        polygon([(53, 32), (224, 32), (224, 203)], "white", ' stroke="@black" stroke-width="2"'),
        polygon([(32, 52), (32, 223), (203, 223)], "white", ' stroke="@black" stroke-width="2"'),
        stroke("M73.5 206V63.5H144.5a39 39 0 0 1 0 78H73.5", k, 31),
    ]
    plate = [
        polygon([(0, 255), (255, 255), (127.5, 380)], "white", ' stroke="@black" stroke-width="2"'),
        path("M91 291L105 277.5H113.5V323H105.5V287L96 296z", k),
        '<ellipse cx="142.5" cy="300" rx="11.5" ry="19" fill="none" '
        'stroke="@black" stroke-width="8"/>',
    ]
    return Drawing(
        (331, 468),
        [rect(0, 0, 331, 468, "white"), *at(38, 43, [*plate, *sign])],
        category="prohibition",
        text="P 10",
        box=(x, y, x + 331, y + 467),
    )


# --- Bijlage 4 ----------------------------------------------------------------------------------


def ship(length: float, beam: float, fill: str, extra="") -> str:
    """A vessel from above, with its bow on the right and its stern in the middle of (0, 0)."""
    b = beam / 2
    stern, bow = beam * 0.45, beam * 0.86
    d = (
        f"M{n(stern)} {n(-b)}H{n(length - bow)}C{n(length - bow * 0.42)} {n(-b)} {n(length)} "
        f"{n(-b * 0.5)} "
        f"{n(length)} 0S{n(length - bow * 0.42)} {n(b)} {n(length - bow)} {n(b)}H{n(stern)}"
        f"C{n(stern * 0.35)} {n(b)} 0 {n(b * 0.6)} 0 0S{n(stern * 0.35)} {n(-b)} {n(stern)} "
        f"{n(-b)}z"
    )
    return path(d, fill, extra)


def dimension(a: float, b: float, width: float, long: float, half: float) -> list[str]:
    """A dimension line from (a, 0) to (b, 0) with a head at both ends."""
    return [
        stroke(f"M{n(a + long - 1)} 0H{n(b - long + 1)}", "blue", width),
        polygon([(a, 0), (a + long, -half), (a + long, half)], "blue"),
        polygon([(b, 0), (b - long, -half), (b - long, half)], "blue"),
    ]


def upright(x: float, a: float, b: float, *sizes) -> list[str]:
    return group(dimension(a, b, *sizes), f"translate({n(x)} 0) rotate(90)")


def reference_ship() -> Drawing:
    g = "gray"
    top, bottom, left, right = 4, 130, 233, 878
    x, y = 370.5, 42
    size = (6, 16, 8.5)

    def name(content, cx, baseline):
        return label(content, cx, baseline, 23, weight=3.2, color=g)

    items = [
        stroke(f"M40 {top + 0.5}H{right}M40 {bottom}H{right}", g, 0.5),
        *at(left, (top + bottom) / 2, [ship(right - left, bottom - top, "blue")]),
        stroke(f"M139 {y}H{x}", g, 2.5),
        stroke(f"M{x} {y}V213", g, 6),
        rect(x - 11.5, y - 11.5, 23, 23, g),
        *upright(51, top, bottom, 10, 15, 8),
        *upright(140, top, y, 8, 15, 8),
        *upright(139, y, bottom, 8, 15, 8),
        *at(0, 217.5, dimension(left + 1, x, *size)),
        *at(0, 217.5, dimension(x, right, *size)),
        *at(0, 281, dimension(left + 1, right, *size)),
        *name("W", 23.5, 75),
        *name("C", 116.5, 32),
        *name("D", 117, 95.5),
        *name("B", 293, 247),
        *name("A", 620.5, 247),
        *name("L", 558.5, 312.5),
        *label("Antenne GPS", 543, 54.5, 23, tracking=2.8, weight=3, color=g),
    ]
    return Drawing(
        (874, 309),
        at(-5, -4, items),
        category="other",
        text="W; C; D; Antenne GPS; B; A; L",
        box=(5, 4, 879, 313),
        notes="Onder de L staat in de bron een tweede, half afgesneden L. Dat is een fout in het "
        "beeld; die is weggelaten.",
    )


def reference_convoy() -> Drawing:
    g = "gray"
    left, right, middle = 132, 818, 475
    beam = 68
    top, bottom = 5, 160
    x, y = 205, 45
    line = ' stroke="@blue" stroke-width="1.5"'
    size = (4.5, 15, 8)

    def name(content, cx, baseline):
        return label(content, cx, baseline, 13, weight=3, color=g)

    items = [
        stroke(f"M80 {top - 0.5}H820M80 {bottom + 0.5}H820", g, 0.5),
        *at(middle, top + beam / 2, [ship(right - middle, beam, "white", line)]),
        *at(middle, top + beam * 1.5, [ship(right - middle, beam, "white", line)]),
        *at(left, bottom - beam / 2, [ship(middle - left - 1, beam, "white", line)]),
        *at(left, bottom - beam * 1.5, [ship(middle - left - 1, beam, "blue")]),
        stroke(f"M79 {y}H{x}", g, 2),
        stroke(f"M{x} {y}V191", g, 3.5),
        rect(x - 6, y - 6, 12, 12, g),
        *upright(32.5, top, bottom, *size),
        *upright(79.5, top, y, *size),
        *upright(79.5, y, bottom, *size),
        *at(0, 191.5, dimension(left, x, *size)),
        *at(0, 191.5, dimension(x, right, *size)),
        *at(0, 225.5, dimension(left, right, *size)),
        *name("W", 14.5, 88),
        *name("C", 62, 32),
        *name("D", 64, 107),
        *name("B", 162, 208.5),
        *name("A", 489.5, 209),
        *name("L", 455.5, 246),
        *label("Antenne GPS", 297, 52, 13, tracking=2.6, weight=2.9, color=g),
    ]
    return Drawing(
        (819, 244),
        at(-2, -3, items),
        category="other",
        text="W; C; D; Antenne GPS; B; A; L",
        box=(2, 3, 821, 247),
        notes="De maten B en L lopen in de bron een paar pixels voorbij het achterschip; hier "
        "precies tot het achterschip.",
    )


def figures() -> dict[str, Drawing]:
    return {
        "B3-N012": horizon(),
        "B3-N119": lng(),
        "B3-N120": no_entry(),
        "B3-N122": no_fire(),
        "B3-N124": no_parallel_mooring(4, 3),
        "B3-N125": no_parallel_mooring(2, 2),
        "B4-N001": reference_ship(),
        "B4-N002": reference_convoy(),
    }


MEANINGS = {
    "B3-N012": "Boog van de horizon waarover de lichten schijnen: toplicht 225°, boordlichten "
    "elk 112°30' "
    "en heklicht 135°",
    "B3-N119": "Kenteken van schepen die vloeibaar aardgas (LNG) als brandstof gebruiken",
    "B3-N120": "Verboden toegang aan boord",
    "B3-N122": "Verboden te roken en onbeschermd licht of vuur te gebruiken",
    "B3-N124": "Verbod evenwijdig aan het schip ligplaats te nemen binnen de afstand in meters "
    "die op het bord staat",
    "B3-N125": "Verbod evenwijdig aan het schip ligplaats te nemen binnen de afstand in meters "
    "die op het bord staat",
    "B4-N001": "Verklaring van de waarden W, L, A, B, C en D voor een schip: de plaats van de "
    "GPS-antenne "
    "ten opzichte van boeg, achterschip en zijden",
    "B4-N002": "Verklaring van de waarden W, L, A, B, C en D voor een samenstel: de plaats van "
    "de GPS-antenne "
    "ten opzichte van de buitenkanten van het samenstel",
}
