#!/usr/bin/env python3
"""
test_keyboard_swap.py - several keyboards, one panel left open. GK600s have no serial number: the
panel may only trust what it read while the same keyboard stays plugged in. Checked through the
real web server, against the real Frieren V1.17 firmware code (emulated, MCU flash modelled):
another keyboard is backed up before it is changed, its own unknown settings bytes are kept, the
same keyboard switched off and on does not pile up backups, and a backup or a profile never turns
the lights off by itself.

Usage (from this folder; unicorn needed):
  python -I test_keyboard_swap.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>"
"""

import hashlib
import http.client
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

import gk600_restore as g  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_fw_emu as E  # noqa: E402
import gk600_panel as P  # noqa: E402
import emu_backend  # noqa: E402
import emu_flash  # noqa: E402

fw = open(sys.argv[1], "rb").read()
ref = open(sys.argv[2], "rb").read()
assert hashlib.sha256(ref).hexdigest() == g.DUMP_SHA256, "not the reference dump"
emu_backend.fw, emu_backend.ref = fw, ref

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def quiet(*_):
    pass


class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, obj=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        h = {"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token}
        body = None
        if obj is not None:
            body = json.dumps(obj).encode()
            h["Content-Type"] = "application/json"
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, json.loads(data)

    def get(self, path):
        return self.req("GET", path)[1]

    def post(self, path, obj):
        return self.req("POST", path, obj)

    def backups(self):
        return [self.post("/api/profiles/get", {"id": p["id"]})[1]["profile"]
                for p in self.get("/api/profiles")["profiles"] if p["backup"]]


def keyboard(**blocks):
    """An emulated GK600 that already holds these blocks (written like another program would)."""
    emu = emu_flash.FlashEmu(fw, E.SpiFlash(16 << 20, init=ref))
    other_software(emu, **blocks)
    return emu


def other_software(emu, **blocks):
    for name, data in blocks.items():
        cfg.write_block(emu_backend.EmuTransport(emu), name, data, log=quiet)


def settings(mark, **known):
    block = bytearray(cfg.build_settings(known))
    block[20] = mark                                    # a byte the panel does not know
    return bytes(block)


def media(key, code):
    return {str(key): {"type": "media", "code": code}}


def swap(emu=None):
    """Unplug, then plug in (another keyboard when given), seen by the page's status requests."""
    backend.present = False
    c.get("/api/status")
    if emu is not None:
        backend.emu = emu
    backend.present = True
    return c.get("/api/status")


# ---------------------------------------------------------------- two keyboards
A = keyboard(keys=cfg.build_keys(media(13, 0xE2)), settings=settings(0xA1, sleep=1))
B = keyboard(keys=cfg.build_keys(media(41, 0xE9)), settings=settings(0xB2, sleep=0, no_win=True),
             colours=cfg.build_colours({20: "#00d5ff"}), lighting=cfg.custom_mode(4))
_, backend, panel, server = emu_backend.new_panel(flash_model=True)
c = Client(server)
backend.emu = A

first = c.get("/api/status")["keyboard"]
c.post("/api/config/read", {"parts": ["keys", "settings"]})
check("W1 first keyboard read, one backup with its keys", len(c.backups()) == 1
      and c.backups()[0]["keys"] == media(13, 0xE2), str(c.backups()))
c.get("/api/status")
again = c.get("/api/status")["keyboard"]
check("W1 the keyboard stays the same as long as it is plugged in", first.get("plug") is not None
      and again.get("plug") == first.get("plug"), "%s %s" % (first.get("plug"), again.get("plug")))

now = swap(B)["keyboard"]
check("W2 another keyboard (same model, same firmware): the page is told", now.get("plug") != first.get("plug"),
      "%s %s" % (now.get("plug"), first.get("plug")))
st, r = c.post("/api/config/write", {"part": "keys", "data": {"actions": media(42, 0xEA)}})
saved = [b.get("keys") for b in c.backups()]
check("W2 second keyboard: its keys are backed up before they are replaced", st == 200 and media(41, 0xE9) in saved, str(saved))
check("W2 the first keyboard's backup is still there, unchanged", media(13, 0xE2) in saved and len(saved) == 2, str(saved))
st, r = c.post("/api/config/write", {"part": "settings", "data": {"sleep": 3, "debounce": 2}})
check("W3 second keyboard: its own unknown settings byte is kept", st == 200 and B.iflash(0x9000 + 20, 1) == b"\xB2",
      B.iflash(0x9000 + 20, 1).hex())
check("W3 the setting itself is written", B.iflash(0x9000 + 6, 1) == b"\x03", B.iflash(0x9000, 9).hex())
c.post("/api/config/write", {"part": "colours", "data": {"colours": {"20": "#ff0000"}, "brightness": 2}})
mine = next((b for b in c.backups() if b.get("keys") == media(41, 0xE9)), {})
check("W4 its backup is complete: keys, settings, colours, lighting",
      (mine.get("settings") or {}).get("no_win") is True and mine.get("colours", {}).get("colours") == {"20": "#00d5ff"}
      and mine.get("lighting") == {"effect": "custom", "brightness": 4}, str({k: v for k, v in mine.items() if k != "raw"}))
st, r = c.post("/api/profiles/apply", {"profile": mine})
check("W4 applying it puts the second keyboard back", st == 200 and B.iflash(0x9400, 576) == cfg.build_keys(media(41, 0xE9))
      and B.iflash(0x9C00, 576) == cfg.build_colours({20: "#00d5ff"}) and B.iflash(0x9800, 16) == cfg.custom_mode(4)[:16]
      and B.iflash(0x9000, 9).hex() == "000100000100000002", "%s %s" % (r, B.iflash(0x9000, 9).hex()))

# ---------------------------------------------------------------- the same keyboard, switched off and on
macro = [{"name": "ok", "steps": [{"t": "down", "code": 18}, {"t": "delay", "ms": 10}, {"t": "up", "code": 18}, {"t": "delay", "ms": 10}]}]
c.post("/api/config/write", {"part": "keys", "data": {"actions": media(42, 0xEA)}})
c.post("/api/config/write", {"part": "macros", "data": {"macros": macro}})
n = len(c.backups())
swap()
st, r = c.post("/api/config/write", {"part": "keys", "data": {"actions": media(43, 0xE9)}})
c.post("/api/config/read", {"parts": ["keys", "settings", "colours", "lighting", "macros"]})
check("W5 same keyboard switched off and on: nothing new, no extra backup", st == 200 and len(c.backups()) == n,
      str([b.get("saved") for b in c.backups()]))

# ---------------------------------------------------------------- a swap nobody saw
C = keyboard(keys=cfg.build_keys(media(44, 0xE2)))
before = panel.plug if hasattr(panel, "plug") else None
backend.emu = C                                         # window minimised: no status request for a while
if hasattr(panel, "seen_at"):
    panel.seen_at -= 60
st, r = c.post("/api/config/write", {"part": "keys", "data": {"actions": media(45, 0xE9)}})
check("W6 swap while the window was minimised: that keyboard is backed up too",
      st == 200 and media(44, 0xE2) in [b.get("keys") for b in c.backups()], str([b.get("keys") for b in c.backups()]))

# ---------------------------------------------------------------- MSI's software used in between
backend.conf = ["DeviceDriver.exe"]
c.get("/api/status")
other_software(C, keys=cfg.build_keys(media(46, 0xCD)))
backend.conf = []
c.get("/api/status")
st, r = c.post("/api/config/write", {"part": "keys", "data": {"actions": media(47, 0xE9)}})
check("W7 keys changed by MSI's software in between: backed up before they are replaced",
      st == 200 and media(46, 0xCD) in [b.get("keys") for b in c.backups()], str([b.get("keys") for b in c.backups()]))

# ---------------------------------------------------------------- a factory keyboard: nothing stored for the lighting
F = keyboard()
swap(F)
st, r = c.post("/api/config/read", {"parts": ["keys", "colours", "lighting", "settings"]})
check("W8 factory keyboard: no colours and no lighting stored", r["parsed"]["colours"] == {}
      and r["parsed"]["lighting"]["effect"] is None, str(r["parsed"])[:200])
st, r = c.post("/api/light", {"effect": 3, "color": "#00ff00", "multicolour": False, "brightness": 4, "speed": 2, "direction": 1})
newest = max(c.get("/api/profiles")["profiles"], key=lambda p: (p["backup"], p["id"]))
full = c.post("/api/profiles/get", {"id": newest["id"]})[1]["profile"]
st, r = c.post("/api/profiles/apply", {"id": newest["id"]})
check("W8 its backup does not switch the keyboard to per-key colours that are all black",
      st == 200 and "colours" not in newest["parts"] and F.iflash(0x9800, 1) == b"\x03", "%s %s" % (r, F.iflash(0x9800, 16).hex()))
old = {"format": "gk600-profile", "version": 1, "backup": True, "name": "v1.1.2", "saved": "2026-12-01 10:00",
       "keys": {}, "colours": {"colours": {}, "brightness": 5}}
st, r = c.post("/api/profiles/apply", {"profile": old})
check("W9 a backup made by an older panel: its empty colours are skipped", st == 200 and r["parts"] == ["keys"]
      and F.iflash(0x9800, 1) == b"\x03", "%s %s" % (r, F.iflash(0x9800, 16).hex()))

# ---------------------------------------------------------------- the panel's idea of the lighting
swap(B)
other_software(B, lighting=cfg.custom_mode(2))
c.post("/api/config/read", {"parts": ["lighting"]})
check("W10 lighting read from the keyboard: the panel shows that one", c.get("/api/status")["lighting"] ==
      {"effect": "custom", "brightness": 2}, str(c.get("/api/status")["lighting"]))

# ---------------------------------------------------------------- two identical keyboards on the cable
def hid_entry(port, page, iface):
    return {"vendor_id": 0x0DB0, "product_id": 0xEA47, "serial_number": "", "usage_page": page, "usage": 1,
            "interface_number": iface, "release_number": 0x0120, "product_string": "MSI FORGE GK600 TKL WIRELESS Keyboard",
            "path": b"\\\\?\\hid#vid_0db0&pid_ea47&mi_%02d#%d" % (iface, port)}


class FakeHid:
    ports = (1,)

    @classmethod
    def enumerate(cls, vid=0, pid=0):
        return [hid_entry(p, page, i) for p in cls.ports for page, i in ((0xFF13, 3), (0xFF68, 2))]


real, g._hid = g._hid, lambda: FakeHid
usb = P.Backend()
check("W11 one GK600 on the cable: one keyboard", len(usb.keyboards()) == 1, str(usb.keyboards()))
FakeHid.ports = (1, 2)
check("W11 two identical GK600s on the cable: two keyboards, not one", len(usb.keyboards()) == 2, str(usb.keyboards()))
backend.keyboards = usb.keyboards
check("W11 the page asks to keep only one", c.get("/api/status")["keyboard_error"] == "several",
      str(c.get("/api/status")["keyboard_error"]))
g._hid = real

check("W12 no program over unerased bytes, nothing refused", not any(k.overprogram or k.refused for k in (A, B, C, F)))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
