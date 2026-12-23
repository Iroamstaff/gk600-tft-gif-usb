# SPDX-License-Identifier: MIT
"""memmap.py - the screen's flash memory (memmap.json): what sits where, and how much room it has.

The map is checked when it is loaded: regions in order, none over another, none past the end of the chip."""

import json
import os


class Region:
    def __init__(self, name, start, end, header=0, what=""):
        self.name, self.start, self.end, self.header, self.what = name, start, end, header, what

    @property
    def size(self):
        return self.end - self.start

    def __repr__(self):
        return "<%s 0x%06X-0x%06X>" % (self.name, self.start, self.end)


def load(data):
    """The regions of a map, by name. Raises ValueError when two of them overlap or one is out of the chip."""
    size, page = int(data["size"], 16), data["page"]
    regions, last = {}, None
    for r in data["regions"]:
        reg = Region(r["id"], int(r["start"], 16), int(r["end"], 16), r.get("header", 0), r.get("what", ""))
        if reg.name in regions or not 0 <= reg.start < reg.end <= size:
            raise ValueError("memory map: %r is out of the chip, empty or there twice" % reg)
        if last and reg.start < last.end:
            raise ValueError("memory map: %r starts inside %r" % (reg, last))
        regions[reg.name] = last = reg
    for name in ("boot", "gif"):                     # both are reached with whole pages
        if regions[name].start % page:
            raise ValueError("memory map: %r does not start on a page" % regions[name])
    return regions


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "memmap.json"), encoding="utf-8") as _f:
    DATA = json.load(_f)
REGIONS = load(DATA)
SIZE = int(DATA["size"], 16)                         # 16 MiB
PAGE = DATA["page"]
SCREEN_W, SCREEN_H = DATA["screen"]["width"], DATA["screen"]["height"]
FRAME = SCREEN_W * SCREEN_H * DATA["screen"]["bytes_per_pixel"]      # one full screen: 30 720 bytes
MENUS, HOME, CLOCK, BOOT, GIF = (REGIONS[n] for n in ("menus", "home", "clock", "boot", "gif"))
HOME_ICONS = (int(DATA["home_icons"]["start"], 16), int(DATA["home_icons"]["end"], 16))


def page_end(address):
    """The end of the page that holds the byte before `address` (writes are made of whole pages)."""
    return -(-address // PAGE) * PAGE
