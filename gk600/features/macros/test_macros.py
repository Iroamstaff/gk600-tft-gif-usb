#!/usr/bin/env python3
"""
test_macros.py - the macros: a step and its 4 bytes, the pause that goes with each event, the table and its 100 slots, whose numbers never move,
how much room there is, the names, that only this PC keeps, and their way to the keyboard: read, changed, sent, refused. Which keys play them is
the page's affair: ui_test_macros.py. On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_macros.py
"""

import hashlib
import http.client
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
from gk600.core import schema  # noqa: E402
from gk600.features.macros import feature as F, steps  # noqa: E402
from gk600.hw import actions, blocks  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def refused(call, *args):
    """The code of a clean refusal, or None."""
    try:
        call(*args)
        return None
    except ValueError as e:
        return getattr(e, "code", "bad_request")


def down(code):
    return {"t": "down", "code": code}


def up(code):
    return {"t": "up", "code": code}


def wait(ms):
    return {"t": "delay", "ms": ms}


def raw(text):
    return {"t": "raw", "bytes": text}


def long(used, slots=1):
    """A table of one macro that takes so many bytes."""
    n = (used - F.DIRECTORY - F.HEAD) // 4
    return [None] * (slots - 1) + [{"name": "Longue", "steps": [down(4 + i // 2 % 26) if i % 2 == 0 else wait(20) for i in range(n)]}]


CTRL, A, C, V = 0xE0, 0x04, 0x06, 0x19
COPY, PASTE = [[down(CTRL), wait(20), down(k), wait(20), up(k), wait(20), up(CTRL), wait(10)] for k in (C, V)]

# ---------------------------------------------------------------- O1 a step: 4 bytes
said = {"a key goes down": (down(A), "000004b0"), "it is released": (up(A), "00000430"), "Ctrl": (down(CTRL), "0000e0b0"), "a button of the mouse": ({"t": "mdown", "button": "middle"}, "00000490"),
        "released": ({"t": "mup", "button": "left"}, "00000110"), "a pause": (wait(300), "2c010050"), "the longest": (wait(65535), "ffff0050"), "the shortest": (wait(10), "0a000050"), "anything else": (raw("000001a0"), "000001a0")}
bad = {name: s for name, (s, b) in said.items() if steps.pack([s])[0].hex() != b or steps.unpack(bytes.fromhex(b)) != [s]}
check("O1 what TECHNICAL.md says of each kind", not bad, str(bad))
known = [{"t": t, "code": c} for c in sorted(actions.USAGE_CODES) for t in ("down", "up")] + [{"t": t, "button": b} for b in steps.BUTTONS for t in ("mdown", "mup")]
check("O1 every key and every button: read back as it was written", all(steps.unpack(b"".join(steps.pack([s]))) == [s, wait(10)] for s in known) and len(known) > 230)
odd = [bytes(b) for b in itertools.product((0, 1, 9, 10, 255), (0, 1, 255), (0, 1, 2, 3, 4, 8, 226, 232), (0x00, 0x10, 0x20, 0x30, 0x50, 0x5F, 0x90, 0xA0, 0xB0, 0xFF))]
got = [steps.unpack(b)[0] for b in odd]
check("O1 anything read from a keyboard can be sent back, byte for byte: what is not known stays in bytes", all(steps.pack([s])[0] == b for s, b in zip(got, odd)) and len([s for s in got if s["t"] == "raw"]) > 1000,
      str([(b.hex(), s) for s, b in zip(got, odd) if steps.pack([s])[0] != b][:4]))
pairs = {"after an event without one": ([down(A), up(A)], [down(A), wait(10), up(A), wait(10)]), "too short": ([down(A), wait(3)], [down(A), wait(10)]), "too long": ([down(A), wait(70000)], [down(A), wait(65535)]),
         "two in a row": ([down(A), wait(300), wait(200)], [down(A), wait(500)]), "two that are too long together": ([down(A), wait(65535), wait(20)], [down(A), wait(65535)]), "after what is not known": ([raw("000001a0"), up(A)], [raw("000001a0"), wait(10), up(A), wait(10)]),
         "one in bytes is one": ([down(A), raw("00000150"), up(A)], [down(A), raw("00000150"), up(A), wait(10)]), "so is one that lasts hours": ([down(A), raw("0000005f"), up(A)], [down(A), raw("0000005f"), up(A), wait(10)]), "at the beginning": ([wait(500), down(A)], [wait(500), down(A), wait(10)]), "alone": ([wait(500)], [wait(500)]), "nothing": ([], [])}
bad = {name: steps.unpack(b"".join(steps.pack(before))) for name, (before, after) in pairs.items() if steps.unpack(b"".join(steps.pack(before))) != after}
check("O1 each event has its pause, 10 to 65535 ms, and never two; what is written that way stays as it is", not bad and all(steps.unpack(b"".join(steps.pack(after))) == after for _, after in pairs.values()), str(bad))
wrong = [None, "x", {}, {"t": "x"}, {"t": "down"}, down(0), down(3), down(0xE8), down("x"), {"t": "mdown"}, {"t": "mdown", "button": "back"}, {"t": "mup", "button": []}, wait("x"), wait(None), raw(""), raw("0011"), raw("zz000000"), raw(None), {"t": "raw"}]
taken = [s for s in wrong if refused(steps.pack, [s]) != "bad_request" or refused(F.check, {"macros": [{"name": "x", "steps": [s]}]}) != "bad_request"]
check("O1 what is not a step is refused, whoever gives it", not taken, str(taken))

# ---------------------------------------------------------------- O2 the table
TABLE = [{"name": "Copier", "steps": COPY}, None, {"name": "Coller", "steps": PASTE}]
data = F.pack(TABLE)
check("O2 100 places of 4 bytes, then each macro: how many steps, and the steps", data[:12].hex() == "90010000" "ffffffff" "b8010000" and data[12:400] == b"\xff" * 388 and data[400:408].hex() == "0800000000000000" and data[408:440] == b"".join(steps.pack(COPY))
      and data[440:448].hex() == "0800000000000000" and len(data) == 576 and data[480:] == bytes(94) + b"\xaa\x55", data[:16].hex())
check("O2 read back: the same slots, and the holes between them. Their names are not in it", F.unpack(data) == [{"name": "Macro 1", "steps": COPY}, None, {"name": "Macro 3", "steps": PASTE}])
gone = F.unpack(F.pack([None] + TABLE[1:]))
check("O2 one goes away: FF FF FF FF in its place, and no other one moves", F.pack([None] + TABLE[1:])[:12].hex() == "ffffffff" "ffffffff" "90010000" and gone[:2] == [None, None] and gone[2]["steps"] == PASTE)
last = [None] * 99 + [{"name": "La dernière", "steps": COPY}]
check("O2 the hundredth slot is one like any other", F.unpack(F.pack(last)) == [None] * 99 + [{"name": "Macro 100", "steps": COPY}] and F.unpack(F.pack([])) == [] and F.unpack(F.pack([None] * 100)) == [])
strange = [bytes(400), b"\xff" * 400, b"\xff\xff\x00\x00" * 100, b"\x90\x01\x00\x00" * 100, b"\x08\x00\x00\x00" * 100, b"", b"\x90\x01"]
check("O2 a block that means nothing: no macro, never an error", all(F.unpack(b) == [] for b in strange) and F.unpack(b"\x90\x01\x00\x00" * 100 + b"\xff\xff" + bytes(200)) == [])
check("O2 a macro that ends with the block is read; one that would go on after it is nothing", F.unpack(data[:480]) == F.unpack(data) and F.unpack(data[:476]) == F.unpack(data)[:1], str(F.unpack(data[:476]))[:200])
sizes = {used: (F.size(long(used)), F.packets(used), len(F.pack(long(used)))) for used in (416, 592, 2944, 2952, 3000, 3008)}
check("O2 how much room they take: the directory is 400 bytes, and there is always room for the end in one packet more", all(size == used and n == -(-used // 64) + 1 and length == n * 64 for used, (size, n, length) in sizes.items()) and F.size([]) == 400 and F.packets(400) == 8 and F.packets(592) == 11, str(sizes))
check("S3 3008 bytes make 48 packets, the last ones that fit; 8 bytes more, or a macro after the hundredth slot, and there is no block at all", F.CAPACITY == 3008 and F.packets(3008) == blocks.MACRO_PACKETS == 48 and F.packets(3016) == 49 and F.size(long(3016)) == 3016
      and [refused(F.pack, t) for t in (long(3008), long(3016), long(3024), long(9000), last, [None] + last, [None] * 101)] == [None, "too_long", "too_long", "too_long", None, "too_long", "too_long"])
wrong = [None, {}, "x", 5, [5], ["x"], [[]], [{"steps": 5}], [{"steps": "x"}], [{"steps": {"t": "down"}}]]
check("O2 what is not a table is refused", [refused(F.build, {"macros": t}) for t in wrong] == ["bad_request"] * len(wrong) and refused(F.build, {}) == "bad_request")

# the same tables, one after the other, as the code that was in panneau/gk600_config.py until version 0.7.0-phase2.4.6a wrote them
some = known + [wait(ms) for ms in (0, 5, 10, 11, 20, 255, 256, 1000, 65534, 65535, 70000)] + [{"t": "delay"}] + [raw(b) for b in ("000001a0", "00000120", "00000890", "01020304", "ffffffff")]
several = [{"name": "m%d" % k, "steps": [some[(k * 37 + i * 101 + i * i * k) % len(some)] for i in range(k % 23)]} for k in range(300)] + [None, {}, {"name": "x", "steps": None}, {"steps": []}]
tables = [several[i:i + n] for n in (1, 3, 7) for i in range(0, len(several), n)] + [last]
got = hashlib.sha256(b"".join(F.build({"macros": t}) for t in tables)).hexdigest()
check("O2 %d tables: the same bytes as before this folder existed" % len(tables), got == "f60c5be02e72081d10d488a62329c15d91725b8e75c51f0af055b96be61b62d9", got)
check("O2 the scripts of panneau/ still have it under its old names", cfg.build_macros(TABLE) == data and cfg.parse_macros(data) == F.unpack(data) and cfg.macro_bytes(TABLE) == F.size(TABLE) and cfg.macro_capacity() == 3008 and cfg.parse("macros", data) == F.unpack(data))

# ---------------------------------------------------------------- O3 what the page sends
with open(os.path.join(HERE, "feature.json"), encoding="utf-8") as f:
    SETTINGS = json.load(f)["settings"]
clean = schema.clean(SETTINGS, {"macros": [{"name": "  Copier\n la\t ligne ", "steps": [down(C), up(C)], "more": 1}, None, {"name": None, "steps": []}, {"name": "é" * 60, "steps": [wait(5), wait(5)]}, None, None]})
got = F.check(clean)["macros"]
check("O3 written the one way the keyboard gives it back, so that two tables can be compared; a name is one line of 40 letters at most", got == [{"name": "Copier la ligne", "steps": [down(C), wait(10), up(C), wait(10)]}, None, {"name": "Macro 3", "steps": []}, {"name": "é" * 40, "steps": [wait(20)]}], str(got))
check("O3 checked once more, nothing changes; the default table is empty, and a new one each time", F.check({"macros": got}) == {"macros": got} and schema.defaults(SETTINGS) == {"macros": []} and schema.defaults(SETTINGS)["macros"] is not schema.defaults(SETTINGS)["macros"])
kept = F.check({"macros": long(3024)}), F.check({"macros": [None] * 100 + TABLE[:1]})
check("O3 too many of them, or too long: kept as they are for the user who is at work on them, and refused when they have to go", F.size(kept[0]["macros"]) == 3024 and len(kept[1]["macros"]) == 101 and refused(F.build, kept[0]) == refused(F.build, kept[1]) == "too_long")
held = F.parse(data)
check("O3 counted by macro, one that comes or goes like one that changes", [F.count(held, {"macros": t}) for t in (held["macros"], held["macros"][:1], [None] + held["macros"][1:], [])] == [0, 1, 1, 2])
names = lambda t: [m and m["name"] for m in t["macros"]]                                         # noqa: E731
check("O3 the names of the last ones that were sent come back on the macros that are still the same, pauses aside", names(F.recall(held, {"macros": TABLE})) == ["Copier", None, "Coller"]
      and names(F.recall(held, {"macros": [dict(TABLE[0], steps=[down(CTRL), down(C), up(C), up(CTRL)]), None, dict(TABLE[2], steps=COPY)]})) == ["Copier", None, "Macro 3"])
check("O3 whatever is on the disk, it is no error", all(names(F.recall(held, last_)) == ["Macro 1", None, "Macro 3"] for last_ in (None, {}, [], {"macros": None}, {"macros": 5}, {"macros": [5, 5, "x"]}, {"macros": [{"name": "x"}]}, {"macros": [{"name": "x", "steps": [5]}]})))


# ---------------------------------------------------------------- O4 on their way to the keyboard
class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None):
        h = {"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token, "Content-Type": "application/json"}
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=None if body is None else json.dumps(body).encode(), headers=h)
        r = k.getresponse()
        got_ = json.loads(r.read())
        k.close()
        return r.status, got_

    def state(self, name="macros"):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def post(self, verb, name="macros", **body):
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


def told(kb, since=0):
    """The blocks that were read (10, 14, 26) or written (11, 15, 27...), in order."""
    return [s for s in kb.sent[since:] if s[3:5] in ("10", "11", "13", "14", "15", "17", "23", "26", "27")]


kb = Keyboard(macros=data, fnkeys=cfg.build_keys({"6": {"type": "macro", "index": 0, "mode": 0, "count": 1}}))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.waits()
info = next(f for f in c.req("GET", "/api/features")[1]["features"] if f["id"] == "macros")
check("O4 the page finds a feature with its view and its words, in a group of its own", info["group"] == "macros" and info["view4"] == "/features/macros/view4.js" and not info.get("view") and info["texts"]["fr"]["send"] == "Envoyer les macros", str(info)[:200])
catalog = c.req("GET", "/api/catalog")[1]
check("O4 and in the catalogue the numbers of this firmware: nothing of them is written in the page", {k: catalog[k] for k in ("macro_slots", "macro_capacity", "macro_packets", "packet", "macro_buttons", "macro_delays")} == {"macro_slots": 100, "macro_capacity": 3008,
      "macro_packets": 48, "packet": 64, "macro_buttons": ["left", "right", "middle"], "macro_delays": [10, 65535]} and catalog["macro_buttons"] == list(steps.BUTTONS))
s = c.state()
check("O4 not read yet: nobody says that there is no macro", s["unread"] and s["held"] is None and s["status"] == "unread" and not told(kb))
s = c.post("read", keep=True)
check("O4 read alone: twice, and compared", told(kb) == ["04 14 x48"] * 2 and s["held"] == s["data"] == F.parse(data) and not s["pending"], str(told(kb)))
s = c.post("draft", data={"macros": TABLE})
check("O4 their names are not in the keyboard: a new one never waits, and it is on the disk already", not s["pending"] and names(s["data"]) == names(s["held"]) == ["Copier", None, "Coller"] and names(panel.state.data["config"]["macros"]) == ["Copier", None, "Coller"] and not c.waits() and len(told(kb)) == 2, str(s))
s = c.post("draft", data={"macros": [dict(TABLE[0], name="Autre", steps=[down(A), up(A)]), None, dict(TABLE[2], name="Coller ici")]})
check("O4 a macro that is changed waits, and the new names with it", s["pending"] and s["changes"] == 1 and names(s["data"]) == ["Autre", None, "Coller ici"] and names(s["held"]) == ["Copier", None, "Coller"] and s["data"]["macros"][0]["steps"] == [down(A), wait(10), up(A), wait(10)], str(s))
fn, n = kb.blocks["fnkeys"], len(kb.sent)
s = c.post("send")
check("O4 sent: the table goes alone, whole, and it is checked; the layer that plays them has not moved", s["status"] == "saved" and told(kb, n) == ["04 15 x9"] and kb.blocks["macros"] == F.pack(s["data"]["macros"]) and kb.blocks["fnkeys"] == fn and names(s["data"]) == ["Autre", None, "Coller ici"], "%s %s" % (s, told(kb, n)))
check("O4 opened the way the firmware wants it for the macros: 04 19, then 04 15", kb.sent[n:][:2] == ["04 19", "04 15 x9"], str(kb.sent[n:]))
used, n = c.req("POST", "/api/config/bytes", {"macros": TABLE})[1]["bytes"], len(kb.sent)
check("O4 how much room a table takes is asked without the keyboard", used == {"used": 480, "capacity": 3008} and c.req("POST", "/api/config/bytes", {"macros": long(3024)})[1]["bytes"]["used"] == 3024 and c.req("POST", "/api/config/bytes", {"macros": [5]})[1]["error"] == "bad_request" and len(kb.sent) == n, str(used))

# ---- S3 never one packet too many
seen = {}
for used, table in ((3008, long(3008)), (3016, long(3016)), (3024, long(3024)), (101, [None] * 100 + TABLE[:1])):
    s, n = c.post("draft", data={"macros": table}), len(kb.sent)
    seen[used] = s["pending"], s["changes"], s["error"], c.waits(), c.post("send") if used != 3008 else c.post("send")["status"], told(kb, n)
check("S3 3008 bytes: sent, in 48 packets", seen[3008] == (True, 2, None, {"macros"}, "saved", ["04 15 x48"]), str(seen[3008]))
check("S3 a 49th packet, or a 101st slot: it waits, it says why, and not a byte goes to the keyboard", all(seen[k] == (True, None, "too_long", {"macros"}, "too_long", []) for k in (3016, 3024, 101)) and kb.blocks["macros"] == F.pack(long(3008)) and kb.blocks["fnkeys"] == fn, str(seen))
s = c.post("draft", data=None)
check("S3 dropped: what the keyboard holds", not s["pending"] and F.size(s["data"]["macros"]) == 3008)

# ---- refused, another keyboard
c.post("draft", data={"macros": TABLE})
kb.refuses = "macros"
e = c.post("send")
s = c.state()
check("O4 refused by the keyboard: what was changed is still there, and nobody claims to know what it holds", (e, s["status"], s["pending"], s["unread"], names(s["data"])) == ("write_failed", "failed", True, True, ["Copier", None, "Coller"]), "%s %s" % (e, s))
panel.session.retry_after = 0.0
c.post("read", keep=True)
check("O4 sent again: over", c.post("send")["status"] == "saved" and kb.blocks["macros"] == data)
c.post("draft", data={"macros": TABLE + [{"name": "Rafale", "steps": [down(A), up(A)]}]})
other = Keyboard(macros=F.pack([None, {"steps": COPY}, {"steps": PASTE}]))
usb.plug(other)
c.waits()
s = c.state()
check("O4 another keyboard: what waits is kept, and compared with this one once it is read", s["pending"] and s["unread"] and s["changes"] is None and c.post("read", keep=True)["changes"] == 3 and not re.search("04 15", " ".join(other.sent)), str(s))
s = c.post("draft", data=None)
check("O4 dropped: its own macros; the name of the one that is the same as in the last table comes with it", names(s["data"]) == [None, "Macro 2", "Coller"], str(names(s["data"])))
mute = Keyboard(pid=0x54EB, version=0x0117)
mute.deaf = "macros"
usb.plug(mute)
s = c.post("read", keep=True)
check("O4 a firmware that does not give them back, and that this panel never sent any to: it is said that nobody knows, and nothing goes", s["unread"] and not s["readable"] and s["held"] is None and not s["pending"] and c.post("send", again=True) == "bad_request" and not told(mute)[2:], "%s %s" % (s, told(mute)))
c.post("draft", data={"macros": TABLE})
c.post("send")
usb.plug()
c.waits()
usb.plug(mute)
c.waits()
s, n = c.post("read", keep=True), len(mute.sent)
check("O4 sent once, then plugged in again: what the panel sent last is shown, and can be sent once more", s["unread"] and not s["readable"] and names(s["data"]) == ["Copier", None, "Coller"] and not s["pending"] and c.post("send", again=True)["status"] != "failed" and told(mute, n) == ["04 15 x9"] and mute.blocks["macros"] == data, str(s))
check("the fake keyboards never got anything they did not expect", not any(k.faults for k in (kb, other, mute)), str([k.faults[:3] for k in (kb, other, mute)]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
