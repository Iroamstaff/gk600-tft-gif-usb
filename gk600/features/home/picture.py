# SPDX-License-Identifier: MIT
"""picture.py - the user's picture as the home screen shows it: 160 x 65, RGB565 little-endian, the top of the screen.

Below it the screen shows the background of the menus, with the icons (31 rows). The firmware draws the battery over the
picture, 25 x 13 at (131, 10): see memmap.json.

A picture of exactly that size is used as it is, and so is a file of 20 800 bytes: it is already in the screen's format.
Any other one either fits, whole, its plain margins taken off, on black, never larger than it was; or fills the place, and
what does not go in is cut."""

from ...core import pictures
from ...core.errors import CoreError
from ...hw import memmap

W, H = memmap.HOME_W, memmap.HOME_H
SIZE = memmap.HOME.size                 # 20 800 bytes


def trim_borders(im, tolerance=40, margin=2):
    """Crops uniform margins (same colour as the top-left pixel), so a logo on a large plain
    background fills the 160 x 65 area. A photo without plain margins is left as it is."""
    from PIL import ImageChops
    bg = im.copy()
    bg.paste(im.getpixel((0, 0)), (0, 0, im.width, im.height))
    diff = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > tolerance else 0)
    box = diff.getbbox()
    if not box:
        return im
    left, top, right, bottom = box
    return im.crop((max(0, left - margin), max(0, top - margin), min(im.width, right + margin),
                    min(im.height, bottom + margin)))


def load(path, fill=False):
    """(the bytes of the screen, what to say about them). size: of the user's picture, None for a file that is already in the
    screen's format; drawn: how much of the 160 x 65 it takes."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) == SIZE:
        return data, {"size": None, "drawn": [W, H], "cut": False}
    Image = pictures.pil()
    try:
        im = Image.open(path)
        im.load()
    except Exception as e:
        raise CoreError("%s: not a picture Pillow can read (%s)" % (path, e), "bad_file")
    im = pictures.upright(im)
    size, cut = list(im.size), False
    clear = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    im = pictures.flatten(im) if clear else im.convert("RGB")
    if im.size != (W, H):
        if fill:
            cut = im.width * H != im.height * W
            im = pictures.fit(im, True, (W, H))
        else:
            im = trim_borders(im)
            im.thumbnail((W, H), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H))
    canvas.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    return pictures.rgb565(canvas), {"size": size, "drawn": list(im.size), "cut": cut}
