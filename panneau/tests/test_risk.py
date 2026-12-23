#!/usr/bin/env python3
"""
test_risk.py - the locks of the panel and the user's way past them (risk mode), the Womier SK80
(05AC:024F) and untested keyboards of the same family, against the emulated keyboard (real Frieren
V1.17 firmware code, MCU flash modelled). Also the keyboard identification of gk600_restore.py with a
fake hidapi (which devices are found, which are refused).

Usage:  python -I test_risk.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>" <anim.gif> <picture.png>
"""

import hashlib
import http.client
import json
import os
import sys
import time
import types
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

import gk600_restore as g  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_home_picture as hp  # noqa: E402
import gk600_panel as P  # noqa: E402

fw_path, dump_path, anim_path, pic_path = sys.argv[1:5]
fw = open(fw_path, "rb").read()
ref = open(dump_path, "rb").read()
assert hashlib.sha256(ref).hexdigest() == g.DUMP_SHA256, "not the reference dump"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


import emu_backend  # noqa: E402
emu_backend.fw, emu_backend.ref = fw, ref


class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        h = {"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token}
        h.update(headers or {})
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, json.loads(data) if r.getheader("Content-Type", "").startswith("application/json") else data

    def post(self, path, obj):
        return self.req("POST", path, json.dumps(obj).encode(), {"Content-Type": "application/json"})

    def upload(self, kind, path, fill=False):
        return self.req("POST", "/api/file?kind=%s&fill=%d" % (kind, int(fill)), open(path, "rb").read(),
                        {"X-File-Name": os.path.basename(path), "Content-Type": "application/octet-stream"})[1]

    def status(self):
        return self.req("GET", "/api/status")[1]

    def wait_job(self, until=("done", "error", "cancelled"), timeout=900):
        t0 = time.time()
        while time.time() - t0 < timeout:
            j = self.status()["job"]
            if j and j["phase"] in until:
                return j
            time.sleep(0.2)
        raise TimeoutError("job did not finish")


def flash(emu):
    return bytes(emu.flash.mem)


def run_screen_job(c, backend, kind, item=None, swap=None):
    """Starts a 04 38 job; if it waits for the restart, unplugs and plugs the keyboard back (optionally
    as another keyboard: swap = dict of backend attributes). Returns the finished job."""
    st, r = c.post("/api/job", {"kind": kind, "id": item} if item else {"kind": kind})
    j = c.wait_job(until=("cycle_off", "done", "error", "cancelled"), timeout=60)
    if j["phase"] == "cycle_off":
        backend.present = False
        c.wait_job(until=("cycle_on",), timeout=30)
        for k, v in (swap or {}).items():
            setattr(backend, k, v)
        backend.present = True
        j = c.wait_job()
    return j


LIGHT = {"effect": 1, "color": "#ff2200", "brightness": 4, "speed": 2, "direction": 0}
t_start = time.time()
picture = None

# ---------------------------------------------------------------- R1 a GK600 on a firmware not validated yet
emu, backend, panel, server = emu_backend.new_panel(0x0117, flash_model=True)
c = Client(server)
mem0 = flash(emu)
k = c.status()["keyboard"]
check("R1 GK600 V1.17: not validated, screen writes need RISK, nothing else locked, no risk yet",
      k["family"] == "gk600" and not k["validated"] and k["needs"] == {"all": None, "screen": "risk"}
      and k["risk"] is None and k["key"] == "0DB0:EA47:0117", str(k))
q = urllib.parse.parse_qs(urllib.parse.urlsplit(k["report_url"]).query)
check("R1 report link: a GitHub issue pre-filled with the keyboard, USB ids, firmware and panel version",
      k["report_url"].startswith(P.REPO + "/issues/new?") and "V1.17" in q["title"][0] and "0DB0:EA47" in q["title"][0]
      and "**Firmware:** V1.17" in q["body"][0] and P.__version__ in q["body"][0] and "- [ ] home picture" in q["body"][0])
home_id = c.upload("home", pic_path)["id"]
j = run_screen_job(c, backend, "home", home_id)
check("R2 locked: home picture refused before any restart, nothing written",
      j["phase"] == "error" and j["error"] == "not_validated" and flash(emu) == mem0)

# ---------------------------------------------------------------- R3 the unlock itself
st, r = c.post("/api/risk", {"word": "oui", "key": k["key"]})
check("R3 wrong word: refused, nothing unlocked", st == 400 and r["error"] == "risk_word" and c.status()["keyboard"]["risk"] is None)
st, r = c.post("/api/risk", {"word": "RISQUE", "key": "0DB0:EA47:0120"})
check("R3 word for another keyboard (key differs): refused", st == 400 and r["error"] == "risk_changed")
st, r = c.post("/api/risk", {"word": " risque ", "key": k["key"]})
k = c.status()["keyboard"]
check("R3 RISQUE (any case, spaces) accepted: risk mode on", st == 200 and r["level"] == "risk" and k["risk"] == "risk")
check("R3 the unlock is written in the panel log", any("RISK MODE: accepted" in line for line in panel.lines))

# ---------------------------------------------------------------- R4 the write goes through, the job says so
home_id = c.upload("home", pic_path)["id"]
picture = panel.items[home_id]["picture"]
j = run_screen_job(c, backend, "home", home_id)
mem = flash(emu)
check("R4 risk mode: home picture written after the restart, exactly as on a validated firmware",
      j["phase"] == "done" and mem[:hp.END] == hp.build_payload(ref, picture), j.get("detail"))
check("R4 the job is marked 'risk' and carries a report link naming the write",
      j["risk"] == "risk" and "home picture, done (risk mode)" in urllib.parse.unquote_plus(j["report_url"]))

# ---------------------------------------------------------------- R5 another keyboard: locks back
backend.version = 0x0118
k = c.status()["keyboard"]
check("R5 another firmware on the cable: risk mode ends by itself", k["risk"] is None and k["key"].endswith("0118"))
j = run_screen_job(c, backend, "home", c.upload("home", pic_path)["id"])
check("R5 and the write is locked again, nothing written", j["error"] == "not_validated" and flash(emu) == mem)
c.post("/api/risk", {"word": "RISK", "key": k["key"]})
j = run_screen_job(c, backend, "home", c.upload("home", pic_path)["id"], swap={"version": 0x0119})
check("R6 keyboard swapped during the restart: refused after the restart, nothing written",
      j["phase"] == "error" and j["error"] == "not_validated" and flash(emu) == mem)
backend.version = 0x0118
c.post("/api/risk", {"word": "RISK", "key": c.status()["keyboard"]["key"]})
st, r = c.post("/api/risk/clear", {})
check("R7 'put the locks back' ends risk mode", st == 200 and c.status()["keyboard"]["risk"] is None
      and any("ended by the user" in line for line in panel.lines))

# ---------------------------------------------------------------- R8 Frieren Edition: the stronger word
backend.version, backend.pid = 0x0120, 0x54EB
k = c.status()["keyboard"]
check("R8 Frieren: screen writes need REPLACE", k["family"] == "frieren" and k["needs"]["screen"] == "replace")
st, r = c.post("/api/risk", {"word": "RISQUE", "key": k["key"]})
check("R8 Frieren: RISQUE is not enough (it would replace its artwork)", st == 400 and r["error"] == "risk_word")
j = run_screen_job(c, backend, "home", c.upload("home", pic_path)["id"])
check("R8 Frieren: still the 'frieren' lock, nothing written", j["error"] == "frieren" and flash(emu) == mem)
st, r = c.post("/api/risk", {"word": "remplacer", "key": k["key"]})
j = run_screen_job(c, backend, "home", c.upload("home", pic_path)["id"])
check("R8 Frieren after REMPLACER: home picture written", st == 200 and j["phase"] == "done" and j["risk"] == "replace"
      and flash(emu)[:hp.END] == hp.build_payload(ref, picture))
c.post("/api/risk/clear", {})

# ---------------------------------------------------------------- R9 Womier SK80
backend.pid, backend.vid, backend.version = 0x024F, None, 0x0105
k = c.status()["keyboard"]
check("R9 SK80 recognised (05AC:024F): family sk80, nothing locked but the screen writes (REPLACE)",
      k["family"] == "sk80" and k["vid"] == "05AC" and k["pid"] == "024F" and k["name"].startswith("WOMIER SK80")
      and k["needs"] == {"all": None, "screen": "replace"} and not k["validated"], str(k))
st, r = c.post("/api/light", LIGHT)
check("R9 SK80: lighting sent without any unlock", st == 200 and r.get("ok"))
st, r = c.post("/api/config/read", {"parts": ["settings"]})
check("R9 SK80: keyboard tabs read without any unlock", st == 200 and r.get("ok"), str(r)[:200])
mem = flash(emu)
f = c.upload("gif", anim_path)
st, j = c.post("/api/job", {"kind": "gif", "id": f["id"]})
j = c.wait_job()
check("R9 SK80: GIF sent to its slot without any unlock", j["phase"] == "done" and j["risk"] is None)
mem = flash(emu)
st, th = c.post("/api/theme", {"id": "neon", "lang": "en", "boot": False, "gif": True})
j = run_screen_job(c, backend, "theme", th["id"])
check("R9 SK80: theme refused before anything is sent (GIF included)",
      j["phase"] == "error" and j["error"] == "foreign_art" and not j["gif_sent"] and flash(emu) == mem)
c.post("/api/risk", {"word": "REPLACE", "key": k["key"]})
j = run_screen_job(c, backend, "home", c.upload("home", pic_path)["id"])
check("R9 SK80 after REPLACE: home picture written", j["phase"] == "done" and j["risk"] == "replace")
c.post("/api/risk/clear", {})

# ---------------------------------------------------------------- R10 an untested keyboard of the same family
backend.vid, backend.pid, backend.version = 0x1234, 0x5678, 0x0100
k = c.status()["keyboard"]
check("R10 unknown 1234:5678: family unknown, every command locked (RISK), screen writes REPLACE",
      k["family"] == "unknown" and k["needs"] == {"all": "risk", "screen": "replace"} and "1234:5678" in k["name"])
mem = flash(emu)
st, r = c.post("/api/light", LIGHT)
check("R10 unknown: lighting refused, nothing sent", st == 400 and r["error"] == "risk_needed")
st, r = c.post("/api/config/read", {"parts": ["settings"]})
check("R10 unknown: keyboard tabs refused", st == 400 and r["error"] == "risk_needed")
st, j = c.post("/api/job", {"kind": "gif", "id": c.upload("gif", anim_path)["id"]})
j = c.wait_job()
check("R10 unknown: GIF refused, flash untouched", j["error"] == "risk_needed" and flash(emu) == mem)
st, r = c.post("/api/risk", {"word": "RISQUE", "key": k["key"]})
st2, r2 = c.post("/api/light", LIGHT)
st, j = c.post("/api/job", {"kind": "gif", "id": c.upload("gif", anim_path)["id"]})
j = c.wait_job()
check("R10 unknown after RISQUE: lighting and GIF go through, the GIF job is marked 'risk'",
      st2 == 200 and j["phase"] == "done" and j["risk"] == "risk")
mem = flash(emu)
j = run_screen_job(c, backend, "home", c.upload("home", pic_path)["id"])
check("R10 unknown after RISQUE: screen writes still locked (they need REPLACE)",
      j["error"] == "foreign_art" and flash(emu) == mem)
server.shutdown()

# ---------------------------------------------------------------- R11 identification (fake hidapi)
def entry(vid, pid, page, iface, version=0x0120, serial=""):
    return {"vendor_id": vid, "product_id": pid, "usage_page": page, "interface_number": iface,
            "release_number": version, "serial_number": serial, "product_string": "kb %04X" % pid,
            "path": ("%04X:%04X:%d" % (vid, pid, iface)).encode()}


def family_set(*devices):
    out = []
    for vid, pid, pages in devices:
        out += [entry(vid, pid, page, i) for i, page in enumerate(pages)]
    return out


def fake(entries):
    m = types.ModuleType("hid")
    m.enumerate = lambda vid=0, pid=0: [e for e in entries if vid in (0, e["vendor_id"])]
    return m


SIG = (0x0001, 0xFF68, 0xFF13)
try:
    sys.modules["hid"] = fake(family_set((0x05AC, 0x024F, SIG)))
    info = g.select_keyboard(lambda *a: None)
    check("R11 CLI: a Womier SK80 is selected and named", info["family"] == "sk80" and info["vid"] == 0x05AC)
    try:
        g.check_screen_write(info, False)
        refused = False
    except g.RestoreError as e:
        refused = "--replace-screen-art" in str(e) and "Womier SK80" in str(e)
    check("R11 CLI: 04 38 write on an SK80 refused without --replace-screen-art", refused)
    g.check_screen_write(info, True)
    check("R11 CLI: allowed with it", True)

    sys.modules["hid"] = fake(family_set((0x05AC, 0x024F, (0x0001, 0x000C))))
    try:
        g.select_keyboard(lambda *a: None)
        apple = False
    except g.RestoreError as e:
        apple = "no GK600" in str(e)
    check("R11 a real Apple keyboard (05AC:024F without FF13 / FF68) is never taken for an SK80", apple)

    sys.modules["hid"] = fake(family_set((0x1234, 0x5678, SIG)))
    try:
        g.select_keyboard(lambda *a: None)
        cli_unknown = False
    except g.RestoreError:
        cli_unknown = True
    info = g.select_keyboard(lambda *a: None, include_unknown=True)
    check("R11 an unknown device of the family: ignored by the CLI, offered to the panel as 'unknown'",
          cli_unknown and info["family"] == "unknown" and info["vid"] == 0x1234)

    sys.modules["hid"] = fake(family_set((0x1234, 0x5678, SIG), (0x0DB0, 0xEA47, SIG)))
    info = g.select_keyboard(lambda *a: None, include_unknown=True)
    check("R11 a GK600 and an unknown device plugged: the GK600 is chosen", info["pid"] == 0xEA47)

    sys.modules["hid"] = fake(family_set((0x0C45, 0x800A, SIG)))
    try:
        g.select_keyboard(lambda *a: None, include_unknown=True)
        ak = False
    except g.RestoreError as e:
        ak = "AK820" in str(e) and "128 x 128" in str(e) and P.error_key(e) == "incompatible"
    check("R11 an AJAZZ AK820 (128 x 128 screen) is refused by name, even in the panel", ak)

    sys.modules["hid"] = fake(family_set((0x05AC, 0x024F, SIG)))
    kbs = P.Backend().keyboards()
    check("R11 panel backend lists the SK80 with its family and vendor", len(kbs) == 1 and kbs[0]["family"] == "sk80"
          and kbs[0]["vid"] == 0x05AC)
finally:
    del sys.modules["hid"]

n_ok = sum(1 for _, ok, _ in results if ok)
print("\n%d/%d passed in %.0f s" % (n_ok, len(results), time.time() - t_start))
sys.exit(0 if n_ok == len(results) else 1)
