#!/usr/bin/env python3
"""
test_keys.py - what each key does: every action and its 4 bytes, the block of a layer, a layer that was never read and an empty
one, and the main layer on its way to the keyboard: read, changed, sent, refused, sent again. What the Fn layer has of its own is in
fnkeys/test_fnkeys.py. On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_keys.py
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
import gk600_layout as lay  # noqa: E402
from gk600.core import keymap, schema  # noqa: E402
from gk600.features.keys import feature as F  # noqa: E402
from gk600.hw import actions, keys  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()


def refused(call, *args):
    """The page and the profiles give anything: a clean refusal, never something else."""
    try:
        call(*args)
        return False
    except ValueError as e:
        return getattr(e, "code", "bad_request") == "bad_request"


def key(mods, code):
    return {"type": "key", "mods": mods, "code": code}


# ---------------------------------------------------------------- T1 an action: 4 bytes
ALL = [{"type": "default"}, {"type": "disabled"}]
ALL += [key(m, c) for c in sorted(actions.USAGE_CODES) for m in range(256)] + [key(m, 0) for m in range(1, 256)]
ALL += [{"type": "mouse", "button": b[0]} for b in actions.MOUSE] + [{"type": "wheel", "dir": w[0]} for w in actions.WHEEL]
ALL += [{"type": "media", "code": c} for c in sorted(actions.MEDIA_CODES)]
ALL += [{"type": "macro", "index": i, "mode": m, "count": n} for i in range(100) for m in range(4) for n in (1, 2, 255)]
ALL += [{"type": "raw", "bytes": b} for b in ("07112233", "ffffffff", "02000001")]
got = sha(b"".join(actions.pack(a) for a in ALL)), sha([actions.unpack(actions.pack(a)) for a in ALL])
check("T1 every one of the %d: the same bytes as before this folder existed, read back the same way" % len(ALL),
      got == ("2005af19ea1285e3a8b809814e51b305cdffb136a71f2cefcd37ae28191970f9", "db482271a5215de8692db0c885d58d5ee51b0a7392400f0f20256dd4963d9034"), str(got))
said = {"a shortcut": (key(10, 0x16), "020a1600"), "Ctrl alone": (key(0, 0xE0), "02010000"), "Ctrl and Shift, nothing else": (key(3, 0), "02030000"), "a media key": ({"type": "media", "code": 0xCD}, "03cd0000"),
        "a media key on two bytes": ({"type": "media", "code": 0x192}, "03920100"), "nothing": ({"type": "disabled"}, "05030000"), "the factory": ({"type": "default"}, "00000000"),
        "a button": ({"type": "mouse", "button": "left"}, "01010100"), "the wheel": ({"type": "wheel", "dir": "up"}, "01030100"),
        "a macro, once": ({"type": "macro", "index": 1, "mode": 0, "count": 1}, "06010001"), "a macro, 5 times": ({"type": "macro", "index": 99, "mode": 1, "count": 5}, "06630105")}
bad = {name: actions.pack(a).hex() for name, (a, raw) in said.items() if actions.pack(a).hex() != raw or actions.unpack(bytes.fromhex(raw)) != a}
check("T1 what TECHNICAL.md says of each kind", not bad, str(bad))
short = {"02030000": {"type": "key", "mods": 3}, "02001600": {"type": "key", "code": 0x16}, "06010001": {"type": "macro", "index": 1}, "06010101": {"type": "macro", "index": 1, "mode": 1}}
got = {raw: actions.pack(a).hex() for raw, a in short.items()}
check("T1 what is not said: nothing is held, there is no other key, and a macro is played once", got == {raw: raw for raw in short}, str(got))
odd = [bytes(b) for b in itertools.product((0, 1, 2, 3, 5, 6, 7, 255), (0, 1, 2, 3, 8, 99, 100, 205, 255), (0, 1, 2, 3, 4, 70, 226, 255), (0, 1, 2, 255))]
other = [b for b in odd if actions.pack(actions.unpack(b)) != b]
same = all((b[0] == 2 and b[1] == 0 and b[2] >= actions.CTRL) or (b[0] == 6 and b[2] != actions.TIMES) for b in other)       # the same thing, written another way: Shift by its number; a count that nothing uses
check("T1 anything read from a keyboard can be sent back: what is not known, byte for byte", other and same, str([b.hex() for b in other][:8]))
with open(os.path.join(HERE, "feature.json"), encoding="utf-8") as f:
    SETTINGS = json.load(f)["settings"]
got = [schema.clean(SETTINGS, {"actions": {"6": actions.unpack(b)}})["actions"]["6"] for b in odd]
check("T1 what the page sends is checked the same way, and written the one way the keyboard gives it back", got == [actions.unpack(actions.pack(actions.unpack(b))) for b in odd]
      and schema.clean(SETTINGS, {"actions": {"6": dict(key(1, 0), extra=1)}}) == {"actions": {"6": key(0, 0xE0)}} and schema.defaults(SETTINGS) == {"actions": {}})
check("T1 a macro played 0 times, which nobody writes: kept as it is, it does not stop the rest", actions.unpack(bytes((6, 3, 1, 0))) == {"type": "raw", "bytes": "06030100"})
bad = [None, [], "key", {}, {"type": "x"}, {"type": "key"}, key(0, 0), key(0, 0x01), key(256, 4), key(-1, 4), key("x", 4), key(float("inf"), 4), {"type": "media"}, {"type": "media", "code": 1}, {"type": "mouse", "button": "x"},
       {"type": "mouse", "button": []}, {"type": "wheel"}, {"type": "macro"}, {"type": "macro", "index": 100}, {"type": "macro", "index": 1, "mode": 4}, {"type": "macro", "index": 1, "mode": 1, "count": 0},
       {"type": "macro", "index": 1, "mode": 1, "count": 256}, {"type": "raw", "bytes": "0102"}, {"type": "raw", "bytes": "xx"}, {"type": "raw"}, {"type": "raw", "bytes": 5}]
taken = [a for a in bad if not refused(F.build, {"actions": {"6": a}}) or not refused(actions.pack, a) or not refused(schema.clean, SETTINGS, {"actions": {"6": a}})]
check("T1 what is no action is refused", not taken, str(taken))
lists = {"usages": actions.USAGES, "mods": actions.MODS, "media": actions.MEDIA, "mouse": actions.MOUSE, "wheel": actions.WHEEL, "modes": actions.MACRO_MODES}
twice = [n for n, entries in lists.items() if len({e[0] for e in entries}) != len(entries)]
check("T1 the lists: nothing in them twice, and every shortcut that is offered can be sent", not twice and not [s for s in actions.SHORTCUTS if refused(actions.pack, key(s[0], s[1]))], str(twice))
check("T1 the older script and the page still have them: the same catalogue", sha(json.dumps(lay.catalog()).encode()) == "634b1fe3b8179f94c0cbdd39e81f2f96a30bb9a6faab91454e078713abb2a07b"
      and cfg.encode_action is actions.pack and cfg.decode_entry is actions.unpack)

# ---------------------------------------------------------------- T2 a layer: 576 bytes
TABLES = [{n: ALL[(n * 37 + k * 991) % len(ALL)] for n in range(1, 143) if n != 96} for k in range(40)] + [{}, {"113": {"type": "disabled"}, "6": ALL[300]}]
got = sha(b"".join(keymap.pack(t) for t in TABLES)), sha([F.parse(keymap.pack(t))["actions"] for t in TABLES])
check("T2 42 layers: the same bytes as before, and the same tables read back", got == ("10b6b1fbb748206d8ac187a27ecd38a20091da6fa74fc2995c8eabb3245a3acc", "f9b8686722945eaca0e9834bef467cbf974794c5fc258a74510a244ddd24260c"), str(got))
raw = F.build({"actions": {"117": key(0, 0x4D), "67": key(0, 0x32), "6": key(10, 0x16)}})
check("T2 each key at its number x 4, the end mark at 574; the two keys that have two numbers are written under both", len(raw) == 576 and raw[574:] == b"\xAA\x55" and raw[24:28].hex() == "020a1600"
      and [raw[n * 4:n * 4 + 4].hex() for n in (117, 113, 67, 110)] == ["02004d00"] * 2 + ["02003200"] * 2 and sum(map(bool, raw)) == 13, raw.hex())
one = bytearray(F.build({"actions": {}}))
one[113 * 4:113 * 4 + 4] = bytes.fromhex("05030000")
check("T2 a keyboard that only holds the second number says the same key", F.parse(bytes(one)) == {"actions": {"117": {"type": "disabled"}}})
a = key(0, 4)
moved = [(name, k["id"]) for name in lay.LAYOUTS for k in lay.keys(name) if k["idx"] != keys.FN and F.check({"actions": {str(k["idx"]): a}}) != {"actions": {str(k["idx"]): a}}]
check("T2 every key of both layouts comes back under the number the page knows it by", not moved, str(moved))
check("T2 Fn: nothing can be given to it, and nothing is said of it", refused(F.build, {"actions": {"96": a}}) and F.build({"actions": {"96": {"type": "default"}}}) == F.build({"actions": {}})
      and F.parse(bytes(384) + bytes.fromhex("05030000") + bytes(186) + b"\xAA\x55") == {"actions": {}})
bad = [{}, {"actions": None}, {"actions": []}, {"actions": {"0": a}}, {"actions": {"143": a}}, {"actions": {"x": a}}, {"actions": {"6": None}}]
check("T2 what is no layer is refused", all(refused(F.build, d) for d in bad), str([d for d in bad if not refused(F.build, d)]))
check("T2 a block that was never written: nothing was given to any key", F.parse(bytes(576)) == F.parse(b"\xff" * 576) == F.parse(raw[:574] + bytes(2)) == {"actions": {}})
check("T2 the same thing said two ways is one thing: no change that nobody made", F.check({"actions": {"113": key(1, 0), "5": {"type": "default"}, "7": {"type": "macro", "index": "2", "mode": 0, "count": 9}}})
      == {"actions": {"117": key(0, 0xE0), "7": {"type": "macro", "index": 2, "mode": 0, "count": 1}}}, str(F.check({"actions": {"113": key(1, 0)}})))
check("T2 how many keys change: given, given something else, taken back", F.count({"actions": {"1": a, "2": key(1, 4), "4": a}}, {"actions": {"1": a, "2": a, "3": a}}) == 3)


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

    def state(self, name="keys"):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def post(self, verb, name="keys", **body):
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


def writes(kb, since=0):
    return [s for s in kb.sent[since:] if s[3:5] in ("11", "13", "15", "17", "23", "27")]


MINE = {"5": key(0, 0x3A), "6": key(10, 0x16)}                   # what this keyboard already holds
kb = Keyboard(keys=keymap.pack(MINE), fnkeys=keymap.pack({"7": {"type": "disabled"}}))
usb, panel, server = fake.new_panel(kb)
c = Client(server)

# ---------------------------------------------------------------- T3 read without losing anything
c.waits()
before = c.state()
after = c.post("read", keep=True)
check("T3 a layer that was not read is not an empty one: each says what it is", (before["unread"], before["held"], before["status"], before["data"]) == (True, None, "unread", {"actions": {}})
      and (after["unread"], after["held"], after["status"], after["data"]) == (False, {"actions": MINE}, "saved", {"actions": MINE}), "%s %s" % (before, after))
check("T3 one exchange, about this layer only: read twice, and compared", [s for s in kb.sent if s.endswith("x9")] == ["04 10 x9"] * 2 and c.state("fnkeys")["unread"], str(kb.sent))
usb.plug(Keyboard(keys=keymap.pack({"5": key(0, 0x3A)})))
c.waits()
s = c.post("draft", data={"actions": {"5": key(0, 0x3A), "9": {"type": "disabled"}}})
check("T3 changed before that keyboard was read: it waits, and cannot be counted yet", s["unread"] and s["pending"] and s["changes"] is None, str(s))
s = c.post("read", keep=True)
check("T3 read then: nothing of it is lost, and it is compared", s["data"]["actions"] == {"5": key(0, 0x3A), "9": {"type": "disabled"}} and s["held"] == {"actions": {"5": key(0, 0x3A)}} and s["changes"] == 1, str(s))
s = c.post("read")
check("T3 read without keeping: what the keyboard holds takes its place", not s["pending"] and s["data"] == {"actions": {"5": key(0, 0x3A)}}, str(s))

# ---------------------------------------------------------------- T4 sent: this layer, and nothing else
usb.plug(kb)
c.waits()
c.post("read", keep=True)


def draft(**given):
    """MINE with these keys (k6=None: put back to the factory)."""
    now = {k: v for k, v in dict(MINE, **{k[1:]: v for k, v in given.items()}).items() if v}
    s = c.post("draft", data={"actions": now})
    return s["pending"], s["changes"]


got = [draft(k9=key(0, 5)), draft(k9=key(0, 5), k6=None), draft(k6=key(8, 0x16)), draft(k9={"type": "default"}), draft()]
check("T4 one change for each key, whatever it is; put back, there is none", got == [(True, 1), (True, 2), (True, 1), (False, 0), (False, 0)], str(got))
e = c.post("draft", data={"actions": {"96": key(0, 5)}}), c.post("draft", data={"actions": {"6": key(0, 0x01)}})
check("T4 a draft that cannot be sent is refused at once, and what was there stays", e == ("bad_request", "bad_request") and c.state()["data"] == {"actions": MINE}, str(e))
n = len(kb.sent)
check("T4 nothing waits: nothing goes on its own", c.post("send") == "bad_request" and not writes(kb, n))
draft(k9={"type": "macro", "index": 4, "mode": 1, "count": 7}, k6=None)
c.post("draft", "fnkeys", data={"actions": {"8": key(0, 5)}})
others = {name: raw for name, raw in kb.blocks.items() if name != "keys"}
s = c.post("send")
now = {"5": key(0, 0x3A), "9": {"type": "macro", "index": 4, "mode": 1, "count": 7}}
check("T4 the whole layer goes in one write, and is checked", s["status"] == "saved" and s["held"] == s["data"] == {"actions": now} and writes(kb, n) == ["04 11 x9"] and kb.blocks["keys"] == keymap.pack(now), "%s %s" % (s, writes(kb, n)))
check("T4 the Fn layer is not touched, nor anything else in the keyboard; what waited for it still does", {name: raw for name, raw in kb.blocks.items() if name != "keys"} == others and c.waits() == {"fnkeys"})
c.post("draft", "fnkeys", data=None)
s = c.post("read", keep=True)
check("T4 read again: the same", s["held"] == {"actions": now} and s["status"] == "saved")

# ---------------------------------------------------------------- T5 refused
c.post("draft", data={"actions": dict(now, **{"10": {"type": "media", "code": 0xE9}})})
kb.refuses = "keys"
e = c.post("send")
s = c.state()
check("T5 refused by the keyboard: it failed, what waited still waits, and nobody knows what is there now", (e, s["status"], s["error"], s["pending"], s["unread"], s["changes"]) == ("write_failed", "failed", "write_failed", True, True, None),
      "%s %s" % (e, s))
panel.session.retry_after = 0.0
s = c.post("read", keep=True)
check("T5 read again: counted again, still said as not sent", s["changes"] == 1 and s["status"] == "failed" and s["pending"], str(s))
s = c.post("send")
check("T5 sent again: over", s["status"] == "saved" and s["error"] is None and not c.waits() and F.parse(kb.blocks["keys"])["actions"]["10"] == {"type": "media", "code": 0xE9}, str(s))
usb.conf = ["DeviceDriver.exe"]
c.post("draft", data={"actions": now})
e = c.post("send")
usb.conf = []
s = c.state()
check("T5 refused before anything was sent: it waits as it did, without a failure", e == "conflict" and s["pending"] and s["error"] is None and not s["unread"], "%s %s" % (e, s))
c.post("send")
check("T5 the backup of the first day is what this keyboard held before anything was sent to it", panel.backup["raw"]["keys"] == keymap.pack(MINE).hex(), str(panel.backup["raw"].get("keys"))[:80])

# ---------------------------------------------------------------- T6 a firmware that cannot give them back
mute = Keyboard(pid=0x54EB, version=0x0117)                    # another model: the panel remembers nothing about it
mute.deaf = "keys"
usb.plug(mute)
c.waits()
s = c.post("read", keep=True)
check("T6 it is said, and it is not an empty layer", (s["readable"], s["unread"], s["held"]) == (False, True, None), str(s))
check("T6 nothing was ever sent to it: nothing to send again", c.post("send", again=True) == "bad_request" and not writes(mute))
s = c.post("draft", data={"actions": {"6": key(1, 6)}})
check("T6 a key can be changed all the same", s["pending"] and s["changes"] is None and c.post("send")["status"] == "saved" and mute.blocks["keys"] == keymap.pack({6: key(1, 6)}))
usb.plug(mute)
c.waits()
s = c.post("read", keep=True)
n = len(mute.sent)
check("T6 plugged in again: what the panel sent last is shown, and can be sent again", s["held"] is None and s["data"] == {"actions": {"6": key(1, 6)}} and not s["pending"]
      and c.post("send", again=True)["status"] == "saved" and writes(mute, n) == ["04 11 x9"], str(s))

# ---------------------------------------------------------------- T7 the older page, and the profiles
usb.plug(kb)
c.waits()
st, r = c.req("POST", "/api/config/read", {"parts": ["keys", "fnkeys"]})
check("T7 the older page reads both layers its own way: they are known here too", st == 200 and r["parsed"]["keys"] == now and c.state()["held"] == {"actions": now} and not c.state("fnkeys")["unread"], str(r)[:300])
c.post("draft", data={"actions": {}})
st, r = c.req("POST", "/api/config/write", {"part": "keys", "data": {"actions": {"113": key(1, 0)}}})
s = c.state()
check("T7 it sends this layer its own way: what waited here is what it has sent, and no longer waits", st == 200 and not c.waits() and s["held"] == s["data"] == {"actions": {"117": key(0, 0xE0)}}, "%s %s" % (r, s))
profile = {"format": "gk600-profile", "version": 1, "keys": MINE, "fnkeys": {"7": {"type": "disabled"}}}
n = len(kb.sent)
st, r = c.req("POST", "/api/profiles/apply", {"profile": profile})
check("T7 a profile with both layers: one write for each, and both are known", st == 200 and writes(kb, n) == ["04 11 x9", "04 27 x9"] and c.state()["held"] == {"actions": MINE} and c.state("fnkeys")["held"] == {"actions": {"7": {"type": "disabled"}}}
      and not c.waits(), "%s %s" % (r, writes(kb, n)))
check("the fake keyboards never got anything they did not expect", not kb.faults and not mute.faults, str((kb.faults + mute.faults)[:3]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
