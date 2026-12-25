# SPDX-License-Identifier: MIT
"""drawing.py - the bytes of the screen made out of a theme.

compose() lays a theme over the reference dump and returns [0x000000, 0x1A0000): menus, icons and home picture. Only
the areas listed in map.json change; everything else (the firmware's font, unused pictures) stays byte for byte from
the reference. The firmware draws every icon opaque, so each icon is put on what it is drawn over first: the battery
on the home picture, the bottom icons on the background. That is also why the battery is redrawn whenever the home
picture changes: a theme has to be composed with the home picture that goes with it, whoever gives it.

What the keyboard will show, drawn from these bytes: gk600/core/screen.py."""

from ...core import pictures
from ...hw import memmap
from .themes import HOME_ADDR, HOME_H, HOME_SIZE, HOME_W, LANGS, ThemeError

MENUS_END = memmap.BOOT.start                 # 0x1A0000: boot animation header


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
