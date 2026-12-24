# SPDX-License-Identifier: MIT
"""screen.py - one image of the screen's memory out of several layers, for one 04 38 write and one restart.

04 38 always starts at address 0: writing the clock means writing the menus and the home picture again. So every
part gives its layer, and assemble() puts them over the backup of a GK600's screen. A layer is a region of the memory
map (gk600/hw/memmap.json) and its bytes, from the start of that region. What no layer covers comes from the backup."""

import collections

from ..hw import memmap
from .errors import CoreError

# data None: what the backup holds there, one page of it. Enough to take away what begins with a header (the clock)
Layer = collections.namedtuple("Layer", "region data")


def assemble(backup, layers):
    """The bytes to write from address 0, whole pages, up to the end of the last layer. backup: at least what no
    layer covers up to there (without a boot animation, the backup of the menus is enough)."""
    placed, end = {}, 0
    for region, data in layers:
        r = memmap.REGIONS.get(region)
        if r is None or r is memmap.GIF:
            raise CoreError("screen: no region called %r for a 04 38 write" % region, "bad_request")
        if region in placed:
            raise CoreError("screen: two layers want the region %s" % region, "check_failed")
        if data is not None and not 0 < len(data) <= r.size:
            raise CoreError("screen: %d bytes for the region %s, which holds %d" % (len(data), region, r.size), "check_failed")
        placed[region] = (r.start, data)
        end = max(end, memmap.page_end(r.start + (memmap.PAGE if data is None else len(data))))
    if not end or end > memmap.GIF.start:
        raise CoreError("screen: nothing to write, or too much of it", "check_failed")
    covered = [(start, start + len(data)) for start, data in placed.values() if data is not None]
    if len(backup) < end and not any(a <= len(backup) and b >= end for a, b in covered):
        raise CoreError("the backup of the screen stops before the end of what has to be written", "no_reference")
    out = bytearray(backup[:end]).ljust(end, b"\0")
    for start, data in placed.values():
        if data is not None:
            out[start:start + len(data)] = data
    return bytes(out)
