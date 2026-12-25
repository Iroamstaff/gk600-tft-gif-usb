# SPDX-License-Identifier: MIT
"""screen.py - one image of the screen's memory out of several layers, for one 04 38 write and one restart.

04 38 always starts at address 0: writing the clock means writing the menus and the home picture again. So every
part gives its layer, whoever made it (a theme, a file of the user), and assemble() puts them over the backup of a
GK600's screen. A layer is a region of the memory map (gk600/hw/memmap.json) and its bytes, from the start of that
region. What no layer covers comes from the backup.

Two questions are answered from the same bytes, so that what the user checks is what the keyboard gets:
    origins()    where each region of the write comes from
    picture()    what the screen will show. It draws any image of this memory, the backup included"""

import collections

from ..hw import memmap
from . import pictures
from .errors import CoreError

# data None: what the backup holds there, one page of it. Enough to take away what begins with a header (the clock).
# source: who gives it, in whatever words the panel likes; origins() gives them back
Layer = collections.namedtuple("Layer", "region data source", defaults=(None,))
BACKUP = "backup"                                    # the source of what no layer covers

# the home screen as the firmware draws it when this is written: on its cable, no lock on
HOME_SCREEN = (("charge", 0), ("usb", 1), ("WIN", 0), ("lock", 0), ("A", 0), ("1", 0))


def assemble(backup, layers):
    """The bytes to write from address 0, whole pages, up to the end of the last layer. backup: at least what no
    layer covers up to there (without a boot animation, the backup of the menus is enough)."""
    placed, end = {}, 0
    for region, data, _ in layers:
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


def origins(image, layers):
    """{region: the source of its layer}, for everything a write of `image` goes over, in the order of the memory.
    BACKUP: no layer gives it, so what the keyboard had there is lost. A region that is not in it is not touched."""
    given = {region: source for region, data, source in layers if data is not None}
    return {name: given.get(name, BACKUP) for name, r in memmap.REGIONS.items() if r.start < len(image)}


# ---------------------------------------------------------------- what the keyboard will show
def picture(image, name):
    """A picture of the screen, from the bytes of its memory (what is about to be written, or the backup): "home", the
    home screen with its icons; "menus", a page of the menus; "boot", the last picture of the boot animation, the one that
    stays a second. None: these bytes do not go that far, or there is no animation in them."""
    if name == "boot":
        count = image[memmap.BOOT.start] if len(image) > memmap.BOOT.start else 0
        at = memmap.BOOT.start + memmap.BOOT.header + (count - 1) * memmap.FRAME
        return _blit(image, at) if count and at + memmap.FRAME <= memmap.BOOT.end else None
    if name == "menus":
        return _blit(image, memmap.EFFECTS)
    screen, home = _blit(image, 0), _blit(image, memmap.HOME.start, memmap.HOME_W, memmap.HOME_H)
    if screen is None or home is None:
        return None
    screen.paste(home, (0, 0))                       # plain blits, one over the other: the firmware mixes nothing
    for name, which in HOME_SCREEN:
        i = memmap.ICONS[name]
        screen.paste(_blit(image, i.at[which], i.w, i.h), (i.x, i.y))
    return screen


def _blit(image, at, w=memmap.SCREEN_W, h=memmap.SCREEN_H):
    data = image[at:at + w * h * 2]
    return pictures.image(data, w, h) if len(data) == w * h * 2 else None
