"""An example location parser for a law made of chapters."""

import re

from wetsvg.locations import LocationParser


class ChapterParser(LocationParser):
    loc_pattern = re.compile(r"H[1-9][0-9]*")
