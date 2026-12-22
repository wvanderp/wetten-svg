"""Pictograms of the RVV signs (SPEC §6 step 4).

Every symbol is drawn once, in the coordinates of the sign where it is largest, and placed on the
other signs with `Symbol.at`. So the same vehicle has the same shape on every sign.
In the drawings ``@red`` stands for a palette color, as in `bpr_signs`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import strokefont as font


def n(value: float) -> str:
    """A coordinate, rounded to the 0.5 grid."""
    return font.number(round(value * 2) / 2)


def path(d: str, fill: str) -> str:
    """A filled path; the inner outlines are holes."""
    holes = ' fill-rule="evenodd"' if d.lower().count("m") > 1 else ""
    return f'<path d="{d}" fill="@{fill}"{holes}/>'


def line(d: str, color: str, width: float, extra: str = "") -> str:
    return f'<path d="{d}" fill="none" stroke="@{color}" stroke-width="{n(width)}"{extra}/>'


def circle(x: float, y: float, r: float, fill: str) -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="@{fill}"/>'


def ring(x: float, y: float, r: float, color: str, width: float) -> str:
    return (
        f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="none" '
        f'stroke="@{color}" stroke-width="{n(width)}"/>'
    )


def rect(x, y, w, h, fill: str, rx: float = 0) -> str:
    corner = f' rx="{n(rx)}"' if rx else ""
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"{corner} fill="@{fill}"/>'


def polygon(points: str, fill: str) -> str:
    return f'<polygon points="{points}" fill="@{fill}"/>'


def group(items: Iterable[str], transform: str) -> list[str]:
    return [f'<g transform="{transform}">', *(f"  {i}" for i in items), "</g>"]


@dataclass(frozen=True)
class Symbol:
    draw: Callable[[str, str], list[str]]
    """Makes the shapes from the color of the symbol and that of its background."""
    box: tuple[float, float, float]
    """Left, top and right side in the coordinates of `draw`."""

    def __call__(self, color: str, ground: str) -> list[str]:
        return self.draw(color, ground)

    def at(self, x, y, width, color: str, ground: str, turn: float = 0) -> list[str]:
        """The symbol with its top left corner at (x, y), `width` wide.

        With a `turn` in degrees, (x, y) is where the top left corner lands.
        """
        left, top, right = self.box
        scale = round(width / (right - left), 3)
        if turn:
            transform = f"translate({n(x)} {n(y)}) rotate({font.number(turn)}) "
            transform += f"scale({font.number(scale)}) translate({n(-left)} {n(-top)})"
        else:
            move = f"translate({n(x - left * scale)} {n(y - top * scale)})"
            transform = f"{move} scale({font.number(scale)})"
        return group(self.draw(color, ground), transform)


# --- Cars -------------------------------------------------------------------------------------

_CAR = (
    "M131 131.5Q166 126.5 200 126.5T269 131.5L285 175L298 185V229L284.5 242.5V272.5L282 275H261"
    "L258.5 272.5V242.5H141.5V272.5L139 275H118L115.5 272.5V242.5L102 229V185L115 175z"
)
_WINDSCREEN = "M138 142Q169 137 200 137T262 142L275 175.5Q238 172.5 200 172.5T125 175.5z"
_HEADLIGHTS = (
    "M112.5 190H145Q147 190 148 193L153 209Q153 214 150 214H115L112.5 211z"
    "M287.5 190H255Q253 190 252 193L247 209Q247 214 250 214H285L287.5 211z"
)
_REAR = "M111 192H117V218H111zM289 192H283V218H289zM174.5 210H225.5V219H174.5z"
car_front = Symbol(lambda c, g: [path(_CAR + _WINDSCREEN + _HEADLIGHTS, c)], (102, 126.5, 298))
car_rear = Symbol(lambda c, g: [path(_CAR + _WINDSCREEN + _REAR, c)], (102, 126.5, 298))


def _car_side(c: str, g: str) -> list[str]:
    return [
        path(
            "M57 473L138.5 458.5L175.5 423H271.5L305 456L348 465V504.5L321.5 509L316 514H92"
            "L87 510.5L57 506z"
            "M177.5 429.5H228V461L145 463zM236 429.5H268L296 458L236 460z",
            c,
        ),
        *(circle(x, 512.5, 29.5, g) for x in (116.5, 292)),
        *(circle(x, 512.5, 23.5, c) for x in (116.5, 292)),
    ]


car_side = Symbol(_car_side, (57, 423, 348))


# --- Lorries, buses and other vehicles -----------------------------------------------------------


def _truck(c: str, g: str) -> list[str]:
    return [
        path(
            "M138 146H320.5V234H78V225H82L79 200L94 161H130.5L136 205.5H138z"
            "M100 169L90 195H125L123 169z",
            c,
        ),
        circle(119.5, 237, 20.5, g),
        line("M236 237H274.5", g, 41, ' stroke-linecap="round"'),
        *(circle(x, 237, 17, c) for x in (119.5, 236, 274.5)),
    ]


truck = Symbol(_truck, (78, 146, 320.5))


def _delivery(c: str, g: str) -> list[str]:
    """The lorry with a tail lift of E7, with the man and his hand truck."""
    return [
        path(
            "M92 418H241.5V512H62L62.5 518H41.5V507H45L43 475L59.5 435H92z"
            "M61.5 441.5L51 469H92V441.5z",
            c,
        ),
        *(circle(x, 518, 24.5, g) for x in (87, 207)),
        *(circle(x, 518, 19, c) for x in (87, 207)),
        rect(248, 418, 31, 74.5, c),
        polygon("232,519 242,519 249,532 279,532 279,537.5 244,537.5 238,524 232,524", c),
        polygon("307.5,480 324.5,496 289,528 273,513", c),
        circle(300.5, 530.5, 7, c),
        circle(331, 457.5, 7.5, c),
        path(
            "M330 472Q331 467 337 467Q343 467 345.5 471L354 484.5L373 537.5H367L348 501L340 515"
            "L339 537.5H333L332 508L334 502L320 503V499.5L329 498.5z",
            c,
        ),
    ]


delivery = Symbol(_delivery, (41.5, 418, 373))


def _van(c: str, g: str) -> list[str]:
    """The delivery van on the plates below C22e."""
    return [
        path(
            "M4 53Q4 49 8 48L38 38L72 4Q75 1 80 1H206Q218 1 218 13V80Q218 91 208 91H4z"
            "M44 48L68 28Q71 26 76 26H83V46L79 50H44z",
            c,
        ),
        *(circle(x, 90, 20, g) for x in (43, 160)),
        *(circle(x, 90, 16, c) for x in (43, 160)),
    ]


van = Symbol(_van, (4, 1, 218))


def _camper(c: str, g: str) -> list[str]:
    return [
        path(
            "M106.5 381H246Q253 381 262.5 391H330Q336.5 391 336.5 397.5V502.5L310.5 514H61V504.5"
            "H66.5V482Q66.5 478 70 477L101 464L128.5 428.5H155V421H89Q79 421 79 410Q79 403 85 398z"
            "M115 389.5H151Q155 389.5 155 393.5V405.5Q155 409.5 151 409.5H115Q111 409.5 111 405.5"
            "V393.5Q111 389.5 115 389.5z"
            "M132 436H151Q155 436 155 440V460Q155 464 151 464H114z"
            "M183 421H216Q220 421 220 425V501.5Q220 505.5 216 505.5H183Q179 505.5 179 501.5V425"
            "Q179 421 183 421z"
            "M248 421H306Q310 421 310 425V449Q310 453 306 453H248Q244 453 244 449V425"
            "Q244 421 248 421z",
            c,
        ),
        *(circle(x, 514, 26, g) for x in (125, 264)),
        *(circle(x, 514, 21, c) for x in (125, 264)),
    ]


camper = Symbol(_camper, (61, 381, 336.5))


def _bus(c: str, g: str) -> list[str]:
    windows = "".join(
        f"M{n(x)} 160H{n(x + w)}V193.5H{n(x)}z"
        for x, w in ((124, 34), (164.5, 36), (207, 37.5), (250.5, 29.5))
    )
    return [
        path(
            "M86.5 151H312.5L314 157L310.5 160L315 194V227L318 231.5L315 234.5L273 238.5H80V231.5"
            "L82.5 230.5V203.5L76.5 191L88.5 160L86 155.5z"
            f"M95.5 164.5L83 190V198H116V164.5z{windows}M288.5 160V193.5H307L302 160z",
            c,
        ),
        *(circle(x, 240, 20.5, g) for x in (133, 253)),
        *(circle(x, 240, 17.5, c) for x in (133, 253)),
    ]


bus = Symbol(_bus, (76.5, 151, 318))


def _tram(c: str, g: str) -> list[str]:
    windows = "".join(
        f"M{n(x)} 182H{n(x + 36.5)}V212H{n(x)}z" for x in (99.5, 140.5, 181.5, 222.5, 263.5)
    )
    bogies = "".join(
        f"M{n(x)} 247.5H{n(x + 59)}A10.5 10.5 0 0 1 {n(x + 39)} 251H{n(x + 20)}"
        f"A10.5 10.5 0 0 1 {n(x)} 247.5z"
        for x in (94.5, 246.5)
    )
    return [
        line("M109.5 150L152 123L194.5 150L152 177z", c, 5),
        path(
            "M74.5 177H325.5L338 212V247.5H62V212z"
            f"M78.5 182L68 212H95V182z{windows}M305 182V212H332L321.5 182z",
            c,
        ),
        *(rect(x, 240.5, 75, 12, g, 3) for x in (86.5, 238.5)),
        path(bogies, c).replace(' fill-rule="evenodd"', ""),
    ]


tram = Symbol(_tram, (62, 120, 338))


def _tractor(c: str, g: str) -> list[str]:
    return [
        path(
            "M97.5 187L100 184.5H182L194 131L192.5 119.5H273V173.5L290.5 193.5L285.5 199L248 240"
            "V246H128V236H97.5z"
            "M201.5 131L190 184.5H204.5L212 173.5H261V131z",
            c,
        ),
        circle(248.5, 235.5, 51.5, g),
        ring(248.5, 235.5, 36.5, c, 19),
        circle(248.5, 235.5, 20.5, c),
        circle(128, 257, 29, g),
        ring(128, 257, 18, c, 13.5),
    ]


tractor = Symbol(_tractor, (97.5, 119.5, 294.5))


def _trailer(c: str, g: str) -> list[str]:
    return [
        rect(109, 148, 182.5, 99.5, c),
        rect(72.5, 245, 40, 2.5, c),
        circle(199, 247.5, 26, g),
        circle(199, 247.5, 24, c),
    ]


trailer = Symbol(_trailer, (72.5, 148, 291.5))


def _axle(c: str, g: str) -> list[str]:
    return [
        *(rect(x, 234, 27.5, 63.5, c, 4) for x in (96, 272.5)),
        polygon("120,257.5 198,254 276,257.5 276,273 120,273", c),
        circle(198, 263, 21, c),
    ]


axle = Symbol(_axle, (96, 234, 300))


# --- Two-wheelers ------------------------------------------------------------------------------


def _motorcycle(c: str, g: str) -> list[str]:
    return [
        *(ring(x, 239, 33.5, c, 15) for x in (128.5, 272.5)),
        path(
            "M167.5 102C169 87 177 80.5 187 80.5C199 80.5 207 90 207 100C207 106 206 109 204 112.5"
            "C195 113 190 116 183 122.5H167.5V111H181V102z",
            c,
        ),
        path(
            "M143.5 170L186 124Q193 117 201 117Q210 117 215 123L246 165Q252 173 252 182"
            "Q251 199 240 199H195.5L225 234L218 247L172 200Q164 186 177 182L210.5 173L187 148.5"
            "L151.5 179z",
            c,
        ),
    ]


motorcycle = Symbol(_motorcycle, (87.5, 80.5, 313.5))


def _moped(c: str, g: str) -> list[str]:
    return [
        *(ring(x, 223, 35.5, c, 14) for x in (126.5, 276)),
        polygon("109.5,172.5 129,172.5 129,180 142,180 138,192 114,186", c),
        line("M190 129.5H171Q163 129.5 160 137L126.5 222.5", c, 14.5),
        circle(126.5, 222.5, 7, c),
        path(
            "M162 153.5H189L202 175.5L193.5 204L201.5 216H276a7 7 0 0 1 0 14H198"
            "Q192 230 188 222.5L154 170z",
            c,
        ),
        path(
            "M229 159Q229 154 234 154H306L307 170.5L272 173Q260 174 254 179Q247 186 240 182"
            "Q238 181 229 159z",
            c,
        ),
    ]


moped = Symbol(_moped, (84, 122, 318.5))


def _bicycle(c: str, g: str) -> list[str]:
    round_join = ' stroke-linejoin="round"'
    return [
        *(ring(x, 222, 40.5, c, 11) for x in (130, 274)),
        line("M189.5 125.5H171Q166 125.5 164 131L130.5 222.5", c, 11),
        circle(130.5, 222.5, 5.5, c),
        line("M159 153H242M160 157L206 222H273.5L243.5 153L249.5 138", c, 11, round_join),
        line("M210 219L240 156", c, 11),
        path("M226 131H264.5V140H226Q221 140 221 135.5T226 131z", c),
    ]


bicycle = Symbol(_bicycle, (84, 120, 320))


# --- People and animals ------------------------------------------------------------------------


def _pedestrian(c: str, g: str) -> list[str]:
    return [
        circle(197.5, 89, 20.5, c),
        path(
            "M191 113H206Q210 113 213 116L247 151.5L250.5 196.5H241L233.5 160L223.5 152.5V189.5"
            "L237 254.5L266 313L255.5 322.5L218 268L204 226.5H201L160.5 324H146L182 193L177.5 152.5"
            "L131 187.5L123.5 180L184 116Q187 113 191 113z",
            c,
        ),
    ]


pedestrian = Symbol(_pedestrian, (123.5, 68.5, 266))


def _parent_and_child(c: str, g: str) -> list[str]:
    """The adult and the child who walk hand in hand on G7."""
    return [
        circle(163.5, 77, 21, c),
        path(
            "M148.5 102.5H178Q188 102.5 192 109L230 185L221.5 188.5L187 138L186 189L211 329.5H198.5"
            "L162 220L126.5 329.5H113.5L139 186L138 138L116.5 196L105.5 193L126 119.5"
            "Q131 102.5 148.5 102.5z",
            c,
        ),
        circle(273, 188, 15, c),
        path(
            "M247.5 205H278L317 245.5L311.5 251.5L286.5 230.5L282 250.5L310 319L300.5 322.5"
            "L271.5 274.5L251 329.5H240.5L256 250.5L255 221L240.5 217.5L224 193L231.5 188.5z",
            c,
        ),
    ]


parent_and_child = Symbol(_parent_and_child, (105.5, 56, 317))


def _children(c: str, g: str) -> list[str]:
    return [
        circle(157, 196, 10.5, c),
        path(
            "M157 209H166L179 217L191.5 228.5L186.5 234L175.5 224H173.5L175 236L182 264.5L202.5 271"
            "V280.5L174 271L167.5 258L155 295.5H148.5L155.5 242L151.5 228.5L137 243.5L132.5 239.5z",
            c,
        ),
        circle(215, 165.5, 11, c),
        path(
            "M217.5 179Q223.5 176.5 229 179.5L250.5 193.5L257.5 216L253 217.5L245.5 200L238.5 197"
            "L242 215L257.5 250L286.5 271L282.5 276L249.5 258L235 237L224.5 295.5L218.5 297L221 224"
            "L214 203L194 224.5L189.5 221.5L213 183z",
            c,
        ),
    ]


children = Symbol(_children, (132.5, 154.5, 286.5))


def _horse(c: str, g: str) -> list[str]:
    return [
        circle(200, 74, 14.5, c),
        path(
            "M67.5 108H109.5Q116 108 124 113L171.5 156L196.5 148L193 126L188.5 132L163.5 141.5"
            "L160.5 135L182 121.5L190.5 98Q194 91.5 201 91.5Q215 91.5 219 102.5L227 150L225 158.5"
            "Q260 149 284 158.5Q306 149 326 159Q338 167 338 186.5Q340 210 351.5 223.5"
            "Q344 229.5 337 229.5Q320 229 318 212Q319 199 316 186.5Q311 167 289 162"
            "Q305 175 304 195Q293 214 298.5 226L307.5 246Q306 275 323.5 296V312L305 298"
            "Q307 255 273.5 238V260Q265 275 265 298L252.5 306.5L248.5 318H233L235 309.5"
            "Q258 292 257.5 254Q255 232 242 219.5Q205 241 160.5 228.5Q163 275 177.5 301L173.5 318"
            "H158L165 303Q155 262 134.5 238Q90 256 90.5 287L93.5 303L84 312.5L76.5 286.5"
            "Q88 252 121 216L118 186.5L101 151.5L89 169.5Q87 178.5 79 178.5Q69 178 69 169.5V140"
            "L66 133L72.5 115z",
            c,
        ),
    ]


horse = Symbol(_horse, (66, 59.5, 351.5))


def _wheelchair(c: str, g: str) -> list[str]:
    return [
        circle(179, 376, 19, c),
        line("M173 391V467H237L268 530L293 518.5M180 436.5H226", c, 15),
        line("M159.5 442A56 56 0 1 0 240 508", c, 15.5),
    ]


wheelchair = Symbol(_wheelchair, (123.5, 357, 296))


def _exit_runner(c: str, g: str) -> list[str]:
    """The figure that runs to the left on L19."""
    return [
        circle(28, 7, 6.5, c),
        path(
            "M5 11H22Q27 11 30 14L38 22L46 18L49 22L38 29L34 26L31 35L42 43H54V48H40L27 41L18 52H8"
            "V47H15L22 33L21 18H5z",
            c,
        ),
    ]


exit_runner = Symbol(_exit_runner, (5, 0.5, 54))


# --- Symbols of one sign, or of a few ------------------------------------------------------------


def _deer(c: str, g: str) -> list[str]:
    antlers = (
        "M192.5 165C205 163 212 151 212 139C212 131 208.5 125 203.5 120.5"
        "M192.5 165C182 165 173 163 168 158.5M187 153.5C194 156 202 155 204 151"
        "M185.5 133C193 135 199 143 199.5 153M200 132.5C204 135 206 142 205.5 149"
    )
    return [
        line(antlers, c, 2.5),
        path(
            "M160 177Q168 171 175 169L177 164H193.5V169.5L189 173L192 177L199.5 200.5"
            "Q202 210 206.5 210Q222 209 232.5 212.5L255.5 223H263.5V226L258 227.5Q258 237 261 241"
            "Q263 249 268 250L277 252L280 281Q286 285 286 292.5L276.5 287.5L274.5 275.5"
            "Q270 260 266 257Q253 258 245 253L229 237.5H206.5L197.5 232H189L172.5 223H167.5"
            "L171.5 239.5H175L179.5 246.5H171.5L159.5 222V217Q172 217 177 212.5V197"
            "Q177 184 171 184H163z",
            c,
        ),
    ]


deer = Symbol(_deer, (159.5, 119, 286))


def _cow(c: str, g: str) -> list[str]:
    return [
        path(
            "M140.5 221L150 207L148 203H157.5L163 206.5L179.5 211.5H256Q258.5 211.5 258.5 214V256"
            "L261 263L259 264.5L255.5 259.5V223.5H254L253.5 284.5H246.5L250 277L251 265L246 258"
            "Q237 258 236 256L231.5 250H197.5L193.5 255L192 284.5H186L189 279L188.5 265L186 253.5"
            "Q178 251 176 245L171.5 236L156.5 224.5L150 223.5L144 226z",
            c,
        ),
    ]


cow = Symbol(_cow, (140.5, 203, 261))


def _plane(c: str, g: str) -> list[str]:
    return [
        path(
            "M124 227.5Q127 219.5 137.5 219.5L175.5 218L209 164H221L209 190V218.5L245 221"
            "L255.5 203.5"
            "H261V226L266 227.5L261 229V251.5H255.5L245 234L209 236.5V265L221 291H209L175.5 237"
            "L137.5 235.5Q127 235.5 124 227.5z",
            c,
        ),
    ]


plane = Symbol(_plane, (124, 164, 266))


def _locomotive(c: str, g: str) -> list[str]:
    smoke = (
        (153, 211, 7), (160, 199, 8.5), (178, 205, 9.5), (186, 180.5, 23), (203.5, 162.5, 11.5),
        (194, 192, 14), (223, 175.5, 18),
    )  # fmt: skip
    return [
        *(circle(*puff, c) for puff in smoke),
        rect(144, 222.5, 12.5, 14, c),
        circle(190, 234, 5.5, c),
        circle(213, 233, 6, c),
        path(
            "M135 234H227V227.5H265.5V234.5H262.5V268.5H265.5V277.5H239.5V269.5H150.5V278.5H135V270"
            "H137V260L135 250z",
            c,
        ),
        *(circle(x, 281, 9.5, c) for x in (161.5, 184, 206.5, 229)),
    ]


locomotive = Symbol(_locomotive, (135, 151, 265.5))


def _worker(c: str, g: str) -> list[str]:
    return [
        circle(205.5, 168, 11.5, c),
        path(
            "M146.5 205L163 180Q165 177.5 170 177L191.5 176Q202 178 203.5 189V231.5L193 226.5"
            "L190 228L196.5 249L194.5 288H187L184 251L172 235L141 288H132L160.5 212L159 208.5z"
            "M160 206L174 190.5H166L156 204zM184 221L194 224V209.5z",
            c,
        ),
        line("M148 205.5L227.5 247", c, 2.5),
        path(
            "M196.5 288L209 264Q212 258 218 257.5Q222 256 226 250L238.5 231Q245.5 222 253 230.5"
            "L300 288z",
            c,
        ),
    ]


worker = Symbol(_worker, (132, 156.5, 300))


def _windsock(c: str, g: str) -> list[str]:
    return [
        rect(133.5, 217, 8, 80, c),
        line("M141 218L191 206L282 246M141 220L167.5 259.5L271 285.5", c, 2),
        path(
            "M191 205L208 213.5Q182 230 186.5 264.5L167 259.5Q160 228 191 205z"
            "M225.5 221L243.5 229Q222 242 225.5 274.5L208 270Q203 236 225.5 221z"
            "M261 236L283 246Q256 255 268.5 286L245 280Q240 247 261 236z",
            c,
        ).replace(' fill-rule="evenodd"', ""),
        '<g transform="rotate(16 276.5 266)">'
        f'<ellipse cx="276.5" cy="266" rx="13.5" ry="20" fill="@{g}" stroke="@{c}" '
        'stroke-width="2"/></g>',
    ]


windsock = Symbol(_windsock, (133.5, 205, 291))


def _snowflake(c: str, g: str) -> list[str]:
    """Six equal arms around (201, 225.5); each has two side branches and pointed ends."""
    arm = (
        "M0-7.5H36L49-26.5L60-25.5L62-18L55-7.5H67.5L73 0"
        "L67.5 7.5H55L62 18L60 25.5L49 26.5L36 7.5H0z"
    )
    turned = [i for a in range(0, 360, 60) for i in group([path(arm, c)], f"rotate({a})")]
    return group(turned, "translate(201 225.5)")


snowflake = Symbol(_snowflake, (128, 163, 274))


def _skid_marks(c: str, g: str) -> list[str]:
    return [
        path(
            "M100 295.5Q118 268 170 268H205Q225 268 228 257Q227 247 214 238.5L221 240"
            "Q234 250 234 258Q234 275 205 276H172Q125 278 119 295.5z",
            c,
        ),
        path(
            "M157 219Q139 222 139 229.5Q141 239 157 243L222 257.5Q262 262 272 295.5H290"
            "Q280 268 250 258L230 252L172 239Q153 234 153 228.5Q153 224 165 221z",
            c,
        ),
    ]


skid_marks = Symbol(_skid_marks, (100, 219, 290))


def _handset(c: str, g: str) -> list[str]:
    return [
        path(
            "M95 131.5Q95 116 110 97Q119 87 133 89Q168 97 200 121Q264 163 292.5 226Q308 252 308 265"
            "Q307 280 296 290Q284 302 271.5 302Q260 302 253 291L229 250Q225 240 230 232L244 224"
            "Q254 215 247 208L198.5 165Q192 150 185 149Q177 148 172 157Q164 169 153 168L107 144"
            "Q95 140 95 131.5z",
            c,
        ),
    ]


handset = Symbol(_handset, (95, 89, 308))


def _extinguisher(c: str, g: str) -> list[str]:
    return [
        path(
            "M157.5 334.5V122Q157.5 107 172 105L195.5 102V88C172 90 150 104 146.5 129H134V94"
            "C150 74 172 66 196 64Q197 59.5 206 59.5T216 64C232 66 241 70 241 77S232 88 216 88V102"
            "L236 105Q250 107 250 122V334.5z",
            c,
        ),
    ]


extinguisher = Symbol(_extinguisher, (134, 59.5, 250))


def _factory(c: str, g: str) -> list[str]:
    return [
        path(
            "M117 78V66L125 61V65L133 61V42.5H137V60L141 62L144 60.5V47H147.5V59L152 62V78z"
            "M121 68V75H127V68zM131.5 68V75H138V68zM143 68V75H149.5V68z",
            c,
        ),
        line("M134.5 44Q145 42 153 38.5M145.5 48.5Q149 45 153 44", c, 2),
    ]


factory = Symbol(_factory, (117, 37.5, 153.5))


def _tree(c: str, g: str) -> list[str]:
    """The tree and tent for a recreation area."""
    return [
        '<ellipse cx="38" cy="334" rx="7.5" ry="9" fill="@' + c + '"/>',
        rect(36.5, 342, 3.5, 12, c),
        line("M42 354L47.5 343L53 354M50 349.5Q55 345 61 354H40", c, 2),
    ]


tree = Symbol(_tree, (30.5, 325, 61.5))


def _cutlery(c: str, g: str) -> list[str]:
    return [
        line("M213 186L265 252M271 173L207 252", c, 4),
        line("M255 239.5L265 252M219 237L207 252", c, 9, ' stroke-linecap="round"'),
        *group(
            [f'<ellipse cx="212" cy="184" rx="11" ry="17" fill="@{c}"/>'], "rotate(-38 212 184)"
        ),
        line("M259 186L271 171M264 191L279 178M256.5 183L267 169M262 189L275 174.5", c, 2),
        line("M255 193L262 184", c, 11),
    ]


cutlery = Symbol(_cutlery, (198, 168, 280))


def _fuel_pump(c: str, g: str) -> list[str]:
    return [
        rect(378, 168.5, 27, 87, c, 3),
        rect(383, 179, 17, 6, g),
        rect(383, 187, 17, 6, g),
        rect(405, 180, 5, 76, c),
        rect(357, 255, 67, 3.5, c),
        line("M379 199L368 193C356 200 352 225 354 243C356 255 367 256 368 243L373 199", c, 2.5),
        polygon("362,190 371,188 374,200 366,202", c),
    ]


fuel_pump = Symbol(_fuel_pump, (352, 168.5, 424))


def _tunnel(c: str, g: str) -> list[str]:
    """A round tunnel in a stone portal."""
    joints = (
        "M97 173L139 184M97 195H139M97 220H139M97 246H139M111 137L146 169M134 112L161 153"
        "M165 107L182 144M200 107V142M232 107L217 144M264 112L238 153M287 137L252 169"
        "M301 173L259 184M301 195H259M301 220H259M301 246H259"
    )
    return [
        path("M91 280V159L148 105H248L305 159V280z", c),
        path("M97 274V161L150 111H246L299 161V274z", g),
        line(joints, c, 6),
        path("M133 280V197C133 160 160 141 197 141S261 160 261 197V280z", c),
    ]


tunnel = Symbol(_tunnel, (91, 105, 305))


def _smoke(c: str, g: str) -> list[str]:
    big = (
        "M234 151A9 9 0 0 1 237 133A9 9 0 0 1 252 126A10 10 0 0 1 270 122A13 13 0 0 1 292 124"
        "A10 10 0 0 1 307 134A8 8 0 0 1 309 153A9 9 0 0 1 298 164A15 15 0 0 1 275 165"
        "A12 12 0 0 1 254 164A10 10 0 0 1 240 158A6 6 0 0 1 234 151z"
    )
    middle = (
        "M255 213A7 7 0 0 1 256 197A6 6 0 0 1 266 192A8 8 0 0 1 283 193A7 7 0 0 1 298 196"
        "A8 8 0 0 1 297 216A9 9 0 0 1 285 220A9 9 0 0 1 270 219A9 9 0 0 1 255 213z"
    )
    small = (
        "M248 253A5 5 0 0 1 248 243A8 8 0 0 1 263 239A6 6 0 0 1 270 248A5 5 0 0 1 267 256"
        "A7 7 0 0 1 256 256A6 6 0 0 1 248 253z"
    )
    return [path(d, c) for d in (big, middle, small)]


smoke = Symbol(_smoke, (230, 116, 316))
