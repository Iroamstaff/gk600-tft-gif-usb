#!/usr/bin/env python3
"""
test_fnkeys.py - what each key does while Fn is held: the same table as the main layer, in a block of its own. What an action is, and
how a layer is written, is tested in keys/test_keys.py; here, that the two layers never mix: each one is read, changed, sent, refused
and dropped alone. On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_fnkeys.py
"""

import http.client
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_keyboard as fake  # noqa: E402
from gk600 import hw  # noqa: E402
from gk600.core import keymap  # noqa: E402
from gk600.features.fnkeys import feature as F  # noqa: E402
from gk600.features.keys import feature as K  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def key(mods, code):
    return {"type": "key", "mods": mods, "code": code}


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

    def state(self, name="fnkeys"):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def post(self, verb, name="fnkeys", **body):
        st, r = self.req("POST", "/api/features/%s/%s" % (name, verb), body)
        return r["state"] if st == 200 else r["error"]

    def waits(self):
        return set(self.req("GET", "/api/status")[1]["pending"])


class Keyboard(fake.FakeKeyboard):
    """refuses: the block whose end it does not confirm, once. deaf: a block it cannot give back."""
    refuses, deaf = None, None

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        return False if self.deaf and fake.READ[p[1]].name == self.deaf else super()._read(p, n, r)


def said(kb, since=0):
    """The blocks that were read (10, 26) or written (11, 27), in order."""
    return [s for s in kb.sent[since:] if s[3:5] in ("10", "11", "13", "15", "17", "23", "26", "27")]


# ---------------------------------------------------------------- N1 the same table, another block
SHOT, PLAY, OFF = key(10, 0x16), {"type": "media", "code": 0xCD}, {"type": "disabled"}
COPY = {"type": "macro", "index": 1, "mode": 1, "count": 3}
table = {"actions": {"6": SHOT, "7": PLAY, "10": COPY, "117": OFF}}
check("N1 written and read like the main layer", F.build(table) == K.build(table) and F.parse(F.build(table)) == table and F.check(table) == table and F.count(table, {"actions": {"6": SHOT}}) == 3)
blocks = {name: (b.write, b.read) for name, b in hw.blocks.BLOCKS.items()}
check("N1 but in another block: 04 27 and 04 26, not 04 11 and 04 10", (blocks["fnkeys"], blocks["keys"]) == ((0x27, 0x26), (0x11, 0x10)), str(blocks))

MAIN = {"6": key(0, 0x04), "9": OFF}
kb = Keyboard(keys=keymap.pack(MAIN), fnkeys=keymap.pack({"6": SHOT}))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.waits()
defs = {f["id"]: f for f in c.req("GET", "/api/features")[1]["features"] if f["group"] == "keys"}
check("N1 the page finds two features in the group of the keys: the main layer, then this one, each with a view and its words", list(defs) == ["keys", "fnkeys"] and all(f["view4"] and not f.get("view") for f in defs.values())
      and [defs[n]["texts"]["fr"]["title"] for n in defs] == ["Couche principale", "Couche Fn"] and [defs[n]["texts"]["en"].get("hold") for n in defs] == [None, "Fn"], str(defs)[:300])

# ---------------------------------------------------------------- N2 one layer at a time
s = c.post("read", keep=True)
check("N2 read alone: twice, and compared. Nobody asked for the main layer", said(kb) == ["04 26 x9"] * 2 and s["held"] == {"actions": {"6": SHOT}} and c.state("keys")["unread"], str(said(kb)))
c.post("draft", data={"actions": {"6": SHOT, "7": PLAY, "10": COPY}})
s = c.state("keys")
check("N2 changed alone: the main layer has nothing to send, and nothing was asked to the keyboard", c.waits() == {"fnkeys"} and not s["pending"] and c.state()["changes"] == 2 and len(said(kb)) == 2)
c.post("read", "keys", keep=True)
c.post("draft", "keys", data={"actions": dict(MAIN, **{"6": key(1, 0x06)})})
check("N2 the same key in both layers: two changes, that do not know each other", c.waits() == {"keys", "fnkeys"} and c.state("keys")["changes"] == 1 and c.state()["changes"] == 2)
n = len(kb.sent)
s = c.post("send")
check("N2 this layer is sent, whole, and checked: 04 27, and nothing else", s["status"] == "saved" and s["held"] == s["data"] == {"actions": {"6": SHOT, "7": PLAY, "10": COPY}} and said(kb, n) == ["04 27 x9"]
      and kb.blocks["fnkeys"] == keymap.pack({6: SHOT, 7: PLAY, 10: COPY}), "%s %s" % (s, said(kb, n)))
s = c.state("keys")
check("N2 the main layer is as it was in the keyboard, byte for byte, and what waits for it still does", kb.blocks["keys"] == keymap.pack(MAIN) and c.waits() == {"keys"} and s["changes"] == 1 and s["data"]["actions"]["6"] == key(1, 0x06))
n = len(kb.sent)
c.post("send", "keys")
check("N2 the other way round: 04 11, and this layer is as it was", said(kb, n) == ["04 11 x9"] and kb.blocks["fnkeys"] == keymap.pack({6: SHOT, 7: PLAY, 10: COPY}) and not c.waits(), str(said(kb, n)))
raw = kb.blocks["fnkeys"]
check("N2 a macro: its slot, the way it is played, how many times", raw[40:44].hex() == "06010103", raw[40:44].hex())

# ---------------------------------------------------------------- N3 what goes wrong with one is not said of the other
c.post("draft", data={"actions": {"6": OFF}})
c.post("draft", "keys", data={"actions": {}})
kb.refuses = "fnkeys"
e = c.post("send")
s, main = c.state(), c.state("keys")
check("N3 refused by the keyboard: it failed, and only this layer did", (e, s["status"], s["pending"], s["unread"]) == ("write_failed", "failed", True, True) and (main["status"], main["error"], main["unread"], main["changes"]) == ("pending", None, False, 2),
      "%s %s %s" % (e, s, main))
panel.session.retry_after = 0.0
s = c.post("read", keep=True)
check("N3 read again, nothing is lost: counted against what is there now", s["pending"] and s["data"] == {"actions": {"6": OFF}} and s["changes"] is not None, str(s))
s = c.post("send")
check("N3 sent again: over. The main layer still waits", s["status"] == "saved" and kb.blocks["fnkeys"] == keymap.pack({6: OFF}) and c.waits() == {"keys"}, str(s))
s = c.post("draft", "keys", data=None)
check("N3 what waited for the main layer is dropped: this one does not move", not s["pending"] and s["data"]["actions"]["6"] == key(1, 0x06) and c.state()["data"] == {"actions": {"6": OFF}} and not c.waits(), str(s))

# ---------------------------------------------------------------- N4 another keyboard
c.post("draft", data={"actions": {"6": OFF, "8": PLAY}})
other = Keyboard(fnkeys=keymap.pack({"8": PLAY}))
usb.plug(other)
c.waits()
s = c.state()
check("N4 another keyboard: what waits is kept, and nothing is known of what this one holds", s["pending"] and s["unread"] and s["changes"] is None and s["data"] == {"actions": {"6": OFF, "8": PLAY}} and not said(other), str(s))
s = c.post("read", keep=True)
check("N4 read then: compared with this one, not with the last one", s["held"] == {"actions": {"8": PLAY}} and s["changes"] == 1, str(s))
mute = Keyboard(pid=0x54EB, version=0x0117)
mute.deaf = "fnkeys"
usb.plug(mute)
c.post("draft", data=None)
s, main = c.post("read", keep=True), c.post("read", "keys", keep=True)
check("N4 a firmware that gives one of them back, and not the other: each says it for itself", (s["readable"], main["readable"], main["unread"]) == (False, True, False), "%s %s" % (s, main))
check("the fake keyboards never got anything they did not expect", not any(k.faults for k in (kb, other, mute)), str([k.faults[:3] for k in (kb, other, mute)]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
