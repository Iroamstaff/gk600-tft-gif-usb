#!/usr/bin/env python3
"""
test_colours.py - a colour for each key: what the bytes mean, a map that was never read and an empty one, and the two blocks that
go together, the colours and the lighting that shows them: sent, refused half way, sent again. On a fake keyboard
(panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_colours.py
"""

import hashlib
import http.client
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402
from gk600 import hw  # noqa: E402
from gk600.features.colours import feature as F  # noqa: E402
from gk600.features.lighting import feature as L  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def refused(data):
    try:
        F.build(data)
        return False
    except ValueError as e:
        return e.code == "bad_request"


# ---------------------------------------------------------------- K1 the bytes
many = {n: "#%02x%02x%02x" % (n, 255 - n, n * 7 % 256) for n in range(1, 143) if n not in (113, 110)}
same = hashlib.sha256(F.pack(many) + F.pack({}) + F.pack({"39": "ff8547", 113: [1, 2, 3], 110: (4, 5, 6)})).hexdigest()
check("K1 the same bytes as before this folder existed", same == "38c5fb0ef0909fc2583ad456313a24593f31661fbb6c0eef75ea167db084a580", same)
raw = F.pack({117: "#010203", 67: "#0a0b0c"})
check("K1 the two keys that have two numbers are lit under both", [raw[n * 4:n * 4 + 4].hex() for n in (117, 113, 67, 110)] == ["75010203", "71010203", "430a0b0c", "6e0a0b0c"]
      and len(raw) == 576 and raw[574:] == F.END, raw.hex())
one = bytearray(F.pack({}))
one[113 * 4:113 * 4 + 4] = bytes((113, 9, 9, 9))
check("K1 a keyboard that only holds the second number says the same key", F.unpack(F.pack(many)) == many and F.unpack(bytes(one)) == {117: "#090909"}, str(F.unpack(bytes(one))))
check("K1 black was asked for; no colour was not: never one for the other", F.unpack(F.pack({5: "#000000"})) == {5: "#000000"} and F.unpack(F.pack({})) == {} and F.pack({5: "#000000"}) != F.pack({}))
both = F.build({"colours": {"39": "#ff8547"}, "brightness": 4})
check("K1 two blocks: the colours, then the mode that shows them, with their brightness", list(both) == ["colours", "lighting"] and both["lighting"] == L.build({"effect": "custom", "brightness": 4})
      and both["colours"] == F.pack({39: "#ff8547"}), str(both))
P = {"colours": {"39": "#ff8547"}, "brightness": 4}
bad = [refused(dict(P, **more)) for more in ({"colours": {"0": "#000000"}}, {"colours": {"143": "#000000"}}, {"colours": {"x": "#000000"}}, {"colours": {"1": "red"}}, {"colours": {"1": [1, 2]}},
                                             {"colours": []}, {"colours": None}, {"brightness": 0}, {"brightness": 6}, {"brightness": "x"}, {"brightness": float("inf")})]
check("K1 what cannot be a key, a colour or a brightness is refused", all(bad), str(bad))
check("K1 they come back as they were sent", F.parse(both) == dict(P, shown=True) and F.parse(F.build({"colours": {}, "brightness": 1})) == {"colours": {}, "brightness": 1, "shown": True})
held = [F.parse({"colours": c, "lighting": li}) for c, li in ((bytes(576), bytes(64)), (b"\xff" * 576, b"\xff" * 64), (F.pack({1: "#010203"}), L.build({"effect": 0})),
                                                            (F.pack({1: "#010203"}), hw.lights.pack(7, (1, 2, 3), False, 2, 3, 0)))]
check("K1 a block that means nothing: an empty map, not shown", held[0] == held[1] == {"colours": {}, "brightness": 5, "shown": False}, str(held[:2]))
check("K1 a map without its end mark is not one", F.parse({"colours": F.pack({1: "#010203"})[:574] + bytes(2), "lighting": L.build({"effect": "custom", "brightness": 2})})["colours"] == {})
check("K1 the keyboard is doing something else: they are there, and not shown", held[2] == {"colours": {"1": "#010203"}, "brightness": 5, "shown": False} and held[3] == dict(held[2], brightness=2), str(held[2:]))
check("K1 the older script still has them", cfg.build_colours is F.pack and cfg.parse_colours(raw) == F.unpack(raw) and lay.mirrors is hw.keys.both and lay.HOME_ALT == 113)


# ---------------------------------------------------------------- a panel, and what the page asks it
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

    def state(self, name="colours"):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def post(self, verb, name="colours", **body):
        st, r = self.req("POST", "/api/features/%s/%s" % (name, verb), body)
        return r["state"] if st == 200 else r["error"]

    def waits(self):
        return set(self.req("GET", "/api/status")[1]["pending"])


class Keyboard(fake.FakeKeyboard):
    """refuses: the block whose end it does not confirm, once. keeps: it has kept the start of it all the same. before: what to do when a
    block is about to be written. deaf: a block it cannot give back."""
    refuses, keeps, before, deaf = None, False, None, False

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            if self.keeps:
                self.blocks[self.refuses] = self.job["data"][:8].ljust(len(self.job["data"]), b"\0")
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _write(self, p, n, r):
        if self.before and fake.WRITE[p[1]].name == self.before[0]:
            call, self.before = self.before[1], None
            call()
        return super()._write(p, n, r)

    def _read(self, p, n, r):
        return False if self.deaf and fake.READ[p[1]].name == self.deaf else super()._read(p, n, r)


def writes(kb, since):
    return [s for s in kb.sent[since:] if s.startswith(("04 23", "04 13"))]


EFFECT = {"effect": 7, "color": "#1020f0", "multicolour": False, "brightness": 2, "speed": 4, "direction": 3}
ZQSD = {"39": "#ff8547", "56": "#ff8547", "57": "#ff8547", "58": "#ff8547"}

# ---------------------------------------------------------------- K2 read without losing anything
kb = Keyboard(lighting=L.build(EFFECT))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.waits()
before = c.state()
after = c.post("read", keep=True)
check("K2 a map that was not read is not an empty one: each says what it is", (before["unread"], before["held"], before["status"]) == (True, None, "unread")
      and (after["unread"], after["held"]["colours"], after["status"]) == (False, {}, "saved") and before["data"]["colours"] == after["data"]["colours"] == {}, "%s %s" % (before, after))
check("K2 one exchange: the colours, then the lighting that goes with them, each block read twice and compared", [s for s in kb.sent if s[3:5] in ("22", "12")] == ["04 22 x9"] * 2 + ["04 12 x1"] * 2, str(kb.sent))
check("K2 so the lighting is known as well", c.state("lighting")["held"] == EFFECT and after["held"] == {"colours": {}, "brightness": 2, "shown": False})
usb.plug(Keyboard(colours=F.pack({39: "#ff8547", 1: "#000000"}), lighting=L.build({"effect": "custom", "brightness": 3})))
c.waits()
s = c.post("draft", data={"colours": ZQSD, "brightness": 3})
check("K2 changed before that keyboard was read: it waits, and cannot be counted yet", s["unread"] and s["pending"] and s["changes"] is None, str(s))
s = c.post("read", keep=True)
check("K2 read then: nothing of it is lost, and it is compared", s["data"]["colours"] == ZQSD and s["held"]["colours"] == {"1": "#000000", "39": "#ff8547"} and s["changes"] == 4, str(s))
s = c.post("read")
check("K2 read without keeping: what the keyboard holds takes its place", not s["pending"] and s["data"] == {"colours": {"1": "#000000", "39": "#ff8547"}, "brightness": 3}, str(s))

# ---------------------------------------------------------------- K3 how many changes
usb.plug(kb)
c.waits()
c.post("read")


def draft(colours, brightness=2):
    s = c.post("draft", data={"colours": colours, "brightness": brightness})
    return s["pending"], s["changes"]


got = [draft(ZQSD), draft(dict(ZQSD, **{"1": "#000000"})), draft({}, 4), draft({})]
check("K3 a key for each colour, black too; the keyboard showing them again is not one more, unless it is all there is", got == [(True, 4), (True, 5), (True, 1), (False, 0)], str(got))
got = draft(ZQSD, 4)
check("K3 as long as they are not shown, the brightness is not theirs: not one more", got == (True, 4), str(got))
n = len(kb.sent)
c.post("draft", data={"colours": ZQSD, "brightness": 2})
s = c.post("send")
got = [draft(ZQSD, 3), draft(dict(ZQSD, **{"39": "#000000"}), 3), draft({k: v for k, v in ZQSD.items() if k != "39"}), draft(ZQSD)]
check("K3 once they are shown, their brightness counts too", got == [(True, 1), (True, 2), (True, 1), (False, 0)], str(got))

# ---------------------------------------------------------------- K4 the two features hold together
check("K4 sent: the colours, then the mode; each one checked", s["status"] == "saved" and s["held"] == {"colours": ZQSD, "brightness": 2, "shown": True} and writes(kb, n) == ["04 23 x9", "04 13 x1"]
      and kb.blocks["colours"] == F.pack(ZQSD) and kb.blocks["lighting"] == L.build({"effect": "custom", "brightness": 2}), "%s %s" % (s, writes(kb, n)))
li = c.state("lighting")
check("K4 the lighting says so at once, and nothing waits", li["held"] == {"effect": "custom", "brightness": 2} and li["status"] == "saved" and not c.waits(), str(li))
c.post("draft", "lighting", data=EFFECT)
draft(dict(ZQSD, **{"1": "#00ff00"}))
check("K4 an effect and a colour wait", c.waits() == {"colours", "lighting"})
s = c.post("send")
li = c.state("lighting")
check("K4 the colours are sent: the effect that was waiting would undo that. It goes, and leaves no mark", s["status"] == "saved" and not c.waits() and (li["status"], li["pending"], li["changes"], li["error"]) == ("saved", False, 0, None)
      and li["data"]["effect"] == "custom", str(li))
draft(dict(ZQSD, **{"2": "#00ff00"}))
c.post("draft", "lighting", data=EFFECT)
c.post("send", "lighting")
s = c.state()
check("K4 the effect is sent: the colours that wait are not lost, and still counted right", c.waits() == {"colours"} and s["changes"] == 2 and s["held"]["shown"] is False and kb.blocks["lighting"] == L.build(EFFECT), str(s))
held = s["held"]["colours"]
got = draft(held, s["held"]["brightness"])
check("K4 put back by hand while the keyboard does something else: no mark that nobody could explain", got == (False, 0) and not c.waits(), str(got))
n = len(kb.sent)
check("K4 nothing waits: nothing goes on its own", c.post("send") == "bad_request" and not writes(kb, n))
s = c.post("send", again=True)
check("K4 asked for: the same colours once more, and the keyboard shows them again", s["held"]["shown"] and not s["pending"] and writes(kb, n) == ["04 23 x9", "04 13 x1"] and not c.waits(), str(s))
kb.before = ("lighting", lambda: panel.board.draft("lighting", EFFECT))
draft(ZQSD)
s = c.post("send")
check("K4 an effect chosen while the colours were on their way: it came later, it stays", s["status"] == "saved" and c.waits() == {"lighting"} and panel.board.wanted("lighting") == EFFECT, str(c.waits()))
c.post("draft", "lighting", data=None)
draft(dict(ZQSD, **{"3": "#00ff00"}))
kb.before = ("colours", lambda: panel.board.draft("colours", {"colours": ZQSD, "brightness": 2}))
s = c.post("send")
check("K4 taken back while they were on their way: it waits, instead of being forgotten", s["pending"] and s["data"]["colours"] == ZQSD and "3" in s["held"]["colours"] and s["changes"] == 1, str(s))
c.post("send")

# ---------------------------------------------------------------- K5 refused half way
draft(dict(ZQSD, **{"4": "#00ff00"}), 5)
c.post("draft", "lighting", data=EFFECT)
kb.refuses = "lighting"
n = len(kb.sent)
e = c.post("send")
s, li = c.state(), c.state("lighting")
check("K5 the mode is refused after the colours went: it failed, and all that was waiting still is", e == "write_failed" and writes(kb, n) == ["04 23 x9", "04 13 x1"] and s["status"] == "failed"
      and s["error"] == "write_failed" and c.waits() == {"colours", "lighting"} and li["error"] is None and li["data"] == EFFECT, "%s %s %s" % (e, s, li))
check("K5 nobody knows what that block holds now: it is not shown as known", s["unread"] and s["changes"] is None and li["unread"] and li["held"] is None, str(s))
panel.session.retry_after = 0.0
s = c.post("read", keep=True)
check("K5 read again: the colours are there, only their mode and brightness are still to send", s["pending"] and s["status"] == "failed" and s["changes"] == 1 and s["held"]["colours"] == s["data"]["colours"], str(s))
s = c.post("send")
check("K5 sent again: over, for both", s["status"] == "saved" and s["error"] is None and not c.waits() and s["held"]["brightness"] == 5)
draft(ZQSD, 5)
kb.refuses, kb.keeps = "lighting", True
e = c.post("send")
s = c.state()
check("K5 the mode was the same already, and is refused: still a failure, not a success", e == "write_failed" and s["status"] == "failed" and s["pending"], "%s %s" % (e, s))
panel.session.retry_after = 0.0
s = c.post("read", keep=True)
check("K5 and reading shows what is left of it", s["held"]["shown"] is False and s["changes"] == 1 and s["pending"], str(s))
kb.keeps = False
kb.refuses = "colours"
panel.session.retry_after = 0.0
n = len(kb.sent)
e = c.post("send")
check("K5 the colours are refused: the mode is not sent after them", e == "write_failed" and writes(kb, n) == ["04 23 x9"], "%s %s" % (e, writes(kb, n)))
backup = panel.backup["raw"]
panel.session.retry_after = 0.0
c.post("read", keep=True)
check("K5 the backup of the first day is not touched by what is read after a failure", panel.backup["raw"] == backup and panel.backup["raw"]["lighting"] == L.build(EFFECT).hex()
      and panel.backup["raw"]["colours"] == F.pack({}).hex(), str(panel.backup["raw"])[:200])
usb.conf = ["DeviceDriver.exe"]
e = c.post("send")
usb.conf = []
s = c.state()
check("K5 refused before anything was sent: it waits as it did, without a failure", e == "conflict" and s["pending"] and s["error"] is None and not s["unread"], "%s %s" % (e, s))
s = c.post("send")
check("K5 then it goes", s["status"] == "saved" and not c.waits(), str(s))
kb.refuses = "lighting"
e = c.post("send", again=True)
s = c.state()
check("K5 nothing waited, the same colours once more, refused: now they wait", e == "write_failed" and s["status"] == "failed" and s["pending"] and s["data"] == {"colours": ZQSD, "brightness": 5}, "%s %s" % (e, s))
panel.session.retry_after = 0.0
c.post("read", keep=True)
c.post("draft", "lighting", data={"effect": "custom", "brightness": 5})
c.post("send", "lighting")
s = c.state()
c.post("draft", "lighting", data=EFFECT)
c.post("send", "lighting")
check("K5 their mode is sent from the other side: nothing is left of that change, even once an effect takes their place", s["status"] == "saved" and s["held"]["shown"] and not c.waits(), "%s %s" % (s, c.state()))

# ---------------------------------------------------------------- K6 a firmware that cannot give them back
mute = Keyboard(pid=0x54EB, version=0x0117)                    # another model: the panel remembers nothing about it
mute.deaf = "colours"
usb.plug(mute)
c.waits()
s = c.post("read", keep=True)
check("K6 it is said, and it is not an empty map", (s["readable"], s["unread"], s["held"]) == (False, True, None), str(s))
check("K6 nothing was ever sent to it: nothing to send again", c.post("send", again=True) == "bad_request" and not writes(mute, 0))
s = c.post("draft", data={"colours": ZQSD, "brightness": 4})
check("K6 it can be painted all the same", s["pending"] and s["changes"] is None and c.post("send")["status"] == "saved" and mute.blocks["colours"] == F.pack(ZQSD))
usb.plug(mute)
c.waits()
s = c.post("read", keep=True)
n = len(mute.sent)
check("K6 plugged in again: what the panel sent last is shown, and can be sent again", s["held"] is None and s["data"] == {"colours": ZQSD, "brightness": 4} and not s["pending"]
      and c.post("send", again=True)["status"] == "saved" and writes(mute, n) == ["04 23 x9", "04 13 x1"], str(s))

# ---------------------------------------------------------------- K7 the older page
usb.plug(kb)
c.waits()
panel.config_read(["colours", "lighting"])
c.post("draft", "lighting", data=EFFECT)
st, r = c.req("POST", "/api/config/write", {"part": "colours", "data": {"colours": ZQSD, "brightness": 3}})
check("K7 it sends the colours its own way: the effect that was waiting goes too", st == 200 and not c.waits() and c.state("lighting")["held"] == {"effect": "custom", "brightness": 3}, str(r))
st, r = c.req("POST", "/api/profiles/apply", {"profile": {"format": "gk600-profile", "version": 1, "colours": {"colours": {"5": "00ff00"}, "brightness": "4"}, "lighting": EFFECT}})
s = c.state()
check("K7 a profile with both: the colours, then the effect, as they are in it", st == 200 and kb.blocks["lighting"] == L.build(EFFECT) and s["held"] == {"colours": {"5": "#00ff00"}, "brightness": 2, "shown": False}
      and not c.waits(), "%s %s" % (r, s))
check("the fake keyboards never got anything they did not expect", not kb.faults and not mute.faults, str((kb.faults + mute.faults)[:3]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
