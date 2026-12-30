#!/usr/bin/env python3
"""
gk600_panel.py - EXPERIMENTAL - one window for the screen and the lighting of the MSI Forge GK600
TKL Wireless: your GIF, screen themes, the RGB effects, the keys, the home picture, the boot animation
and the repair, over USB, without MSI's software.

It runs a small web server on this PC only (127.0.0.1) and opens its page in a window of its own, with
Edge or Chrome (otherwise in a tab of the default browser). Every request must come from that page: the
server checks the Host and Origin headers and a random token given to the page at start-up, so no
website can drive the keyboard.

What it uses:
  the keyboard   ../gk600/hw        USB, commands, memory map, models, and which keyboard is on the cable
  the session    ../gk600/core      the keyboard one operation at a time, what is waiting to be sent, how far
                                    a long write is, the locks, one screen image out of several layers
  features       ../gk600/features  one folder each:
      settings, clock               the keyboard's settings, the standby clock
      keys, fnkeys                  04 11 and 04 27, what each key does: the main layer and the Fn one, each sent on its own
      macros                        04 15, the 100 macros that the keys can play
      lighting, colours             04 13, one effect for the whole keyboard; 04 23, a colour for each key, sent with the mode
                                    that shows them
      gif                           04 72, the GIF slot at 0x3C0000, like MSI's software
      theme                         the themes (themes/), 04 72 for their GIF; the shared ones (state/themes), imported from
                                    a file or from the community gallery (community-themes/ in the repository, read only
                                    when the user opens it), checked first. The same gallery has GIFs and boot animations:
                                    kept in state/clips (../gk600/app/clips.py), then ready like a file of the user
      home, boot                    the user's own home picture and boot animation
      audio                         04 CE, a band for the microphone and the volume of the PC, in RAM. Only a modified firmware has it
  the screen     ../gk600/app/draft.py  icons, menus, home picture, boot animation and the features' layers (the clock)
                                    put together, whoever gives them: one 04 38, one restart. The repair too: [0, 0x3C0000)
                                    from the dump
  the profiles   ../gk600/app/profiles.py  saved on this PC (state/profiles), like MSI's: the keyboard holds one setup. The
                                    automatic backup of what it held is one of them
  the page       ../gk600/app      the interface. The one of versions 1.x (web/index.html) stays for now, at /?ui=1
  Windows        ../gk600/app/windows.py  a shortcut on the desktop, the panel's folder in the Explorer: when the user clicks. The
                                    black window closes with the panel when the shortcut left it in the taskbar
  the background ../gk600/app/background.py  as long as the user turned on a feature that follows the PC (audio): an icon beside the
                                    clock of Windows, and the panel stays when its window is closed. Otherwise nothing of it exists
The 04 38 writes need a freshly restarted keyboard and a validated firmware (V1.04, V1.20, V1.22),
exactly like the .bat files of ../restauration. They are locked on the Frieren Edition (PID 54EB) and
on the Womier SK80 (05AC:024F, same board): the only public backup is a standard GK600's, so they
would replace their own artwork for good. A device that is not on the list but exposes the same two
collections (FF13 + FF68) is shown as an untested keyboard: everything is locked on it.

Risk mode: each lock can be lifted by the user, for the keyboard on the cable and until the panel
stops, by typing a word in the warning (RISQUE / RISK; REMPLACER / REPLACE when the write would replace
the keyboard's own artwork). Every unlock is logged, and the page then offers a pre-filled GitHub
issue to report the result: the panel itself never sends anything anywhere.

A GET request never talks to the keyboard: it shows what the last exchange learnt. What has to be said
to a keyboard that arrives (the time, for its clock) is said by the session's own thread.

New versions: at most once a day, in the background, the panel asks GitHub for the number of the
latest release (one anonymous request to api.github.com, nothing about the user or the keyboard is
sent). It can be turned off in the About tab. When there is a newer one, a window leads the user
through three steps that he does himself: his browser downloads the ZIP, the Explorer opens the folder
it goes in, and the panel stops. The panel never downloads, writes or starts a file of its own.
What he has (state/) is not in the ZIP: it stays. After an update, what it brought shows once.

Start it with GK600-Panel.bat (it fetches a portable Python, hidapi, Pillow and the reference dump),
or by hand:  python gk600_panel.py   (Python 3.8+, pip install hidapi pillow, the dump in
../restauration).
"""
import http.server
import io
import json
import os
import re
import secrets
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.join(ROOT, "restauration")
sys.path.insert(0, RESTO)
sys.path.insert(0, HERE)
import gk600_restore as g  # noqa: E402
import gk600_lighting as light  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402
from gk600 import core, features, hw  # noqa: E402
from gk600.app import draft as drafts, page as pages, windows  # noqa: E402
from gk600.app.background import Background  # noqa: E402
from gk600.app.clips import Clips  # noqa: E402
from gk600.app.profiles import Profiles  # noqa: E402
from gk600.core import BadData, CoreError, code_of as error_key, schema  # noqa: E402
from gk600.core.pictures import save_film  # noqa: E402
from gk600.features.gif.stream import check_stream  # noqa: E402
from gk600.features.theme import sharing, themes  # noqa: E402
from gk600.features.theme.gallery import Gallery, entries as community_entries, sign  # noqa: E402,F401
from gk600.hw.devices import device_key, firmware_name as fw_name, kb_family, needs, validated  # noqa: E402

RELEASE = pages.release()                          # "v2.0.0", in gk600/app/news.json: the tag of the GitHub release this panel ships in
__version__ = RELEASE.lstrip("v")                  # the same number: there is only one since 2.0.0

PORT = 47600
REPO = "https://github.com/Iroamstaff/gk600-tft-gif-usb"
RELEASES_API = "https://api.github.com/repos/Iroamstaff/gk600-tft-gif-usb/releases/latest"
UPDATE_EVERY_S = 24 * 3600
LOG_LINES = 120                                    # how much of the log the page gets
# the community's gallery: a list kept in the repository, read only when the user opens it
COMMUNITY_BASE = "https://raw.githubusercontent.com/Iroamstaff/gk600-tft-gif-usb/main/community-themes/"
COMMUNITY_SUBMIT = REPO + "/issues/new?template=theme.yml"
CODES = dict(windows.CODES, **{                    # what can go wrong here, besides gk600/core/errors.py
    "file_again": "the file chosen is not there any more",
    "theme_file": "not a theme, or a damaged one",
    "theme_user": "a theme that cannot be exported or removed",
    "community_offline": "the gallery cannot be reached, or does not have that entry",
    "community_download": "the download of a file of the gallery failed",
    "community_mismatch": "the file downloaded is not the one the gallery announced",
})
MAX_UPLOAD = 64 << 20
WORK, IN_USE = "gk600_panel_", "in_use"            # the folder in TEMP where files are made ready, and what stays open in it: Panel.sweep()
OLD_S = 24 * 3600
IDLE_EXIT_S, BYE_S = 300, 6                        # no page left open: the server stops. Sooner when it said that it was closed
HEARD_S = 75                                       # a page that was heard within that time is open: nobody sees it, it speaks once a minute
TITLES = "GK600 · ", "GK600 — "                    # how the title of its window begins: this page, the one of versions 1.x
LAUNCHER = os.path.join(HERE, "GK600-Panel.bat")   # what the shortcut starts
CONSOLE = "GK600 - panel"                          # the title it gives to its black window
WEB = os.path.join(HERE, "web", "index.html")      # the page of versions 1.x
STATE_DIR = os.path.join(HERE, "state")
THEMES = os.path.join(HERE, "themes")              # the built-in ones


def version_tuple(tag):
    """'v1.2.3' -> (1, 2, 3); anything else -> None."""
    t = str(tag or "").strip().lstrip("vV")
    parts = t.split(".")
    if not 1 <= len(parts) <= 4 or not all(x.isdigit() and len(x) <= 4 for x in parts):
        return None
    return tuple(int(x) for x in parts) + (0,) * (4 - len(parts))


def fetch_latest():
    """The latest published release (pre-releases excluded by GitHub), checked before use."""
    req = urllib.request.Request(RELEASES_API, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "GK600Panel/" + __version__})
    with urllib.request.urlopen(req, timeout=5) as r:
        data = json.loads(r.read(1 << 20).decode("utf-8"))
    tag, url = data.get("tag_name"), str(data.get("html_url") or "")
    if not version_tuple(tag) or not url.startswith(REPO + "/releases/"):
        raise ValueError("unexpected answer from GitHub")
    return {"tag": str(tag), "url": url, "name": str(data.get("name") or tag)[:80]}


def fetch_url(url, limit):
    """GET over HTTPS, at most `limit` bytes; only the community folder of the repository."""
    if not url.startswith(COMMUNITY_BASE):
        raise ValueError("refused address")
    req = urllib.request.Request(url, headers={"User-Agent": "GK600Panel/" + __version__})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file too large")
    return data


Backend = hw.UsbBackend                            # the real keyboard; the tests plug in others


# ---------------------------------------------------------------- the long writes
class Job(core.Task):
    """What the page asks to write in the screen's memory: a GIF, a theme, the home picture, the boot animation, or
    the repair. gk600/core/tasks.py says how it goes; `phase` is the same in the words the page has always used.
    parts: the features whose change goes with it."""

    def __init__(self, kind, item, keep_home=False):
        stream = (item or {}).get("stream")
        super().__init__(kind, ([("gif", len(stream) // g.PAGE)] if stream else [])
                         + ([] if kind == "gif" else ["restart", "check", "screen"]))
        self.item, self.keep_home = item, keep_home
        self.parts = [] if kind == "repair" else list((item or {}).get("included") or [kind])

    @property
    def phase(self):
        s = self.current
        if not self.active or s is None:
            return "starting" if self.active else self.state
        if s.name == "restart":
            return "cycle_" + (s.wait or "off")
        if s.name == "gif":
            return "gif" if self.kind == "theme" else "write" if s.done else "check"
        return "check" if s.name == "check" else "write"

    def snapshot(self):
        item, theme = self.item or {}, self.kind == "theme"
        return dict(super().snapshot(), phase=self.phase, name=item.get("name"), item=item.get("id"), lang=item.get("lang"),
                    parts=self.parts, gif=bool(theme and item.get("stream")), gif_sent=theme and self.finished("gif"),
                    boot=bool(theme and item["parts"]["boot"]["from"]), layers=[k for k, v in item.get("layers", {}).items() if v])


class Panel:
    def __init__(self, backend=None, state_dir=STATE_DIR, reference=None):
        self.lines = []
        self.log_file = os.path.join(HERE, "gk600_panel.log")
        self.backend = backend or Backend()
        self.state = core.Store(state_dir, self.log)
        # "What's new" once after an update: only when the panel was used before (a state file)
        seen = self.state.data.get("seen_release")
        self.show_news = bool(self.state.data) and seen != RELEASE
        if not self.show_news and seen != RELEASE:
            self.state.data["seen_release"] = RELEASE
        # the keyboard, and what the panel can do with it
        self.session = core.Session(self.backend, self.log)
        self.link = self.session.link                         # which keyboard is on the cable
        self.link.on_change(self._keyboard_changed)
        self.features = core.Registry(features, self.log)
        self.board = core.Board(self.features, self.session, self.log)
        self.board.last_sent, self.board.sent, self.board.noted = self._last_sent, self._sent, self._noted
        live = self.board.widgets                             # what follows the PC, on the keyboard's screen
        live.load, live.save, live.night = self._live_settings, self._keep_live_settings, self.night
        self.background = Background(self)
        # the automatic backup of what a keyboard held before the panel changes anything
        self.shelf, copies = Profiles(os.path.join(state_dir, "profiles"), self.board, self.log), self.session.copies
        copies.new_keyboard, copies.first_read, copies.sent = self.shelf.new_keyboard, self.shelf.first_read, self.shelf.sent
        # files, themes
        self.work = tempfile.mkdtemp(prefix=WORK)
        self._in_use = open(os.path.join(self.work, IN_USE), "wb")
        self.items = {}                       # what is ready to be written: a GIF, the user's files, the draft of the screen
        self._making = threading.RLock()      # one draft of the screen at a time, even with two pages open
        self._reference = reference           # full 16 MiB dump (or None: loaded on demand)
        self._reference_error = None
        self.drafts = drafts.Drafts(self.features, self.board, self.state, self.reference, self.find_theme, self.log)
        self.user_themes = os.path.join(state_dir, "themes")   # themes the user imported or installed
        self.verify = {f.asset: f.code.verify_asset for f in self.features.folders() if f.asset}    # ... and what checks their files
        self.clips = Clips(os.path.join(state_dir, "clips"))   # the GIFs and boot animations of the gallery that he installed
        self.fetch = fetch_url                # replaced in tests
        self.gallery = Gallery(COMMUNITY_BASE, lambda url, limit: self.fetch(url, limit), self.themes, self.clips.all, self.log)

    # the last long write, and the lock the user lifted: both belong to the session
    job = property(lambda self: self.session.task, lambda self, job: setattr(self.session, "task", job))
    risk = property(lambda self: self.session.locks.accepted)

    # ------------------------------------------------------------ log
    def log(self, msg):
        line = "%s %s" % (time.strftime("%H:%M:%S"), msg)
        self.lines = (self.lines + [line])[-300:]
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (time.strftime("%Y-%m-%d"), line))
        except OSError:
            pass

    # ------------------------------------------------------------ reference dump
    def reference(self, end):
        if self._reference is None and self._reference_error is None:
            try:
                self._reference = g.find_reference(None, g.BOOT_END)[1]
            except g.RestoreError:
                try:
                    self._reference = g.find_reference(None, g.MENUS_END)[1]
                except g.RestoreError as e:
                    self._reference_error = str(e)
        if self._reference is None:
            raise CoreError(self._reference_error or "reference image not found", "no_reference")
        if len(self._reference) < end:
            raise CoreError("the repair needs the full 16 MiB dump (reference image too short)", "no_reference")
        return self._reference[:end]

    # ------------------------------------------------------------ which keyboard
    def _keyboard_changed(self, event):
        """What was read from a keyboard is forgotten by the session. What the panel remembers having written to
        this one comes back from the disk."""
        if event.kind == "plugged" and self.link.holds(event.plug):
            self.state.use(device_key(event.keyboard))

    def _last_sent(self, name):
        """What this keyboard got last from the panel, for what it cannot tell by itself."""
        d = self.state.data
        if name in ("gif", "boot", "lighting"):
            return d.get(name)
        if name == "theme":
            return self.state.theme()
        if name == "home":
            return d.get("home") if (d.get("home") or {}).get("active") else None
        if name == "clock":                                    # kept with its theme, None: written without it
            t = self.state.theme() or {}
            return (dict(t["clock"], on=True) if t["clock"] else {"on": False}) if "clock" in t else None
        return d.get("config", {}).get(name) or d.get("layers", {}).get(name)

    # ------------------------------------------------------------ the live features
    def _live_settings(self, name):
        """Kept on this PC, whichever keyboard is on the cable."""
        kept = self.state.data.get("live")
        return kept.get(name) if isinstance(kept, dict) else None

    def _keep_live_settings(self, name, data):
        d, before = self.state.data, self.state.data.get("live")
        d["live"] = dict(before if isinstance(before, dict) else {}, **{name: data})
        try:
            self.state.save()
        except OSError:
            d["live"] = before
            raise

    def night(self):
        """Is it the hour of the dark version of the standby clock? The hours are the ones of the clock this keyboard has, or the usual ones."""
        if "clock" not in self.features:
            return False
        clock = self.features["clock"]
        hours = schema.kept(clock.settings, self.board.shown("clock"))
        return clock.code.resource.is_night(time.localtime().tm_hour, hours["night_on"], hours["night_off"])

    # ------------------------------------------------------------ status
    def status(self):
        """Everything the page shows, except the data of each feature (feature_state). It lists what USB sees, and
        says nothing to the keyboard."""
        kb, err, conflicts = None, None, self.backend.conflicts()
        try:
            found = self.session.look()
            if len(found) == 1:
                f = found[0]
                fam = kb_family(f)
                kb = {"name": f["name"], "product": f["product"], "firmware": fw_name(f["version"]),
                      "vid": "%04X" % f.get("vid", g.VID), "pid": "%04X" % f["pid"], "family": fam,
                      "frieren": fam == "frieren", "validated": validated(f), "key": device_key(f),
                      "plug": self.link.plug, "needs": needs(f), "risk": self.session.locks.level(f),
                      "report_url": self.report_url(f)}
            elif len(found) > 1:
                err = "several"
        except g.RestoreError as e:
            err = str(e)
        try:
            self.reference(g.MENUS_END)
            ref = "full" if len(self._reference) >= g.BOOT_END else "menus"
        except g.RestoreError:
            ref = None
        home = self.state.data.get("home") or {}
        job = self.job.snapshot() if self.job else None
        if job and self.job.keyboard and self.job.phase in ("done", "error"):
            job["report_url"] = self.report_url(self.job.keyboard, self.job)
        states = self.board.states()
        return {"app": "gk600-panel", "version": __version__, "windows": windows.HERE, "keyboard": kb, "keyboard_error": err,
                "conflicts": conflicts, "reference": ref,
                "job": job,
                "features": states, "pending": [k for k, s in states.items() if s["pending"]], "background": self.background.info(),
                "home": {"name": home.get("name"), "active": bool(self.drafts.own_picture())},
                "themes": [t.info() for t in self.themes()],
                "theme_submit": COMMUNITY_SUBMIT,
                "theme": self.state.theme(),
                "lighting": self.state.data.get("lighting") or light.DEFAULT_JSON,
                "effects": [{"key": k, "en": en, "fr": fr} for k, en, fr in light.EFFECTS],
                "update": self.update_info(), "news": RELEASE if self.show_news else None}

    def feature_state(self, name):
        """One feature, with its data, and the number of the keyboard it is about (plug).
        prepared    for a file: what is ready to be written, how it was prepared, what to say about it. For the themes: the
                    draft of the screen, whatever is in it (`theme`: the one that was chosen, or None)
        For anything that goes in the write of the screen, besides the themes:
        draft       what the draft that is ready puts there: where it comes from (`from`, None: it does not touch it), its name,
                    what it was made from (`sign`)
        known       the theme this keyboard has, as far as the panel knows, and whether it has something for this feature. Its
                    name is None when these are the original menus of a GK600. None: the panel does not know
        For a layer:
        theme       the theme this draft is drawn with, and what it has of this layer
        For a file:
        source      where the draft takes it from; sources: from where it could"""
        out, f, item = self.board.full(name), self.features[name], self._item("theme")
        out["plug"] = self.link.plug if self.link.keyboard else None
        if f.region:
            known = self.drafts.known()
            out["known"] = ({"name": known[0].text("name", known[1]), "has": f.kind == "media" or known[0].has(f.asset or "")} if known
                            else {"name": None, "has": False} if self.state.original() else None)
            out["draft"] = dict(item["parts"][name], item=item["id"], sent=item["sent"], info=item["info"].get(name),
                                sign=item["files"].get(name) or item["look"]) if item else None
        if f.kind == "layer":
            out["theme"] = dict(item["options"], lang=item["lang"], theme=item["look"], name=item["look_name"], item=item["id"],
                                has=name in item["art"], ready=bool(item["layers"].get(name)),
                                settings=item["wanted"].get(name)) if item and item["look"] else None
        elif f.kind == "media":
            out["prepared"] = self._prepared(self._item(name))
        if name in drafts.FILES:
            out["source"], out["sources"] = self._sources(name, item)
        if name == "theme":                                    # the ones of this PC, and the home picture that could be kept
            own = self.state.data.get("home") or {}
            clips = [dict(c, sign=sign(c["sha256"])) for c in self.clips.all()]
            out.update(themes=[t.info() for t in self.themes()], clips=clips, submit=COMMUNITY_SUBMIT, device=self.state.data.get("keyboard"),
                       home=own.get("name") or "" if self.drafts.own_picture() else None)
        return out

    def _sources(self, name, screen):
        waits = bool(screen) and self._is_waiting(screen)
        theme = next((t for t in self.themes() if t.id == screen["theme"]), None) if waits else None
        kept = name == "boot" or not theme or self.drafts.own_picture() is not None       # there is something to keep there
        now = "file" if self.board.state(name)["pending"] else screen["wish"][name] if waits else "kept"
        return now, ["theme"] * bool(theme and (name == "home" or theme.has(name))) + ["file"] + ["kept"] * kept

    def feature_picture(self, name, view):
        """(bytes, type), or None. What the screen will show, drawn from the very bytes that are ready to be written."""
        f, item = self.features[name], self._item("theme")
        if not item or f.kind not in ("layer", "media") or view not in f.pictures:
            return None
        if f.kind == "layer":
            data = item["layers"].get(name)
        else:                                                  # its own region, when this write goes there; a theme: all of it
            there = item["parts"][name]["from"] if f.region else True
            data = item["payload"][hw.memmap.REGIONS[f.region].start if f.region else 0:] if there else None
        shown = f.code.picture(data, view) if data else None
        if shown is None:
            return None
        if not isinstance(shown, list):
            return drafts.png(shown), "image/png"
        if view not in item["films"]:                          # an animation: made once
            out = io.BytesIO()
            save_film(shown, out)
            item["films"][view] = out.getvalue()
        return item["films"][view], "image/gif"

    # ------------------------------------------------------------ new versions
    def update_info(self):
        """folder: where the files of a newer version go. The ZIP of a release holds panneau/, gk600/ and the rest directly, not in a
        folder of its own: it is put over this one, whatever its name is here, and nothing ends up in a second folder."""
        u = self.state.data.get("update") or {}
        enabled = u.get("enabled", True)
        latest = u.get("latest") or {}
        newer = version_tuple(latest.get("tag")) and version_tuple(latest.get("tag")) > version_tuple(RELEASE)
        return {"enabled": enabled, "current": RELEASE,
                "available": bool(enabled and newer and u.get("dismissed") != latest.get("tag")),
                "tag": latest.get("tag") if newer else None, "url": latest.get("url") if newer else None, "folder": ROOT}

    def check_update(self, now=None, force=False, fetch=None):
        """At most once a day (or when forced): asks GitHub for the latest release. Never raises."""
        u = self.state.data.setdefault("update", {})
        if not u.get("enabled", True):
            return False
        now = time.time() if now is None else now
        last = u.get("checked")
        if not force and last is not None and 0 <= now - last < UPDATE_EVERY_S:
            return False
        u["checked"] = now
        try:
            u["latest"] = (fetch or fetch_latest)()
            self.log("new version check: latest release %s (this panel: %s)" % (u["latest"]["tag"], RELEASE))
        except Exception as e:
            self.log("new version check failed (ignored): %s" % e)
        try:
            self.state.save()
        except OSError:
            pass
        return True

    def update_setting(self, enabled=None, dismiss=None):
        u = self.state.data.setdefault("update", {})
        if enabled is not None:
            u["enabled"] = bool(enabled)
            self.log("new version check %s" % ("on" if enabled else "off"))
        if dismiss:
            u["dismissed"] = str(dismiss)[:20]
        self.state.save()
        return self.update_info()

    def news_seen(self):
        self.show_news = False
        self.state.data["seen_release"] = RELEASE
        self.state.save()

    # ------------------------------------------------------------ Windows, when the user clicks
    def make_shortcut(self):
        """True: there was one already."""
        again = windows.shortcut(LAUNCHER, pages.ICON)
        self.log("shortcut on the desktop: %s" % ("written again" if again else "made"))
        return again

    def open_folder(self):
        """Where the files of a newer version go: see update_info()."""
        windows.show(ROOT)
        self.log("the panel's folder was opened, for an update")

    # ------------------------------------------------------------ risk mode
    def accept_risk(self, word, key):
        """The user lifts the locks of the keyboard on the cable, knowingly: see gk600/core/locks.py."""
        level = self.session.locks.accept(self.backend.keyboards(), word, key)
        self.session.wake()
        return level

    def clear_risk(self):
        self.session.locks.clear()

    def report_url(self, kb, job=None):
        """A pre-filled GitHub issue: the user reads it, completes it and sends it himself."""
        name = (kb.get("product") or kb.get("name") or "keyboard").strip()
        fw = fw_name(kb.get("version") or 0)
        ids = "%04X:%04X" % (kb.get("vid", g.VID), kb["pid"])
        lines = ["**Keyboard:** %s" % name, "**USB:** %s" % ids, "**Firmware:** %s" % fw,
                 "**Panel:** %s" % __version__, ""]
        if job:
            what = {"gif": "GIF", "home": "home picture", "boot": "boot animation", "theme": "theme",
                    "repair": "repair"}.get(job.kind, job.kind)
            lines += ["**Last write:** %s, %s%s" % (what, "done" if job.phase == "done" else "error " + str(job.error),
                                                    " (risk mode)" if job.risk else ""), ""]
        lines += ["What I tried (tick what works):", "- [ ] GIF", "- [ ] RGB effects", "- [ ] per-key colours",
                  "- [ ] keys / Fn layer / macros", "- [ ] home picture", "- [ ] boot animation", "- [ ] theme",
                  "- [ ] repair", "", "What I saw on the screen (a photo helps):", ""]
        title = "Report: %s, firmware %s (%s)" % (name, fw, ids)
        return REPO + "/issues/new?" + urllib.parse.urlencode({"title": title, "body": "\n".join(lines)})

    # ------------------------------------------------------------ what is ready to be written
    def _item(self, kind):
        """What is ready to be written, of this kind, or None. "theme": the draft of the screen (gk600/app/draft.py)."""
        return next((i for i in self.items.values() if i["kind"] == kind), None)

    @staticmethod
    def _prepared(item):
        """What the page may know about it: enough to show it again after it was loaded again."""
        keys = ("name", "info", "options") + (("parts", "included", "files", "device", "wish", "sent", "whole") if item and item["kind"] == "theme" else ())
        return dict({k: item[k] for k in keys}, item=item["id"], theme=item.get("theme"), clip=sign(item["clip"]["sha256"]) if item.get("clip") else None,
                    layers=[k for k, blob in item.get("layers", {}).items() if blob]) if item else None

    def _put(self, item):
        """One of each kind at a time."""
        self.items = dict({k: v for k, v in self.items.items() if v["kind"] != item["kind"]}, **{item["id"]: item})

    def _take_away(self, kind):
        gone = self._item(kind)
        self.items = {k: v for k, v in self.items.items() if v["kind"] != kind}
        if gone and kind == "theme":
            self._told()

    def _told(self):
        """The draft of the screen is another one, or gone: what each part of it says of it has changed."""
        for f in self.features.folders():
            if "screen.write" in f.needs:
                self.board.touch(f.id)

    def _waits(self, name, item_id, title):
        """What was chosen waits until it is written."""
        self.board.draft(name, {"item": item_id, "name": title})

    def _is_waiting(self, item):
        """Is this draft still to be written? Once it was, what changes after that is for another one."""
        return not item["sent"] and any(self.board.state(n)["pending"] for n in item["included"])

    def draft(self, name, data):
        """A change that is not sent yet. None drops it, and the file (or the theme) that was chosen with it: the draft of
        the screen is then made again without it, or goes away when nothing else is in it."""
        if data is not None:
            if self.features[name].kind == "media":
                raise BadData("a file or a theme waits once it is prepared, not before")
            return self.board.draft(name, data)
        with self._making:
            screen = self._item("theme")
            again = bool(screen) and screen["whole"] and name in screen["included"] and self._is_waiting(screen)
            self.board.draft(name, None)
            if again:
                self._take_away(name)
                self._again(screen, without=name)
            elif name != "theme" or screen and screen["theme"]:
                self._take_away(name)

    def _again(self, screen, without=None):
        """The same draft of the screen, made again with what there is now. When nothing is left of it, it goes away."""
        wish = dict(screen["wish"])
        if without == "theme":
            wish.update(theme=None, gif=False)
        for n in drafts.FILES:
            if n == without or wish[n] == "theme":
                wish[n] = "theme" if wish["theme"] else "kept"
        try:
            self.prepare_screen(**wish)
        except (g.RestoreError, ValueError, OSError) as e:
            self.log("the draft of the screen goes away: %s" % e)
            self.board.draft("theme", None)
            self._take_away("theme")

    # ------------------------------------------------------------ the user's files
    def _prepare_file(self, item, options):
        """A feature turns the user's file into what is written. The panel keeps the file: other options can be tried on it."""
        f = self.features[item["kind"]]
        options, preview = schema.clean(f.options, options), os.path.join(self.work, item["id"] + ".preview")
        got = f.code.prepare(item["path"], options, preview)
        end = hw.memmap.REGIONS[f.region].start + len(got["layer"]) if f.region else len(got["stream"])       # written alone
        pages = hw.memmap.page_end(end) // g.PAGE
        item.update(got, options=options, info=dict(got["info"], pages=pages, minutes=drafts.minutes(pages)))
        if not f.region:                                   # the others are shown with what is around them: see preview()
            item["preview"] = preview

    def prepare_again(self, kind, options):
        """The same file, with other options."""
        old = self._item(kind)
        if not old or self.features[kind].kind != "media" or not self.features[kind].accepts:
            raise CoreError("choose the file again", "file_again")
        item = {"id": secrets.token_hex(6), "kind": kind, "name": old["name"], "path": old["path"], "clip": old["clip"]}
        self._prepare_file(item, dict(old["options"], **options))
        self._ready(item)

    def add_file(self, kind, name, data, fill=False, clip=None):
        """clip: a file of the gallery, {id, sha256, title}: it goes by its title."""
        f = self.features[kind] if kind in self.features else None
        if f is None or f.kind != "media" or not f.accepts:
            raise CoreError("unknown file kind", "bad_request")
        ext = os.path.splitext(name)[1].lower()[:8] or ".bin"
        item_id = secrets.token_hex(6)
        path = os.path.join(self.work, item_id + ext)
        with open(path, "wb") as file:
            file.write(data)
        item = {"id": item_id, "kind": kind, "name": clip["title"] if clip else os.path.basename(name)[:120], "path": path, "clip": clip}
        self._prepare_file(item, {"fill": bool(fill)})
        self._ready(item)
        return {"id": item_id, "kind": kind, "name": item["name"], "info": item["info"],
                "preview": "/api/preview/" + item_id}

    def _ready(self, item):
        with self._making:
            screen = self._item("theme")
            again = bool(screen) and screen["whole"] and screen["files"].get(item["kind"]) and self._is_waiting(screen)
            self._put(item)
            self._waits(item["kind"], item["id"], item["name"])
            self.log("file %s: %s%s %s %s" % (item["kind"], item["name"], " (%s of the gallery)" % item["clip"]["id"] if item["clip"] else "",
                                              item["options"], item["info"]))
            if again:                                          # it takes the place of the one that was in the draft
                self._again(screen)

    def preview(self, item_id, view=None):
        """(bytes, type) of what the screen will show of it, drawn once it is asked for. view: one place of a whole screen
        (draft.VIEWS); otherwise what sums it up, the home screen or the animation."""
        item = self.items.get(item_id)
        if not item:
            return None, None
        with self._making:                                     # the page may ask for it twice at once
            if view is not None:
                return self.drafts.picture(item, view) or (None, None)
            if "preview" not in item:
                path = os.path.join(self.work, item_id + ".preview")
                item["ctype"] = self.drafts.show(item, path)
                item["preview"] = path
        with open(item["preview"], "rb") as f:
            return f.read(), item["ctype"]

    # ------------------------------------------------------------ keys, colours, lighting, macros, settings
    def _sent(self, part, data):
        """The keyboard has it: kept on the disk for this keyboard. A firmware that cannot read a block back is
        shown what it was sent last."""
        d = self.state.data
        d.setdefault("config", {})[part] = data
        if part == "colours":
            d["lighting"] = {"effect": "custom", "brightness": int(data.get("brightness", 5))}
        elif part == "lighting":
            d["lighting"] = self.features["lighting"].code.tidy(data)
        self.state.try_to_save()
        self.log("wrote %s" % part)

    def _noted(self, part, data):
        """The keyboard has it already; what is new is what only this PC knows of it: the name of a macro."""
        self.state.data.setdefault("config", {})[part] = data
        self.state.try_to_save()

    def apply_lighting(self, s):
        self.config_write("lighting", s)

    def config_read(self, names):
        names = [p for p in names if p in cfg.BLOCKS]
        if not names:
            raise BadData("invalid parts")
        raw = self.board.read(names)
        out = {p: cfg.parse(p, raw[p]) for p in names}
        now, stored = out.get("lighting"), self.state.data
        if now and now.get("effect") is not None and now != stored.get("lighting"):
            stored["lighting"] = now                     # the keyboard has the last word
            self.state.try_to_save()
        self.log("read %s" % ", ".join("%s%s" % (p, "" if raw[p] is not None else " (not supported)")
                                       for p in names))
        return {"parsed": out, "unsupported": [p for p in names if raw[p] is None],
                "cached": {p: self._last_sent(p) for p in names if raw[p] is None}}

    def config_write(self, part, data):
        if part not in cfg.BLOCKS or not isinstance(data, dict):
            raise BadData("invalid data")
        self.board.send(part, data)

    # ------------------------------------------------------------ profiles, and the automatic backup: gk600/app/profiles.py
    @property
    def backup(self):
        """What this keyboard held before the panel changed anything."""
        return self.shelf.backup

    def profiles(self):
        return self.shelf.list()

    def profile_save(self, profile):
        return self.shelf.save(profile)

    def profile_get(self, pid):
        return self.shelf.get(pid)

    def profile_delete(self, pid):
        self.shelf.delete(pid)

    def profile_apply(self, profile, plug=None):
        return self.shelf.apply(profile, plug)

    @staticmethod
    def macro_bytes(macros):
        return {"used": cfg.macro_bytes(macros or []), "capacity": cfg.macro_capacity()}

    # ------------------------------------------------------------ themes
    def themes(self):
        """The ones of this PC: built in, then installed by the user."""
        return themes.list_themes(THEMES, self.user_themes)

    def find_theme(self, theme_id):
        return themes.find(theme_id, THEMES, self.user_themes)

    # ------------------------------------------------------------ the draft of the screen
    def wanted_layers(self):
        """The settings of every layer a feature can add to a theme on this keyboard."""
        return self.drafts.wanted()

    def prepare_theme(self, theme_id, lang="en", boot=True, with_gif=True, keep_home=False,
                      clock=None, layers=None):
        """Builds everything a theme write sends, like a file: what is previewed is what is written. The user's files that
        wait are not in it: the older page sends them one by one.
        layers: {feature: settings} for what the features add to it; clock: the settings of that one."""
        wanted = {}
        for name, data in dict(layers or {}, **({"clock": clock} if clock else {})).items():
            if name not in self.features or self.features[name].kind != "layer":
                raise BadData("no layer called %s" % str(name)[:40])
            if data is not None:
                wanted[name] = self.features[name].check(data)
        self.find_theme(str(theme_id or ""))                   # there has to be one here
        with self._making:
            return self._keep_screen(self.drafts.build(
                theme_id, lang, "kept" if keep_home else "theme", "theme" if boot else "kept", with_gif, wanted=wanted), whole=False)

    def prepare_screen(self, theme=None, lang="en", home=None, boot=None, gif=False):
        """Everything one write of the screen sends, with the user's own files: see gk600/app/draft.py for `home` and `boot`
        (not said: the theme's when there is one, else the ones of the keyboard). A file that is not in it any more does not
        wait any more; it stays there, ready to be taken again."""
        usual = "theme" if theme else "kept"
        with self._making:
            files = {n: self._item(n) for n in drafts.FILES}
            item = self.drafts.build(theme, lang, home or usual, boot or usual, gif, files, self.wanted_layers())
            for n in drafts.FILES:
                if item and item["files"][n]:
                    self._waits(n, files[n]["id"], files[n]["name"])
                else:
                    self.board.draft(n, None)
            if not item:                                       # nothing is chosen any more
                self.board.draft("theme", None)
                self._take_away("theme")
                return {"id": None}
            return self._keep_screen(item, whole=True)

    def drop_screen(self):
        """Nothing waits for the screen any more, all of it at once. The user's files stay ready: one click puts them back."""
        with self._making:
            self.board.drop([f.id for f in self.features.folders() if "screen.write" in f.needs])
            self._take_away("theme")
        self.log("the draft of the screen was dropped")

    def _keep_up(self):
        """This keyboard's screen is not what it was. A draft that waits, made with what it had (`device`), is made again: as it is,
        it would bring the older theme back. The write itself is over: whatever goes wrong here is not a failure of it."""
        try:
            with self._making:
                screen = self._item("theme")
                if screen and screen["whole"] and screen["device"] and self._is_waiting(screen):
                    self._again(screen)
        except Exception:
            self.log("internal error:\n%s" % traceback.format_exc())

    def prepare_repair(self):
        """The repair is looked at first, like everything that is written to the screen, and what was looked at is what is sent."""
        item = self.drafts.repair()
        with self._making:
            self._put(item)
        return {"id": item["id"], "kind": "repair", "info": item["info"], "preview": "/api/preview/" + item["id"]}

    def _keep_screen(self, item, whole):
        """whole: everything the user chose for the screen is in it."""
        item["whole"] = whole
        self._put(item)
        if item["theme"]:
            self._waits("theme", item["id"], item["name"])
        else:
            self.board.draft("theme", None)
        self._told()
        self.log("screen (%s): %s; GIF: %s; %d pages" % (item["lang"], ", ".join(
            "%s %s" % (n, "not touched" if not p["from"] else "from the %s%s" % (p["from"], " " + str(p["name"]) if p["name"] else ""))
            + (" %s" % item["wanted"][n] if item["layers"].get(n) else "") for n, p in item["parts"].items()),
            "yes" if item["stream"] else "no", item["info"]["pages"]))
        return {"id": item["id"], "kind": "theme", "name": item["name"], "info": item["info"],
                "layers": [k for k, blob in item["layers"].items() if blob], "preview": "/api/preview/" + item["id"]}

    # ------------------------------------------------------------ shared themes
    def _forget_theme(self, theme_id):
        """It is another one now, or none: what was made from it is not ready any more, and the page is told."""
        self.drafts.forget(theme_id)
        item = self._item("theme")
        if item and item["theme"] == theme_id:
            self.draft("theme", None)
        elif item and item["look"] == theme_id and self._is_waiting(item):       # its menus go with a file of the user
            with self._making:
                self._again(item)
        self.board.touch("theme")

    def check_theme(self, data):
        """A shared theme goes through every check, and is not installed: what it is, and whether it would replace one."""
        info, replaced = sharing.unpack(data, self.user_themes, THEMES, self.verify, keep=False)
        return {"theme": info, "replaced": replaced}

    def import_theme(self, name, data, origin="file", expect=None):
        theme, replaced = sharing.unpack(data, self.user_themes, THEMES, self.verify, expect)
        self._forget_theme(theme.id)
        self.log("theme %s %s from %s (%s, %d bytes, sha256 %s)" % (
            theme.id, "replaced" if replaced else "installed", origin, os.path.basename(str(name))[:80],
            len(data), sharing.sha256(data)[:16]))
        return {"theme": theme.info(), "replaced": replaced}

    def export_theme(self, theme_id):
        try:
            return sharing.pack(self.find_theme(str(theme_id or "")))
        except (themes.ThemeError, OSError) as e:
            raise CoreError("theme export: %s" % e, "theme_user")

    def remove_theme(self, theme_id):
        try:
            sharing.remove(theme_id, self.user_themes)
        except themes.ThemeError as e:
            raise CoreError("theme: %s" % e, "theme_user")
        on_kb = self.state.theme()
        if on_kb and on_kb.get("id") == theme_id:        # its pictures are gone: it can no longer be redrawn
            on_kb["active"] = False
            self.state.save()
        self._forget_theme(theme_id)
        self.log("theme %s removed" % theme_id)

    # ------------------------------------------------------------ the gallery of the community, and its files on this PC
    def install_community(self, entry_id, load=False, replace=False, lang="en"):
        """An entry of the gallery: downloaded, compared with what the list announced, checked, and kept on this PC. load: a GIF or
        a boot animation is then ready in the draft, like a file of the user. Nothing is sent to the keyboard."""
        entry = self.gallery.entry(entry_id)
        kind, name = entry["type"], os.path.basename(entry["file"])
        if kind == "theme":
            return self.import_theme(name, self.gallery.download(entry), origin="the community gallery", expect=entry["id"])
        if load:
            self._ask_first(kind, entry["sha256"], replace)    # before anything is downloaded
        data = self.gallery.download(entry)
        try:
            with self._making:
                replaced = self.clips.install(entry, data)
        except CoreError as e:
            self.log("%s %s of the community gallery refused: %s" % (kind, entry["id"], e))
            raise
        self.log("%s %s %s from the community gallery (%s, %d bytes, sha256 %s)" % (
            kind, entry["id"], "replaced" if replaced else "installed", name, len(data), entry["sha256"][:16]))
        self.board.touch("theme")
        if load:
            self.load_clip(kind, entry["id"], replace, lang)
        return {"clip": {"type": kind, "id": entry["id"]}, "replaced": replaced, "loaded": bool(load)}

    def _ask_first(self, kind, sha256, replace):
        """What waits in the draft, a file of the user or the boot animation of a theme, is only replaced when he said so. The very
        same file replaces nothing."""
        own, screen = self._item(kind), self._item("theme")
        waits = self.board.state(kind)["pending"] and not (own and own["clip"] and own["clip"]["sha256"] == sha256)
        if kind == "boot" and screen and self._is_waiting(screen):
            waits = waits or screen["parts"]["boot"]["from"] == "theme"
        if waits and not replace:
            raise CoreError("%s: something waits in the draft already" % kind, "draft_waits")

    def load_clip(self, kind, clip_id, replace=False, lang="en"):
        """A GIF or a boot animation of the gallery that is on this PC, in the draft. From there on, it is a file of the user."""
        about, data = self.clips.read(kind, clip_id)
        title = about["name"].get(str(lang)) or about["name"].get("en") or next(iter(about["name"].values()), clip_id)
        with self._making:
            self._ask_first(kind, about["sha256"], replace)
            return self.add_file(kind, clip_id + ".gif", data, clip={"id": clip_id, "sha256": about["sha256"], "title": title})

    def remove_clip(self, kind, clip_id):
        """Off this PC. What was made ready from it is a copy: it still waits in the draft."""
        self.clips.remove(kind, clip_id)
        self.log("%s %s of the community gallery removed from this PC" % (kind, clip_id))
        self.board.touch("theme")

    # ------------------------------------------------------------ writes
    def start_job(self, kind, item_id=None, keep_home=False, plug=None):
        """plug: the number of the keyboard the user agreed to write to. It is refused when another one is there now."""
        item = None
        if kind in ("gif", "home", "boot", "theme") or kind == "repair" and item_id is not None:      # the older page does not look at the repair first
            item = self.items.get(item_id or "")
            if not item or item["kind"] != kind:
                raise CoreError("choose the file again", "file_again")
            if item.get("device") not in (None, self.state.data.get("keyboard")):
                raise CoreError("the draft of the screen was made for another keyboard", "file_again")
            if kind == "theme" and not item["theme"]:          # named after what is in it
                kind = next((n for n in reversed(drafts.FILES) if item["files"][n]), kind)
        elif kind != "repair":
            raise CoreError("unknown action", "bad_request")
        job = Job(kind, item, keep_home)
        self.session.begin(job, plug)
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job.snapshot()

    def cancel_job(self):
        return bool(self.job and self.job.ask_cancel())

    def _screen_of(self, job):
        """Everything that a job writes on the screen. A home picture or a boot animation sent alone, from the older page: with the
        theme of the keyboard under it, as it is."""
        if job.kind == "repair":
            return job.item or self.drafts.repair()
        if job.item["kind"] == "theme":
            return job.item
        sources = dict(home="file", boot="kept") if job.kind == "home" else dict(home="kept" if job.keep_home else "theme", boot="file")
        return self.drafts.build(files={job.kind: job.item}, changes=False, **sources)

    def _run(self, job):
        """A long write, in its own thread, from start to end."""
        job.run(self._write, self.log)
        for f in self.features:                                # what this keyboard's screen holds is not what it was
            if f.group == "screen":
                self.board.touch(f.id)
        self.session.wake()                                    # what was waiting for the keyboard has its turn

    def _write(self, job):
        """GIF first (04 72), then one restart and one 04 38 write: icons, menus, home picture, layers and boot
        animation. A 04 38 write needs a freshly restarted keyboard, the GIF does not."""
        item, stream = job.item, (job.item or {}).get("stream")
        for n in (n for n in job.parts if self.features[n].kind == "media"):       # the same one can be written again
            own = item["files"].get(n) if item["kind"] == "theme" else None
            self._waits(n, own or item["id"], item["parts"][n]["name"] if own else item["name"])
        with self.board.working(job.parts):
            screen = None if job.kind == "gif" else self._screen_of(job)
            if screen:
                job["screen"].total = len(screen["payload"]) // g.PAGE
                self.session.may_write_screen(job)             # before anything is sent, or asked to the user
            if stream:
                check_stream(stream)
                self.session.send_gif(job, stream)
                self.state.data["gif"] = {"name": job.item["name"], "time": time.strftime("%Y-%m-%d %H:%M")}
                self.state.try_to_save()
            if screen:
                self.session.send_screen(job, screen["payload"])
                try:                                           # before anybody is told that nothing waits any more
                    self.drafts.remember(screen)
                except OSError as e:                           # the write itself succeeded
                    self.log("could not save the panel state: %s" % e)
                self.state.try_to_save()
        if screen:
            self._keep_up()

    def start(self):
        """The part that works by itself: the session's thread, and the ones of the live features that are turned on."""
        self.session.start()
        self.board.widgets.start()

    def close(self):
        """What is shown on the keyboard's screen goes first, then the icon beside the clock."""
        self.board.widgets.close()
        self.background.close()
        self.session.close()
        self._in_use.close()
        shutil.rmtree(self.work, ignore_errors=True)

    def sweep(self):
        """The folders left in TEMP by panels that could not delete theirs: their black window was closed, the PC was switched off. One
        that still runs has a file open in its own (IN_USE), and Windows lets nobody delete it; versions 1.x had none, theirs has to be
        a day old. Only on Windows: the other systems empty that place by themselves."""
        if not windows.HERE:
            return
        place, gone = tempfile.gettempdir(), 0
        for path in [os.path.join(place, n) for n in os.listdir(place) if n.startswith(WORK)]:
            try:
                if path == self.work or not os.path.isdir(path):
                    continue
                old = time.time() - os.stat(path).st_mtime > OLD_S
                try:
                    os.remove(os.path.join(path, IN_USE))
                except FileNotFoundError:
                    if not old:
                        continue
                shutil.rmtree(path)
                gone += 1
            except OSError:                                    # in use, or gone meanwhile
                pass
        if gone:
            self.log("%d working %s of a panel that was cut short: deleted" % (gone, "folder" if gone == 1 else "folders"))


# ---------------------------------------------------------------- web server
STATIC = re.compile(r"^/app/([a-z][a-z0-9_-]{0,40}\.(?:js|css))$|^/features/([a-z][a-z0-9_]{1,23})/(view4?)\.js$")
PAGE_ERRORS = OSError, ValueError, LookupError, TypeError           # a file is missing, or is not what it should be
FEATURE = re.compile(r"^/api/features/([a-z][a-z0-9_]{1,23})(?:/([a-z]+))?$")


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, panel, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.panel = panel
        self.port = self.server_address[1]
        self.token = secrets.token_urlsafe(24)
        self.hosts = {"127.0.0.1:%d" % self.port, "localhost:%d" % self.port}
        self.origins = {"http://" + h for h in self.hosts}
        self.last_seen = time.monotonic()
        self.bye_at = None
        self.leaving = self.update = False

    def leave(self, update=True):
        """The user closes the panel: to put another version over it, or not (update). Refused during a long write. Nothing new begins
        after that, and watchdog() stops the server once the page has its answer."""
        self.leaving = True                          # first: no write can be asked for while we look
        if self.panel.session.busy:
            self.leaving = False
            raise CoreError("a long write is going on: the panel stays", "busy")
        self.update = update
        self.panel.log("closed by the user" + ", for an update" * update)


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "GK600Panel/" + __version__

    def log_message(self, fmt, *args):
        pass

    def handle(self):
        """The page can go away at any time. On Windows, this may show while its request is read: it is no error either."""
        try:
            super().handle()
        except ConnectionError:
            pass

    # ------------------------------------------------------------ helpers
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        try:
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:                           # the page was closed meanwhile: nobody to answer
            self._headers_buffer, self.close_connection = [], True

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, code, key, detail=""):
        self._json(code, {"ok": False, "error": key, "detail": detail})

    def _allowed(self, need_token=True):
        """Our own page only: right Host (no DNS rebinding), right Origin (no other website),
        and the token the page received at start-up."""
        s = self.server
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in s.hosts or (origin and origin not in s.origins):
            self._error(403, "forbidden")
            return False
        if need_token and not secrets.compare_digest(self.headers.get("X-Token", ""), s.token):
            self._error(403, "forbidden")
            return False
        if s.leaving:
            self._error(503, "offline")
            return False
        s.last_seen = time.monotonic()
        s.bye_at = None
        return True

    def _body(self, limit, drain=0):
        """What the page sent, `limit` bytes at most. A file a little too large (up to `drain`) is read all
        the same before it is refused: the page then gets our answer, not a cut connection."""
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            left = n if n <= drain else 0
            while left > 0:
                chunk = self.rfile.read(min(left, 1 << 20))
                if not chunk:
                    break
                left -= len(chunk)
            raise ValueError("too large")
        return self.rfile.read(n) if n else b""

    # ------------------------------------------------------------ routes
    def _query(self, name, default=None):
        return urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get(name, [default])[0]

    def _static(self, match):
        """The page's modules and style sheets: the same for everybody. The browser asks for them without the token."""
        name, feature, view = match.groups()
        found = None
        if feature:
            f = next((x for x in self.server.panel.features.folders() if x.id == feature and view in x.views), None)
            try:
                with open(os.path.join(f.folder, view + ".js") if f else "", "rb") as file:
                    found = file.read(), pages.TYPES[".js"]
            except OSError:
                pass
        else:
            try:
                found = pages.static(name)
            except PAGE_ERRORS:
                return self._error(500, "missing_page")
        if not found:
            return self._error(404, "not_found")
        self._send(200, *found)

    def _page(self):
        """The panel's page. /?ui=1: the one of versions 1.x, as long as it is there."""
        if self._query("ui") != "1":
            return pages.page(self.server.token, REPO)
        with open(WEB, encoding="utf-8") as f:
            html = f.read()
        return html.replace("__GK600_TOKEN__", self.server.token).replace("__GK600_VERSION__", __version__).encode("utf-8")

    def do_GET(self):
        """Nothing here talks to the keyboard: what a GET shows is what the last exchange learnt."""
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/", "/index.html"):
            if not self._allowed(need_token=False):
                return
            try:
                html = self._page()
            except PAGE_ERRORS:
                return self._error(500, "missing_page")
            return self._send(200, html, "text/html; charset=utf-8")
        if path in pages.ICONS:
            if self._allowed(need_token=False):
                icon = pages.icon(path)
                self._send(200, *icon) if icon else self._error(404, "not_found")
            return
        if path == "/api/ping":                     # lets a second launch find this one
            if self._allowed(need_token=False):
                self._json(200, {"app": "gk600-panel"})
            return
        if STATIC.match(path):
            if self._allowed(need_token=False):
                self._static(STATIC.match(path))
            return
        if not self._allowed():
            return
        panel = self.server.panel
        if path == "/api/status":
            return self._json(200, panel.status())
        if path == "/api/log":
            return self._json(200, {"lines": panel.lines[-LOG_LINES:]})
        if path == "/api/features":                 # the live ones apart: the pages draw one form for each of the others, with its button
            info = [f.info() for f in panel.features.folders()]
            return self._json(200, {"features": [f for f in info if f["kind"] != "live"], "live": [f for f in info if f["kind"] == "live"]})
        m = FEATURE.match(path)
        if m and m.group(1) in panel.features:
            if not m.group(2):
                return self._json(200, {"ok": True, "state": panel.feature_state(m.group(1))})
            picture = panel.feature_picture(m.group(1), self._query("view")) if m.group(2) == "picture" else None
            return self._send(200, *picture) if picture else self._error(404, "not_found")
        if path == "/api/catalog":
            return self._json(200, dict(lay.catalog(), macro_capacity=cfg.macro_capacity(), macro_slots=cfg.MACRO_SLOTS,
                                        macro_packets=cfg.MACRO_PACKETS, packet=cfg.PACKET,
                                        macro_buttons=list(cfg.MACRO_BUTTONS), macro_delays=[cfg.MIN_DELAY, cfg.MAX_DELAY]))
        if path == "/api/profiles":
            return self._json(200, {"profiles": panel.profiles(), "blocks": list(cfg.ORDER)})
        if path == "/api/config/cached":
            return self._json(200, {"config": panel.state.data.get("config", {})})
        if path.startswith("/api/theme/preview/"):
            try:
                data = panel.find_theme(path.rsplit("/", 1)[1]).asset("preview", self._query("lang", "en"))
            except (OSError, themes.ThemeError):
                data = None
            if data is None:
                return self._error(404, "not_found")
            return self._send(200, data, "image/png")
        if path.startswith("/api/theme/export/"):
            try:
                return self._send(200, panel.export_theme(urllib.parse.unquote(path.rsplit("/", 1)[1])), "application/zip")
            except g.RestoreError as e:
                return self._error(400, error_key(e), str(e))
        if path == "/api/community":
            try:
                items = panel.gallery.shown(self._query("force") == "1")
            except g.RestoreError as e:
                return self._error(502, error_key(e), str(e))
            only = [e for e in items if e["type"] == "theme"]      # for the older page, that shows nothing else
            return self._json(200, {"ok": True, "items": items, "themes": only, "submit": COMMUNITY_SUBMIT})
        if path.startswith("/api/community/clip/"):
            data = panel.clips.preview(*path.rsplit("/", 2)[1:])
            return self._send(200, data, "image/png") if data else self._error(404, "not_found")
        if path.startswith("/api/community/preview/"):
            try:
                return self._send(200, panel.gallery.preview(path.rsplit("/", 1)[1], self._query("lang", "en")), "image/png")
            except Exception:
                return self._error(404, "not_found")
        if path.startswith("/api/preview/"):
            data, ctype = panel.preview(path.rsplit("/", 1)[1], self._query("view"))
            if data is None:
                return self._error(404, "not_found")
            return self._send(200, data, ctype)
        self._error(404, "not_found")

    def _feature(self, name, verb, body):
        """POST /api/features/<id>/<verb>. The answer is where the feature stands afterwards."""
        panel = self.server.panel
        if verb == "draft":
            panel.draft(name, body.get("data"))
        elif verb == "read":
            panel.board.read([name], keep=bool(body.get("keep")))
        elif verb == "send":
            panel.board.send(name, again=bool(body.get("again")))
        elif verb == "act":
            panel.board.act(name, body.get("action"))
        elif verb == "prepare":
            panel.prepare_again(name, body)
        elif verb == "set":                         # a live feature: kept on this PC, followed at once
            panel.board.set(name, body.get("data"))
        else:
            return self._error(404, "not_found")
        self._json(200, {"ok": True, "state": panel.feature_state(name)})

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        panel = self.server.panel
        if u.path == "/api/bye":                    # sent by the page as it closes (no custom header)
            try:
                token = self._body(256).decode("ascii", "ignore")
            except ValueError:
                token = ""
            origin = self.headers.get("Origin")
            if (self.headers.get("Host") in self.server.hosts and (not origin or origin in self.server.origins)
                    and secrets.compare_digest(token, self.server.token)):
                self.server.bye_at = time.monotonic()
            return self._send(204, b"", "text/plain")
        if not self._allowed():
            return
        try:
            if u.path == "/api/file":
                q = urllib.parse.parse_qs(u.query)
                name = urllib.parse.unquote(self.headers.get("X-File-Name", "file"))
                data = self._body(MAX_UPLOAD, drain=4 * MAX_UPLOAD)
                if not data:
                    return self._error(400, "bad_file", "empty file")
                res = panel.add_file(q.get("kind", [""])[0], name, data, q.get("fill", ["0"])[0] == "1")
                return self._json(200, dict(res, ok=True))
            if u.path == "/api/theme/import":
                name = urllib.parse.unquote(self.headers.get("X-File-Name", "theme"))
                try:
                    data = self._body(sharing.MAX_PACK, drain=MAX_UPLOAD)
                except ValueError:
                    return self._error(400, "theme_file", "theme file: larger than %d MB" % (sharing.MAX_PACK >> 20))
                if not data:
                    return self._error(400, "theme_file", "theme file: empty")
                only_check = self._query("check") == "1"       # what it is, before the user agrees to install it
                return self._json(200, dict(panel.check_theme(data) if only_check else panel.import_theme(name, data), ok=True))
            body = json.loads(self._body(1 << 20) or b"{}")
            if not isinstance(body, dict):
                raise BadData("invalid data")
            m = FEATURE.match(u.path)
            if m and m.group(2) and m.group(1) in panel.features:
                return self._feature(m.group(1), m.group(2), body)
            if u.path == "/api/theme/remove":
                panel.remove_theme(body.get("id"))
                return self._json(200, {"ok": True})
            if u.path == "/api/community/install":
                return self._json(200, dict(panel.install_community(
                    body.get("id"), body.get("load") is True, body.get("replace") is True, body.get("lang")), ok=True))
            if u.path == "/api/community/load":
                return self._json(200, dict(panel.load_clip(
                    body.get("type"), body.get("id"), body.get("replace") is True, body.get("lang")), ok=True))
            if u.path == "/api/community/remove":
                panel.remove_clip(body.get("type"), body.get("id"))
                return self._json(200, {"ok": True})
            if u.path == "/api/light":
                panel.apply_lighting(body)
                return self._json(200, {"ok": True})
            if u.path == "/api/theme":
                layers = body["layers"] if "layers" in body else panel.wanted_layers()
                res = panel.prepare_theme(body.get("id"), body.get("lang"), body.get("boot", True),
                                          body.get("gif", True), bool(body.get("keep_home")), layers=layers)
                return self._json(200, dict(res, ok=True))
            if u.path == "/api/screen":
                wish = {k: body[k] for k in ("theme", "lang", "home", "boot", "gif") if k in body}
                return self._json(200, dict(panel.prepare_screen(**wish), ok=True))
            if u.path == "/api/screen/drop":
                panel.drop_screen()
                return self._json(200, {"ok": True})
            if u.path == "/api/repair":
                return self._json(200, dict(panel.prepare_repair(), ok=True))
            if u.path == "/api/job":
                return self._json(200, {"ok": True, "job": panel.start_job(body.get("kind"), body.get("id"),
                                                                            bool(body.get("keep_home")), body.get("plug"))})
            if u.path == "/api/job/cancel":
                return self._json(200, {"ok": panel.cancel_job()})
            if u.path == "/api/risk":
                return self._json(200, {"ok": True, "level": panel.accept_risk(body.get("word"), body.get("key"))})
            if u.path == "/api/update":
                return self._json(200, {"ok": True, "update": panel.update_setting(
                    body.get("enabled") if "enabled" in body else None, body.get("dismiss"))})
            if u.path == "/api/update/folder":
                panel.open_folder()
                return self._json(200, {"ok": True})
            if u.path == "/api/shortcut":
                return self._json(200, {"ok": True, "again": panel.make_shortcut()})
            if u.path == "/api/close":
                self.server.leave(update=body.get("update") is not False)
                return self._json(200, {"ok": True})
            if u.path == "/api/background":
                panel.background.set(body.get("paused"), body.get("lang"))
                return self._json(200, {"ok": True, "background": panel.background.info()})
            if u.path == "/api/news/seen":
                panel.news_seen()
                return self._json(200, {"ok": True})
            if u.path == "/api/risk/clear":
                panel.clear_risk()
                return self._json(200, {"ok": True})
            if u.path == "/api/config/read":
                return self._json(200, dict(panel.config_read(body.get("parts") or []), ok=True))
            if u.path == "/api/config/write":
                panel.config_write(body.get("part"), body.get("data"))
                return self._json(200, {"ok": True})
            if u.path == "/api/config/bytes":                 # what a block would look like (no keyboard)
                return self._json(200, {"ok": True, "bytes": panel.macro_bytes(body.get("macros"))})
            if u.path == "/api/profiles/save":
                return self._json(200, {"ok": True, "id": panel.profile_save(body.get("profile"))})
            if u.path == "/api/profiles/get":
                return self._json(200, {"ok": True, "profile": panel.profile_get(body.get("id"))})
            if u.path == "/api/profiles/delete":
                panel.profile_delete(body.get("id"))
                return self._json(200, {"ok": True})
            if u.path == "/api/profiles/apply":
                prof = body.get("profile") if body.get("profile") is not None else panel.profile_get(body.get("id"))
                return self._json(200, {"ok": True, "parts": panel.profile_apply(prof, body.get("plug"))})
            self._error(404, "not_found")
        except (g.RestoreError, ValueError) as e:             # every one of ours has a code
            self._error(400, error_key(e), str(e))
        except Exception as e:
            panel.log("request error:\n%s" % traceback.format_exc())
            self._error(500, "internal", "%s: %s" % (type(e).__name__, e))


def watchdog(server, stays=lambda: False):
    """Stops the server when the page is gone (closed tab, or no request for a while), or when the user closed the panel. stays(): the
    icon beside the clock is there, no page is needed. When it goes, a page that was closed has its few seconds from then on."""
    while True:
        time.sleep(1)
        job = server.panel.job
        if job and job.active:
            continue
        now = time.monotonic()
        if stays() and not server.leaving:
            server.bye_at, server.last_seen = server.bye_at and now, max(server.last_seen, now - IDLE_EXIT_S + BYE_S)
            continue
        if server.leaving or (server.bye_at and now - server.bye_at > BYE_S) or now - server.last_seen > IDLE_EXIT_S:
            server.shutdown()
            return


def find_browser():
    """The browser that gives the page a window of its own, with its icon in the taskbar: Edge, or Chrome when it is the one the user has
    chosen for the web. None: the page opens in a tab of his browser."""
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.environ.get("LocalAppData")):
        if base:
            p = os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")
            if os.path.isfile(p):
                return p
    mine = windows.browser()
    return mine if os.path.basename(mine).lower() == "chrome.exe" else None


def open_page(url):
    browser = find_browser()
    if browser:
        try:
            subprocess.Popen([browser, "--app=" + url, "--window-size=1180,860"])
            return
        except OSError:
            pass
    webbrowser.open(url)


def show_page(server):
    """The panel's window, from the icon beside the clock: the one that is open, or a new one."""
    heard = server.bye_at is None and time.monotonic() - server.last_seen < HEARD_S
    if not (heard and windows.front(TITLES)):
        open_page("http://127.0.0.1:%d/" % server.port)


def already_running(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1) as s:
            s.sendall(b"GET /api/ping HTTP/1.0\r\nHost: 127.0.0.1:%d\r\n\r\n" % port)
            return b"gk600-panel" in s.makefile("rb").read(4096)     # up to the end: the headers may come first, alone
    except OSError:
        return False


def make_server(panel, port=PORT):
    try:
        return Server(panel, port)
    except OSError:
        return Server(panel, 0)                  # port taken by something else: any free port


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if already_running(PORT):
        print("The panel is already running: opening it again.", flush=True)
        open_page("http://127.0.0.1:%d/" % PORT)
        return 0
    panel = Panel()
    server = make_server(panel)
    url = "http://127.0.0.1:%d/" % server.port
    panel.log("panel %s started on %s" % (__version__, url))
    print("GK600 panel %s: %s" % (__version__, url), flush=True)
    print("Garde cette fenêtre ouverte pendant que tu utilises le panneau. / "
          "Keep this window open while you use the panel.", flush=True)
    panel.start()
    panel.background.start(lambda: show_page(server), lambda: server.leave(update=False))
    threading.Thread(target=watchdog, args=(server, lambda: panel.background.stays), daemon=True).start()
    threading.Thread(target=panel.check_update, daemon=True).start()     # never blocks the panel
    threading.Thread(target=panel.sweep, daemon=True).start()
    open_page(url)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        panel.close()
    print("Panel stopped.", flush=True)
    if server.update:
        print("Mets maintenant le contenu de GK600-Panel.zip dans ce dossier, en remplaçant les fichiers, puis relance le panneau. / "
              "Now put what is in GK600-Panel.zip into this folder, replacing the files, then start the panel again:\n%s" % ROOT, flush=True)
    return 0


if __name__ == "__main__":
    code = main()
    if code == 0:
        windows.close_console(CONSOLE)                  # after an error, it stays: it says what happened
    sys.exit(code)
