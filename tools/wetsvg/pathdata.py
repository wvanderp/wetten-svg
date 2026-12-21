"""A tokenizer for SVG path data, just enough to lint coordinates."""

from __future__ import annotations

import re
from collections.abc import Iterator

NUMBER = r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"

_SEPARATOR = re.compile(r"[\s,]*")
_COMMAND = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")
_NUMBER = re.compile(NUMBER)
_FLAG = re.compile(r"[01]")
_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_ARC_NON_COORDINATES = (2, 3, 4)  # x-axis-rotation, large-arc-flag, sweep-flag


def path_coordinates(data: str) -> Iterator[str]:
    """Yield every coordinate and radius in `data`; raise ValueError if it is malformed.

    Arc flags may be written without separators (``a5 5 0 01 5 5``), so they need their own
    pattern. Relative coordinates are yielded as written: if they are all on the grid, so
    are the absolute positions.
    """
    pos = _SEPARATOR.match(data).end()
    while pos < len(data):
        command = _COMMAND.match(data, pos)
        if not command:
            raise ValueError(f"expected a command at {data[pos : pos + 10]!r}")
        letter = command[0].upper()
        pos = _SEPARATOR.match(data, command.end()).end()
        arity = _ARITY[letter]
        first = True
        while arity and (first or _NUMBER.match(data, pos)):
            first = False
            for index in range(arity):
                is_flag = letter == "A" and index in (3, 4)
                token = (_FLAG if is_flag else _NUMBER).match(data, pos)
                if not token:
                    raise ValueError(f"{command[0]} needs {arity} numbers per segment")
                if letter != "A" or index not in _ARC_NON_COORDINATES:
                    yield token[0]
                pos = _SEPARATOR.match(data, token.end()).end()
