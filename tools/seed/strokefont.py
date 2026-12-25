"""Lettering for the seeders: single-stroke glyphs, so that no font is needed (SPEC §5.3).

A glyph is ``(width, path)`` in glyph units: the baseline is y=0, capitals are 14 high, the
x-height is 10, and the path is the center line of a stroke 2 wide (but see `FILLED`).
Uppercase path commands are absolute, so that a glyph can be moved sideways.
"""

from __future__ import annotations

import re

CAP_HEIGHT = 14

GLYPHS = {
    "0": (11, "M1-7a4.5 6 0 1 0 9 0a4.5 6 0 1 0-9 0z"),
    "1": (5, "M0.5-10.5L4-12.5V0"),
    "2": (10, "M1-10C1.5-12 3-12.5 4.5-12.5C7.5-12.5 8.5-11 8.5-9.5C8.5-7 4-4.5 1.5-1H10"),
    "3": (9, "M1-10a3.5 3 0 1 1 3.5 3a3.5 3 0 1 1-3.5 3"),
    "4": (10, "M7 0V-13L1.5-4H10"),
    "5": (9.5, "M8.5-13H2.5V-8H5a3.5 3.5 0 0 1 0 7H1"),
    "6": (10, "M7.5-13C3.5-11 1-8.5 1-5a4 4 0 1 0 8 0a4 4 0 1 0-8 0"),
    "7": (9.5, "M0-14H9.5V-12L3.5 0H0.5L6.5-12H0z"),
    "8": (10, "M5-7.5a3 3 0 1 0 0-5.5a3 3 0 1 0 0 5.5a4 3 0 1 0 0 6.5a4 3 0 1 0 0-6.5z"),
    "9": (10, "M2.5-1C6.5-3 9-5.5 9-9a4 4 0 1 0-8 0a4 4 0 1 0 8 0"),
    ",": (2.5, "M1.5-2L0.5 2"),
    "+": (8, "M0-6H8M4-10V-2"),
    "-": (5, "M0-5H5"),
    "~": (9, "M0-5.5c1.5-2.5 3-2.5 4.5-1s3 1.5 4.5-1"),
    "*": (9, "M4.5-13.5V-5.5M1-11.5L8-7.5M8-11.5L1-7.5"),
    "°": (6, "M1-11a2 2 0 1 0 4 0a2 2 0 1 0-4 0z"),
    "'": (2, "M1-14V-10"),
    "/": (5.5, "M0.5 1L5-15"),
    ".": (2, "M0-1H2"),
    "(": (4, "M3.5-15C0.5-10 0.5-3 3.5 2"),
    ")": (4, "M0.5-15C3.5-10 3.5-3 0.5 2"),
    "A": (12, "M0 0L5-14H7L12 0H9.5L8.5-3H3.5L2.5 0zM4-5H8L6-11z"),
    "B": (9.5, "M1-7H5.5a3 3 0 0 0 0-6H1V-1H5.5a3 3 0 0 0 0-6"),
    "C": (11.5, "M10.5-10.5C9.5-12 8-13 6.5-13a5.5 6 0 0 0 0 12C8-1 9.5-2 10.5-3.5"),
    "D": (11, "M1-13V-1H4.5a5.5 6 0 0 0 0-12z"),
    "E": (8, "M8-13H1V-1H8M1-7H7"),
    "F": (8, "M8-13H1V0M1-7H7"),
    "G": (12.5, "M11-10.5C10-12 8.5-13 6.5-13a5.5 6 0 0 0 0 12C9-1 11-2.5 11.5-6.5H7"),
    "H": (11, "M1 0V-14M10 0V-14M1-7H10"),
    "I": (2, "M1 0V-14"),
    "J": (7, "M6-14V-4C6-0.5 2-0.5 0.5-3"),
    "K": (10.5, "M1 0V-14M9.5-14L1.5-6M4.5-8.5L9.5 0"),
    "L": (8, "M1-14V-1H8"),
    "M": (13, "M0 0V-14H2.5L6.5-6L10.5-14H13V0H11V-10L7-2.5H6L2-10V0z"),
    "N": (11, "M0 0V-14H2.5L9-4V-14H11V0H8.5L2-10V0z"),
    "O": (14, "M1-7a6 6 0 1 0 12 0a6 6 0 1 0-12 0z"),
    "P": (9.5, "M1 0V-13H5a3.5 3.5 0 0 1 0 7H1"),
    "Q": (14, "M1-7a6 6 0 1 0 12 0a6 6 0 1 0-12 0zM8.5-4.5L13 0"),
    "R": (9.5, "M1 0V-13H5.5a3 3 0 0 1 0 6H1M5-7L8.5 0"),
    "S": (
        9.5,
        "M8-11.5C7-12.5 6-13 4.5-13C2.5-13 1-12 1-10C1-6 8.5-8 8.5-4"
        "C8.5-2 7-1 4.5-1C3-1 2-1.5 0.5-2.5",
    ),
    "T": (10, "M0-13H10M5-13V0"),
    "U": (11, "M1-14V-5a4.5 4 0 0 0 9 0V-14"),
    "V": (12, "M0-14H2.5L6-3.5L9.5-14H12L7 0H5z"),
    "W": (17, "M0-14H2.5L5-4L7.5-14H9.5L12-4L14.5-14H17L13 0H11L8.5-10L6 0H4z"),
    "Y": (11, "M1-14L5.5-7L10-14M5.5-7V0"),
    "Z": (9.5, "M0.5-14H9.5V-12L3.5-2H9.5V0H0V-2L6.5-12H0.5z"),
    "a": (8.5, "M2-9H4.5a3 3 0 0 1 3 3V0M7.5-6H3.5a2.5 2.5 0 0 0 0 5H4.5a3 3 0 0 0 3-3"),
    "b": (10, "M1 0V-14M1-5a4 4 0 1 0 8 0a4 4 0 1 0-8 0"),
    "c": (9, "M8.5-7.5a4 4 0 1 0 0 5"),
    "d": (10, "M9 0V-14M9-5a4 4 0 1 0-8 0a4 4 0 1 0 8 0"),
    "e": (10, "M1-5H9a4 4 0 1 0-1 2.5"),
    "f": (6, "M2.5 0V-10.5a2.5 2.5 0 0 1 2.5-2.5H6M0-9H6"),
    "g": (10, "M9-10V0a3.5 3.5 0 0 1-3.5 3.5H2M9-5a4 4 0 1 0-8 0a4 4 0 1 0 8 0"),
    "h": (9, "M1 0V-14M1-5.5a3.5 3.5 0 0 1 7 0V0"),
    "i": (2, "M1 0V-10M1-14V-12"),
    "j": (3.5, "M2.5-10V1.5a2 2 0 0 1-2 2H0M2.5-14V-12"),
    "k": (8.5, "M1 0V-14M7.5-10L1.5-4.5M3.5-6.5L7.5 0"),
    "l": (2, "M1 0V-14"),
    "m": (14, "M1 0V-10M1-6a3 3 0 0 1 6 0V0M7-6a3 3 0 0 1 6 0V0"),
    "n": (9, "M1 0V-10M1-5.5a3.5 3.5 0 0 1 7 0V0"),
    "o": (10, "M1-5a4 4 0 1 0 8 0a4 4 0 1 0-8 0z"),
    "p": (10, "M1 4V-10M1-5a4 4 0 1 0 8 0a4 4 0 1 0-8 0"),
    "r": (6, "M1 0V-10M1-5.5a3.5 3.5 0 0 1 3.5-3.5H6"),
    "s": (8, "M7-9H3a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H0.5"),
    "t": (6.5, "M2.5-13V-3.5a2.5 2.5 0 0 0 2.5 2.5H6.5M0-9H6.5"),
    "u": (9, "M1-10V-4.5a3.5 3.5 0 0 0 7 0M8-10V0"),
    "v": (9, "M0-10H2.5L4.5-3L6.5-10H9L5.5 0H3.5z"),
    "w": (14, "M0-10H2.5L4-3.5L6-10H8L10-3.5L11.5-10H14L11 0H9L7-6.5L5 0H3z"),
    "x": (9, "M0 0L3.5-5L0-10H2.5L4.5-7L6.5-10H9L5.5-5L9 0H6.5L4.5-3L2.5 0z"),
    "z": (8, "M0.5-10H7.5V-8.5L3-2H7.5V0H0V-1.5L4.5-8H0.5z"),
}
SPACE = 4
BEVELED = set("4")
"""Glyphs with a sharp corner that would stick out with a mitered join."""
FILLED = set("7AMNVWZvwxz")
"""Diagonal glyphs, given as an outline so that their ends are flat."""

_TOKEN = re.compile(r"[A-Za-z]|-?[0-9]*\.?[0-9]+")
_ABSOLUTE_X = {"M": (0,), "L": (0,), "H": (0,), "V": (), "C": (0, 2, 4)}
_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6}


def number(value: float) -> str:
    """A coordinate without trailing zeros."""
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _shift(path: str, dx: float) -> str:
    """Move the absolute commands of `path` sideways by `dx`."""
    out, command, index = [], "", 0
    for token in _TOKEN.findall(path):
        if token.isalpha():
            command, index = token, 0
            out.append(token)
            continue
        if command in _ABSOLUTE_X and index % _ARITY[command] in _ABSOLUTE_X[command]:
            token = number(float(token) + dx)
        separator = "" if out[-1].isalpha() or token.startswith("-") else " "
        out.append(separator + token)
        index += 1
    return "".join(out)


def measure(text: str, tracking: float) -> float:
    """Width in glyph units."""
    widths = [SPACE if c == " " else GLYPHS[c][0] for c in text]
    return sum(widths) + tracking * (len(text) - 1)


def paths(text: str, tracking: float, color: str) -> list[str]:
    """One <path> per letter."""
    x, result = 0.0, []
    for character in text:
        if character == " ":
            x += SPACE + tracking
            continue
        width, path = GLYPHS[character]
        join = ' stroke-linejoin="bevel"' if character in BEVELED else ""
        paint = f' fill="{color}" stroke="none"' if character in FILLED else ""
        # On the 0.5 grid, also if the tracking is not.
        shifted = _shift(path, round(x * 2) / 2)
        result.append(f'<path d="{shifted}"{join}{paint}/>')
        x += width + tracking
    return result
