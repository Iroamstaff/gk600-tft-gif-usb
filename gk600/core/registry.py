# SPDX-License-Identifier: MIT
"""registry.py - the features of the panel: one folder each, found by itself.

    feature.json        what it is: kind, settings, what the keyboard must be able to do
    feature.py          what its bytes mean
    fr.json, en.json    its words
    view.js             its view, when the form drawn from its settings is not enough
    view4.js            the same for the interface of step 4, as long as there are two of them

gk600/features/README.md says what goes in them. The core never names a feature: it is given a package and takes
every folder of it that holds a feature.json. One that is not well made is left out, the reason goes to the log,
and the others work."""

import importlib
import itertools
import json
import os
import re

from .. import hw
from . import schema
from .errors import BadData

LANGS = ("fr", "en")
KINDS = {"block": ("parse", "build"), "layer": ("layer",), "live": (), "media": ()}      # and the functions each one must have
ABILITIES = {"blocks", "gif.write", "screen.write", "fw.clock"}               # hw.devices.abilities
REGIONS = set(hw.memmap.REGIONS) - {hw.memmap.GIF.name}                       # what one 04 38 can write: 04 72 has its own
ID = re.compile(r"^[a-z][a-z0-9_]{1,23}$")


def changes(a, b):
    """How many entries differ between two values: keys of a table, settings of a form, macros of a list."""
    if isinstance(a, dict) and isinstance(b, dict):
        return sum(a.get(k) != b.get(k) for k in set(a) | set(b))
    if isinstance(a, list) and isinstance(b, list):
        return sum(x != y for x, y in itertools.zip_longest(a, b))
    return int(a != b)


class Feature:
    """One folder. The board (board.py) only uses the methods at the end, so that anything with the same ones can
    stand beside the folders: the parts of the older panel that are not folders yet do.

    A "media" has no settings of its own on the keyboard: it is prepared first, from a file or from what this PC has, and
    its change is the very bytes that are ready ({"item", "name"}), until a long write has sent them. With a region, these
    bytes go there, in the same write as the layers and the rest of the screen."""

    def __init__(self, folder, package):
        self.folder, self.id = folder, os.path.basename(folder)
        m = self.meta = self._json("feature.json")
        if m.get("id") != self.id or not ID.match(self.id):
            raise ValueError("id: %r, in a folder called %s" % (m.get("id"), self.id))
        self.kind, self.group, self.order = m.get("kind"), m.get("group"), m.get("order", 100)
        if self.kind not in KINDS or self.group not in ("screen", "keyboard") or not isinstance(self.order, int):
            raise ValueError("kind (%s), group (screen, keyboard) or order (a number)" % ", ".join(sorted(KINDS)))
        self.block, self.region = m.get("block"), m.get("region")
        if not (self.block in hw.blocks.BLOCKS if self.kind == "block" else self.block is None):
            raise ValueError("block: one of the keyboard's, for a block feature and no other")
        if not (self.region in REGIONS if self.kind == "layer" or self.kind == "media" and self.region else self.region is None):
            raise ValueError("region: one of 04 38, for a layer feature, or for a media feature whose file goes there")
        self.needs = set(m.get("needs", ()))
        if self.needs - ABILITIES or self.region and "screen.write" not in self.needs:
            raise ValueError("needs: %s; screen.write, for a region of the screen" % ", ".join(sorted(ABILITIES)))
        self.settings, self.actions, self.pictures = m.get("settings", {}), tuple(m.get("actions", ())), tuple(m.get("pictures", ()))
        schema.check(self.settings)
        if self.kind in ("live", "media") and self.settings:
            raise ValueError("a %s feature has no settings: the keyboard would not keep them" % self.kind)
        self.options, self.accepts, self.asset = m.get("options", {}), tuple(m.get("accepts", ())), m.get("asset")
        schema.check(self.options)
        if self.kind != "media" and (self.options or self.accepts) or self.kind != "layer" and self.asset:
            raise ValueError("options and accepts are for a media feature, asset for a layer feature")
        if self.kind == "media" and self.region and not self.accepts:
            raise ValueError("accepts: the files that go in its region")
        self.every_s = m.get("greet_every_s")
        if self.every_s is not None and not (isinstance(self.every_s, int) and self.every_s >= 60):
            raise ValueError("greet_every_s: 60 at least")
        self.texts = {lang: self._json(lang + ".json") for lang in LANGS}
        if set(self.texts["fr"]) != set(self.texts["en"]) or "title" not in self.texts["en"]:
            raise ValueError("fr.json and en.json: the same words in both, title at least")
        self.sections = self._sections(m.get("sections"))
        self.views = {n: "/features/%s/%s.js" % (self.id, n) for n in ("view", "view4")
                      if os.path.isfile(os.path.join(folder, n + ".js"))}
        self.code = importlib.import_module("%s.%s.feature" % (package, self.id))
        needed = KINDS[self.kind] + (("act",) if self.actions else ()) + (("picture",) if self.pictures else ())
        if self.kind == "layer" and self.greets:
            needed += ("held",)                          # its settings, as the keyboard says them
        needed += (("prepare",) if self.accepts else ()) + (("verify_asset",) if self.asset else ())
        missing = [n for n in needed if not hasattr(self.code, n)]
        if missing:
            raise ValueError("feature.py has no %s()" % ", ".join(missing))

    def _json(self, name):
        with open(os.path.join(self.folder, name), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("%s: an object is expected" % name)
        return data

    def _sections(self, sections):
        """How a form puts the settings together: every one of them in one section, or no section at all."""
        if sections is None:
            return []
        if (sorted(n for s in sections for n in s["settings"]) != sorted(self.settings)
                or any("section." + s["id"] not in self.texts["en"] for s in sections)):
            raise ValueError("sections: every setting once, and a word section.<id> for each of them")
        return [{"id": s["id"], "icon": s.get("icon"), "settings": list(s["settings"])} for s in sections]

    def info(self):
        """For the page."""
        return {"id": self.id, "kind": self.kind, "group": self.group, "order": self.order, "region": self.region,
                "needs": sorted(self.needs), "settings": self.settings, "sections": self.sections,
                "actions": list(self.actions), "pictures": list(self.pictures),
                "options": self.options, "accepts": list(self.accepts), "icon": self.meta.get("icon"), "texts": self.texts,
                "view": self.views.get("view"), "view4": self.views.get("view4")}

    def greet(self, t, log):
        return self.code.greet(t, log)

    @property
    def greets(self):
        return hasattr(self.code, "greet")

    # ------------------------------------------------------------ what the board asks
    def check(self, data):
        """What the page sent, or BadData."""
        if self.kind == "media":                         # the panel says so itself, once it has prepared it
            if not isinstance(data, dict) or set(data) != {"item", "name"}:
                raise BadData("not something that was prepared")
            return data
        data = schema.clean(self.settings, data)
        return self.code.check(data) if hasattr(self.code, "check") else data

    def verify(self, data):
        """Raises BadData when it cannot be written. More patient than check(): it is also asked about profiles
        that were saved by an older panel."""
        self.code.build(data, None)

    def held(self, copies, live):
        """What the keyboard holds, as the page shows it. None when it is not known, or when it holds nothing."""
        if self.kind == "block":
            raw = copies.get(self.block)
            return None if raw is None else self.code.parse(raw)
        return self.code.held(live) if live and hasattr(self.code, "held") else live

    def known(self, copies, live):
        return copies.get(self.block) is not None if self.kind == "block" else bool(live) or not self.greets and self.kind != "media"

    def difference(self, data, copies, live):
        """How many settings of `data` are not what the keyboard holds. None when that cannot be told yet."""
        if self.kind == "media":
            return 1                                     # it is ready, and it was not written since
        if not self.known(copies, live):
            return None
        if self.kind == "block":
            raw = copies.get(self.block)
            return changes(self.code.parse(self.code.build(data, raw)), self.code.parse(raw))
        means = getattr(self.code, "means", lambda d: d)
        new, old, nothing = means(data), means(self.held(copies, live)), means(None)
        return int(new != old) if nothing in (new, old) else changes(new, old)

    def same(self, a, b):
        """Only asked when `a` is already what the keyboard holds: would the page show the same thing with `b`?"""
        means = getattr(self.code, "means", lambda d: d)
        return self.kind == "block" or not changes(means(a), means(b))

    def write(self, t, copies, data):
        """Sends it, with the keyboard open. The block is read again first: the bytes this feature does not know
        stay the keyboard's own, whatever another program did to them meanwhile."""
        base = copies.read(t, self.block) or copies.get(self.block)
        copies.write(t, self.block, self.code.build(data, base))

    def reads(self):
        """The blocks to read from the keyboard to know what it holds."""
        return (self.block,) if self.kind == "block" else ()


class Registry:
    def __init__(self, package=None, log=lambda m: None):
        self._features, self.errors = {}, {}
        for folder in getattr(package, "__path__", ()):
            for name in sorted(os.listdir(folder)):
                path = os.path.join(folder, name)
                if not os.path.isfile(os.path.join(path, "feature.json")):
                    continue
                try:
                    self.add(Feature(path, package.__name__))
                except Exception as e:                   # whatever is wrong with it, the panel starts
                    self.errors[name] = "%s: %s" % (type(e).__name__, e)
                    log("feature %s left out: %s" % (name, self.errors[name]))

    def add(self, feature):
        if feature.id in self._features:
            raise ValueError("there is already a feature called %s" % feature.id)
        self._features[feature.id] = feature

    def __iter__(self):
        return iter(sorted(self._features.values(), key=lambda f: (f.group, f.order, f.id)))

    def __contains__(self, name):
        return name in self._features

    def __getitem__(self, name):
        return self._features[name]

    def folders(self):
        """The ones that are a folder of gk600/features."""
        return [f for f in self if isinstance(f, Feature)]
