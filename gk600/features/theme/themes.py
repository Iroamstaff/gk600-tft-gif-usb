# SPDX-License-Identifier: MIT
"""themes.py - a screen theme, and the ones there are on this PC: home-screen icons, every menu screen, home picture,
boot animation and screen GIF, in matching styles.

A theme is a folder (the built-in ones: panneau/themes/, see its README.md):
  theme.json      name, description, files
  map.json        where each screen resource goes in the screen's flash, and what it is drawn over
  atlas_fr.png    every resource stacked in one picture, menus written in French
  atlas_en.png    the same, in English
  home.png        home picture, 160 x 65
  screen.gif      screen GIF, optional
  boot.gif        boot animation, optional
  clock_fr.dat    a file for another feature, optional: here the standby clock's, in French; clock_en.dat in English
  preview_fr.png  what the gallery shows, menus in French; preview_en.png in English

drawing.py makes the bytes of the screen out of one, sharing.py shares one as a file, gallery.py reads the shared ones."""

import json
import os

from ...core import pictures
from ...core.errors import CoreError
from ...hw import memmap

HOME_ADDR, HOME_W, HOME_H = memmap.HOME.start, memmap.HOME_W, memmap.HOME_H         # 0x17A1CE, 160 x 65
HOME_SIZE = HOME_W * HOME_H * 2
AREA_END = memmap.page_end(memmap.HOME.end)   # 0x180000: every themed resource and the home picture end before this
LANGS = ("fr", "en")


class ThemeError(CoreError):
    def __init__(self, message="", code="theme_file"):
        super().__init__(message, code)


class Theme:
    def __init__(self, folder, user=False):
        self.dir = folder
        self.user = user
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

    def asset(self, key, lang=None):
        """What is in the file theme.json calls `key`, or None."""
        if not self.has(key):
            return None
        with open(self.file(key, lang), "rb") as f:
            return f.read()

    def text(self, key, lang):
        v = self.meta.get(key) or {}
        return v.get(lang) or v.get("en") or self.id

    def info(self):
        author = self.meta.get("author") if isinstance(self.meta.get("author"), dict) else {}
        return {"id": self.id, "name": self.meta.get("name"), "description": self.meta.get("description"),
                "gif": self.has("gif"), "boot": self.has("boot"), "home": self.has("home_picture"),
                "clock": self.has("clock"),
                "source": "user" if self.user else "builtin", "author": str(author.get("name") or "")[:60],
                "version": str(self.meta.get("version") or "")[:20]}

    def home_picture(self):
        Image = pictures.pil()
        pic = Image.open(self.file("home_picture")).convert("RGB")
        if pic.size != (HOME_W, HOME_H):
            raise ThemeError("theme %s: home picture must be 160 x 65" % self.id)
        return pictures.rgb565(pic)


# ---------------------------------------------------------------- the ones of this PC
def scan(folder, user=False, kind=Theme):
    """The themes of a folder. One that cannot be read is left out. kind: Theme, or a class made from it."""
    found = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return found
    for n in names:
        if not n.startswith(".") and os.path.isfile(os.path.join(folder, n, "theme.json")):
            try:
                found.append(kind(os.path.join(folder, n), user))
            except ThemeError:
                continue
    return found


def list_themes(folder, user_folder=None, kind=Theme):
    """Built-in themes, then the ones the user installed (a built-in name always wins)."""
    found = scan(folder, False, kind)
    ids = {t.id for t in found}
    if user_folder:
        found += [t for t in scan(user_folder, True, kind) if t.id not in ids]
    return found


def find(theme_id, folder, user_folder=None, kind=Theme):
    for t in list_themes(folder, user_folder, kind):
        if t.id == theme_id:
            return t
    raise ThemeError("unknown theme", "bad_request")
