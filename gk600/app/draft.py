# SPDX-License-Identifier: MIT
"""draft.py - the draft of the screen: everything one 04 38 write puts on it, out of what the user chose.

04 38 always starts at address 0, so that one write holds, in the order of the memory: the menus, the home picture, the
layers of the features (the standby clock), the boot animation. Where each of them comes from:

    theme   the one that was chosen. None: the menus this keyboard got last from the panel are written again as they are.
            When the panel does not know them, the ones of the backup come back: origins say so, before anything is sent
    home    "file": the user's picture that waits. "theme": the theme's. "kept": his own one that the keyboard already has
    boot    "file": the user's animation that waits. "theme": the theme's. "kept": the write stops before it, and the
            one of the keyboard stays
    layers  a chosen theme brings them, with the settings that are wanted. Without one, a layer whose settings were
            changed goes too, and one the write would go over is written again as it was

What is ready holds its bytes (`payload`), and what to say about them. `parts` says where each thing on the screen will
come from, `included` which changes go with this write: they are over, all together, once the keyboard has accepted it.
This is the only place of the panel where features meet: it may name them.

The repair is ready the same way: repair() gives the backup as it is, for the menus, the home picture and the boot animation.
It is looked at from the very bytes that will be written, like the rest (picture)."""

import io
import os
import secrets
import time

from .. import core
from ..core import BACKUP, BadData, CoreError, Layer, pictures
from ..features.boot import area as boots
from ..features.theme import drawing, themes
from ..hw import memmap

PAGES_PER_S = 7.0                                    # measured on a real keyboard
SOURCES = ("theme", "file", "kept")
FILES = ("home", "boot")                             # the features whose file goes in the write of the screen
VIEWS = ("home", "menus", "boot", "play")            # what can be looked at of a write: core.picture(), and its boot animation, played
SCALE = 3                                            # a picture for the page: each dot of the screen is 3 x 3


def minutes(pages):
    return round(pages / PAGES_PER_S / 60, 1)


def png(picture):
    out = io.BytesIO()
    picture.resize((picture.width * SCALE, picture.height * SCALE), 0).save(out, "PNG")
    return out.getvalue()


class Look:
    """What a layer may be drawn with: the files of the theme that is being written, in the language of its menus."""

    def __init__(self, theme, lang):
        self.theme, self.lang = theme, lang

    def asset(self, name):
        """The file a theme.json calls `name`, or None."""
        return self.theme.asset(name, self.lang)


class Drafts:
    """Makes them for a panel. features, board, state: the panel's (gk600/core). reference(end): the backup of a GK600's
    screen. find(theme_id): a theme of this PC."""

    def __init__(self, features, board, state, reference, find, log=lambda m: None):
        self.features, self.board, self.state, self.reference, self.find, self.log = features, board, state, reference, find, log
        self._media = {}                             # what became of the animations of the themes: it takes a moment

    @property
    def layers(self):
        """The features that add something to the screen, in the order of its memory."""
        return sorted((f for f in self.features.folders() if f.kind == "layer"), key=lambda f: memmap.REGIONS[f.region].start)

    # ------------------------------------------------------------ what the panel knows of this keyboard
    def known(self):
        """The theme it got last, if it is still there: (theme, language of its menus). None: not known."""
        t = self.state.theme()
        try:
            return (self.find(t.get("id")), t.get("lang") or "en") if t else None
        except themes.ThemeError:                    # it is not on this PC any more
            return None

    def own_picture(self):
        """The home picture of the user it got last, if it is still there."""
        return self.state.home_picture(memmap.HOME.size)

    def wanted(self):
        """{layer: its settings}, for the ones this keyboard has. A feature that asks the keyboard something first (greet)
        only counts once it has answered."""
        return {f.id: self.board.wanted(f.id) for f in self.layers
                if (self.board.live(f.id) if f.greets else self.board.state(f.id)["status"] != "absent")}

    def _kept(self, f):
        """The settings of a layer nobody changed: what the keyboard says it has, or, when it cannot tell, what it got last
        from this panel. Another PC may have changed them since."""
        live = self.board.live(f.id) if f.greets else None
        return f.held(None, live) if live else self.board.last_sent(f.id)

    # ------------------------------------------------------------ what a theme gives
    def media(self, theme, key):
        """A theme's boot animation (its region of the memory) or GIF (its pages), and what to say about it. Made once."""
        k = (theme.id, key)
        if k not in self._media:
            self._media[k] = (self.features["gif"].code if key == "gif" else boots).encode(theme.file(key))
        return self._media[k]

    def forget(self, theme_id):
        """It is another one now, or none."""
        self._media = {k: v for k, v in self._media.items() if k[0] != theme_id}

    def _layer(self, f, look, settings):
        """The bytes of a layer drawn with this theme, or None: nothing of it is wanted, or the theme has nothing for it."""
        try:
            return f.code.layer(settings, look) if settings and look else None
        except (OSError, ValueError) as e:           # the settings were checked: it is the theme's file
            raise themes.ThemeError("theme %s: %s (%s)" % (look.theme.id, f.id, e))

    # ------------------------------------------------------------ one image out of all of it
    def build(self, theme=None, lang="en", home="theme", boot="theme", gif=False, files=None, wanted=None, changes=True):
        """What a write of the screen sends, ready, with what to say about it. None: nothing that waits goes in it.
        files: {"home": item, "boot": item}, the ones that wait. wanted: {layer: settings}, for a chosen theme.
        changes: without a theme, do the layers whose settings were changed go too?"""
        files, wanted = files or {}, dict(wanted or {})
        if home not in SOURCES or boot not in SOURCES:
            raise BadData("home, boot: %s" % ", ".join(SOURCES))
        for name, source in (("home", home), ("boot", boot)):
            if source == "file" and not files.get(name):
                raise CoreError("choose the file again", "file_again")
        chosen, asked = self.find(str(theme)) if theme else None, lang if lang in themes.LANGS else "en"
        base, lang = (chosen, asked) if chosen else self.known() or (None, asked)
        look, name = Look(base, lang) if base else None, base.text("name", lang) if base else None
        given = {"from": "theme", "name": name} if chosen else {"from": "kept", "name": name}

        # the home picture, before the theme: the battery is drawn over it
        own = self.own_picture() if home == "kept" else None
        if home == "file":
            picture, home_is = files["home"]["layer"], {"from": "file", "name": files["home"]["name"]}
        elif own is not None:
            picture, home_is = own, {"from": "kept", "name": (self.state.data.get("home") or {}).get("name") or ""}
        else:
            picture, home_is = None, given if home == "kept" else {"from": "theme", "name": name}
        ref, stack = self.reference(memmap.BOOT.start), []
        if base:
            image = drawing.compose(ref, base, lang, picture)
            stack += [Layer("menus", image[:memmap.HOME.start], given), Layer("home", image[memmap.HOME.start:memmap.HOME.end], home_is)]
        elif picture is not None:
            stack.append(Layer("home", picture, home_is))

        # the boot animation
        blob, about = None, None
        if boot == "file":
            blob, about, boot_is = files["boot"]["layer"], files["boot"]["info"], {"from": "file", "name": files["boot"]["name"]}
        elif boot == "theme" and chosen and chosen.has("boot"):
            (blob, about), boot_is = self.media(chosen, "boot"), {"from": "theme", "name": name}
        if blob:
            boots.playback(blob)                     # read back the way the firmware does: 72 slots, all of them there
            stack.append(Layer("boot", blob + bytes(-len(blob) % memmap.PAGE), boot_is))

        # the layers of the features
        art, end = {f.id: bool(base and f.asset and base.has(f.asset)) for f in self.layers}, self._end(stack)
        blobs, included = dict.fromkeys(art), []
        if chosen:
            for f in self.layers:
                blobs[f.id] = self._layer(f, look, wanted.get(f.id))
                if blobs[f.id] or (self.board.live(f.id) if f.greets else self.board.last_sent(f.id)):       # the old one goes away
                    stack.append(Layer(f.region, blobs[f.id], given))
            included = [f.id for f in self.layers if f.id in wanted]
        else:
            wanted = {n: data for n, data in self.wanted().items() if self.board.state(n)["pending"]} if changes and look else {}
            included = list(wanted)
            end = max([end] + [memmap.REGIONS[self.features[n].region].start + 1 for n in wanted])
            for f in self.layers:
                if f.id not in wanted and memmap.REGIONS[f.region].start >= end:
                    continue                         # the write does not go that far: it stays as it is
                settings = wanted[f.id] if f.id in wanted else self._kept(f)
                try:
                    blobs[f.id] = self._layer(f, look, settings)
                except themes.ThemeError as e:
                    if f.id in included:
                        raise
                    self.log("%s not kept: %s" % (f.id, e))
                if blobs[f.id] or f.id in included:
                    wanted[f.id] = settings
                    stack.append(Layer(f.region, blobs[f.id], given))
                    end = max(end, self._end(stack))
        included = (["theme"] if chosen else []) + [n for n, s in (("home", home), ("boot", boot)) if s == "file"] + included
        if not included:
            return None

        payload = core.assemble(ref, stack)
        came = core.origins(payload, stack)
        if not base and self.state.original():       # what the backup gives there is what this keyboard has
            has_his = bool((self.state.data.get("home") or {}).get("active"))
            came.update({region: given for region in ["menus"] + ["home"] * (not has_his) if came[region] == BACKUP})
        parts = {n: self._origin(came.get(region)) for n, region in
                 [("theme", "menus"), ("home", "home")] + [(f.id, f.region) for f in self.layers] + [("boot", "boot")]}
        gif = bool(gif and chosen and chosen.has("gif"))
        stream, about_gif = self.media(chosen, "gif") if gif else (None, None)
        screen_pages, gif_pages = len(payload) // memmap.PAGE, len(stream or b"") // memmap.PAGE
        waiting = [files[n]["name"] for n in FILES if n in included]
        return {
            "id": secrets.token_hex(6), "kind": "theme", "theme": chosen.id if chosen else None, "lang": lang if base else None,
            "name": name if chosen else " + ".join(waiting) or name, "look": base.id if base else None, "look_name": name,
            "payload": payload, "stream": stream, "parts": parts, "included": included,
            "files": {n: files[n]["id"] if n in included else None for n in FILES},
            "layers": blobs, "wanted": wanted, "art": [n for n, there in art.items() if there], "films": {}, "sent": False,
            # what depends on what this keyboard got before is not for another one
            "device": self.state.data.get("keyboard") if not chosen or home_is["from"] == "kept" else None,
            "wish": {"theme": chosen.id if chosen else None, "lang": asked, "gif": gif, "boot": boot if blob else "kept",
                     "home": home if home == "file" else "kept" if own is not None or home == "kept" and not chosen else "theme"},
            "options": {"lang": lang, "boot": boot == "theme" and bool(blob), "gif": gif, "keep_home": own is not None},
            "info": {"pages": screen_pages + gif_pages, "screen_pages": screen_pages, "gif_pages": gif_pages,
                     "minutes": minutes(screen_pages + gif_pages), "boot": about, "gif": about_gif}}

    @staticmethod
    def _end(stack):
        """How far a write of these layers goes."""
        return max([memmap.page_end(memmap.HOME.end)] + [memmap.page_end(memmap.REGIONS[x.region].start + len(x.data or b"\0")) for x in stack])

    @staticmethod
    def _origin(source):
        """For the page. from: "theme", "file", "kept", "backup"; None: this write does not touch it."""
        return {"from": BACKUP, "name": None} if source == BACKUP else dict(source) if source else {"from": None, "name": None}

    def repair(self):
        """The repair, ready to be looked at: the backup of a GK600's screen as it is, up to the end of its boot animation."""
        payload = self.reference(memmap.BOOT.end)
        pages = len(payload) // memmap.PAGE
        return {"id": secrets.token_hex(6), "kind": "repair", "name": None, "payload": payload,
                "info": {"pages": pages, "minutes": minutes(pages)}}

    # ------------------------------------------------------------ what it will look like
    @staticmethod
    def picture(item, view):
        """(bytes, type): one of VIEWS, drawn from everything this item writes. None: it does not write that. Made once."""
        if view not in VIEWS or "payload" not in item:
            return None
        looks = item.setdefault("looks", {})
        if view not in looks:
            data = item["payload"]
            if view != "play":
                shown = core.picture(data, view)
                made = (png(shown), "image/png") if shown else None
            elif core.picture(data, "boot"):         # there is one
                out = io.BytesIO()
                pictures.save_film(boots.film(data[memmap.BOOT.start:]), out)
                made = out.getvalue(), "image/gif"
            else:
                made = None
            looks[view] = made
        return looks[view]

    def show(self, item, path):
        """The picture of an item, in the file `path`. Returns its type. The home screen; for an animation of the user, what the
        screen plays once it is switched on, then its home screen."""
        if "payload" in item:                        # all of it is there
            screen, data = item, None
        else:                                        # a file of the user, with what the keyboard has around it
            sources = {n: "file" if n == item["kind"] else "kept" for n in FILES}
            screen, data = self.build(files={item["kind"]: item}, changes=False, **sources), item["layer"] if item["kind"] == "boot" else None
        home = core.picture(screen["payload"], "home")
        if data:
            boots.save_preview(data, path, home, SCALE)
            return "image/gif"
        with open(path, "wb") as f:
            f.write(png(home))
        return "image/png"

    # ------------------------------------------------------------ once it is on the keyboard
    def remember(self, item):
        """What the panel knows of this keyboard's screen from now on. Whatever the write went over is what it holds."""
        stamp, d, item["sent"] = time.strftime("%Y-%m-%d %H:%M"), self.state.data, True
        if item["kind"] == "repair":                 # MSI's: nothing of what the panel wrote is there any more
            for k in ("boot", "theme", "layers"):
                d.pop(k, None)
            if d.get("home"):
                d["home"]["active"] = False
            d["original"] = stamp
            return
        parts = item["parts"]
        if item["theme"]:
            d["theme"] = {"id": item["theme"], "lang": item["lang"], "name": item["name"], "time": stamp, "active": True, "clock": None}
            d["layers"] = {}
            d.pop("original", None)
        elif parts["theme"]["from"] == BACKUP:       # the menus of the backup took its place
            if d.get("theme"):
                d["theme"]["active"] = False
            d["original"] = stamp
        for f in self.layers:
            if item["theme"] or parts[f.id]["from"]:
                settings = item["wanted"].get(f.id)
                if f.id == "clock":                                      # where it has always been
                    if d.get("theme"):
                        d["theme"]["clock"] = {k: v for k, v in settings.items() if k != "on"} if settings and item["layers"][f.id] else None
                elif settings and (item["theme"] or item["layers"][f.id]):
                    d.setdefault("layers", {})[f.id] = settings
                else:
                    d.get("layers", {}).pop(f.id, None)
        if item["files"]["home"]:
            os.makedirs(self.state.folder, exist_ok=True)
            with open(self.state.file(core.store.PICTURE), "wb") as f:
                f.write(item["payload"][memmap.HOME.start:memmap.HOME.end])
            d["home"] = {"name": parts["home"]["name"], "time": stamp, "active": True}
        elif d.get("home") and not item["options"]["keep_home"]:
            d["home"]["active"] = False
        if parts["boot"]["from"]:
            d["boot"] = {"name": parts["boot"]["name"], "time": stamp}
