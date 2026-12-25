#!/usr/bin/env python3
"""
test_hw.py - the hardware layer (gk600/hw): its rules, its data, its errors, the older scripts that repeat
its names, and above all which keyboard is on the cable. A GK600 has no serial number: whatever the panel
read from one must never be used for another, even when an identical one takes its place in the same USB
port between two looks. The last parts run the real USB code over a fake hidapi (fake_hid.py): no hardware,
no MSI file.

Usage:  python test_hw.py
"""

import ast
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_clock as gc  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_panel as P  # noqa: E402
import gk600_restore as g  # noqa: E402
from gk600 import hw  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
HW = os.path.join(REPO, "gk600", "hw")
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def quiet(*_):
    pass


def read(*path):
    with open(os.path.join(REPO, *path), encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------- K1 the rules of the layer
sources = {os.path.relpath(p, REPO).replace(os.sep, "/"): open(p, encoding="utf-8").read()
           for folder in ("gk600", "panneau", "restauration", "community-themes")
           for p in glob.glob(os.path.join(REPO, folder, "**", "*.py"), recursive=True)
           if os.sep + "tests" + os.sep not in p and os.sep + "runtime" + os.sep not in p}
trees, too_new = {}, []
for name, text in sources.items():
    try:
        trees[name] = ast.parse(text, name, feature_version=(3, 8))
    except SyntaxError as e:
        too_new.append("%s: %s" % (name, e))
check("K1 every script can be read by Python 3.8", trees and not too_new, str(too_new))
inside = {n: t for n, t in trees.items() if n.startswith("gk600/hw/")}
outside = {n: t for n, t in trees.items() if n not in inside}


def imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            yield "." * node.level + (node.module or "")


def calls(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")


bad = [n for n, t in outside.items() if "hid" in imports(t)]
check("K1 only gk600/hw talks to hidapi", not bad and "hid" in imports(inside["gk600/hw/usb.py"]), str(bad))
wire = {"set_feature", "get_feature", "write_page", "read_ack", "send_feature_report", "get_feature_report", "build_command"}
bad = ["%s: %s" % (n, sorted(wire & set(calls(t)))) for n, t in outside.items() if wire & set(calls(t))]
check("K1 only gk600/hw builds and sends frames", not bad, str(bad))
allowed = {"collections", "contextlib", "ctypes", "datetime", "hid", "json", "os", "struct", "subprocess", "threading", "time"}
bad = ["%s: %s" % (n, m) for n, t in inside.items() for m in imports(t) if not m.startswith(".") and m.split(".")[0] not in allowed]
check("K1 gk600/hw needs nothing but the standard library, hidapi and itself", not bad, str(bad))
bad = [n for n, t in trees.items() if n.startswith("gk600/") and "/test_" not in n for node in ast.walk(t)
       if isinstance(node, ast.Attribute) and node.attr == "path" and getattr(node.value, "id", "") == "sys"]
check("K1 nothing in gk600/ touches sys.path", not bad, str(bad))
edges = {r.start for r in hw.memmap.REGIONS.values()} | {r.end for r in hw.memmap.REGIONS.values()}
edges |= {at for i in hw.memmap.ICONS.values() for at in i.at} | {hw.memmap.EFFECTS}
edges = {e for e in edges | {hw.memmap.page_end(hw.memmap.HOME.end)} if e and e != hw.memmap.FRAME}       # the first icon comes after one full screen
bad = ["%s line %d: 0x%06X" % (n, node.lineno, node.value) for n, t in outside.items() for node in ast.walk(t)
       if isinstance(node, ast.Constant) and type(node.value) is int and node.value in edges
       and "/themes/source/" not in n]                      # the themes' drawing board: it writes files, not keyboards
check("K1 no other script writes down where an area or an icon of the screen's memory starts or ends", not bad, str(bad))

# ---------------------------------------------------------------- K2 the data
M, D = hw.memmap, hw.devices
check("K2 memory map: the areas are where they always were",
      [(r.name, r.start, r.end) for r in M.REGIONS.values()] == [
          ("menus", 0, 0x17A1CE), ("home", 0x17A1CE, 0x17F30E), ("free", 0x17F30E, 0x187000), ("clock", 0x187000, 0x1A0000),
          ("boot", 0x1A0000, 0x3C0000), ("gif", 0x3C0000, 0x1000000)] and M.PAGE == 4096 and M.FRAME == 30720, str(M.REGIONS))


def refuses(change):
    data = json.loads(json.dumps(M.DATA))
    change(data["regions"])
    try:
        M.load(data)
        return False
    except ValueError:
        return True


check("K2 a map with an area over another one, out of the chip, empty or there twice is refused", all(map(refuses, (
    lambda r: r[3].update(end="0x1A1000"), lambda r: r[5].update(end="0x1001000"), lambda r: r[1].update(end="0x17A1CE"),
    lambda r: r.insert(1, dict(r[0], start="0x17A1CE", end="0x17B000")), lambda r: r.reverse(),
    lambda r: r[4].update(start="0x1A0100")))) and not refuses(lambda r: None))
check("K2 the icons of the home screen are where the firmware takes them: its battery, its locks, its connection, and where it puts them",
      (sorted(M.ICONS), len(M.ICONS["battery"].at), M.HOME_ICONS) == (sorted(["battery", "charge", "bt", "24g", "usb", "WIN", "MAC", "lock", "A", "1"]), 6, (0x7800, 0x10806))
      and [tuple(M.ICONS[n])[1:] for n in ("battery", "charge", "usb", "lock")] == [(25, 13, 131, 10)] * 2 + [(64, 20, 26, 71), (21, 20, 92, 71)] and (M.HOME_W, M.HOME_H) == (160, 65)
      and (M.ICONS["charge"].at, M.ICONS["usb"].at[1], M.EFFECTS) == ((0xF1CC,), 0xD73C, 0x10FBC6), str(M.HOME_ICONS))


def misplaced(change):
    data = json.loads(json.dumps(M.DATA))
    change(data["icons"])
    try:
        M.icons(data, M.MENUS)
        return False
    except ValueError:
        return True


check("K2 an icon out of the menus, out of the screen or there twice is refused", all(map(misplaced, (
    lambda i: i[0].update(at=["0x17A1CE"]), lambda i: i[0].update(at=["0x17A000"]), lambda i: i[1].update(pos=[136, 10]), lambda i: i[1].update(pos=[131, -1]),
    lambda i: i[4].update(pos=[26, 77]), lambda i: i.append(dict(i[0]))))) and not misplaced(lambda i: None))
ps1 = read("restauration", "gk600_easy.ps1")
listed = re.findall(r"'(V[0-9.]+)'", re.search(r"\$Validated = @\((.*?)\)", ps1).group(1))
check("K2 the .bat launcher knows the same validated firmwares", sorted(listed) == sorted(D.VALIDATED.values()), str(listed))
programs = {p[:-4].lower() for p in D.OTHER_PROGRAMS}
check("K2 ... and the same programs to close first", all(p in ps1.lower() for p in programs), str(programs))


def kb(vid, pid, version):
    return {"vid": vid, "pid": pid, "version": version}


table = [(kb(0x0DB0, 0xEA47, 0x0104), "gk600", None, None, False), (kb(0x0DB0, 0xEA47, 0x0122), "gk600", None, None, False),
         (kb(0x0DB0, 0xEA47, 0x0117), "gk600", None, "risk", True), (kb(0x0DB0, 0xEA47, 0x0999), "gk600", None, "risk", False),
         (kb(0x0DB0, 0x54EB, 0x0117), "frieren", None, "replace", False), (kb(0x0DB0, 0x54EB, 0x0122), "frieren", None, "replace", False),
         (kb(0x05AC, 0x024F, 0x0120), "sk80", None, "replace", False), (kb(0x1234, 0x5678, 0x0120), "unknown", "risk", "replace", False)]
bad = [k for k, family, everything, screen, clock in table
       if (D.kb_family(k), D.needs(k), D.may_have_clock(k)) != (family, {"all": everything, "screen": screen}, clock)]
check("K2 what each keyboard needs before a write, and which ones may get 04 CB", not bad, str(bad))

# ---------------------------------------------------------------- K3 the errors
raised, without = set(), []
for n, t in inside.items():
    for node in ast.walk(t):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "HwError":
            code = node.args[1] if len(node.args) > 1 else None
            found = {c.value for c in ast.walk(code) if isinstance(c, ast.Constant) and isinstance(c.value, str)} if code else set()
            raised |= found
            if not found:
                without.append("%s line %d" % (n, node.lineno))
check("K3 every error of gk600/hw carries a code, and every code is described", not without and raised
      and raised | {"not_supported"} == set(hw.CODES), "%s %s" % (without, raised ^ set(hw.CODES)))
page = read("panneau", "web", "index.html")
texts = [part for part in (page[page.index("fr: {"):page.index("\n  en: {")], page[page.index("\n  en: {"):page.index("\n};")])]
missing = [(lang, k) for lang, part in zip(("fr", "en"), texts) for k in sorted(hw.CODES) if not re.search(r"\be_%s: " % k, part)]
check("K3 the page has a sentence for each, in French and in English", not missing, str(missing))
check("K3 the code decides, never the words", P.error_key(hw.HwError("busy: a refused page", "lost")) == "lost"
      and P.error_key(hw.NotSupported("x")) == "not_supported" and P.error_key(g.RestoreError("busy: no code")) == "failed")

# ---------------------------------------------------------------- K4 the older scripts repeat the names they had
RELAYS = {
    g: "VID KNOWN_DEVICES KNOWN_PIDS KNOWN_VIDS FRIEREN_PIDS FOREIGN_ART INCOMPATIBLE CONFLICTING USAGE_PAGE_CTRL USAGE_PAGE_DATA "
       "PAGE MENUS_END USER_GIF BOOT_END ICONS CMD_DELAY ACK STATE_HINT RestoreError build_command command handshake raw_write "
       "family device_name enumerate_keyboards key_ids incompatible_present win_caps other_software_running select_keyboard "
       "HidTransport",
    cfg: "PACKET OPEN CLOSE REFRESH OPEN_MACROS CLOCK DATA_DELAY READ_DELAY TABLE MACRO_PACKETS Block BLOCKS ORDER NotSupported "
         "write_block read_block set_clock",
    gif: "SLOT_ADDR SLOT_NUMBER HDR_SIZE CHIP_END gif_write",
    gc: "BASE ROOM OP STATE SHOW HIDE MODES ask"}
missing = [(m.__name__, n) for m, names in RELAYS.items() for n in names.split() if not hasattr(m, n)]
check("K4 the names that moved to gk600/hw are still where the older scripts had them", not missing, str(missing))
check("K4 ... and are the same objects, not copies", g.command is hw.protocol.command and g.HidTransport is hw.HidTransport
      and g.RestoreError is hw.HwError and cfg.NotSupported is hw.NotSupported and cfg.write_block is hw.blocks.write_block
      and gc.ask is hw.protocol.ask_clock)
check("K4 same values as before", (g.MENUS_END, g.USER_GIF, g.BOOT_END, g.ICONS, gc.BASE, gc.ROOM, gif.SLOT_ADDR, gif.CHIP_END, cfg.CLOCK, gc.OP)
      == (0x1A0000, 0x3C0000, 0x3C0000, (0x7800, 0x10806), 0x187000, 0x19000, 0x3C0000, 1 << 24, 0x28, 0xCB))


def script(*args, **kw):
    return subprocess.run([sys.executable, "-I"] + list(args), capture_output=True, text=True, cwd=tempfile.gettempdir(), **kw)


# -I: the script's own folder is not on sys.path, exactly like the portable Python of the .bat files
runs = {n: script(os.path.join(REPO, *n.split("/")), *a) for n, a in {
    "restauration/gk600_restore.py": ["--help"], "restauration/gk600_home_picture.py": ["--help"],
    "restauration/gk600_boot_animation.py": ["--help"], "panneau/gk600_gif.py": ["--help"], "panneau/gk600_config.py": ["--help"],
    "panneau/gk600_lighting.py": ["list"], "community-themes/add_theme.py": ["--help"]}.items()}
check("K4 every command still starts", all(r.returncode == 0 and r.stdout for r in runs.values()),
      str({n: r.stderr[-200:] for n, r in runs.items() if r.returncode}))
alone = tempfile.mkdtemp(prefix="gk600_alone_")
os.makedirs(os.path.join(alone, "restauration"))
shutil.copy(os.path.join(REPO, "restauration", "gk600_restore.py"), os.path.join(alone, "restauration"))
r = script(os.path.join(alone, "restauration", "gk600_restore.py"), "check")
check("K4 a script copied without the gk600 folder says what is missing", r.returncode == 1 and "whole ZIP" in r.stderr
      and "Traceback" not in r.stderr, r.stderr[-300:])


# ---------------------------------------------------------------- K5 which keyboard is on the cable
class Bench:
    """A link on a fake cable, and the news it gave."""

    def __init__(self, watch=True):
        self.usb = fake.FakeUsb(fake.FakeKeyboard())
        if not watch:
            self.usb.watch = None
        self.link, self.news = hw.Link(self.usb), []
        self.link.on_change(lambda e: self.news.append((e.kind, e.plug, e.reason)))

    def use(self):
        """An operation: the keyboard is opened, then its number asked."""
        return self.link.hold(self.usb.select(quiet))

    def new(self):
        news, self.news = self.news, []
        return news


def left(n, reason):
    return [("unplugged", n, reason), ("plugged", n + 1, None)]


b = Bench()
b.link.look()
check("K5 a keyboard arrives: number 1", b.link.plug == 1 and b.new() == [("plugged", 1, None)] and b.link.holds(1))
n = b.use()
for _ in range(3):
    b.link.look()
check("K5 same number as long as it stays, one watch", n == b.use() == 1 and not b.new() and len(b.usb.watches) == 1)
b.usb.plug()
check("K5 it leaves: said at once, before anybody looks", b.new() == [("unplugged", 1, "ended")] and not b.link.holds(1)
      and b.link.keyboard is None)
b.link.look()
b.usb.plug(fake.FakeKeyboard())
b.link.look()
check("K5 it comes back, or an identical one does: a new number", b.new() == [("plugged", 2, None)] and not b.link.holds(1))
b.use()
b.usb.plug(fake.FakeKeyboard())
check("K5 an identical one takes its place in the same port, between two looks: a new number all the same",
      b.use() == 3 and b.new() == left(2, "ended") and b.link.holds(3) and not b.link.holds(2))
b.usb.keyboards = lambda: [dict(b.usb.plugged[0].info, ctrl_path=b"another-port")]
b.link.look()
check("K5 another HID path: a new number", b.link.plug == 4 and b.new() == left(3, "other"), str(b.link.plug))
del b.usb.keyboards
b.link.look()
b.usb.plugged[0].info["version"] = 0x0104
b.link.look()
check("K5 another firmware at the same place: a new number", b.link.plug == 6 and b.new()[-2:] == left(5, "other"))
b.link.seen_at -= 60
b.link.look()
check("K5 nobody looked for a minute: a new number", b.link.plug == 7 and b.new() == left(6, "unseen"))
b.usb.conf = ["DeviceDriver.exe"]
b.link.look()
check("K5 another program drives it: what is known no longer holds, and the watch lets go",
      b.new() == [("unplugged", 7, "program")] and b.link.keyboard is None and all(w.closed or w.gone for w in b.usb.watches))
b.usb.conf = []
b.link.look()
b.usb.plugged.append(fake.FakeKeyboard())
b.link.look()
check("K5 two keyboards on the cable: neither is trusted", b.new() == [("plugged", 8, None), ("unplugged", 8, "several")])
b.usb.plug(fake.FakeKeyboard())
b.use()
b.new()
try:
    with b.link.alone(b.usb.select(quiet)):
        b.usb.plugged = [fake.FakeKeyboard()]               # no watch at that moment: nothing can tell
        raise hw.HwError("page 3/9: no ACK", "write_failed")
except hw.HwError:
    pass
check("K5 a screen write stopped in the middle: a new number next time", b.new() == [("unplugged", 9, "stopped")] and b.use() == 10)

b = Bench()
b.use()
check("K5 while pages are written, the watch is closed, then it comes back", len(b.usb.watches) == 1)
with b.link.alone(b.usb.select(quiet)):
    during = [w.closed for w in b.usb.watches]
check("K5 ... with the same number", during == [True] and [w.closed for w in b.usb.watches] == [True, False] and b.link.plug == 1, str(during))
b.usb.plug(fake.FakeKeyboard())
check("K5 ... and it still sees the keyboard leave", b.new()[-1] == ("unplugged", 1, "ended"))

b = Bench(watch=False)
b.use()
b.usb.plug(fake.FakeKeyboard())
check("K5 no watch (Linux): everything works, but such a swap needs a look at the wrong moment to be seen", b.use() == 1)
b = Bench()
opened = []


def refuse(info, on_end):
    opened.append(info)
    raise hw.HwError("cannot watch the keyboard", "in_use")


b.usb.watch = refuse
check("K5 a watch that cannot be opened is no error, and is not tried again at every operation",
      b.use() == b.use() == 1 and len(opened) == 1, str(len(opened)))
b = Bench()
for _ in range(5):
    b.use()
    b.usb.watches[-1].end(false_alarm=True)                 # the handle dies, the keyboard is still there
check("K5 a PC where watches die for nothing: no endless round of new numbers", b.link.plug == 2 and len(b.usb.watches) == 1,
      "%d %d" % (b.link.plug, len(b.usb.watches)))


# ---------------------------------------------------------------- K6 the same, with the real USB code over a fake hidapi
def until(what, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.01)
    return False


def backups(panel):
    return [panel.profile_get(p["id"]) for p in panel.profiles() if p["backup"]]


def key(n, code):
    return {str(n): {"type": "media", "code": code}}


def settings(mark):
    block = bytearray(cfg.build_settings({"sleep": 1}))
    block[20] = mark                                        # a byte the panel does not know
    return bytes(block)


A = fake.FakeKeyboard(keys=cfg.build_keys(key(13, 0xE2)), settings=settings(0xA1))
B = fake.FakeKeyboard(keys=cfg.build_keys(key(41, 0xE9)), settings=settings(0xB2))
usb, panel, server = fake.new_panel(A, hidapi=True)
panel.status()
before = panel.config_read(["keys", "settings"])["parsed"]
check("K6 first keyboard read and backed up", before["keys"] == key(13, 0xE2) and [b["keys"] for b in backups(panel)] == [key(13, 0xE2)])
check("K6 one handle stays open on it, on the pages' side: nothing is sent through it", [h.interface for h in usb.handles] == [2]
      and [t.name for t in threading.enumerate()].count("gk600-watch") == 1)
usb.swap(B)
seen = until(lambda: any("gone (ended)" in line for line in panel.lines))
check("K6 another GK600, same model, same firmware, same port, same HID path, no look in between: noticed on its own",
      seen and usb.enumerate()[0]["path"] == b"\\\\?\\hid#vid_0db0&pid_ea47&mi_00#port1", str(panel.lines[-3:]))
panel.config_write("keys", {"actions": key(42, 0xEA)})
saved = [b["keys"] for b in backups(panel)]
check("K6 its own keys are backed up before they are replaced", key(41, 0xE9) in saved and len(saved) == 2, str(saved))
panel.config_write("settings", {"sleep": 3})
check("K6 its own unknown settings byte is kept", B.blocks["settings"][20] == 0xB2, hex(B.blocks["settings"][20]))
check("K6 the first keyboard got nothing", A.blocks["keys"] == cfg.build_keys(key(13, 0xE2)) and not A.faults and not B.faults)
check("K6 the page is told: a new number", panel.status()["keyboard"]["plug"] == 2)

stream = gif.build_stream([(bytes(gif.FRAME_SIZE), 100)] * 3)
item = {"id": "a", "kind": "gif", "name": "a.gif", "stream": stream}


def job(kind, item):
    j = panel.job = P.Job(kind, item)
    panel._run(j)
    return j


j = job("gif", item)
check("K6 a GIF is written with no other handle open, and the watch comes back", j.phase == "done" and not B.faults
      and len(usb.handles) == 1 and panel.link.plug == 2, "%s %s" % (j.detail, B.faults[:1]))
C = fake.FakeKeyboard(keys=cfg.build_keys(key(44, 0xE2)))
usb.swap(C)
panel.config_write("keys", {"actions": key(45, 0xE9)})     # at once: the watch may not even have said it yet
check("K6 a swap right after a GIF, then a write at once: backed up too", key(44, 0xE2) in [b["keys"] for b in backups(panel)])


def watches():
    return [t.name for t in threading.enumerate()].count("gk600-watch")


D, number = fake.FakeKeyboard(keys=cfg.build_keys(key(46, 0xE2))), panel.link.plug
usb.unplug(ghost=0.4)
over = until(lambda: not panel.link.holds(number))
ghost = panel.status()["keyboard"]
until(lambda: not usb.stays)
usb.plug(D)
panel.session.retry_after, got = 0.0, panel.config_read(["keys"])["parsed"]["keys"]
number = panel.link.plug
usb.swap(C)
check("K6 Windows still shows for a moment the one that has just left (seen on a real one): no false alarm, the next one is watched at once",
      over and ghost and got == key(46, 0xE2) and until(lambda: not panel.link.holds(number)), "%s %s %s" % (over, got, panel.lines[-4:]))
doubt, hw.usb.Watch.DOUBT_S = hw.usb.Watch.DOUBT_S, 0.3
panel.config_read(["keys"])
number = panel.link.plug
usb.fail()
until(lambda: not panel.link.holds(number))
panel.status()
until(lambda: not watches())
for _ in range(3):
    panel.config_read(["keys"])
check("K6 a handle that dies for nothing, the keyboard still being there: a new number once, then no watch for a while",
      panel.link.plug == number + 1 and not watches() and doubt >= 1.0, "%d %d" % (panel.link.plug - number, watches()))
panel.link._watch_after = 0.0
panel.config_read(["keys"])
hw.usb.Watch.DOUBT_S, hw.usb.Watch.DOUBT_EVERY_S, back, opened = 5.0, 0.001, (doubt, hw.usb.Watch.DOUBT_EVERY_S), []
C.write_page = lambda page: (opened.append(usb.opened), time.sleep(0.01), type(C).write_page(C, page))
usb.fail()
until(lambda: not panel.link.holds(number + 1))
j = job("gif", item)
check("K6 ... and nothing is opened any more to find out why once pages are written", j.phase == "done" and not C.faults
      and len(opened) > 3 and len(set(opened)) == 1, "%s %s %s" % (j.detail, C.faults[:1], opened))
hw.usb.Watch.DOUBT_S, hw.usb.Watch.DOUBT_EVERY_S = back
del C.write_page


class Leaves(fake.FakeKeyboard):
    """Unplugged after so many frames or pages."""

    def __init__(self, frames=None, pages=None):
        super().__init__()
        self.frames, self.pages_left = frames, pages

    def set_feature(self, payload):
        super().set_feature(payload)
        if self.frames is not None:
            self.frames -= 1
            if self.frames == 0:
                usb.unplug()

    def write_page(self, page):
        super().write_page(page)
        if self.pages_left is not None:
            self.pages_left -= 1
            if self.pages_left == 0:
                usb.unplug()


def error(fn, *args):
    try:
        fn(*args)
        return None
    except hw.HwError as e:
        return P.error_key(e)


usb.swap(Leaves(frames=5))
number = panel.status()["keyboard"]["plug"]
got = error(panel.config_read, ["keys"])
check("K6 unplugged in the middle of an exchange: said as such", got == "lost" and not panel.link.holds(number), str(got))
D2 = fake.FakeKeyboard()
usb.plug(D2)
panel.session.retry_after = 0.0
check("K6 ... and the next one starts from nothing", panel.config_read(["keys"])["parsed"]["keys"] == {} and panel.link.plug == number + 1)
usb.swap(Leaves(pages=7))
j = job("gif", item)
check("K6 unplugged in the middle of a GIF: a stopped write, with what to do", j.phase == "error" and j.error == "write_failed"
      and not panel.link.keyboard, "%s %s" % (j.error, j.detail))
usb.plug(fake.FakeKeyboard())
usb.next = fake.FakeKeyboard(vid=0x1234, pid=0x5678)
panel.session.retry_after = 0.0
j = job("repair", None)
check("K6 an untested keyboard plugged in instead during the restart: nothing is sent to it", j.phase == "error"
      and j.error == "risk_needed" and not usb.next.sent, "%s %s" % (j.error, usb.next.sent[:3]))
usb.unplug()
usb.plug(fake.FakeKeyboard())
panel.session.retry_after, usb.refuse = 0.0, True
check("K6 a keyboard that does not open: said as such", error(panel.config_read, ["keys"]) == "in_use")
usb.refuse = False
usb.plug(fake.FakeKeyboard(), port=2)
check("K6 two identical keyboards: said as such", error(panel.config_read, ["keys"]) == "several"
      and panel.status()["keyboard_error"] == "several")
usb.unplug(2)
panel.config_read(["keys"])
server.shutdown()
panel.close()
check("K6 closing the panel closes everything", until(lambda: not usb.handles) and not [
    t for t in threading.enumerate() if t.name == "gk600-watch"], str(usb.handles))

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
