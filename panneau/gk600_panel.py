#!/usr/bin/env python3
"""
gk600_panel.py - EXPERIMENTAL - one window for the screen and the lighting of the MSI Forge GK600
TKL Wireless: your GIF, screen themes, the RGB effects, the keys, the home picture, the boot animation
and the repair, over USB, without MSI's software.

It runs a small web server on this PC only (127.0.0.1) and opens its page in Edge (or the default
browser). Every request must come from that page: the server checks the Host and Origin headers
and a random token given to the page at start-up, so no website can drive the keyboard.

What it uses:
  the keyboard   ../gk600/hw        USB, commands, memory map, models, and which keyboard is on the cable
  the session    ../gk600/core      the keyboard one operation at a time, what is waiting to be sent, how far
                                    a long write is, the locks, one screen image out of several layers
  features       ../gk600/features  one folder each: the keyboard's settings, the standby clock
Not in a folder yet (gk600_parts.py shows them to the core as if they were):
  GIF            gk600_gif.py       04 72, the GIF slot at 0x3C0000, like MSI's software
  RGB effects    gk600_lighting.py  04 13, one effect for the whole keyboard
  keys, Fn layer, per-key colours, macros
                 gk600_config.py    04 11 / 27 / 23 / 15, read back with 10 / 26 / 22 / 14, every write
                                    checked by the keyboard's own sum
  profiles       saved by the panel (state/profiles), like MSI's: the keyboard holds one setup
  home picture   ../restauration/gk600_home_picture.py    04 38, [0, 0x180000)
  boot animation ../restauration/gk600_boot_animation.py  04 38, [0, end of the animation)
  themes         gk600_theme.py + themes/                 04 72 for the GIF, then 04 38 for icons, menus, home
                                                          picture, boot animation and the features' layers (the
                                                          clock) in one write
  shared themes  gk600_theme.py + state/themes            the same, imported from a file or from the community
                                                          gallery (community-themes/ in the repository, read
                                                          only when the user opens it), checked first
  repair         ../restauration/gk600_restore.py         04 38, [0, 0x3C0000) from the dump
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
sent). A newer one shows a banner with a link to its page; nothing is downloaded or installed. It can
be turned off in the About tab. After an update, a "What's new" window shows once.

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
import gk600_home_picture as hp  # noqa: E402
import gk600_boot_animation as ba  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_lighting as light  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402
import gk600_parts as parts  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600 import core, features, hw  # noqa: E402
from gk600.app import page as step4  # noqa: E402
from gk600.core import BadData, CoreError, Layer, code_of as error_key  # noqa: E402
from gk600.hw.devices import device_key, firmware_name as fw_name, kb_family, needs, validated  # noqa: E402

__version__ = "0.7.0-phase2.4.1"                   # the first part of step 4 of phase 2

PORT = 47600
REPO = "https://github.com/Iroamstaff/gk600-tft-gif-usb"
RELEASE = "v1.1.3"                                 # the GitHub release this panel ships in
RELEASES_API = "https://api.github.com/repos/Iroamstaff/gk600-tft-gif-usb/releases/latest"
UPDATE_EVERY_S = 24 * 3600
# community themes: a list kept in the repository, read only when the user opens the gallery
COMMUNITY_BASE = "https://raw.githubusercontent.com/Iroamstaff/gk600-tft-gif-usb/main/community-themes/"
COMMUNITY_INDEX = COMMUNITY_BASE + "index.json"
COMMUNITY_EVERY_S = 10 * 60
COMMUNITY_SUBMIT = REPO + "/issues/new?template=theme.yml"
CODES = {                                          # what can go wrong here, besides gk600/core/errors.py
    "file_again": "the file chosen is not there any more",
    "theme_file": "not a theme, or a damaged one",
    "theme_user": "a theme that cannot be exported or removed",
    "community_offline": "the gallery cannot be reached, or does not have that theme",
    "community_download": "the download of a theme failed",
    "community_mismatch": "the file downloaded is not the one the gallery announced",
}
PAGES_PER_S = 7.0                                  # measured on a real keyboard
MAX_UPLOAD = 64 << 20
IDLE_EXIT_S = 300                                  # no page left open: the server stops
WEB = os.path.join(HERE, "web", "index.html")
STATE_DIR = os.path.join(HERE, "state")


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


COMMUNITY_PATH = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}/[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")


def community_entries(raw):
    """The gallery's list, checked entry by entry (a bad entry is skipped, not trusted)."""
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict) or data.get("format") != 1 or not isinstance(data.get("themes"), list):
        raise ValueError("unexpected gallery list")
    out = []
    for e in data["themes"][:200]:
        try:
            tid = e["id"]
            if not th.ID_RE.match(tid) or any(x["id"] == tid for x in out):
                continue
            paths = [e["file"]] + list(e["preview"].values())
            if not all(isinstance(p, str) and COMMUNITY_PATH.match(p) and p.startswith(tid + "/") for p in paths):
                continue
            if not re.match(r"^[0-9a-f]{64}$", e["sha256"]) or not 0 < int(e["size"]) <= th.MAX_PACK:
                continue
            text = lambda v, n: {k: str(v[k])[:n] for k in ("fr", "en") if isinstance(v, dict) and v.get(k)}
            out.append({"id": tid, "name": text(e.get("name"), 80), "description": text(e.get("description"), 300),
                        "author": str(e.get("author") or "")[:60], "version": str(e.get("version") or "")[:20],
                        "file": e["file"], "sha256": e["sha256"], "size": int(e["size"]),
                        "preview": {k: v for k, v in e["preview"].items() if k in ("fr", "en")}})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out


Backend = hw.UsbBackend                            # the real keyboard; the tests plug in others


# ---------------------------------------------------------------- the long writes
class Job(core.Task):
    """What the page asks to write in the screen's memory: a GIF, a theme, the home picture, the boot animation, or
    the repair. gk600/core/tasks.py says how it goes; `phase` is the same in the words the page has always used."""

    def __init__(self, kind, item, keep_home=False):
        stream = (item or {}).get("stream")
        super().__init__(kind, ([("gif", len(stream) // g.PAGE)] if stream else [])
                         + ([] if kind == "gif" else ["restart", "check", "screen"]))
        self.item, self.keep_home = item, keep_home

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
        return dict(super().snapshot(), phase=self.phase, name=item.get("name"),
                    gif=bool(theme and item.get("stream")), gif_sent=theme and self.finished("gif"),
                    boot=bool(theme and item.get("boot")), layers=[k for k, v in item.get("layers", {}).items() if v])


class Look:
    """What a layer may be drawn with: the files of the theme that is being written, in the language of its menus."""

    def __init__(self, theme, lang):
        self.theme, self.lang = theme, lang

    def asset(self, name):
        """The file a theme.json calls `name`, or None."""
        if not self.theme.has(name):
            return None
        with open(self.theme.file(name, self.lang), "rb") as f:
            return f.read()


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
        for part in parts.BLOCKS + parts.FILES:               # the ones that have no folder yet
            if part.id not in self.features:
                self.features.add(part)
        self.board = core.Board(self.features, self.session, self.log)
        self.board.last_sent, self.board.sent = self._last_sent, self._sent
        # the automatic backup of what a keyboard held before the panel changes anything
        copies = self.session.copies
        copies.new_keyboard, copies.first_read, copies.sent = self._new_keyboard, self._back_up, self._keep_content
        self.backup = None                    # what this keyboard held
        self.backup_file = None               # ... on disk, once it holds something the panel did not know
        self.kept = set()                     # contents already in a backup, or sent by the panel, this session
        # files, themes
        self.work = tempfile.mkdtemp(prefix="gk600_panel_")
        self.items = {}
        self._reference = reference           # full 16 MiB dump (or None: loaded on demand)
        self._reference_error = None
        self._theme_media_cache = {}
        self.user_themes = os.path.join(state_dir, "themes")   # themes the user imported or installed
        self._community = None                # {"at", "entries"}: the gallery list, kept 10 minutes
        self._community_previews = {}
        self.fetch = fetch_url                # replaced in tests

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

    # ------------------------------------------------------------ status
    def status(self):
        """Everything the page shows, except the data of each feature (feature_state). It lists what USB sees, and
        says nothing to the keyboard."""
        kb, err, conflicts = None, None, self.backend.conflicts()
        try:
            found = self.session.look()
            if len(found) == 1:
                f, risk = found[0], self.risk
                fam = kb_family(f)
                kb = {"name": f["name"], "product": f["product"], "firmware": fw_name(f["version"]),
                      "vid": "%04X" % f.get("vid", g.VID), "pid": "%04X" % f["pid"], "family": fam,
                      "frieren": fam == "frieren", "validated": validated(f), "key": device_key(f),
                      "plug": self.link.plug, "needs": needs(f), "risk": risk["level"] if risk else None,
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
        return {"app": "gk600-panel", "version": __version__, "keyboard": kb, "keyboard_error": err,
                "conflicts": conflicts, "reference": ref,
                "job": job,
                "features": states, "pending": [k for k, s in states.items() if s["pending"]],
                "home": {"name": home.get("name"), "active": bool(self._home_picture())},
                "themes": [t.info() for t in th.list_themes(user_folder=self.user_themes)],
                "theme_submit": COMMUNITY_SUBMIT,
                "theme": self.state.theme(),
                "lighting": self.state.data.get("lighting") or light.DEFAULT_JSON,
                "effects": [{"key": k, "en": en, "fr": fr} for k, en, fr in light.EFFECTS],
                "update": self.update_info(), "news": RELEASE if self.show_news else None}

    def feature_state(self, name):
        """One feature, with its data, and the number of the keyboard it is about (plug). For a layer of the screen,
        also the theme ready to be written, how it was prepared, and what it has of this layer: its pictures are drawn
        from those very bytes."""
        out, f = self.board.full(name), self.features[name]
        out["plug"] = self.link.plug if self.link.keyboard else None
        if f.kind == "layer":
            item = next((i for i in self.items.values() if i["kind"] == "theme"), None)
            out["theme"] = dict({k: item[k] for k in ("theme", "name", "lang", "boot", "keep_home")}, item=item["id"],
                                gif=bool(item["stream"]), has=name in item["art"], ready=bool(item["layers"].get(name)),
                                settings=item["wanted"].get(name)) if item else None
        return out

    def feature_picture(self, name, view):
        """PNG, or None. What the screen will show of a layer that is ready to be written."""
        f = self.features[name]
        blob = next((i["layers"].get(name) for i in self.items.values() if i["kind"] == "theme"), None)
        if f.kind != "layer" or not blob or view not in f.pictures:
            return None
        out = io.BytesIO()
        im = f.code.picture(blob, view)
        im.resize((im.width * 3, im.height * 3), 0).save(out, "PNG")
        return out.getvalue()

    # ------------------------------------------------------------ new versions
    def update_info(self):
        u = self.state.data.get("update") or {}
        enabled = u.get("enabled", True)
        latest = u.get("latest") or {}
        newer = version_tuple(latest.get("tag")) and version_tuple(latest.get("tag")) > version_tuple(RELEASE)
        return {"enabled": enabled, "current": RELEASE,
                "available": bool(enabled and newer and u.get("dismissed") != latest.get("tag")),
                "tag": latest.get("tag") if newer else None, "url": latest.get("url") if newer else None}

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

    # ------------------------------------------------------------ files
    def _keep_item(self, item):
        """One of each kind at a time."""
        self.items = dict({k: v for k, v in self.items.items() if v["kind"] != item["kind"]}, **{item["id"]: item})
        self._waits(item)

    def _waits(self, item):
        """A file that was chosen waits until it is written."""
        self.board.draft(item["kind"], {"item": item["id"], "name": item["name"]})

    def draft(self, name, data):
        """A change that is not sent yet. None drops it, and the file (or the theme) that was chosen with it."""
        self.board.draft(name, data)
        if data is None and any(i["kind"] == name for i in self.items.values()):
            self.items = {k: v for k, v in self.items.items() if v["kind"] != name}
            for f in self.features.folders():
                if f.kind == "layer":                       # what it says of the theme that was ready is no longer true
                    self.board.touch(f.id)

    def add_file(self, kind, name, data, fill=False):
        if kind not in ("gif", "home", "boot"):
            raise CoreError("unknown file kind", "bad_request")
        ext = os.path.splitext(name)[1].lower()[:8] or ".bin"
        item_id = secrets.token_hex(6)
        path = os.path.join(self.work, item_id + ext)
        with open(path, "wb") as f:
            f.write(data)
        item = {"id": item_id, "kind": kind, "name": os.path.basename(name)[:120], "path": path}
        if kind == "gif":
            frames = ba.load_animation(path, fill)
            slots, used = gif.plan(frames)
            stream = gif.build_stream(slots)
            loop_ms = sum(ms for _, ms in gif.playback(stream))
            pages = len(stream) // g.PAGE
            item.update(stream=stream, preview=path + ".preview.gif", ctype="image/gif",
                        info={"frames_in": len(frames), "frames": len(used), "slots": len(slots),
                              "loop_s": round(loop_ms / 1000, 1),
                              "pages": pages, "minutes": round(pages / PAGES_PER_S / 60, 1)})
            gif.save_preview(stream, item["preview"])
        elif kind == "home":
            picture = hp.load_picture(path)
            ref = self.reference(g.MENUS_END)
            item.update(picture=picture, preview=path + ".preview.png", ctype="image/png",
                        info={"pages": hp.END // g.PAGE,
                              "minutes": round(hp.END // g.PAGE / PAGES_PER_S / 60, 1)})
            active = self._active_theme()
            if active:
                th.save_home_preview(th.compose(ref, active[0], active[1], picture), item["preview"], scale=3)
            else:
                hp.save_preview(ref, picture, item["preview"], scale=3)
        else:
            frames = ba.load_animation(path, fill)
            slots, used = ba.plan(frames)
            ref = self.reference(g.MENUS_END)
            area = ba.build_boot_area(slots)
            pages = len(ba.build_payload(ref, area)) // g.PAGE
            total = sum(ms for _, ms in ba.playback(slots))
            item.update(area=area, preview=path + ".preview.gif", ctype="image/gif",
                        info={"frames_in": len(frames), "frames": len(used), "slots": len(slots),
                              "seconds": round(total / 1000, 1),
                              "pages": pages, "minutes": round(pages / PAGES_PER_S / 60, 1)})
            active = self._active_theme()
            if active:
                ba.save_preview(slots, item["preview"],
                                th.compose(ref, active[0], active[1], self._home_picture()))
            else:
                ba.save_preview(slots, item["preview"], ref, self._home_picture())
        self._keep_item(item)
        self.log("file %s: %s %s" % (kind, item["name"], item["info"]))
        return {"id": item_id, "kind": kind, "name": item["name"], "info": item["info"],
                "preview": "/api/preview/" + item_id}

    def preview(self, item_id):
        item = self.items.get(item_id)
        if not item:
            return None, None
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
            d["lighting"] = parts.lighting_block(data)[1]
        self.state.try_to_save()
        self.log("wrote %s" % part)

    def apply_lighting(self, s):
        self.config_write("lighting", s)

    def config_read(self, names):
        names = [p for p in names if p in cfg.BLOCKS]
        if not names:
            raise BadData("invalid parts")
        raw = self.board.read(names)
        out = {p: parts.parse(p, raw[p]) for p in names}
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

    # ------------------------------------------------------------ the automatic backup
    @staticmethod
    def _content(part, data):
        """What a block means, to compare two of them (a macro block is read with what follows it)."""
        return part, json.dumps(parts.parse(part, data), sort_keys=True)

    def _keep_content(self, part, data):
        self.kept.add(self._content(part, data))

    def _new_keyboard(self):
        self.backup = self.backup_file = None

    def _back_up(self, part, data):
        """The first time a block is read since the keyboard was plugged in, it goes into this keyboard's backup: a
        profile named "Keyboard backup <date>" (state/profiles), which can be applied to put everything back. The
        raw bytes are kept in it as well. The file is only written once it holds something new: the same keyboard,
        switched off and on, is known."""
        if self.backup is None:
            stamp = time.strftime("%Y-%m-%d %H:%M")
            self.backup = {"format": "gk600-profile", "version": 1, "backup": True, "saved": stamp,
                           "name": "Keyboard backup %s" % stamp, "raw": {}}
        b = self.backup
        b["raw"][part] = data.hex()
        parsed = parts.parse(part, data)
        if part in ("keys", "fnkeys"):
            b[part] = parsed
        elif part == "colours" and parsed:               # empty: never set (see _without_black)
            b["colours"] = {"colours": parsed, "brightness": (b.get("lighting") or {}).get("brightness", 5)}
        elif part == "lighting" and parsed and parsed.get("effect") is not None:
            b["lighting"] = parsed
            if b.get("colours") and parsed.get("effect") == "custom":
                b["colours"]["brightness"] = parsed.get("brightness", 5)
        elif part == "settings" and parsed:
            b["settings"] = parsed
        elif part == "macros":
            b["macros"] = parsed
        if self.backup_file is None:
            if self._content(part, data) in self.kept:
                return
            self.backup_file = self._new_backup_file()
        try:
            os.makedirs(self._profiles_dir(), exist_ok=True)
            with open(self.backup_file, "w", encoding="utf-8") as f:
                json.dump(b, f, indent=1, ensure_ascii=False)
            self.kept.update(self._content(p, bytes.fromhex(raw)) for p, raw in b["raw"].items())
        except OSError as e:
            self.log("could not save the backup: %s" % e)

    def _new_backup_file(self):
        base, n = os.path.join(self._profiles_dir(), "backup-" + time.strftime("%Y%m%d-%H%M%S")), 1
        path = base + ".json"
        while os.path.exists(path):                      # never over the backup of another keyboard
            n += 1
            path = "%s-%d.json" % (base, n)
        return path

    # ------------------------------------------------------------ profiles
    def _profiles_dir(self):
        return os.path.join(self.state.folder, "profiles")

    @staticmethod
    def _profile_id(pid):
        if not isinstance(pid, str) or not pid or len(pid) > 80 or not all(c.isalnum() or c in "-_" for c in pid):
            raise ValueError("invalid profile")
        return pid

    @staticmethod
    def _without_black(p):
        """A keyboard that never got per-key colours gives an empty table. Sending it would show the
        per-key colours with every key black, lights off: leave it out (panels up to 0.6.2 saved it)."""
        if isinstance(p, dict) and isinstance(p.get("colours"), dict) and p["colours"].get("colours") == {}:
            p = {k: v for k, v in p.items() if k != "colours"}
        return p

    def profiles(self):
        out = []
        folder = self._profiles_dir()
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            names = []
        for n in names:
            if not n.endswith(".json"):
                continue
            try:
                with open(os.path.join(folder, n), encoding="utf-8") as f:
                    p = self._without_black(json.load(f))
            except (OSError, ValueError):
                continue
            out.append({"id": n[:-5], "name": p.get("name") or n[:-5], "saved": p.get("saved", ""),
                        "backup": bool(p.get("backup")), "parts": [k for k in cfg.ORDER if p.get(k) is not None]})
        out.sort(key=lambda p: p["saved"], reverse=True)
        return out

    @staticmethod
    def _profile_part(part, value):
        """A part of a profile, as config_write takes it."""
        return {"actions": value} if part in ("keys", "fnkeys") else {"macros": value} if part == "macros" else value

    def _check_profile(self, p):
        """Every part must build into a valid block before anything is written."""
        p = self._without_black(p)
        if not isinstance(p, dict) or p.get("format") != "gk600-profile":
            raise BadData("invalid profile")
        try:
            for part in cfg.ORDER:
                if p.get(part) is not None:
                    self.features[part].verify(self._profile_part(part, p[part]))
        except (TypeError, AttributeError, KeyError, g.RestoreError):
            raise BadData("invalid profile")
        return p

    @staticmethod
    def macro_bytes(macros):
        try:
            return {"used": cfg.macro_bytes(macros or []), "capacity": cfg.macro_capacity()}
        except (TypeError, AttributeError):
            raise ValueError("invalid macros")

    def profile_save(self, profile):
        p = self._check_profile(profile)
        name = str(p.get("name") or "Profil")[:60]
        p = dict(p, name=name, saved=time.strftime("%Y-%m-%d %H:%M"))
        slug = "".join(c if c.isalnum() else "-" for c in name.lower())[:40].strip("-") or "profil"
        pid = "%s-%s" % (slug, secrets.token_hex(3))
        os.makedirs(self._profiles_dir(), exist_ok=True)
        with open(os.path.join(self._profiles_dir(), pid + ".json"), "w", encoding="utf-8") as f:
            json.dump(p, f, indent=1, ensure_ascii=False)
        self.log("profile saved: %s" % name)
        return pid

    def profile_get(self, pid):
        try:
            with open(os.path.join(self._profiles_dir(), self._profile_id(pid) + ".json"), encoding="utf-8") as f:
                return self._without_black(json.load(f))
        except (OSError, ValueError):
            raise CoreError("unknown profile", "bad_request")

    def profile_delete(self, pid):
        path = os.path.join(self._profiles_dir(), self._profile_id(pid) + ".json")
        if not os.path.isfile(path):
            raise CoreError("unknown profile", "bad_request")
        os.remove(path)
        self.log("profile deleted: %s" % pid)

    def profile_apply(self, profile):
        p = self._check_profile(profile)
        done = [part for part in cfg.ORDER if p.get(part) is not None]
        for part in done:
            self.config_write(part, self._profile_part(part, p[part]))
        self.log("profile applied: %s (%s)" % (p.get("name"), ", ".join(done)))
        return done

    # ------------------------------------------------------------ themes
    def _theme_media(self, theme, key):
        """A theme's boot animation (planned slots) or GIF (stream), prepared once."""
        k = (theme.id, key)
        if k not in self._theme_media_cache:
            frames = ba.load_animation(theme.file(key))
            self._theme_media_cache[k] = (ba.plan(frames)[0] if key == "boot"
                                          else gif.build_stream(gif.plan(frames)[0]))
        return self._theme_media_cache[k]

    def _active_theme(self):
        """The theme on the keyboard, or None: (theme, language of its menus)."""
        t = self.state.theme()
        if not t:
            return None
        try:
            return th.find(t.get("id"), user_folder=self.user_themes), t.get("lang") or "en"
        except th.ThemeError:
            return None

    def _home_picture(self):
        """The home picture last written by the panel, if it is still on the keyboard."""
        return self.state.home_picture(hp.PIC_SIZE)

    def wanted_layers(self):
        """The settings of every layer a feature can add to a theme on this keyboard. A feature that asks the
        keyboard something first (greet) only counts once it has answered."""
        return {f.id: self.board.wanted(f.id) for f in self.features.folders() if f.kind == "layer"
                and (self.board.live(f.id) if f.greets else self.board.state(f.id)["status"] != "absent")}

    def _layers(self, theme, lang, wanted):
        """{feature: the bytes of its layer, or None}. wanted: {feature: settings}."""
        out, look = {}, Look(theme, lang)
        for f in self.features.folders():
            if f.kind == "layer":
                try:
                    out[f.id] = f.code.layer(wanted[f.id], look) if wanted.get(f.id) else None
                except (OSError, ValueError) as e:       # the settings were checked: it is the theme's file
                    raise th.ThemeError("theme %s: %s (%s)" % (theme.id, f.id, e))
        return out

    def _screen(self, theme=None, lang=None, home=None, layers=None, boot=None):
        """One image out of everything a 04 38 write puts on the screen: see gk600/core/screen.py."""
        ref, out, home_area = self.reference(g.MENUS_END), [], hw.memmap.HOME
        if theme:                                          # its battery is drawn over the home picture
            image = th.compose(ref, theme, lang, home)
            out += [Layer("menus", image[:home_area.start]), Layer("home", image[home_area.start:home_area.end])]
        elif home is not None:
            out.append(Layer("home", home))
        for name, blob in (layers or {}).items():
            f = self.features[name]
            if blob or (self.board.live(name) if f.greets else self._last_sent(name)):       # the old one goes away
                out.append(Layer(f.region, blob))
        if boot:
            out.append(Layer("boot", boot + bytes(-len(boot) % g.PAGE)))
        return core.assemble(ref, out)

    def prepare_theme(self, theme_id, lang="en", boot=True, with_gif=True, keep_home=False,
                      clock=None, layers=None):
        """Builds everything a theme write sends, like a file: what is previewed is what is written.
        layers: {feature: settings} for what the features add to it; clock: the settings of that one."""
        theme = th.find(str(theme_id or ""), user_folder=self.user_themes)
        lang = lang if lang in th.LANGS else "en"
        boot = bool(boot) and theme.has("boot")
        with_gif = bool(with_gif) and theme.has("gif")
        home = self._home_picture() if keep_home else None
        wanted = {}
        for name, data in dict(layers or {}, **({"clock": clock} if clock else {})).items():
            if name not in self.features or self.features[name].kind != "layer":
                raise BadData("no layer called %s" % str(name)[:40])
            if data is not None:
                wanted[name] = self.features[name].check(data)
        blobs = self._layers(theme, lang, wanted)
        payload = self._screen(theme, lang, home, blobs, ba.build_boot_area(self._theme_media(theme, "boot")) if boot else None)
        stream = self._theme_media(theme, "gif") if with_gif else None
        item_id = secrets.token_hex(6)
        preview = os.path.join(self.work, item_id + ".preview.png")
        th.save_home_preview(payload, preview, scale=3)
        screen_pages, gif_pages = len(payload) // g.PAGE, len(stream) // g.PAGE if stream else 0
        item = {"id": item_id, "kind": "theme", "theme": theme.id, "lang": lang, "name": theme.text("name", lang),
                "boot": boot, "keep_home": home is not None, "wanted": wanted, "layers": blobs,
                "art": [name for name in blobs if theme.has(name)], "payload": payload, "stream": stream,
                "preview": preview, "ctype": "image/png",
                "info": {"pages": screen_pages + gif_pages, "screen_pages": screen_pages, "gif_pages": gif_pages,
                         "minutes": round((screen_pages + gif_pages) / PAGES_PER_S / 60, 1)}}
        self._keep_item(item)
        for name in blobs:
            self.board.touch(name)
        self.log("theme %s (%s): boot %s, GIF %s, own home picture %s, layers %s, %d pages"
                 % (theme.id, lang, boot, with_gif, item["keep_home"],
                    {k: wanted.get(k) for k, blob in blobs.items() if blob}, item["info"]["pages"]))
        return {"id": item_id, "kind": "theme", "name": item["name"], "info": item["info"],
                "layers": [k for k, blob in blobs.items() if blob], "preview": "/api/preview/" + item_id}

    # ------------------------------------------------------------ shared themes
    def _forget_theme(self, theme_id):
        self._theme_media_cache = {k: v for k, v in self._theme_media_cache.items() if k[0] != theme_id}
        if any(i["kind"] == "theme" and i["theme"] == theme_id for i in self.items.values()):
            self.draft("theme", None)

    def import_theme(self, name, data, origin="file", expect=None):
        theme, replaced = th.unpack(data, self.user_themes, expect=expect)
        self._forget_theme(theme.id)
        self.log("theme %s %s from %s (%s, %d bytes, sha256 %s)" % (
            theme.id, "replaced" if replaced else "installed", origin, os.path.basename(str(name))[:80],
            len(data), th.sha256(data)[:16]))
        return {"theme": theme.info(), "replaced": replaced}

    def export_theme(self, theme_id):
        try:
            return th.pack(th.find(str(theme_id or ""), user_folder=self.user_themes))
        except (th.ThemeError, OSError) as e:
            raise CoreError("theme export: %s" % e, "theme_user")

    def remove_theme(self, theme_id):
        try:
            th.remove(theme_id, self.user_themes)
        except th.ThemeError as e:
            raise CoreError("theme: %s" % e, "theme_user")
        self._forget_theme(theme_id)
        on_kb = self.state.theme()
        if on_kb and on_kb.get("id") == theme_id:        # its pictures are gone: it can no longer be redrawn
            on_kb["active"] = False
            self.state.save()
        self.log("theme %s removed" % theme_id)

    def community(self, force=False, now=None):
        """The gallery: fetched when the user opens it, kept 10 minutes."""
        now = time.time() if now is None else now
        c = self._community
        if force or not c or not 0 <= now - c["at"] < COMMUNITY_EVERY_S:
            try:
                entries = community_entries(self.fetch(COMMUNITY_INDEX, 1 << 20))
            except Exception as e:
                self.log("community gallery: not reachable (%s)" % e)
                raise CoreError("community: gallery not reachable", "community_offline")
            c = self._community = {"at": now, "entries": entries}
            self.log("community gallery: %d theme(s)" % len(entries))
        builtin = {t.id for t in th.list_themes()}
        mine = {t.id: t for t in th.list_themes(user_folder=self.user_themes) if t.user}
        out = []
        for e in c["entries"]:
            t = mine.get(e["id"])
            out.append(dict({k: e[k] for k in ("id", "name", "description", "author", "version", "size")},
                            installed=bool(t), update=bool(t) and t.meta.get("pack") != e["sha256"],
                            clash=e["id"] in builtin))
        return out

    def _gallery_entry(self, theme_id):
        e = next((x for x in (self._community or {}).get("entries", []) if x["id"] == theme_id), None)
        if not e:
            raise CoreError("community: unknown theme", "community_offline")
        return e

    def community_preview(self, theme_id, lang):
        e = self._gallery_entry(theme_id)
        path = e["preview"].get(lang) or e["preview"].get("en") or next(iter(e["preview"].values()), None)
        if not path:
            raise CoreError("community: no preview", "community_offline")
        if path not in self._community_previews:
            data = self.fetch(COMMUNITY_BASE + path, 512 << 10)
            if data[:8] != b"\x89PNG\r\n\x1a\n":
                raise CoreError("community: preview is not a PNG", "community_offline")
            self._community_previews[path] = data
        return self._community_previews[path]

    def install_community(self, theme_id):
        e = self._gallery_entry(theme_id)
        try:
            data = self.fetch(COMMUNITY_BASE + e["file"], th.MAX_PACK)
        except Exception as ex:
            self.log("community: download of %s failed (%s)" % (theme_id, ex))
            raise CoreError("community: download failed", "community_download")
        if len(data) != e["size"] or th.sha256(data) != e["sha256"]:
            self.log("community: %s does not match the gallery list (size or sha256): refused" % theme_id)
            raise CoreError("community: file does not match the gallery list", "community_mismatch")
        return self.import_theme(e["file"], data, origin="the community gallery", expect=theme_id)

    # ------------------------------------------------------------ writes
    def start_job(self, kind, item_id=None, keep_home=False):
        item = None
        if kind in ("gif", "home", "boot", "theme"):
            item = self.items.get(item_id or "")
            if not item or item["kind"] != kind:
                raise CoreError("choose the file again", "file_again")
            if kind == "theme":
                keep_home = item["keep_home"]                  # the previewed choice
        elif kind != "repair":
            raise CoreError("unknown action", "bad_request")
        job = Job(kind, item, keep_home)
        self.session.begin(job)
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job.snapshot()

    def cancel_job(self):
        return bool(self.job and self.job.ask_cancel())

    def _payload(self, job):
        """What a 04 38 write sends: the theme of the keyboard stays under a new home picture or boot animation."""
        if job.kind == "theme":
            return job.item["payload"]
        if job.kind == "repair":
            return self.reference(g.BOOT_END)                  # menus + MSI animation
        theme, lang = self._active_theme() or (None, None)
        if job.kind == "home":
            return self._screen(theme, lang, job.item["picture"])
        layers = {}
        if theme:                                              # a boot animation write goes over their areas
            kept = dict(self.state.data.get("layers", {}), clock=self._last_sent("clock"))
            try:
                layers = {k: blob for k, blob in self._layers(theme, lang, kept).items() if blob}
            except th.ThemeError as e:
                self.log("layers not kept: %s" % e)
        return self._screen(theme, lang, self._home_picture() if job.keep_home else None, layers, job.item["area"])

    def _run(self, job):
        """A long write, in its own thread, from start to end."""
        job.run(self._write, self.log)
        self.session.wake()                                    # what was waiting for the keyboard has its turn

    def _write(self, job):
        """GIF first (04 72), then one restart and one 04 38 write: icons, menus, home picture, layers and boot
        animation. A 04 38 write needs a freshly restarted keyboard, the GIF does not."""
        stream = (job.item or {}).get("stream")
        about = ([] if job.kind == "repair" else [job.kind]) + (list(job.item["layers"]) if job.kind == "theme" else [])
        if job.item:
            self._waits(job.item)                              # the same one can be written again
        with self.board.working(about):
            if job.kind != "gif":
                payload = self._payload(job)
                job["screen"].total = len(payload) // g.PAGE
                self.session.may_write_screen(job)             # before anything is sent, or asked to the user
            if stream:
                gif.check_stream(stream)
                self.session.send_gif(job, stream)
                self.state.data["gif"] = {"name": job.item["name"], "time": time.strftime("%Y-%m-%d %H:%M")}
                self.state.try_to_save()
            if job.kind != "gif":
                self.session.send_screen(job, payload)
        if job.kind != "gif":
            try:
                self._after_write(job)
            except OSError as e:                               # the write itself succeeded
                self.log("could not save the panel state: %s" % e)
            self.state.try_to_save()

    def _after_write(self, job):
        """What the panel remembers of this keyboard's screen."""
        stamp, d = time.strftime("%Y-%m-%d %H:%M"), self.state.data
        if job.kind == "home":
            os.makedirs(self.state.folder, exist_ok=True)
            with open(self.state.file(core.store.PICTURE), "wb") as f:
                f.write(job.item["picture"])
            d["home"] = {"name": job.item["name"], "time": stamp, "active": True}
        elif job.kind == "boot":
            d["boot"] = {"name": job.item["name"], "time": stamp}
            if not job.keep_home and d.get("home"):
                d["home"]["active"] = False
        elif job.kind == "theme":
            item = job.item
            layers = dict(item["wanted"])
            clock = layers.pop("clock", None) if item["layers"].get("clock") else None       # where it has always been
            d["theme"] = {"id": item["theme"], "lang": item["lang"], "name": item["name"], "time": stamp, "active": True,
                          "clock": {k: v for k, v in clock.items() if k != "on"} if clock else None}
            d["layers"] = {k: v for k, v in layers.items() if k != "clock"}
            if d.get("home") and not (job.keep_home and self._home_picture()):
                d["home"]["active"] = False
            if item["boot"]:
                d["boot"] = {"name": item["name"], "time": stamp}
        elif job.kind == "repair":
            for k in ("boot", "theme", "layers"):
                d.pop(k, None)
            if d.get("home"):
                d["home"]["active"] = False

    def start(self):
        """The part that works by itself: the session's thread."""
        self.session.start()

    def close(self):
        self.session.close()
        shutil.rmtree(self.work, ignore_errors=True)


# ---------------------------------------------------------------- web server
STATIC = re.compile(r"^/app/([a-z][a-z0-9_-]{0,40}\.(?:js|css))$|^/features/([a-z][a-z0-9_]{1,23})/(view4?)\.js$")
STEP4_ERRORS = OSError, ValueError, LookupError, TypeError           # a file is missing, or is not what it should be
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


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "GK600Panel/" + __version__

    def log_message(self, fmt, *args):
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
                    found = file.read(), step4.TYPES[".js"]
            except OSError:
                pass
        else:
            try:
                found = step4.static(name)
            except STEP4_ERRORS:
                return self._error(500, "missing_page")
        if not found:
            return self._error(404, "not_found")
        self._send(200, *found)

    def _page(self):
        """The panel's page. /?ui=4: the interface of step 4, until it does all that the older one does."""
        if self._query("ui") == "4":
            return step4.page(self.server.token, __version__)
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
            except STEP4_ERRORS:
                return self._error(500, "missing_page")
            return self._send(200, html, "text/html; charset=utf-8")
        if path == "/favicon.ico":
            if self._allowed(need_token=False):
                self._send(204, b"", "image/x-icon")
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
            return self._json(200, {"lines": panel.lines[-120:]})
        if path == "/api/features":
            return self._json(200, {"features": [f.info() for f in panel.features.folders()]})
        m = FEATURE.match(path)
        if m and m.group(1) in panel.features:
            if not m.group(2):
                return self._json(200, {"ok": True, "state": panel.feature_state(m.group(1))})
            picture = panel.feature_picture(m.group(1), self._query("view")) if m.group(2) == "picture" else None
            return self._send(200, picture, "image/png") if picture else self._error(404, "not_found")
        if path == "/api/catalog":
            return self._json(200, dict(lay.catalog(), macro_capacity=cfg.macro_capacity(),
                                        macro_slots=cfg.MACRO_SLOTS))
        if path == "/api/profiles":
            return self._json(200, {"profiles": panel.profiles()})
        if path == "/api/config/cached":
            return self._json(200, {"config": panel.state.data.get("config", {})})
        if path.startswith("/api/theme/preview/"):
            try:
                data = open(th.find(path.rsplit("/", 1)[1], user_folder=panel.user_themes).file("preview", self._query("lang", "en")),
                            "rb").read()
            except (OSError, th.ThemeError):
                return self._error(404, "not_found")
            return self._send(200, data, "image/png")
        if path.startswith("/api/theme/export/"):
            try:
                return self._send(200, panel.export_theme(urllib.parse.unquote(path.rsplit("/", 1)[1])), "application/zip")
            except g.RestoreError as e:
                return self._error(400, error_key(e), str(e))
        if path == "/api/community":
            try:
                return self._json(200, {"ok": True, "themes": panel.community(self._query("force") == "1"), "submit": COMMUNITY_SUBMIT})
            except g.RestoreError as e:
                return self._error(502, error_key(e), str(e))
        if path.startswith("/api/community/preview/"):
            try:
                return self._send(200, panel.community_preview(path.rsplit("/", 1)[1], self._query("lang", "en")), "image/png")
            except Exception:
                return self._error(404, "not_found")
        if path.startswith("/api/preview/"):
            data, ctype = panel.preview(path.rsplit("/", 1)[1])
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
            panel.board.send(name)
        elif verb == "act":
            panel.board.act(name, body.get("action"))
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
                    data = self._body(th.MAX_PACK, drain=MAX_UPLOAD)
                except ValueError:
                    return self._error(400, "theme_file", "theme file: larger than %d MB" % (th.MAX_PACK >> 20))
                if not data:
                    return self._error(400, "theme_file", "theme file: empty")
                return self._json(200, dict(panel.import_theme(name, data), ok=True))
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
                return self._json(200, dict(panel.install_community(body.get("id")), ok=True))
            if u.path == "/api/light":
                panel.apply_lighting(body)
                return self._json(200, {"ok": True})
            if u.path == "/api/theme":
                layers = body["layers"] if "layers" in body else panel.wanted_layers()
                res = panel.prepare_theme(body.get("id"), body.get("lang"), body.get("boot", True),
                                          body.get("gif", True), bool(body.get("keep_home")), layers=layers)
                return self._json(200, dict(res, ok=True))
            if u.path == "/api/job":
                return self._json(200, {"ok": True, "job": panel.start_job(body.get("kind"), body.get("id"),
                                                                            bool(body.get("keep_home")))})
            if u.path == "/api/job/cancel":
                return self._json(200, {"ok": panel.cancel_job()})
            if u.path == "/api/risk":
                return self._json(200, {"ok": True, "level": panel.accept_risk(body.get("word"), body.get("key"))})
            if u.path == "/api/update":
                return self._json(200, {"ok": True, "update": panel.update_setting(
                    body.get("enabled") if "enabled" in body else None, body.get("dismiss"))})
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
                return self._json(200, {"ok": True, "parts": panel.profile_apply(prof)})
            self._error(404, "not_found")
        except (g.RestoreError, ValueError) as e:             # every one of ours has a code
            self._error(400, error_key(e), str(e))
        except Exception as e:
            panel.log("request error:\n%s" % traceback.format_exc())
            self._error(500, "internal", "%s: %s" % (type(e).__name__, e))


def watchdog(server):
    """Stops the server when the page is gone (closed tab, or no request for a while)."""
    while True:
        time.sleep(1)
        job = server.panel.job
        if job and job.active:
            continue
        now = time.monotonic()
        if (server.bye_at and now - server.bye_at > 6) or now - server.last_seen > IDLE_EXIT_S:
            server.shutdown()
            return


def find_edge():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.environ.get("LocalAppData")):
        if base:
            p = os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")
            if os.path.isfile(p):
                return p
    return None


def open_page(url):
    edge = find_edge()
    if edge:
        try:
            subprocess.Popen([edge, "--app=" + url, "--window-size=1180,860"])
            return
        except OSError:
            pass
    webbrowser.open(url)


def already_running(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1) as s:
            s.sendall(b"GET /api/ping HTTP/1.0\r\nHost: 127.0.0.1:%d\r\n\r\n" % port)
            return b"gk600-panel" in s.recv(4096)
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
    threading.Thread(target=watchdog, args=(server,), daemon=True).start()
    threading.Thread(target=panel.check_update, daemon=True).start()     # never blocks the panel
    open_page(url)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        panel.close()
    print("Panel stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
