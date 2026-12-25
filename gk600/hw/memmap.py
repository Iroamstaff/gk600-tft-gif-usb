# SPDX-License-Identifier: MIT
"""memmap.py - the screen's flash memory (memmap.json): what sits where, and how much room it has.

The map is checked when it is loaded: regions in order, none over another, none past the end of the chip; icons inside
the menus, drawn inside the screen."""

import collections
import json
import os

# what the firmware draws over the home screen. at: the address of each of its pictures; x, y: where it goes
Icon = collections.namedtuple("Icon", "at w h x y")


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


def icons(data, menus):
    """The icons of a map, by name. Raises ValueError when one of them is not where an icon can be."""
    out, screen = {}, data["screen"]
    for i in data["icons"]:
        icon = Icon(tuple(int(a, 16) for a in i["at"]), *i["size"], *i["pos"])
        end = max(icon.at) + icon.w * icon.h * screen["bytes_per_pixel"]
        if i["id"] in out or min(icon.at) < menus.start or end > menus.end or not (
                0 <= icon.x and icon.x + icon.w <= screen["width"] and 0 <= icon.y and icon.y + icon.h <= screen["height"]):
            raise ValueError("memory map: icon %s there twice, or out of its place" % i["id"])
        out[i["id"]] = icon
    return out


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "memmap.json"), encoding="utf-8") as _f:
    DATA = json.load(_f)
REGIONS = load(DATA)
SIZE = int(DATA["size"], 16)                         # 16 MiB
PAGE = DATA["page"]
SCREEN_W, SCREEN_H = DATA["screen"]["width"], DATA["screen"]["height"]
FRAME = SCREEN_W * SCREEN_H * DATA["screen"]["bytes_per_pixel"]      # one full screen: 30 720 bytes
MENUS, HOME, CLOCK, BOOT, GIF = (REGIONS[n] for n in ("menus", "home", "clock", "boot", "gif"))
HOME_W, HOME_H = SCREEN_W, HOME.size // (SCREEN_W * DATA["screen"]["bytes_per_pixel"])       # 160 x 65: the top of the screen
ICONS = icons(DATA, MENUS)
HOME_ICONS = (min(min(i.at) for i in ICONS.values()),            # from the first one to the end of the last one
              max(max(i.at) + i.w * i.h * DATA["screen"]["bytes_per_pixel"] for i in ICONS.values()))
EFFECTS = int(DATA["effects"], 16)                   # a page of the menus, to show what they look like


def page_end(address):
    """The end of the page that holds the byte before `address` (writes are made of whole pages)."""
    return -(-address // PAGE) * PAGE
