# SPDX-License-Identifier: MIT
"""drawing.py - the bytes of the screen made out of a theme, and the pictures made out of these bytes.

compose() lays a theme over the reference dump and returns [0x000000, 0x1A0000): menus, icons and home picture. Only
the areas listed in map.json change; everything else (the firmware's font, unused pictures) stays byte for byte from
the reference. The firmware draws every icon opaque, so each icon is put on what it is drawn over first: the battery
on the home picture, the bottom icons on the background. That is also why the battery is redrawn whenever the home
picture changes.

screen() is the other way round: what the keyboard will show, drawn from the very bytes that will be written."""

from ...core import pictures
from ...hw import memmap
from .themes import HOME_ADDR, HOME_H, HOME_SIZE, HOME_W, LANGS, ThemeError

MENUS_END = memmap.BOOT.start                 # 0x1A0000: boot animation header

# where the firmware blits the home screen (draw calls of the platform's firmware)
HOME_ICONS = {
    "battery": [0x007800, 0x007A8A, 0x007D14, 0x007F9E, 0x008228, 0x0084B2], "charge": 0x00F1CC,
    "usb": [0x00CD3C, 0x00D73C, 0x00E13C], "24g": [0x00AF3C, 0x00B93C, 0x00C33C],
    "bt": [0x00873C, 0x00913C, 0x009B3C], "A": (0x00EB3C, 0x00EE84), "1": (0x00F456, 0x00F79E),
    "lock": (0x010176, 0x0104BE), "WIN": 0x00FE2E, "MAC": 0x00FAE6,
}
EFFECTS = 0x10FBC6                            # the first page of the lighting effects, a full screen


def compose(reference, theme, lang, picture=None):
    """[0, 0x1A0000): the reference, the theme's screens and icons, then the home picture
    (raw RGB565 160 x 65; None = the theme's own picture)."""
    if len(reference) < MENUS_END:
        raise ThemeError("reference image too short", "no_reference")
    lang, Image = lang if lang in LANGS else "en", pictures.pil()
    atlas = Image.open(theme.file("atlas", lang)).convert("RGBA")
    picture = theme.home_picture() if picture is None else picture
    if len(picture) != HOME_SIZE:
        raise ThemeError("home picture must be %d bytes" % HOME_SIZE)
    tiles = {}
    for r in theme.resources:
        if r["y"] < 0 or r["y"] + r["h"] > atlas.height or r["w"] > atlas.width:
            raise ThemeError("theme %s: atlas too small" % theme.id)
        tiles[r["addr"]] = atlas.crop((0, r["y"], r["w"], r["y"] + r["h"]))
    home_bg = tiles[0]
    scene = home_bg.copy()
    scene.paste(pictures.image(picture, HOME_W, HOME_H).convert("RGBA"), (0, 0))
    buf = bytearray(reference[:MENUS_END])
    for r in theme.resources:
        tile = tiles[r["addr"]]
        if r.get("on"):
            x, y = r["pos"]
            under = (scene if r["on"] == "scene" else home_bg).crop((x, y, x + r["w"], y + r["h"]))
            under.alpha_composite(tile)
            tile = under
        raw = pictures.rgb565(tile)
        buf[r["addr"]:r["addr"] + len(raw)] = raw
    buf[HOME_ADDR:HOME_ADDR + HOME_SIZE] = picture
    return bytes(buf)


# ---------------------------------------------------------------- what the keyboard will show
def home_screen(image, usb=True, battery="charge"):
    """The home screen as the firmware draws it from a [0, 0x1A0000) image: plain blits."""
    scr = pictures.image(image[0:160 * 96 * 2])

    def blit(addr, w, h, x, y):
        scr.paste(pictures.image(image[addr:addr + w * h * 2], w, h), (x, y))

    blit(HOME_ADDR, HOME_W, HOME_H, 0, 0)
    blit(HOME_ICONS["charge"] if battery == "charge" else HOME_ICONS["battery"][battery], 25, 13, 131, 10)
    blit((HOME_ICONS["usb"] if usb else HOME_ICONS["bt"])[1], 64, 20, 26, 71)
    blit(HOME_ICONS["WIN"], 21, 20, 4, 71)
    blit(HOME_ICONS["lock"][0], 21, 20, 92, 71)
    blit(HOME_ICONS["A"][0], 21, 20, 113, 71)
    blit(HOME_ICONS["1"][0], 21, 20, 135, 71)
    return scr


def boot_screen(image):
    """The last picture of the boot animation, the one that stays a second. None: this write has none."""
    at = memmap.BOOT.start
    frames = image[at] if len(image) > at else 0
    at += memmap.BOOT.header + (frames - 1) * memmap.FRAME
    return pictures.image(image[at:at + memmap.FRAME]) if frames and len(image) >= at + memmap.FRAME else None


def screen(image, name):
    """A picture of the screen, from the bytes of a 04 38 write: "home", "menus" or "boot"."""
    if name == "menus":
        return pictures.image(image[EFFECTS:EFFECTS + memmap.FRAME])
    return boot_screen(image) if name == "boot" else home_screen(image)


def save_home_preview(image, path, scale=3):
    scr = home_screen(image)
    scr.resize((scr.width * scale, scr.height * scale), 0).save(path, "PNG")
