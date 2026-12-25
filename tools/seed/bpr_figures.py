"""First drafts of the figures in Bijlagen 3, 4, 6 and 8 of the BPR (SPEC §6 step 4).

Bijlage 3 holds the lights and day marks of vessels, Bijlage 4 the reference point of the
position information, Bijlage 6 the sound signals and Bijlage 8 the buoyage.

Coordinates were measured in the rasters, then made regular and put on the 0.5 grid. Unless a
figure says otherwise, one unit is one pixel of its raster. In the drawings ``@red`` stands for a
palette color; `Drawing.svg` fills in the hex.
"""

from __future__ import annotations

import json
import math
from datetime import date
from itertools import pairwise

import bpr_boards
import bpr_buoyage
import bpr_scene_data
import strokefont as font
from bpr_signs import (
    Drawing,
    _content_box,
    _meaning,
    _sector,
    at,
    circle,
    n,
    path,
    polygon,
    rect,
    stroke,
)

from wetsvg.config import Law
from wetsvg.naming import parse_name
from wetsvg.project import Project
from wetsvg.seed import write_seed

ONLY: set[str] | None = None
"""Names without the law prefix, such as ``B6-N001``: seed only these. For development."""


def letters(content: str, centers: list[float], baseline, height, color="black", weight=1.75):
    """Lettering with each letter centered on its own x, as measured in the raster.

    `centers` has one value per letter of `content`, spaces not counted.
    """
    scale = round(height / font.CAP_HEIGHT, 2)
    glyphs = [c for c in content if c != " "]
    if len(glyphs) != len(centers):
        raise ValueError(f"{content!r} has {len(glyphs)} letters and {len(centers)} centers")
    paths = []
    for character, center in zip(glyphs, centers, strict=True):
        width, d = font.GLYPHS[character]
        x = round((center / scale - width / 2) * 2) / 2
        join = ' stroke-linejoin="bevel"' if character in font.BEVELED else ""
        paint = f' fill="@{color}" stroke="none"' if character in font.FILLED else ""
        paths.append(f'<path d="{font._shift(d, x)}"{join}{paint}/>')
    return [
        f'<g transform="translate(0 {n(baseline)}) scale({font.number(scale)})" fill="none" '
        f'stroke="@{color}" stroke-width="{font.number(weight)}">',
        *(f"  {p}" for p in paths),
        "</g>",
    ]


def centers(runs: str, offset: float) -> list[float]:
    """Centers of letters from the measured ``start-end`` runs of their ink, moved by `offset`."""
    pairs = [tuple(map(float, r.split("-"))) for r in runs.split()]
    return [(a + b) / 2 - offset for a, b in pairs]


def fit(box: tuple[float, float, float, float], items: list[str], **kwargs) -> Drawing:
    """A drawing in raster pixels of the part `box` (x0, y0, x1, y1) of the raster."""
    x0, y0, x1, y1 = box
    return Drawing((int(x1 - x0), int(y1 - y0)), at(-x0, -y0, items), **kwargs)


FRINGE = "De genegeerde vlakjes zijn blauwe kleurranden van de scan langs de zwarte lijnen."


def box(x: int, y: int, w: int, h: int) -> dict[str, int]:
    """An area of the raster, in pixels, for ``source.ignore``."""
    return {"x": x, "y": y, "width": w, "height": h}


def line(d: str, width=3.0, color="black") -> str:
    return stroke(d, color, width, ' stroke-linejoin="round" stroke-linecap="round"')


def arc(cx, cy, r, start, end) -> str:
    """Path data of an arc, clockwise from `start` to `end` degrees (0 = right, 90 = down)."""
    a, b = (math.radians(d) for d in (start, end))
    large = 1 if (end - start) % 360 > 180 else 0
    x0, y0 = cx + r * math.cos(a), cy + r * math.sin(a)
    x1, y1 = cx + r * math.cos(b), cy + r * math.sin(b)
    return f"M{n(x0)} {n(y0)}A{n(r)} {n(r)} 0 {large} 1 {n(x1)} {n(y1)}"


# --- Bijlage 3, I: the symbols --------------------------------------------------------------


def _symbols() -> dict[str, Drawing]:
    k = "black"
    cone = "M52 247H254L153 48zM153 247V274"
    figures = {
        "N001": fit(
            (0, 0, 148, 240),
            [
                circle(91, 57, 55, "white", f' stroke="@{k}" stroke-width="3"'),
                line("M1.5 240V57H36"),
            ],
        ),
        "N002": fit(
            (0, 0, 148, 241),
            [
                rect(36.5, 1.5, 109.5, 110.5, "white", f' stroke="@{k}" stroke-width="3"'),
                line("M1.5 241V57H36"),
            ],
        ),
        "N003": fit(
            (0, 0, 150, 150),
            [
                circle(75, 75, 73.5, "white", f' stroke="@{k}" stroke-width="3"'),
                path("".join(_sector(75, 75, 74, a, a + 48) for a in (43, 133, 223, 313)), k),
            ],
        ),
        "N004": fit(
            (32, 28, 201, 196),
            [
                line(
                    "".join(
                        arc(113.5, 111.5, 76, a, b)
                        for a, b in (
                            (-18, 17),
                            (30, 65),
                            (79, 117),
                            (137, 170),
                            (190, 228),
                            (250, 284),
                            (298, 327),
                        )
                    ),
                    6,
                )
            ],
            ignore=[
                box(169, 64, 4, 5),
                box(184, 90, 3, 34),
                box(171, 154, 4, 5),
                box(143, 180, 3, 3),
            ],
            notes=FRINGE,
        ),
        "N005": fit((0, 0, 149, 274), [line("M146 0V274M146 16.5H1.5V163.5H146")]),
        "N006": fit((0, 0, 302, 360), [line("M236 336V28L32 105L236 180", 5.5)]),
        "N007": fit(
            (0, 0, 170, 170),
            [
                circle(85, 85, 83.5, "white", f' stroke="@{k}" stroke-width="3"'),
                line("M82 1.5Q37 85 82 168.5M1.5 82Q65 124 168.5 82"),
            ],
        ),
        "N008": fit(
            (0, 0, 106, 221),
            [
                rect(1.5, 18.5, 103, 183, "white", f' stroke="@{k}" stroke-width="3"'),
                rect(0, 35, 106, 35, k),
                rect(0, 150, 106, 34, k),
                line("M52 0V17M52 203V221"),
            ],
        ),
        "N010": fit((0, 0, 142, 240), [line("M71 1.5L140.5 120L71 238.5L1.5 120z", 2.5)]),
        "N011": fit(
            (15, 18, 247, 250),
            [
                line(
                    "M129 24L240 134L131 243L21 134zM21 134H240M130 24V134M30 129L130 94L232 129", 7
                )
            ],
        ),
    }
    point_down = "M500 48H704L602 248zM602 48V22"
    up = fit((44, 40, 262, 282), [line(cone, 5.5)], crop=(0, 0, 0.5, 1))
    down = fit((492, 14, 712, 256), [line(point_down, 5.5)], crop=(0.5, 0, 1, 1))
    figures["N009"] = fit(
        (44, 14, 712, 282), [line(cone, 5.5), line(point_down, 5.5)], parts=[up, down]
    )
    for drawing in figures.values():
        drawing.category = "other"
    return figures


# --- Bijlage 3: the vessels in their scenes -----------------------------------------------------
#
# The measurements of every scene are in `bpr_scene_data`, in pixels of its raster. A scene is
# drawn 640 wide: the frame, the waves (sine curves), the hull under water over the waves, the line
# drawing, and the lights and day marks.

SCENE_WIDTH = 640


def _sine(w: dict, k: int, xa: float, xb: float, s: float, fx: float, fy: float) -> str:
    """Path data of the center line of wave row `k` from xa to xb, in quarter periods."""
    P, A, ph = w["P"], w["A"], w["ph"]

    def y(x):
        return (
            w["y0"]
            + k * w["dy"]
            + w["b"] * (x - w["x0"])
            + A * math.sin(2 * math.pi * (x - ph) / P)
        )

    def slope(x):
        return w["b"] + A * 2 * math.pi / P * math.cos(2 * math.pi * (x - ph) / P)

    def pt(x, yy):
        return f"{n((x - fx) * s)} {n((yy - fy) * s)}"

    q = P / 4
    first = ph + math.floor((xa - ph) / q) * q
    xs = (
        [xa]
        + [first + i * q for i in range(1, int((xb - first) / q) + 1) if first + i * q < xb]
        + [xb]
    )
    d = f"M{pt(xa, y(xa))}"
    for a, b in pairwise(xs):
        h = (b - a) / 3
        d += f"C{pt(a + h, y(a) + slope(a) * h)} {pt(b - h, y(b) - slope(b) * h)} {pt(b, y(b))}"
    return d


def scene(spec: dict) -> Drawing:
    fx0, fy0, fx1, fy1 = spec["frame"]
    s = SCENE_WIDTH / (fx1 - fx0)
    size = (SCENE_WIDTH, int(math.ceil((fy1 - fy0) * s)))
    night = spec["night"]
    ink, paper = ("white", "black") if night else ("black", "white")

    def X(x):
        return n((x - fx0) * s)

    def Y(y):
        return n((y - fy0) * s)

    fw, fh = (fx1 - fx0) * s, (fy1 - fy0) * s
    items = []
    b = spec["border"] * s
    items.append(rect(0, 0, fw, fh, paper))
    w = spec.get("waves")
    if w:
        inner = f'x="{n(b)}" y="{n(b)}" width="{n(fw - 2 * b)}" height="{n(fh - 2 * b)}"'
        items.append(f'<clipPath id="water"><rect {inner}/></clipPath>')
        d = "".join(
            _sine(w, int(k), max(lo - 6, fx0), min(hi + 6, fx1), s, fx0, fy0)
            for k, (lo, hi) in w["rows"].items()
        )
        items.append(
            f'<path d="{d}" fill="none" stroke="@{ink}" stroke-width="{n(w["t"] * s)}" '
            f'clip-path="url(#water)"/>'
        )
        for poly in spec.get("occluders", []):
            items.append(polygon([((x - fx0) * s, (y - fy0) * s) for x, y in poly], paper))
    if spec["lines"]:
        d = "".join("M" + "L".join(f"{X(x)} {Y(y)}" for x, y in pl) for pl in spec["lines"])
        width = max(1.5, round(spec.get("line_width", 2) * s * 2) / 2)
        items.append(stroke(d, ink, width, ' stroke-linecap="round" stroke-linejoin="round"'))
    for solid in spec.get("solids", []):
        items.append(polygon([((x - fx0) * s, (y - fy0) * s) for x, y in solid], ink))
    for light in spec["lights"]:
        items += _light(light, s, fx0, fy0, night)
    sides = spec.get("sides", "tblr") if b else ""
    if sides == "tblr":
        items.append(
            f'<rect x="{n(b / 2)}" y="{n(b / 2)}" width="{n(fw - b)}" height="{n(fh - b)}" '
            f'fill="none" stroke="@black" stroke-width="{n(b)}"/>'
        )
    elif sides:
        edges = {
            "t": f"M0 {n(b / 2)}H{n(fw)}",
            "b": f"M0 {n(fh - b / 2)}H{n(fw)}",
            "l": f"M{n(b / 2)} 0V{n(fh)}",
            "r": f"M{n(fw - b / 2)} 0V{n(fh)}",
        }
        items.append(stroke("".join(edges[e] for e in sides), "black", b))
    W, H = spec["size"]
    crop = (fx0 / W, fy0 / H, fx1 / W, fy1 / H)
    notes = "De genegeerde vlakjes zijn stofjes op de scan." if spec.get("specks") else None
    category = "light-configuration" if night else "day-mark"
    return Drawing(
        size, items, category=category, crop=crop, ignore=spec.get("specks", []), notes=notes
    )


def _light(b: dict, s: float, fx: float, fy: float, night: bool) -> list[str]:
    """A light at night (signal colors), or a day mark by day (sign colors)."""
    color = {"orange": "yellow"}.get(b["color"], b["color"])
    if color == "black" or (color == "white" and not night):
        fill = color
    else:
        fill = f"signal-{color}" if night else color
    cx, cy = (b["cx"] - fx) * s, (b["cy"] - fy) * s
    w, h = b["w"] * s, b["h"] * s
    shape = b["shape"]
    if shape == "flicker":
        r = (w + h) / 4
        d = "".join(
            _blade_path(cx, cy, r * 0.2, r, b["start"] + turn) for turn in (0, 90, 180, 270)
        )
        return [path(d, fill)]
    if shape == "circle":
        items = [circle(cx, cy, (w + h) / 4, fill)]
    elif shape == "square":
        items = [rect(cx - w / 2, cy - h / 2, w, h, fill)]
    elif shape == "diamond":
        items = [
            polygon([(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)], fill)
        ]
    elif shape == "up":
        items = [
            polygon(
                [(cx, cy - h * 2 / 3), (cx + w / 2, cy + h / 3), (cx - w / 2, cy + h / 3)], fill
            )
        ]
    else:
        items = [
            polygon(
                [(cx, cy + h * 2 / 3), (cx + w / 2, cy - h / 3), (cx - w / 2, cy - h / 3)], fill
            )
        ]
    if "hole" in b:
        hx, hy, r = b["hole"]
        items.append(circle((hx - fx) * s, (hy - fy) * s, max(r * s, 1.5), "black"))
    return items


def _blade_path(x, y, near, far, start, width=42) -> str:
    """One blade of a flickering light: a sector of a ring."""

    def point(radius, degrees):
        a = math.radians(degrees)
        return f"{n(x + radius * math.cos(a))} {n(y + radius * math.sin(a))}"

    end, middle = start + width, start + width / 2
    return f"M{point(near, middle)}L{point(far, start)}A{n(far)} {n(far)} 0 0 1 {point(far, end)}z"


def _scenes() -> dict[str, Drawing]:
    return {name: scene(spec) for name, spec in bpr_scene_data.SCENES.items()}


# --- Bijlage 6: sound signals ---------------------------------------------------------------


def blasts(x: float, y: float, widths: list[float], gap: float, height=20.0) -> list[str]:
    """Blasts of the horn, from left to right, `gap` apart."""
    items = []
    for w in widths:
        items.append(rect(x, y, w, height, "black"))
        x += w + gap
    return items


def dashes(x: float, y: float, count: int, step=26.5, width=11.0) -> list[str]:
    """The thin dashes that mean: and so on."""
    d = "".join(f"M{n(x + i * step)} {n(y)}h{n(width)}" for i in range(count))
    return [stroke(d, "black", 3)]


def bell(x: float, y: float) -> list[str]:
    """The ship's bell, 42 wide and 46 high, with its top left corner at (x, y)."""
    d = "M1 45C6 42 7 38 7.5 30C8 18 13 7 21 7C29 7 34 18 34.5 30C35 38 36 42 41 45zM21 7V1"
    return at(x, y, [stroke(d, "black", 2.5, ' stroke-linejoin="round"')])


def ringing_bell(cx: float, y: float) -> list[str]:
    """A small bell with rays on both sides, the knob at the top in (cx, y)."""

    def p(dx, dy):
        return f"{n(cx + dx)} {n(y + dy)}"

    body = (
        f"M{p(-16, 28)}C{p(-11, 25)} {p(-10, 22)} {p(-10, 16)}C{p(-10, 9)} {p(-6, 5)} {p(0, 5)}"
        f"C{p(6, 5)} {p(10, 9)} {p(10, 16)}C{p(10, 22)} {p(11, 25)} {p(16, 28)}z"
        f"M{p(-5, 29)}a5 5 0 0 0 10 0"
    )
    rays = "".join(
        f"M{p(s * a, b)}L{p(s * c, d)}"
        for s in (-1, 1)
        for a, b, c, d in ((22, 1, 13, 10), (24, 14, 15, 14), (24, 27, 15, 18))
    )
    knob = rect(cx - 3.5, y, 7, 5, "black")
    return [stroke(body + rays, "black", 2.5, ' stroke-linejoin="round"'), knob]


def _sound_signals() -> dict[str, Drawing]:
    old, new = (33, 100, 21), (23, 68, 4)  # short, long and gap of the two drawing styles
    s, lo, g = old
    s2, lo2, g2 = new

    def row(widths, gap) -> Drawing:
        width = sum(widths) + gap * (len(widths) - 1)
        return Drawing((int(width), 20), blasts(0, 0, widths, gap))

    drawings = {
        "N001": row([18], 0),
        "N002": row([30], 0),
        "N003": row([100], 0),
        "N007": row([s, s], g),
        "N008": row([s, s, s], g),
        "N009": Drawing((195, 20), blasts(0, 0, [35, 34, 32, 33], 20)),
        "N011": row([s, s, s, s, lo], g),
        "N014": row([lo, s, lo], g + 2),
        "N015": row([21, 21], 8),
        "N027": row([21, 21], 8),
        "N022": row([lo2, lo2, s2, s2], g2 + 1),
        "N026": row([lo2, lo2, s2], g2),
        "N030": row([s2] * 5, g2),
        "N031": row([lo2, s2], g2),
        "N032": row([lo2, s2, s2], g2),
        "N033": row([lo2, lo2, lo2, s2], g2),
        "N034": row([lo2, lo2, lo2, s2, s2], g2),
        "N035": row([lo2, lo2, lo2], g2),
        "N037": row([lo2, s2, s2, s2, s2], g2),
        "N041": row([s2, lo2, s2], g2),
    }
    drawings["N004"] = Drawing((42, 46), bell(0, 0))
    drawings["N040"] = Drawing(
        (178, 36),
        [
            *ringing_bell(24.5, 0),
            *(rect(65 + 8.5 * i, 12, 3, 3, "black") for i in range(7)),
            *ringing_bell(152, 0),
        ],
    )
    drawings["N010"] = Drawing(
        (334, 66),
        [
            *(rect(27 * i, 0, 17, 20, "black") for i in range(8)),
            *dashes(217, 4.5, 5),
            *letters(
                "(reeks)",
                centers("51-58 66-77 81-100 105-123 129-145 149-166 172-179", 10),
                59.5,
                28,
            ),
        ],
        text="(reeks)",
    )
    drawings["N012"] = Drawing(
        (400, 202),
        [
            *blasts(0, 1, [lo, lo], 18),
            *dashes(232, 5, 4),
            *letters(
                "(herhaalde stoten)",
                centers(
                    "15-22 29-47 54-73 79-91 95-114 121-138 143-162 169-173 179-199 205-224 "
                    "238-255 258-269 273-294 298-310 313-332 338-357 364-371",
                    9,
                ),
                64,
                29,
                weight=1.4,
            ),
            *bell(3, 86.5),
            *dashes(61, 122, 2, 23),
            *bell(112, 86.5),
            *bell(172, 86.5),
            *dashes(218, 122, 2, 27),
            *bell(272, 86.5),
            *bell(331, 86.5),
            *letters(
                "(reeks) (reeks)",
                centers(
                    "16-23 31-42 46-63 70-88 94-110 115-131 138-145 "
                    "188-194 202-213 217-236 240-259 265-281 285-302 308-314",
                    9,
                ),
                186,
                29,
                weight=1.4,
            ),
            stroke(
                "M387 0C391 0 392 2 392 6V94C392 99 394 102 397 102"
                "C394 102 392 105 392 110V196C392 200 391 202 387 202",
                "black",
                3,
            ),
        ],
        text="(herhaalde stoten) (reeks) (reeks)",
    )
    drawings["N013"] = Drawing(
        (396, 128),
        [
            *blasts(0, 0, [s, lo], g),
            *dashes(168, 4, 3, 25),
            *blasts(243, 0, [s, lo], 19),
            *letters(
                "(ononderbroken",
                centers(
                    "16-22 29-50 57-75 81-102 109-127 133-153 159-177 184-195 201-220 227-238 "
                    "241-262 268-284 288-307 313-331",
                    11,
                ),
                72,
                30,
                weight=1.4,
            ),
            *letters(
                "ten minste 15 min)",
                centers(
                    "14-25 29-47 54-73 90-121 130-133 142-160 166-182 187-197 202-220 238-248 "
                    "259-277 292-325 332-336 344-362 370-377",
                    11,
                ),
                122,
                30,
                weight=1.4,
            ),
        ],
        text="(ononderbroken ten minste 15 min)",
    )
    for drawing in drawings.values():
        drawing.category = "sound-signal"
    return drawings


# --- Writing the files ------------------------------------------------------------------------


def figures() -> dict[str, Drawing]:
    result = {}
    result.update({f"B3-{k}": v for k, v in _symbols().items()})
    result.update({f"B3-{k}": v for k, v in _scenes().items()})
    result.update({f"B6-{k}": v for k, v in _sound_signals().items()})
    result.update(bpr_boards.figures())
    result.update({f"B8-{k}": v for k, v in bpr_buoyage.figures().items()})
    return result


MEANINGS: dict[str, str] = {
    **bpr_boards.MEANINGS,
    **{f"B8-{k}": v for k, v in bpr_buoyage.MEANINGS.items()},
}
TITLES = {f"B8-{k}": v for k, v in bpr_buoyage.TITLES.items()}
"""Titles where the caption is missing, or is not a title."""


def _finish(data: dict, drawing: Drawing, meaning: str) -> None:
    data["semantics"] = {
        "meaning_nl": meaning,
        "category": drawing.category or "other",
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
    drawings = figures()
    sidecars = {}
    for annex in ("B3", "B4", "B6", "B8"):
        for file in project.images.glob(f"BPR-{annex}-*.json"):
            if len(file.stem.split("-")) == 3:
                sidecars[file.stem.removeprefix("BPR-")] = json.loads(file.read_bytes())
    if ONLY is None:
        for name in sorted(sidecars.keys() - drawings.keys()):
            print(f"no drawing for BPR-{name}")

    def write(name: str, data: dict, drawing: Drawing, meaning: str, part: str = "") -> None:
        if (project.images / f"{name}.svg").exists():
            print(f"skipped {name}: it exists")
            return
        _finish(data, drawing, meaning)
        code, caption = data["legal"]["official_id"], data["legal"]["caption_nl"] or meaning
        caption = TITLES.get(name.removeprefix("BPR-"), caption)
        title = f"{code}: {caption}" if code else caption
        file = project.images / f"{name}.json"
        file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        shown = f" Tekst: {drawing.text}." if drawing.text else ""
        svg = drawing.svg(title + part, meaning.rstrip(".") + "." + shown, colors)
        write_seed(project, parse_name(name, project.registry), svg)

    for short, data in sorted(sidecars.items(), key=lambda i: i[1]["legal"]["sequence"]):
        if short not in drawings or (ONLY is not None and short not in ONLY):
            continue
        name, drawing = f"BPR-{short}", drawings[short]
        meaning = MEANINGS.get(short) or _meaning(data["legal"]["caption_nl"] or "")
        source = project.root / data["source"]["sources_path"]
        names = [f"{name}-{i}" for i in range(1, len(drawing.parts) + 1)]
        for i, (part_name, part) in enumerate(zip(names, drawing.parts, strict=True), 1):
            copy = json.loads(json.dumps(data))
            copy["source"]["crop"] = _content_box(source, part.crop or (0, 0, 1, 1))
            if part.ignore:
                copy["source"]["ignore"] = part.ignore
            copy["commons"]["existing_files"] = []
            copy["relations"] = {"composite_parent": name, "composite_parts": []}
            write(part_name, copy, part, meaning, f" (deel {i} van {len(names)})")
        data["relations"]["composite_parts"] = names
        if drawing.box:
            x0, y0, x1, y1 = drawing.box
            size = data["source"]["pixel_size"]
            pad = 0 if drawing.bleeds else 4  # so that the outline is complete
            left, top = max(int(x0) - pad, 0), max(int(y0) - pad, 0)
            right = min(math.ceil(x1) + pad, size["width"])
            bottom = min(math.ceil(y1) + pad, size["height"])
            data["source"]["crop"] = box(left, top, right - left, bottom - top)
        else:
            data["source"]["crop"] = _content_box(source, drawing.crop or (0, 0, 1, 1))
        if drawing.ignore:
            data["source"]["ignore"] = drawing.ignore
        write(name, data, drawing, meaning)
