#!/usr/bin/env python3
"""
test_lighting.py - one effect for the whole keyboard: what its 64 bytes mean, the same ones as before this folder existed, what is
refused, and the life of a change. On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_lighting.py
"""

import hashlib
import http.client
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_lighting as light  # noqa: E402
from gk600 import hw  # noqa: E402
from gk600.features.lighting import feature as F  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def refused(**settings):
    try:
        F.build(settings)
        return False
    except ValueError as e:
        return e.code == "bad_request"


# ---------------------------------------------------------------- L1 the bytes
FULL = {"effect": 7, "color": "#1020f0", "multicolour": False, "brightness": 2, "speed": 4, "direction": 3}
every = [dict(effect=e, color=c, brightness=b, speed=s, direction=d, multicolour=m)
         for e, b, s, d, m, c in itertools.product(range(20), range(1, 6), range(1, 6), range(4), (False, True), ("#ff8547", "#000000"))]
mode = [{"effect": "custom", "brightness": b} for b in range(1, 6)]
same = hashlib.sha256(b"".join(F.build(s) for s in every + mode)).hexdigest()
check("L1 the %d possible settings: the same bytes as before this folder existed" % len(every + mode), same == "ce75acba11297ecd5890f7686e7941a8854825b4446e3e0351a23c49b87a66c5", same)
check("L1 they come back as they were sent; an effect that is off has nothing else", all(F.parse(F.build(s)) == (s if s["effect"] else {"effect": 0}) for s in every + mode))
b = F.build(FULL)
check("L1 each setting in its byte", (b[:12].hex(), b[14:16].hex(), len(b), sum(b[16:])) == ("071020f00000000000020403", "aa55", 64, 0), b.hex())
check("L1 per key: the mode, its brightness and nothing else", F.build(mode[3])[:16].hex() == "8000000000000000000400000000aa55", F.build(mode[3]).hex())
odd = hw.lights.pack(7, (1, 2, 3), True, 9, 0, 7)
check("L1 nothing valid: nothing known. Odd values are shown as the usual ones", F.parse(bytes(64)) is None and F.parse(b"") is None and F.parse(hw.lights.pack(25)) is None
      and (F.parse(odd)["brightness"], F.parse(odd)["speed"], F.parse(odd)["direction"]) == (5, 3, 3), str(F.parse(odd)))
bad = [refused(**dict(FULL, **{k: v})) for k, v in (("effect", 20), ("effect", -1), ("effect", "x"), ("effect", None), ("color", "red"), ("color", "#12345"), ("color", [1, 2, 300]),
                                                   ("brightness", 0), ("brightness", 6), ("speed", 0), ("speed", 6), ("direction", 4), ("direction", -1))]
bad += [refused(**{k: v for k, v in FULL.items() if k != gone}) for gone in ("effect", "color", "brightness", "speed", "direction")] + [refused(effect="custom", brightness=9)]
check("L1 out of range, or missing: refused", all(bad), str(bad))
old = {"effect": "7", "color": "1020F0", "brightness": "2", "speed": "4", "direction": "3"}
check("L1 a profile may hold numbers written as texts, and a colour without its #", F.tidy(old) == FULL and F.tidy({"effect": "custom"}) == mode[4]
      and F.tidy({"effect": 0}) == {"effect": 0, "color": "#000000", "multicolour": False, "brightness": 5, "speed": 3, "direction": 0}, str(F.tidy(old)))

# ---------------------------------------------------------------- L2 the older names
check("L2 the older script gives the same bytes, and its own errors", light.payload(7, (16, 32, 240), 2, 4, 3, False) == b and cfg.custom_mode(4) == F.build(mode[3]))
try:
    light.payload(99, (0, 0, 0), 5, 3, 0, False)
    check("L2 a RestoreError", False)
except light.g.RestoreError as e:
    check("L2 a RestoreError when the effect does not exist", e.code == "bad_request" and "0 to 19" in str(e), str(e))
check("L2 what it read of a block that is off, or that means nothing", cfg.parse_lighting(F.build({"effect": 0})) == F.tidy({"effect": 0}) and cfg.parse_lighting(bytes(64)) == {"effect": None}
      and cfg.parse_lighting(b) == FULL)
texts = {lang: json.load(open(os.path.join(HERE, lang + ".json"), encoding="utf-8")) for lang in ("fr", "en")}
check("L2 the names of the effects are in one place", len(light.EFFECTS) == 20 and [e[1] for e in light.EFFECTS] == [texts["en"]["effect.%d" % i] for i in range(20)]
      and light.EFFECTS[9] == ("outward", "Outward", "Vers l'extérieur") and light.effect_index("vers l'extérieur") == 9 and light.effect_index("Shuttle") == 19)


# ---------------------------------------------------------------- L3 a change, from the page to the keyboard
class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None):
        h = {"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token, "Content-Type": "application/json"}
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=None if body is None else json.dumps(body).encode(), headers=h)
        r = k.getresponse()
        data = json.loads(r.read())
        k.close()
        return r.status, data

    def state(self):
        return self.req("GET", "/api/features/lighting")[1]["state"]

    def post(self, verb, **body):
        st, r = self.req("POST", "/api/features/lighting/" + verb, body)
        return r["state"] if st == 200 else r["error"]


kb = fake.FakeKeyboard(lighting=F.build(FULL))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.req("GET", "/api/status")
s = c.state()
check("L3 before it is read: not known, and it says so", s["unread"] and s["status"] == "unread" and s["held"] is None and s["data"]["effect"] == 11, str(s))
s = c.post("read", keep=True)
check("L3 read: what a program sent last", not s["unread"] and s["held"] == FULL == s["data"] and s["status"] == "saved", str(s))
n = len(kb.sent)
s = c.post("draft", data=dict(FULL, effect=1, color="#FF8547", brightness=5))
check("L3 three settings changed: they wait, nothing is sent", (s["status"], s["changes"]) == ("pending", 3) and s["data"]["color"] == "#ff8547" and len(kb.sent) == n, str(s))
s = c.post("draft", data=dict(FULL, effect=0, color="#00ff00", speed=1))
check("L3 off: one change, whatever the settings it does not have", (s["status"], s["changes"]) == ("pending", 1), str(s))
s = c.post("draft", data=FULL)
check("L3 put back by hand: nothing waits any more", (s["status"], s["pending"]) == ("saved", False), str(s))
bad = [c.post("draft", data=d) for d in (dict(FULL, effect=20), dict(FULL, effect="7"), dict(FULL, color="#12"), dict(FULL, color="#1020f0\n"), dict(FULL, brightness=0), dict(FULL, other=1))]
check("L3 what the page may not say is refused, and changes nothing", bad == ["bad_request"] * 6 and c.state()["status"] == "saved", str(bad))
c.post("draft", data=dict(FULL, effect=0))
s = c.post("send")
check("L3 sent: the keyboard has it, nothing waits", s["status"] == "saved" and s["held"] == {"effect": 0} and kb.blocks["lighting"] == F.build({"effect": 0})
      and s["data"]["color"] == "#ff0000", str(s))
s = c.post("draft", data=dict(s["data"], color="#00ff00"))
check("L3 off, and another colour: no change", not s["pending"], str(s))
s = c.post("draft", data=dict(FULL, brightness=1, speed=1))
check("L3 lit again: one change, the keyboard had no other setting", s["changes"] == 1, str(s))
c.post("draft", data=None)

# ---------------------------------------------------------------- L4 what the keyboard cannot say
n = len(kb.sent)
e = c.post("send")
check("L4 nothing waits: nothing goes on its own", e == "bad_request" and len(kb.sent) == n, str(e))
s = c.post("send", again=True)
check("L4 asked for: what is shown goes once more, for an effect that was chosen with Fn", s["status"] == "saved" and not s["pending"] and kb.sent[n:].count("04 13 x1") == 1, str(kb.sent[n:]))
new = fake.FakeKeyboard()
usb.plug(new)
c.req("GET", "/api/status")
e = c.post("send", again=True)
check("L4 but never before that keyboard was read: what is shown is not its own", e == "bad_request" and not new.sent, "%s %s" % (e, new.sent))
s = c.post("read", keep=True)
check("L4 no program ever sent it anything: read, and nothing in it", not s["unread"] and s["held"] is None and s["data"]["effect"] == 11 and not s["pending"], str(s))
s = c.post("draft", data=dict(s["data"], effect=3))
t = c.post("draft", data=dict(s["data"], effect=11))
check("L4 another effect waits; the one that is shown at first does not", s["changes"] == 1 and not t["pending"], "%s %s" % (s, t))
s = c.post("send", again=True)
check("L4 it can be sent all the same", s["held"]["effect"] == 11 and new.blocks["lighting"] == F.build(s["data"]) and not s["pending"], str(s))
page = c.req("GET", "/api/status")[1]
check("L4 the older page gets it too", page["lighting"] == F.tidy(s["data"]) and len(page["effects"]) == 20 and page["effects"][9]["fr"] == "Vers l'extérieur", str(page["lighting"]))
check("L4 the fake keyboards never got anything they did not expect", not kb.faults and not new.faults, str((kb.faults + new.faults)[:3]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
