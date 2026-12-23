#!/usr/bin/env python3
"""
gk600_panel.py - EXPERIMENTAL - one window for the screen and the lighting of the MSI Forge GK600
TKL Wireless: your GIF, screen themes, the RGB effects, the home picture, the boot animation and
the repair, over USB, without MSI's software.

It runs a small web server on this PC only (127.0.0.1) and opens its page in Edge (or the default
browser). Every request must come from that page: the server checks the Host and Origin headers
and a random token given to the page at start-up, so no website can drive the keyboard.

What it uses:
  GIF            gk600_gif.py       04 72, the GIF slot at 0x3C0000, like MSI's software
  RGB effects    gk600_lighting.py  04 13, one effect for the whole keyboard
  keys, Fn layer, per-key colours, macros, settings
                 gk600_config.py    04 11 / 27 / 23 / 15 / 17, read back with 10 / 26 / 22 / 14 / 16,
                                    every write checked by the keyboard's own sum
  profiles       saved by the panel (state/profiles), like MSI's: the keyboard holds one setup
  home picture   ../restauration/gk600_home_picture.py    04 38, [0, 0x180000)
  boot animation ../restauration/gk600_boot_animation.py  04 38, [0, end of the animation)
  themes         gk600_theme.py + themes/                 04 72 for the GIF, then 04 38 for icons, menus,
                                                          home picture and boot animation in one write
  shared themes  gk600_theme.py + state/themes            the same, imported from a file or from the community
                                                          gallery (community-themes/ in the repository, read
                                                          only when the user opens it), checked first
  standby clock  gk600_clock.py                           part of a theme, in the same 04 38 write; only shown when
                                                          the keyboard runs the clock firmware (04 CB answers)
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

New versions: at most once a day, in the background, the panel asks GitHub for the number of the
latest release (one anonymous request to api.github.com, nothing about the user or the keyboard is
sent). A newer one shows a banner with a link to its page; nothing is downloaded or installed. It can
be turned off in the About tab. After an update, a "What's new" window shows once.

Start it with GK600-Panel.bat (it fetches a portable Python, hidapi, Pillow and the reference dump),
or by hand:  python gk600_panel.py   (Python 3.8+, pip install hidapi pillow, the dump in
../restauration).
"""

import datetime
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
RESTO = os.path.normpath(os.path.join(HERE, "..", "restauration"))
sys.path.insert(0, RESTO)
sys.path.insert(0, HERE)
import gk600_restore as g  # noqa: E402
import gk600_home_picture as hp  # noqa: E402
import gk600_boot_animation as ba  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_lighting as light  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402
import gk600_theme as th  # noqa: E402
import gk600_clock as gc  # noqa: E402

__version__ = "0.7.0-phase2"

PORT = 47600
VALIDATED = {0x0104: "V1.04", 0x0120: "V1.20", 0x0122: "V1.22"}   # V1.22: confirmed on a MARS edition
REPO = "https://github.com/Iroamstaff/gk600-tft-gif-usb"
RELEASE = "v1.1.3"                                 # the GitHub release this panel ships in
RELEASES_API = "https://api.github.com/repos/Iroamstaff/gk600-tft-gif-usb/releases/latest"
UPDATE_EVERY_S = 24 * 3600
CLOCK_FW = 0x0117                                  # the clock firmware is a modified V1.17: only then is 04 CB sent
CLOCK_CHECK_S = 3600                               # the keyboard's time is compared with the PC's that often
# community themes: a list kept in the repository, read only when the user opens the gallery
COMMUNITY_BASE = "https://raw.githubusercontent.com/Iroamstaff/gk600-tft-gif-usb/main/community-themes/"
COMMUNITY_INDEX = COMMUNITY_BASE + "index.json"
COMMUNITY_EVERY_S = 10 * 60
COMMUNITY_SUBMIT = REPO + "/issues/new?template=theme.yml"
RISK_WORDS = {"risk": ("RISQUE", "RISK"), "replace": ("REMPLACER", "REPLACE")}
RANK = {None: 0, "risk": 1, "replace": 2}
PAGES_PER_S = 7.0                                  # measured on a real keyboard
MAX_UPLOAD = 64 << 20
IDLE_EXIT_S = 300                                  # no page left open: the server stops
LOOK_S = 15.0                                      # no look at the USB bus for longer: a swap may go unseen
WEB = os.path.join(HERE, "web", "index.html")
STATE_DIR = os.path.join(HERE, "state")


class Cancelled(Exception):
    pass


def fw_name(version):
    return "V%X.%02X" % (version >> 8, version & 0xFF)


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


def device_key(kb):
    """One keyboard on the cable: vendor, product and firmware. An unlock is for this key only."""
    return "%04X:%04X:%04X" % (kb.get("vid", g.VID), kb["pid"], kb.get("version") or 0)


def kb_family(kb):
    return kb.get("family") or g.family(kb.get("vid", g.VID), kb["pid"])


def needs(kb):
    """What the user must accept on this keyboard. 'all': before any command (untested device);
    'screen': before a 04 38 write. None, 'risk' or 'replace' (the write replaces its own artwork)."""
    fam = kb_family(kb)
    screen = ("replace" if fam in g.FOREIGN_ART
              else None if (kb.get("version") in VALIDATED and fam == "gk600") else "risk")
    return {"all": "risk" if fam == "unknown" else None, "screen": screen}


def clock_options(c):
    """Clock settings from the page or the state file -> gk600_clock options, or None (no clock)."""
    if not c:
        return None
    if not isinstance(c, dict):
        raise ValueError("invalid clock settings")
    try:
        o = {k: int(c.get(k, gc.DEFAULTS[k])) for k in ("idle_s", "off_s", "night_on", "night_off")}
    except (TypeError, ValueError):
        raise ValueError("invalid clock settings")
    gc.check_options(dict(gc.DEFAULTS, **o))
    return o


def error_key(e):
    m = str(e)
    if m.startswith("clock:"):
        return "clock"
    if m.startswith("theme file:"):
        return "theme_file"
    if m.startswith("theme export:") or m.startswith("theme:"):
        return "theme_user"
    if m.startswith("community:"):
        return ("community_mismatch" if "does not match" in m else
                "community_download" if "download" in m else "community_offline")
    if m.startswith("risk:"):
        return "risk_word"
    if m.startswith("keyboard changed"):
        return "risk_changed"
    if "accept the risk first" in m:
        return "risk_needed"
    if m.startswith("timeout"):
        return "timeout"
    if m.startswith("choose the file again"):
        return "file_again"
    if m.startswith("invalid") or m.startswith("unknown"):
        return "bad_request"
    if "no GK600" in m:
        return "no_keyboard"
    if "128 x 128" in m:
        return "incompatible"
    if m.startswith("close "):
        return "conflict"
    if "not idle" in m or "busy" in m:
        return "not_idle"
    if "reference image" in m or "dump" in m:
        return "no_reference"
    if "Pillow" in m or "not a picture" in m or "no frame" in m:
        return "bad_file"
    if "not supported" in m:
        return "not_supported"
    if "check failed" in m or "different data" in m:
        return "check_failed"
    if "too long" in m or "too many" in m:
        return "too_long"
    if "page " in m or "ACK" in m or "04 38" in m or "04 72" in m or "04 02" in m or "refused" in m:
        return "write_failed"
    return "failed"


# ---------------------------------------------------------------- device access
def running_conflicts():
    """Windows: programs that also talk to the keyboard (MSI's software, OpenRGB, SignalRGB).
    Reads tasklist as bytes, so its code page (accents, separators) can never break the check."""
    if os.name != "nt":
        return []
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:
        return []
    text = out.decode("latin-1").lower()
    return [p for p in g.CONFLICTING if '"%s"' % p.lower() in text]


class Backend:
    """The real keyboard, through hidapi (gk600_restore.py)."""

    def __init__(self):
        self._conflicts = (0.0, [])

    def keyboards(self):
        found = g.enumerate_keyboards(include_unknown=True)
        known = {k: v for k, v in found.items() if len(k) == 2}
        out = []
        for key, entries in (known or found).items():   # a known keyboard always wins
            vid, pid = g.key_ids(key, entries)
            # no serial number: two identical keyboards come as one entry with two FF13 collections
            for c in [e for e in entries if e["usage_page"] == g.USAGE_PAGE_CTRL] or entries[:1]:
                out.append({"vid": vid, "pid": pid, "family": g.family(vid, pid), "name": g.device_name(vid, pid),
                            "product": c.get("product_string"), "version": c.get("release_number") or 0,
                            "ctrl_path": c.get("path")})
        return out

    def conflicts(self):
        now = time.monotonic()
        if now - self._conflicts[0] > 5:
            self._conflicts = (now, running_conflicts())
        return self._conflicts[1]

    def select(self, log):
        busy = running_conflicts()
        if busy:
            raise g.RestoreError("close %s first (also from the system tray): it talks to the keyboard "
                                 "and would mix its commands with ours" % ", ".join(busy))
        return g.select_keyboard(log, include_unknown=True)

    def open(self, info):
        return g.HidTransport(info)


# ---------------------------------------------------------------- state kept between sessions
class State:
    def __init__(self, folder):
        self.folder = folder
        self.path = os.path.join(folder, "state.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}

    _lock = threading.Lock()

    def save(self):
        with self._lock:
            self._save()

    def _save(self):
        os.makedirs(self.folder, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def file(self, name):
        return os.path.join(self.folder, name)

    def home_picture(self):
        """The home picture last written by the panel, if it is still on the keyboard."""
        h = self.data.get("home")
        if not h or not h.get("active"):
            return None
        try:
            data = open(self.file("home_picture.rgb565"), "rb").read()
        except OSError:
            return None
        return data if len(data) == hp.PIC_SIZE else None

    def theme(self):
        """The theme last written by the panel, if it is still on the keyboard."""
        t = self.data.get("theme")
        return t if t and t.get("active") else None


# ---------------------------------------------------------------- jobs
class Job:
    def __init__(self, kind, item, keep_home=False):
        self.id = secrets.token_hex(4)
        self.written_s = 0.0                  # theme job: time spent on its GIF
        self.gif_sent = False
        self.kind = kind
        self.item = item
        self.keep_home = keep_home
        self.phase = "starting"
        self.done = 0
        self.total = 0
        self.t0 = None
        self.error = None
        self.detail = ""
        self.risk = None                      # level the user accepted, when a lock was lifted for this job
        self.keyboard = None                  # the keyboard it ran on (for the report link)
        self.cancel = threading.Event()

    @property
    def active(self):
        return self.phase not in ("done", "error", "cancelled")

    def snapshot(self):
        elapsed = time.time() - self.t0 if self.t0 else 0
        eta = elapsed / self.done * (self.total - self.done) if self.done else None
        return {"id": self.id, "kind": self.kind, "phase": self.phase, "done": self.done,
                "total": self.total, "elapsed": round(elapsed, 1),
                "eta": round(eta) if eta is not None else None, "error": self.error,
                "detail": self.detail, "name": self.item.get("name") if self.item else None,
                "gif": bool(self.kind == "theme" and self.item.get("stream")), "gif_sent": self.gif_sent,
                "boot": bool(self.kind == "theme" and self.item.get("boot")),
                "clock": bool(self.kind == "theme" and self.item.get("clock")), "risk": self.risk}


class Panel:
    def __init__(self, backend=None, state_dir=STATE_DIR, reference=None):
        self.backend = backend or Backend()
        self.state = State(state_dir)
        self.work = tempfile.mkdtemp(prefix="gk600_panel_")
        self.items = {}
        self.job = None
        self.lock = threading.Lock()          # one keyboard operation at a time
        self.lines = []
        self.log_file = os.path.join(HERE, "gk600_panel.log")
        self._reference = reference           # full 16 MiB dump (or None: loaded on demand)
        self._reference_error = None
        self.plug = 0                         # goes up each time a keyboard is plugged in (see _seen)
        self.who, self.seen_at = None, 0.0    # the keyboard on the cable, and when it was last seen there
        self.seen_lock = threading.Lock()
        self.copies_of = 0                    # the plug-in that the next four belong to
        self.kb_copy = {}                     # blocks read from (or written to) this keyboard
        self.unsupported = set()              # blocks this firmware cannot read
        self.backup = None                    # what this keyboard held
        self.backup_file = None               # ... on disk, once it holds something the panel did not know
        self.kept = set()                     # contents already in a backup, or sent by the panel, this session
        self.risk = None                      # {"key", "level"}: a lock lifted by the user (memory only)
        # "What's new" once after an update: only when the panel was used before (a state file)
        seen = self.state.data.get("seen_release")
        self.show_news = bool(self.state.data) and seen != RELEASE
        if not self.show_news and seen != RELEASE:
            self.state.data["seen_release"] = RELEASE
        self.retry_after = 0.0                # after a failed transfer: the keyboard drops it after 2 s
        self._theme_media_cache = {}
        self.clock = None                     # {"key", "next", "tries", "state"}: what 04 CB answered
        self.user_themes = os.path.join(state_dir, "themes")   # themes the user imported or installed
        self._community = None                # {"at", "entries"}: the gallery list, kept 10 minutes
        self._community_previews = {}
        self.fetch = fetch_url                # replaced in tests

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
            raise g.RestoreError(self._reference_error or "reference image not found")
        if len(self._reference) < end:
            raise g.RestoreError("the repair needs the full 16 MiB dump (reference image too short)")
        return self._reference[:end]

    # ------------------------------------------------------------ which keyboard
    def _seen(self, kb):
        """Called at every look at the USB bus with the keyboard on the cable (None: no keyboard,
        several, or another program is using it). GK600s have no serial number: two of them look the
        same from here. What was read from a keyboard is only trusted while it stays in sight."""
        who = (device_key(kb), kb.get("ctrl_path")) if kb else None
        now = time.monotonic()
        with self.seen_lock:
            if who and (who != self.who or now - self.seen_at > LOOK_S):
                self.plug += 1
            self.who, self.seen_at = who, now

    # ------------------------------------------------------------ status
    def status(self):
        kb, err, conflicts = None, None, self.backend.conflicts()
        try:
            found = self.backend.keyboards()
            self._seen(found[0] if len(found) == 1 and not conflicts else None)
            if len(found) == 1:
                f = found[0]
                v, fam, key = f["version"], kb_family(f), device_key(f)
                if self.risk and self.risk["key"] != key:     # another keyboard: its locks are back
                    self.log("risk mode ended: the keyboard changed")
                    self.risk = None
                clock = self._clock_state(f)
                kb = {"name": f["name"], "product": f["product"], "firmware": fw_name(v),
                      "vid": "%04X" % f.get("vid", g.VID), "pid": "%04X" % f["pid"], "family": fam,
                      "frieren": fam == "frieren", "validated": v in VALIDATED and fam == "gk600",
                      "key": key, "plug": self.plug,
                      "needs": needs(f), "risk": self.risk["level"] if self.risk else None,
                      "report_url": self.report_url(f), "clock": clock}
            elif len(found) > 1:
                err = "several"
            if len(found) != 1:
                self.clock = None                          # ask again when it comes back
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
        return {"app": "gk600-panel", "version": __version__, "keyboard": kb, "keyboard_error": err,
                "conflicts": conflicts, "reference": ref,
                "job": job,
                "home": {"name": home.get("name"), "active": bool(self.state.home_picture())},
                "themes": [t.info() for t in th.list_themes(user_folder=self.user_themes)],
                "theme_submit": COMMUNITY_SUBMIT,
                "theme": self.state.theme(),
                "lighting": self.state.data.get("lighting") or light.DEFAULT_JSON,
                "effects": [{"key": k, "en": en, "fr": fr} for k, en, fr in light.EFFECTS],
                "unsupported": sorted(self.unsupported) if self.copies_of == self.plug else [],
                "update": self.update_info(), "news": RELEASE if self.show_news else None}

    # ------------------------------------------------------------ standby clock
    def _clock_state(self, kb):
        """What the clock firmware says (None: no such firmware). Asked when the keyboard arrives, then
        once an hour; its time is set again when it is wrong. Never while something is being written."""
        if kb_family(kb) != "gk600" or kb.get("version") != CLOCK_FW:
            return None
        key, now = device_key(kb), time.monotonic()
        c = self.clock
        if not c or c["key"] != key:
            c = self.clock = {"key": key, "next": now, "tries": 0, "state": None}
        if now < c["next"] or now < self.retry_after or (self.job and self.job.active) \
                or not self.lock.acquire(blocking=False):
            return c["state"]
        try:
            t = self.backend.open(self.backend.select(lambda m: None))
            try:
                self._clock_refresh(t)
            finally:
                t.close()
        except g.RestoreError as e:
            self.log("clock: %s" % e)
        finally:
            self.lock.release()
        c["tries"] = 0 if c["state"] else c["tries"] + 1
        c["next"] = time.monotonic() + (10 if not c["state"] and c["tries"] < 3 else CLOCK_CHECK_S)
        return c["state"]

    def _clock_refresh(self, t, force=False):
        s = gc.ask(t)
        if s and (force or s["time"] is None or abs((s["time"] - datetime.datetime.now()).total_seconds()) > 5):
            cfg.set_clock(t, log=self.log)
            s = gc.ask(t) or s
        if self.clock:
            self.clock["state"] = dict(s, time=s["time"].strftime("%H:%M:%S") if s["time"] else None) if s else None
        return s

    def clock_action(self, action):
        """Buttons of the page: the clock now (day / night pictures), back, set the time."""
        if not (self.clock and self.clock["state"]):
            raise g.RestoreError("clock: this keyboard's firmware has no clock")
        if action not in ("day", "night", "hide", "sync"):
            raise ValueError("invalid clock action")

        def run(t):
            if action == "sync":
                ok = self._clock_refresh(t, force=True)
            elif action == "hide":
                ok = gc.ask(t, gc.HIDE)
            else:
                self._clock_refresh(t)
                ok = gc.ask(t, gc.SHOW, action)
            if not ok:
                raise g.RestoreError("clock: the keyboard refused (no clock theme written yet, menu open, or "
                                     "screen asleep)")
        self._with_keyboard(run)
        return self.clock["state"]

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
        """The user lifts the locks of the keyboard on the cable, knowingly, until the panel stops or
        another keyboard is plugged in. The word says how far: RISQUE / RISK (untested firmware or
        keyboard), REMPLACER / REPLACE (also a write that replaces the keyboard's own artwork)."""
        found = self.backend.keyboards()
        if len(found) != 1:
            raise g.RestoreError("risk: plug in exactly one keyboard")
        kb = found[0]
        if key != device_key(kb):
            raise g.RestoreError("keyboard changed: read the warning again")
        n = needs(kb)
        wanted = [lvl for lvl in (n["all"], n["screen"]) if lvl]
        if not wanted:
            raise g.RestoreError("risk: nothing is locked on this keyboard")
        w = str(word or "").strip().upper()
        got = next((lvl for lvl, words in RISK_WORDS.items() if w in words), None)
        if RANK[got] < min(RANK[lvl] for lvl in wanted):
            raise g.RestoreError("risk: type the word shown in the warning")
        self.risk = {"key": device_key(kb), "level": got}
        self.log("RISK MODE: accepted by the user (%s) for %s %s:%s, firmware %s, family %s"
                 % (got, kb["name"], "%04X" % kb.get("vid", g.VID), "%04X" % kb["pid"],
                    fw_name(kb["version"]), kb_family(kb)))
        return got

    def clear_risk(self):
        if self.risk:
            self.log("RISK MODE: ended by the user, locks back")
        self.risk = None

    def _risk_level(self, info):
        r = self.risk
        return r["level"] if r and r["key"] == device_key(info) else None

    def _device_allowed(self, info, job=None):
        """Every command: an untested device needs the user's go-ahead first."""
        need = needs(info)["all"]
        if need:
            if RANK[self._risk_level(info)] < RANK[need]:
                if job:
                    job.error = "risk_needed"
                raise g.RestoreError("untested keyboard %04X:%04X: accept the risk first"
                                     % (info.get("vid", g.VID), info["pid"]))
            if job:
                job.risk = job.risk or self._risk_level(info)
        if job:
            job.keyboard = dict(info)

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
    def add_file(self, kind, name, data, fill=False):
        if kind not in ("gif", "home", "boot"):
            raise g.RestoreError("unknown file kind")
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
                th.save_home_preview(th.compose(self.reference(g.MENUS_END), active[0], active[1], picture),
                                     item["preview"], scale=3)
            else:
                hp.save_preview(ref, picture, item["preview"], scale=3)
        else:
            frames = ba.load_animation(path, fill)
            slots, used = ba.plan(frames)
            ref = self.reference(g.MENUS_END)
            area = ba.build_boot_area(slots)
            pages = len(ba.build_payload(ref, area)) // g.PAGE
            total = sum(ms for _, ms in ba.playback(slots))
            item.update(slots=slots, preview=path + ".preview.gif", ctype="image/gif",
                        info={"frames_in": len(frames), "frames": len(used), "slots": len(slots),
                              "seconds": round(total / 1000, 1),
                              "pages": pages, "minutes": round(pages / PAGES_PER_S / 60, 1)})
            active = self._active_theme()
            if active:
                ba.save_preview(slots, item["preview"],
                                th.compose(ref, active[0], active[1], self.state.home_picture()))
            else:
                ba.save_preview(slots, item["preview"], ref, self.state.home_picture())
        self.items = {k: v for k, v in self.items.items() if v["kind"] != kind}   # one file per kind
        self.items[item_id] = item
        self.log("file %s: %s %s" % (kind, item["name"], item["info"]))
        return {"id": item_id, "kind": kind, "name": item["name"], "info": item["info"],
                "preview": "/api/preview/" + item_id}

    def preview(self, item_id, view=None):
        item = self.items.get(item_id)
        if not item:
            return None, None
        if view in ("clock_day", "clock_night"):
            if not item.get("clock_blob"):
                return None, None
            out = io.BytesIO()
            gc.Clock(item["clock_blob"]).image(datetime.datetime.now(), night=view == "clock_night").resize(
                (480, 288), 0).save(out, "PNG")
            return out.getvalue(), "image/png"
        with open(item["preview"], "rb") as f:
            return f.read(), item["ctype"]

    # ------------------------------------------------------------ lighting
    @staticmethod
    def _lighting_block(s):
        """Lighting settings from the page -> (block, settings as stored)."""
        try:
            if s.get("effect") == "custom":
                brightness = int(s.get("brightness", 5))
                return cfg.custom_mode(brightness), {"effect": "custom", "brightness": brightness}
            effect = int(s["effect"])
            color = s["color"].lstrip("#")
            rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
            brightness, speed, direction = int(s["brightness"]), int(s["speed"]), int(s["direction"])
            multicolour = bool(s.get("multicolour"))
            data = light.payload(effect, rgb, brightness, speed, direction, multicolour)
        except (KeyError, ValueError, TypeError, AttributeError, g.RestoreError):
            raise g.RestoreError("invalid lighting settings")
        return data, {"effect": effect, "color": "#%02x%02x%02x" % rgb, "multicolour": multicolour,
                      "brightness": brightness, "speed": speed, "direction": direction}

    def apply_lighting(self, s):
        data, stored = self._lighting_block(s)
        self._with_keyboard(lambda t: self._write(t, "lighting", data))
        self.state.data["lighting"] = stored
        self.state.save()
        self.log("lighting: %s" % stored)

    # ------------------------------------------------------------ keys, colours, macros, settings
    def _with_keyboard(self, fn):
        """Runs fn(transport) alone on the keyboard. After a failed transfer, waits until the
        keyboard has dropped it (2 s without a command) before talking to it again."""
        if self.job and self.job.active:
            raise g.RestoreError("busy: a write is in progress")
        with self.lock:
            wait = self.retry_after - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            info = self.backend.select(self.log)
            self._device_allowed(info)
            self._seen(info)
            if self.copies_of != self.plug:      # another keyboard, or the same one plugged in again
                self.copies_of, self.kb_copy, self.unsupported = self.plug, {}, set()
                self.backup = self.backup_file = None
            t = self.backend.open(info)
            try:
                return fn(t)
            except g.RestoreError:
                self.retry_after = time.monotonic() + 2.5
                raise
            finally:
                t.close()

    def _content(self, part, data):
        """What a block means, to compare two of them (a macro block is read with what follows it)."""
        return part, json.dumps(self._parse(part, data), sort_keys=True)

    def _remember(self, part, data):
        """Keeps a copy of a block just read. The first time since the keyboard was plugged in, it goes
        into this keyboard's backup too: a profile named "Keyboard backup <date>" (state/profiles),
        which can be applied to put everything back. The raw bytes are kept in it as well. The file is
        only written once it holds something new: the same keyboard, switched off and on, is known."""
        first = part not in self.kb_copy
        self.kb_copy[part] = data
        if not first:
            return
        if self.backup is None:
            stamp = time.strftime("%Y-%m-%d %H:%M")
            self.backup = {"format": "gk600-profile", "version": 1, "backup": True, "saved": stamp,
                           "name": "Keyboard backup %s" % stamp, "raw": {}}
        b = self.backup
        b["raw"][part] = data.hex()
        parsed = self._parse(part, data)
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

    def _read(self, t, part):
        """Reads one block (and keeps it as the backup of this session). None if not supported."""
        if part in self.unsupported:
            return None
        try:
            data = cfg.read_block(t, part, log=self.log)
        except cfg.NotSupported as e:
            self.unsupported.add(part)
            self.log(str(e))
            return None
        self._remember(part, data)
        return data

    def _write(self, t, part, data):
        if part not in self.kb_copy:                 # keep a copy of what was there before
            self._read(t, part)
        cfg.write_block(t, part, data, log=self.log)
        self.kb_copy[part] = data
        self.kept.add(self._content(part, data))

    @staticmethod
    def _parse(part, data):
        if data is None:
            return None
        if part in ("keys", "fnkeys"):
            return {str(k): v for k, v in cfg.parse_keys(data).items()} if cfg.keys_valid(data) else {}
        if part == "colours":
            return {str(k): v for k, v in cfg.parse_colours(data).items()} if cfg.keys_valid(data) else {}
        if part == "lighting":
            return cfg.parse_lighting(data)
        if part == "settings":
            return cfg.parse_settings(data)
        return cfg.parse_macros(data)

    def config_read(self, parts):
        parts = [p for p in parts if p in cfg.BLOCKS]
        if not parts:
            raise g.RestoreError("invalid parts")

        def run(t):
            return {p: self._read(t, p) for p in parts}
        raw = self._with_keyboard(run)
        out = {p: self._parse(p, d) for p, d in raw.items()}
        now, stored = out.get("lighting"), self.state.data
        if now and now.get("effect") is not None and now != stored.get("lighting"):
            stored["lighting"] = now                     # the keyboard has the last word
            try:
                self.state.save()
            except OSError as e:
                self.log("could not save the panel state: %s" % e)
        self.log("read %s" % ", ".join("%s%s" % (p, "" if raw[p] is not None else " (not supported)")
                                       for p in parts))
        return {"parsed": out, "unsupported": [p for p in parts if raw[p] is None],
                "cached": {p: stored.get("lighting") if p == "lighting" else stored.get("config", {}).get(p)
                           for p in parts if raw[p] is None}}

    def _build(self, part, data):
        """Page data -> blocks to write, in order."""
        if part in ("keys", "fnkeys"):
            actions = data.get("actions")
            if not isinstance(actions, dict):
                raise ValueError("invalid keys")
            return [(part, cfg.build_keys(actions))]
        if part == "colours":
            colours = data.get("colours")
            if not isinstance(colours, dict):
                raise ValueError("invalid colours")
            return [("colours", cfg.build_colours(colours)),            # MSI's order: colours, then
                    ("lighting", cfg.custom_mode(int(data.get("brightness", 5))))]   # the per-key mode
        if part == "macros":
            macros = data.get("macros")
            if not isinstance(macros, list):
                raise ValueError("invalid macros")
            return [("macros", cfg.build_macros(macros))]
        if part == "settings":
            return [("settings", None)]                # built against the keyboard's own copy
        if part == "lighting":
            return [("lighting", self._lighting_block(data)[0])]
        raise ValueError("invalid part")

    def config_write(self, part, data):
        if not isinstance(data, dict):
            raise ValueError("invalid data")
        blocks = self._build(part, data)

        def run(t):
            for name, block in blocks:
                if name == "settings":                    # the bytes we do not know stay this keyboard's own
                    block = cfg.build_settings(data, self._read(t, "settings") or self.kb_copy.get("settings"))
                self._write(t, name, block)
        self._with_keyboard(run)
        stored = self.state.data.setdefault("config", {})
        stored[part] = data
        if part == "colours":
            self.state.data["lighting"] = {"effect": "custom", "brightness": int(data.get("brightness", 5))}
        elif part == "lighting":
            self.state.data["lighting"] = self._lighting_block(data)[1]
        self.state.save()
        self.log("wrote %s" % part)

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
    def _check_profile(p):
        """Every part must build into a valid block before anything is written."""
        p = Panel._without_black(p)
        if not isinstance(p, dict) or p.get("format") != "gk600-profile":
            raise ValueError("invalid profile")
        try:
            for part in cfg.ORDER:
                v = p.get(part)
                if v is None:
                    continue
                if part in ("keys", "fnkeys"):
                    cfg.build_keys(v)
                elif part == "colours":
                    cfg.build_colours(v["colours"])
                    cfg.custom_mode(int(v.get("brightness", 5)))
                elif part == "macros":
                    cfg.build_macros(v)
                elif part == "settings":
                    cfg.build_settings(v)
                elif part == "lighting":
                    Panel._lighting_block(v)
        except (TypeError, AttributeError, KeyError, g.RestoreError):
            raise ValueError("invalid profile")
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
            raise g.RestoreError("unknown profile")

    def profile_delete(self, pid):
        path = os.path.join(self._profiles_dir(), self._profile_id(pid) + ".json")
        if not os.path.isfile(path):
            raise g.RestoreError("unknown profile")
        os.remove(path)
        self.log("profile deleted: %s" % pid)

    def profile_apply(self, profile):
        p = self._check_profile(profile)
        done = []
        for part in cfg.ORDER:
            v = p.get(part)
            if v is None:
                continue
            if part in ("keys", "fnkeys"):
                self.config_write(part, {"actions": v})
            elif part == "macros":
                self.config_write(part, {"macros": v})
            else:
                self.config_write(part, v)
            done.append(part)
        self.log("profile applied: %s (%s)" % (p.get("name"), ", ".join(done)))
        return done

    # ------------------------------------------------------------ writes
    def start_job(self, kind, item_id=None, keep_home=False):
        if self.job and self.job.active:
            raise g.RestoreError("busy: a write is in progress")
        item = None
        if kind in ("gif", "home", "boot", "theme"):
            item = self.items.get(item_id or "")
            if not item or item["kind"] != kind:
                raise g.RestoreError("choose the file again")
            if kind == "theme":
                keep_home = item["keep_home"]                  # the previewed choice
        elif kind != "repair":
            raise g.RestoreError("unknown action")
        job = Job(kind, item, keep_home)
        self.job = job
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job.snapshot()

    # ------------------------------------------------------------ themes
    def _theme_media(self, theme, key):
        """A theme's boot animation (planned slots) or GIF (stream), prepared once."""
        k = (theme.id, key)
        if k not in self._theme_media_cache:
            frames = ba.load_animation(theme.file(key))
            self._theme_media_cache[k] = (ba.plan(frames)[0] if key == "boot"
                                          else gif.build_stream(gif.plan(frames)[0]))
        return self._theme_media_cache[k]

    def prepare_theme(self, theme_id, lang="en", boot=True, with_gif=True, keep_home=False,
                      clock=None):
        """Builds everything a theme write sends, like a file: what is previewed is what is written."""
        try:
            theme = th.find(str(theme_id or ""), user_folder=self.user_themes)
        except th.ThemeError:
            raise g.RestoreError("unknown theme")
        lang = lang if lang in th.LANGS else "en"
        boot = bool(boot) and theme.has("boot")
        with_gif = bool(with_gif) and theme.has("gif")
        home = self.state.home_picture() if keep_home else None
        clock = clock_options(clock) if theme.has("clock") else None
        ref = self.reference(g.MENUS_END)
        try:
            blob = theme.clock(lang, **clock) if clock else None
            image = th.compose(ref, theme, lang, home, blob)
            end = hp.END
            if blob:
                end = gc.BASE + -(-len(blob) // g.PAGE) * g.PAGE
            elif self.clock and self.clock["state"]:
                end = gc.BASE + g.PAGE                         # clears the header: the old clock goes away
            payload = (ba.build_payload(image, ba.build_boot_area(self._theme_media(theme, "boot")))
                       if boot else image[:end])
            stream = self._theme_media(theme, "gif") if with_gif else None
        except th.ThemeError as e:
            raise g.RestoreError("theme %s: %s" % (theme.id, e))
        item_id = secrets.token_hex(6)
        preview = os.path.join(self.work, item_id + ".preview.png")
        th.save_home_preview(image, preview, scale=3)
        screen_pages, gif_pages = len(payload) // g.PAGE, len(stream) // g.PAGE if stream else 0
        item = {"id": item_id, "kind": "theme", "theme": theme.id, "lang": lang, "name": theme.text("name", lang),
                "boot": boot, "keep_home": home is not None, "clock": clock, "clock_blob": blob, "payload": payload, "stream": stream,
                "preview": preview, "ctype": "image/png",
                "info": {"pages": screen_pages + gif_pages, "screen_pages": screen_pages, "gif_pages": gif_pages,
                         "minutes": round((screen_pages + gif_pages) / PAGES_PER_S / 60, 1)}}
        self.items = {k: v for k, v in self.items.items() if v["kind"] != "theme"}
        self.items[item_id] = item
        self.log("theme %s (%s): boot %s, GIF %s, own home picture %s, clock %s, %d pages"
                 % (theme.id, lang, boot, with_gif, item["keep_home"], clock, item["info"]["pages"]))
        return {"id": item_id, "kind": "theme", "name": item["name"], "info": item["info"], "clock": bool(blob),
                "preview": "/api/preview/" + item_id}

    # ------------------------------------------------------------ shared themes
    def _forget_theme(self, theme_id):
        self._theme_media_cache = {k: v for k, v in self._theme_media_cache.items() if k[0] != theme_id}
        self.items = {k: v for k, v in self.items.items() if not (v["kind"] == "theme" and v.get("theme") == theme_id)}

    def import_theme(self, name, data, origin="file", expect=None):
        try:
            theme, replaced = th.unpack(data, self.user_themes, expect=expect)
        except th.ThemeError as e:
            raise g.RestoreError("theme file: %s" % e)
        self._forget_theme(theme.id)
        self.log("theme %s %s from %s (%s, %d bytes, sha256 %s)" % (
            theme.id, "replaced" if replaced else "installed", origin, os.path.basename(str(name))[:80],
            len(data), th.sha256(data)[:16]))
        return {"theme": theme.info(), "replaced": replaced}

    def export_theme(self, theme_id):
        try:
            return th.pack(th.find(str(theme_id or ""), user_folder=self.user_themes))
        except (th.ThemeError, OSError) as e:
            raise g.RestoreError("theme export: %s" % e)

    def remove_theme(self, theme_id):
        try:
            th.remove(theme_id, self.user_themes)
        except th.ThemeError as e:
            raise g.RestoreError("theme: %s" % e)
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
                raise g.RestoreError("community: gallery not reachable")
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

    def community_preview(self, theme_id, lang):
        e = next((x for x in (self._community or {}).get("entries", []) if x["id"] == theme_id), None)
        if not e:
            raise g.RestoreError("community: unknown theme")
        path = e["preview"].get(lang) or e["preview"].get("en") or next(iter(e["preview"].values()), None)
        if not path:
            raise g.RestoreError("community: no preview")
        if path not in self._community_previews:
            data = self.fetch(COMMUNITY_BASE + path, 512 << 10)
            if data[:8] != b"\x89PNG\r\n\x1a\n":
                raise g.RestoreError("community: preview is not a PNG")
            self._community_previews[path] = data
        return self._community_previews[path]

    def install_community(self, theme_id):
        e = next((x for x in (self._community or {}).get("entries", []) if x["id"] == theme_id), None)
        if not e:
            raise g.RestoreError("community: unknown theme")
        try:
            data = self.fetch(COMMUNITY_BASE + e["file"], th.MAX_PACK)
        except Exception as ex:
            self.log("community: download of %s failed (%s)" % (theme_id, ex))
            raise g.RestoreError("community: download failed")
        if len(data) != e["size"] or th.sha256(data) != e["sha256"]:
            self.log("community: %s does not match the gallery list (size or sha256): refused" % theme_id)
            raise g.RestoreError("community: file does not match the gallery list")
        return self.import_theme(e["file"], data, origin="the community gallery", expect=theme_id)

    def _active_theme(self):
        t = self.state.theme()
        if not t:
            return None
        try:
            return th.find(t.get("id"), user_folder=self.user_themes), t.get("lang") or "en"
        except th.ThemeError:
            return None

    def _active_clock(self):
        """The clock written with the active theme (a boot animation write goes over its area)."""
        active, t = self._active_theme(), self.state.theme()
        if not active or not t.get("clock"):
            return None
        try:
            return active[0].clock(active[1], **clock_options(t["clock"]))
        except (th.ThemeError, ValueError) as e:
            self.log("clock not kept: %s" % e)
            return None

    def cancel_job(self):
        job = self.job
        if job and job.phase in ("starting", "cycle_off", "cycle_on", "check"):
            job.cancel.set()
            return True
        return False

    def _wait(self, job, seconds):
        if job.cancel.wait(seconds):
            raise Cancelled()

    def _present(self):
        try:
            found = self.backend.keyboards()
        except g.RestoreError:
            return False
        self._seen(found[0] if len(found) == 1 else None)
        return bool(found)

    def _wait_power_cycle(self, job):
        deadline = time.monotonic() + 600
        job.phase = "cycle_off"
        while self._present():
            if time.monotonic() > deadline:
                raise g.RestoreError("timeout: the keyboard was not restarted")
            self._wait(job, 0.4)
        job.phase = "cycle_on"
        while not self._present():
            if time.monotonic() > deadline:
                raise g.RestoreError("timeout: the keyboard did not come back")
            self._wait(job, 0.4)
        self._wait(job, 2.0)

    def _check_idle(self, job):
        job.phase = "check"
        last = None
        for attempt in range(5):
            try:
                with self.lock:
                    info = self.backend.select(self.log)
                    t = self.backend.open(info)
                    try:
                        g.handshake(t, log=self.log)
                    finally:
                        t.close()
                return info
            except g.RestoreError as e:
                last = e
                self.log("check %d/5: %s" % (attempt + 1, e))
                self._wait(job, 3.0)
        raise last

    def _payload(self, job):
        ref = self.reference(g.MENUS_END) if job.kind in ("home", "boot") else None
        active = self._active_theme()
        try:
            if job.kind == "theme":
                return job.item["payload"]
            if job.kind == "home":
                if active:                                     # keep the theme, battery redrawn on the picture
                    return th.compose(ref, active[0], active[1], job.item["picture"])[:hp.END]
                return hp.build_payload(ref, job.item["picture"])
            if job.kind == "boot":
                home = self.state.home_picture() if job.keep_home else None
                area = ba.build_boot_area(job.item["slots"])
                if active:
                    return ba.build_payload(th.compose(ref, active[0], active[1], home, self._active_clock()), area)
                return ba.build_payload(ref, area, home)
        except th.ThemeError as e:
            raise g.RestoreError(str(e))
        return self.reference(g.BOOT_END)                      # repair: menus + MSI animation

    def _progress(self, job, done, total, elapsed):
        job.done, job.total = done, total

    def _screen_write_allowed(self, job, info):
        """04 38 writes: a standard GK600 on a validated firmware, or a lock lifted by the user."""
        self._device_allowed(info, job)
        need, have, fam = needs(info)["screen"], self._risk_level(info), kb_family(info)
        if need and RANK[have] < RANK[need]:
            if fam == "frieren":
                job.error = "frieren"
                raise g.RestoreError("Frieren Edition: this write would replace its Frieren artwork with "
                                     "the standard GK600 one, for good")
            if need == "replace":
                job.error = "foreign_art"
                raise g.RestoreError("%s: this write would replace its own screen artwork with the "
                                     "standard GK600 one, for good" % g.FOREIGN_ART.get(fam, fam))
            job.error = "not_validated"
            raise g.RestoreError("firmware %s has not been validated for this write"
                                 % fw_name(info["version"]))
        if need:
            job.risk = have
            self.log("RISK MODE: %s on %s, firmware %s, accepted by the user (%s)"
                     % (job.kind, info.get("name"), fw_name(info["version"]), have))

    def _run(self, job):
        self.log("job %s started: %s" % (job.id, job.kind))
        try:
            if job.kind == "theme":
                self._run_theme(job)
            elif job.kind == "gif":
                stream = job.item["stream"]
                job.total = len(stream) // g.PAGE
                job.phase = "check"
                with self.lock:
                    info = self.backend.select(self.log)
                    self._device_allowed(info, job)
                    t = self.backend.open(info)
                    try:
                        job.phase, job.t0 = "write", time.time()
                        gif.gif_write(t, stream, log=self.log,
                                      progress=lambda d, n, e: self._progress(job, d, n, e))
                    finally:
                        t.close()
                self.state.data["gif"] = {"name": job.item["name"], "time": time.strftime("%Y-%m-%d %H:%M")}
            else:
                payload = self._payload(job)
                job.total = len(payload) // g.PAGE
                self._screen_write_allowed(job, self.backend.select(self.log))
                self._wait_power_cycle(job)
                info = self._check_idle(job)
                self._screen_write_allowed(job, info)          # same keyboard after the restart
                with self.lock:
                    t = self.backend.open(info)
                    try:
                        job.phase, job.t0 = "write", time.time()
                        g.raw_write(t, payload, log=self.log,
                                    progress=lambda d, n, e: self._progress(job, d, n, e))
                    finally:
                        t.close()
            job.phase = "done"
            self.log("job %s done" % job.id)
            try:
                if job.kind != "gif":
                    self._after_write(job)
                self.state.save()
            except OSError as e:                                # the write itself succeeded
                self.log("could not save the panel state: %s" % e)
        except Cancelled:
            job.phase = "cancelled"
            self.log("job %s cancelled" % job.id)
        except g.RestoreError as e:
            job.error = job.error or error_key(e)
            job.detail = str(e)
            job.phase = "error"
            self.log("job %s error: %s" % (job.id, e))
        except Exception as e:                              # keep the server alive, show the cause
            job.error, job.detail, job.phase = "internal", "%s: %s" % (type(e).__name__, e), "error"
            self.log("job %s internal error:\n%s" % (job.id, traceback.format_exc()))

    def _send_gif(self, job, stream):
        with self.lock:
            info = self.backend.select(self.log)
            self._device_allowed(info, job)
            t = self.backend.open(info)
            try:
                job.t0 = time.time()
                gif.gif_write(t, stream, log=self.log, progress=lambda d, n, e: setattr(job, "done", d))
            finally:
                t.close()

    def _run_theme(self, job):
        """GIF first (04 72), then one restart and one 04 38 write: icons, menus, home picture
        and boot animation. A 04 38 write needs a freshly restarted keyboard, the GIF does not."""
        payload = self._payload(job)
        stream = job.item.get("stream")
        gif_pages = len(stream) // g.PAGE if stream else 0
        job.total = gif_pages + len(payload) // g.PAGE
        self._screen_write_allowed(job, self.backend.select(self.log))
        if stream:
            job.phase = "gif"
            self._send_gif(job, stream)
            job.written_s = time.time() - job.t0
            job.gif_sent = True
            self.state.data["gif"] = {"name": job.item["name"], "time": time.strftime("%Y-%m-%d %H:%M")}
            try:
                self.state.save()
            except OSError:
                pass
        self._wait_power_cycle(job)
        info = self._check_idle(job)
        self._screen_write_allowed(job, info)
        with self.lock:
            t = self.backend.open(info)
            try:
                job.phase, job.t0 = "write", time.time() - job.written_s
                g.raw_write(t, payload, log=self.log,
                            progress=lambda d, n, e: setattr(job, "done", gif_pages + d))
            finally:
                t.close()

    def _after_write(self, job):
        stamp = time.strftime("%Y-%m-%d %H:%M")
        if job.kind == "home":
            os.makedirs(self.state.folder, exist_ok=True)
            with open(self.state.file("home_picture.rgb565"), "wb") as f:
                f.write(job.item["picture"])
            self.state.data["home"] = {"name": job.item["name"], "time": stamp, "active": True}
        elif job.kind == "boot":
            self.state.data["boot"] = {"name": job.item["name"], "time": stamp}
            if not job.keep_home and self.state.data.get("home"):
                self.state.data["home"]["active"] = False
        elif job.kind == "theme":
            kept = job.keep_home and self.state.home_picture()
            self.state.data["theme"] = {"id": job.item["theme"], "lang": job.item["lang"],
                                        "name": job.item["name"], "time": stamp, "active": True,
                                        "clock": job.item["clock"]}
            if not kept and self.state.data.get("home"):
                self.state.data["home"]["active"] = False
            if job.item["boot"]:
                self.state.data["boot"] = {"name": job.item["name"], "time": stamp}
        elif job.kind == "repair":
            self.state.data.pop("boot", None)
            self.state.data.pop("theme", None)
            if self.state.data.get("home"):
                self.state.data["home"]["active"] = False

    def close(self):
        shutil.rmtree(self.work, ignore_errors=True)


# ---------------------------------------------------------------- web server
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
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/", "/index.html"):
            if not self._allowed(need_token=False):
                return
            try:
                page = open(WEB, encoding="utf-8").read()
            except OSError:
                return self._error(500, "missing_page")
            page = page.replace("__GK600_TOKEN__", self.server.token).replace("__GK600_VERSION__", __version__)
            return self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/favicon.ico":
            if self._allowed(need_token=False):
                self._send(204, b"", "image/x-icon")
            return
        if path == "/api/ping":                     # lets a second launch find this one
            if self._allowed(need_token=False):
                self._json(200, {"app": "gk600-panel"})
            return
        if not self._allowed():
            return
        panel = self.server.panel
        if path == "/api/status":
            return self._json(200, panel.status())
        if path == "/api/log":
            return self._json(200, {"lines": panel.lines[-120:]})
        if path == "/api/catalog":
            return self._json(200, dict(lay.catalog(), macro_capacity=cfg.macro_capacity(),
                                        macro_slots=cfg.MACRO_SLOTS))
        if path == "/api/profiles":
            return self._json(200, {"profiles": panel.profiles()})
        if path == "/api/config/cached":
            return self._json(200, {"config": panel.state.data.get("config", {})})
        if path.startswith("/api/theme/preview/"):
            lang = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("lang", ["en"])[0]
            try:
                data = open(th.find(path.rsplit("/", 1)[1], user_folder=panel.user_themes).file("preview", lang),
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
            force = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("force", ["0"])[0] == "1"
            try:
                return self._json(200, {"ok": True, "themes": panel.community(force), "submit": COMMUNITY_SUBMIT})
            except g.RestoreError as e:
                return self._error(502, "community_offline", str(e))
        if path.startswith("/api/community/preview/"):
            lang = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("lang", ["en"])[0]
            try:
                return self._send(200, panel.community_preview(path.rsplit("/", 1)[1], lang), "image/png")
            except Exception:
                return self._error(404, "not_found")
        if path.startswith("/api/preview/"):
            view = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("view", [None])[0]
            data, ctype = panel.preview(path.rsplit("/", 1)[1], view)
            if data is None:
                return self._error(404, "not_found")
            return self._send(200, data, ctype)
        self._error(404, "not_found")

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
            if u.path == "/api/theme/remove":
                panel.remove_theme(body.get("id"))
                return self._json(200, {"ok": True})
            if u.path == "/api/community/install":
                return self._json(200, dict(panel.install_community(body.get("id")), ok=True))
            if u.path == "/api/light":
                panel.apply_lighting(body)
                return self._json(200, {"ok": True})
            if u.path == "/api/theme":
                res = panel.prepare_theme(body.get("id"), body.get("lang"), body.get("boot", True),
                                          body.get("gif", True), bool(body.get("keep_home")), body.get("clock"))
                return self._json(200, dict(res, ok=True))
            if u.path == "/api/clock":
                return self._json(200, {"ok": True, "clock": panel.clock_action(body.get("action"))})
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
        except ValueError as e:
            m = str(e)
            self._error(400, "too_long" if ("too long" in m or "too many" in m) else "bad_request", m)
        except g.RestoreError as e:
            self._error(400, "busy" if str(e).startswith("busy") else error_key(e), str(e))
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
