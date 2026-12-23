"""
gk600_theme.py - screen themes for the MSI Forge GK600 TKL: home-screen icons, every menu screen,
home picture, boot animation and screen GIF, in matching styles.

A theme is a folder in themes/ (see themes/README.md):
  theme.json      name, description, files
  map.json        where each screen resource goes in the screen's flash, and what it is drawn over
  atlas_fr.png    every resource stacked in one picture, menus written in French
  atlas_en.png    the same, in English
  home.png        home picture, 160 x 65
  screen.gif      screen GIF (sent with 04 72, like the GIF tab)
  clock_fr.dat    standby clock (gk600_clock.py), French; clock_en.dat in English. Only drawn by the
                  clock firmware; optional
  boot.gif        boot animation (written after the menus, like the boot animation tab)
  preview.png     what the gallery shows

compose() lays a theme over the reference dump and returns [0x000000, 0x1A0000): what 04 38 writes.
Only the areas listed in map.json change; everything else (the firmware's font, unused pictures)
stays byte for byte from the reference. The firmware draws every icon opaque, so each icon is put
on what it is drawn over first: the battery on the home picture, the bottom icons on the
background. That is also why the battery is redrawn whenever the home picture changes.
"""
import json
import os

import gk600_clock as gc

HERE = os.path.dirname(os.path.abspath(__file__))
THEMES_DIR = os.path.join(HERE, "themes")
HOME_ADDR, HOME_W, HOME_H = 0x17A1CE, 160, 65
HOME_SIZE = HOME_W * HOME_H * 2
AREA_END = 0x180000           # every themed resource and the home picture end before this
MENUS_END = 0x1A0000          # boot animation header
LANGS = ("fr", "en")

# where the firmware blits the home screen (draw calls of the platform's firmware)
HOME_ICONS = {
    "battery": [0x007800, 0x007A8A, 0x007D14, 0x007F9E, 0x008228, 0x0084B2], "charge": 0x00F1CC,
    "usb": [0x00CD3C, 0x00D73C, 0x00E13C], "24g": [0x00AF3C, 0x00B93C, 0x00C33C],
    "bt": [0x00873C, 0x00913C, 0x009B3C], "A": (0x00EB3C, 0x00EE84), "1": (0x00F456, 0x00F79E),
    "lock": (0x010176, 0x0104BE), "WIN": 0x00FE2E, "MAC": 0x00FAE6,
}


class ThemeError(Exception):
    pass


def _pil():
    try:
        from PIL import Image
    except ImportError as e:
        raise ThemeError("Pillow is needed for themes (pip install pillow)") from e
    return Image


def rgb565le(img):
    """RGB picture -> the screen's format, RGB565 little-endian, row by row."""
    data = img.convert("RGB").tobytes()
    r, g, b = data[0::3], data[1::3], data[2::3]
    out = bytearray(len(r) * 2)
    out[0::2] = bytes(((gg & 0x1C) << 3) | (bb >> 3) for gg, bb in zip(g, b))
    out[1::2] = bytes((rr & 0xF8) | (gg >> 5) for rr, gg in zip(r, g))
    return bytes(out)


def from_rgb565le(data, w, h):
    Image = _pil()
    px = bytearray(w * h * 3)
    for i in range(w * h):
        v = data[2 * i] | data[2 * i + 1] << 8
        px[3 * i] = ((v >> 11) & 31) * 255 // 31
        px[3 * i + 1] = ((v >> 5) & 63) * 255 // 63
        px[3 * i + 2] = (v & 31) * 255 // 31
    return Image.frombytes("RGB", (w, h), bytes(px))


class Theme:
    def __init__(self, folder):
        self.dir = folder
        try:
            with open(os.path.join(folder, "theme.json"), encoding="utf-8") as f:
                self.meta = json.load(f)
            with open(os.path.join(folder, self.meta["map"]), encoding="utf-8") as f:
                m = json.load(f)
            self.id = str(self.meta["id"])
            self.resources = [dict(r, addr=int(r["addr"], 16)) for r in m["resources"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise ThemeError("theme %s: unreadable (%s)" % (os.path.basename(folder), e))
        if self.meta.get("format") != 1 or m.get("format") != 1:
            raise ThemeError("theme %s: unknown format" % self.id)
        self._check()

    def _check(self):
        spans = sorted((r["addr"], r["addr"] + r["w"] * r["h"] * 2) for r in self.resources)
        spans.append((HOME_ADDR, HOME_ADDR + HOME_SIZE))
        spans.sort()
        end = 0
        for a, e in spans:
            if a < end or e > AREA_END:
                raise ThemeError("theme %s: areas overlap or leave the menus area" % self.id)
            end = e
        bg = [r for r in self.resources if r["addr"] == 0]
        if not bg or (bg[0]["w"], bg[0]["h"]) != (160, 96):
            raise ThemeError("theme %s: no home-screen background" % self.id)
        for r in self.resources:
            if r.get("on") not in (None, "scene", "home_bg"):
                raise ThemeError("theme %s: unknown background %r" % (self.id, r.get("on")))
            if r.get("on"):
                x, y = r["pos"]
                if not (0 <= x and x + r["w"] <= 160 and 0 <= y and y + r["h"] <= 96):
                    raise ThemeError("theme %s: icon outside the screen" % self.id)

    def file(self, key, lang=None):
        name = self.meta[key]
        if isinstance(name, dict):
            name = name.get(lang) or name.get("en")
        path = os.path.join(self.dir, name)
        if os.path.dirname(os.path.abspath(path)) != os.path.abspath(self.dir):
            raise ThemeError("theme %s: file outside its folder" % self.id)
        return path

    def has(self, key):
        try:
            return os.path.isfile(self.file(key))
        except (KeyError, ThemeError):
            return False

    def text(self, key, lang):
        v = self.meta.get(key) or {}
        return v.get(lang) or v.get("en") or self.id

    def info(self):
        return {"id": self.id, "name": self.meta.get("name"), "description": self.meta.get("description"),
                "gif": self.has("gif"), "boot": self.has("boot"), "home": self.has("home_picture"),
                "clock": self.has("clock")}

    def clock(self, lang, **options):
        """The theme's standby clock with these delays and night hours, checked."""
        try:
            with open(self.file("clock", lang), "rb") as f:
                return gc.with_options(f.read(), **options)
        except (OSError, KeyError, ValueError) as e:
            raise ThemeError("theme %s: clock (%s)" % (self.id, e))

    def home_picture(self):
        Image = _pil()
        pic = Image.open(self.file("home_picture")).convert("RGB")
        if pic.size != (HOME_W, HOME_H):
            raise ThemeError("theme %s: home picture must be 160 x 65" % self.id)
        return rgb565le(pic)


def list_themes(folder=THEMES_DIR):
    themes = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return themes
    for n in names:
        if os.path.isfile(os.path.join(folder, n, "theme.json")):
            try:
                themes.append(Theme(os.path.join(folder, n)))
            except ThemeError:
                continue
    return themes


def find(theme_id, folder=THEMES_DIR):
    for t in list_themes(folder):
        if t.id == theme_id:
            return t
    raise ThemeError("unknown theme")


def compose(reference, theme, lang, picture=None, clock=None):
    """[0, 0x1A0000): the reference, the theme's screens and icons, then the home picture
    (raw RGB565 160 x 65; None = the theme's own picture) and the standby clock, if any."""
    Image = _pil()
    if len(reference) < MENUS_END:
        raise ThemeError("reference image too short")
    lang = lang if lang in LANGS else "en"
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
    scene.paste(from_rgb565le(picture, HOME_W, HOME_H).convert("RGBA"), (0, 0))
    buf = bytearray(reference[:MENUS_END])
    for r in theme.resources:
        tile = tiles[r["addr"]]
        if r.get("on"):
            x, y = r["pos"]
            under = (scene if r["on"] == "scene" else home_bg).crop((x, y, x + r["w"], y + r["h"]))
            under.alpha_composite(tile)
            tile = under
        raw = rgb565le(tile)
        buf[r["addr"]:r["addr"] + len(raw)] = raw
    buf[HOME_ADDR:HOME_ADDR + HOME_SIZE] = picture
    if clock:
        if gc.BASE < AREA_END or len(clock) > gc.ROOM or gc.BASE + gc.ROOM > MENUS_END:
            raise ThemeError("clock outside its area")
        buf[gc.BASE:gc.BASE + len(clock)] = clock
    return bytes(buf)


def home_screen(image, usb=True, battery="charge"):
    """The home screen as the firmware draws it from a [0, 0x1A0000) image: plain blits."""
    scr = from_rgb565le(image[0:160 * 96 * 2], 160, 96)

    def blit(addr, w, h, x, y):
        scr.paste(from_rgb565le(image[addr:addr + w * h * 2], w, h), (x, y))

    blit(HOME_ADDR, HOME_W, HOME_H, 0, 0)
    blit(HOME_ICONS["charge"] if battery == "charge" else HOME_ICONS["battery"][battery], 25, 13, 131, 10)
    blit((HOME_ICONS["usb"] if usb else HOME_ICONS["bt"])[1], 64, 20, 26, 71)
    blit(HOME_ICONS["WIN"], 21, 20, 4, 71)
    blit(HOME_ICONS["lock"][0], 21, 20, 92, 71)
    blit(HOME_ICONS["A"][0], 21, 20, 113, 71)
    blit(HOME_ICONS["1"][0], 21, 20, 135, 71)
    return scr


def save_home_preview(image, path, scale=3):
    Image = _pil()
    home_screen(image).resize((160 * scale, 96 * scale), Image.NEAREST).save(path)
