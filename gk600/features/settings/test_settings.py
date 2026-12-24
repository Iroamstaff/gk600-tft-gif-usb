#!/usr/bin/env python3
"""
test_settings.py - the keyboard's own settings: what the 64 bytes mean, the bytes nobody knows left as this
keyboard has them, and the life of a change: waiting, sent, refused, still there when the keyboard comes back.
On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_settings.py
"""

import http.client
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
from gk600.features.settings import feature as F  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def refused(**settings):
    try:
        F.build(settings)
        return False
    except ValueError:
        return True


# ---------------------------------------------------------------- S1 the bytes
flags = ("no_alt_tab", "no_alt_f4", "no_win", "fn_toggle")
every = [dict(zip(flags, f), sleep=s, debounce=d) for f in itertools.product((False, True), repeat=4) for s in F.SLEEP for d in range(1, 6)]
check("S1 the %d possible settings come back as they were sent" % len(every), all(F.parse(F.build(s)) == s for s in every))
check("S1 nothing chosen: MSI's own block", F.build({}).hex() == "000100000000020002" + "00" * 53 + "aa55", F.build({}).hex())
one = F.build({"no_alt_tab": True, "no_win": True, "fn_toggle": True, "sleep": 3, "debounce": 5})
check("S1 each setting in its byte", one[:9].hex() == "000101000101030005", one[:9].hex())
odd = bytes(range(100, 162)) + F.END
new = F.build({"sleep": 1}, odd)
check("S1 the bytes nobody knows stay this keyboard's own", [i for i in range(64) if new[i] != odd[i]] == [2, 3, 4, 5, 6, 8]
      and F.build({"sleep": 1}, bytes(64)) == F.build({"sleep": 1}), new.hex())
check("S1 a damaged block means nothing, odd values are shown as the usual ones", F.parse(bytes(64)) is None and F.parse(b"") is None
      and (F.parse(odd)["sleep"], F.parse(odd)["debounce"]) == (2, 2))
check("S1 values out of range refused", refused(sleep=4) and refused(debounce=0) and refused(debounce=6) and refused(sleep="x") and not refused(sleep="3"))
check("S1 the older script still has them", cfg.build_settings is F.build and cfg.parse_settings is F.parse)


# ---------------------------------------------------------------- S2 a change, from the form to the keyboard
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
        return self.req("GET", "/api/features/settings")[1]["state"]

    def post(self, verb, **body):
        st, r = self.req("POST", "/api/features/settings/" + verb, body)
        return r["state"] if st == 200 else r["error"]


class Refuses(fake.FakeKeyboard):
    """Takes everything, then says no to the last word of a write (04 02), or to a read."""
    no_end = no_read = False

    def _op_02(self, p, n, r):
        if self.no_end and self.job and self.job["what"] == "settings":
            self.job = self.opened = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        return False if self.no_read else super()._read(p, n, r)


def mark(byte, **settings):
    block = bytearray(F.build(settings))
    block[20] = byte
    return bytes(block)


kb = Refuses(settings=mark(0xA1, sleep=1))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
s = c.state()
check("S2 no keyboard was looked at yet: nothing known, the defaults shown", s["status"] == "unread" and s["held"] is None and s["data"]["sleep"] == 2, str(s))
c.req("GET", "/api/status")
s = c.post("read")
check("S2 read: what the keyboard holds", s["status"] == "saved" and s["held"]["sleep"] == 1 and s["data"] == s["held"] and not s["pending"], str(s))
rev, want = s["rev"], dict(s["data"], sleep=3, no_win=True)
n = len(kb.sent)
s = c.post("draft", data=want)
check("S2 two settings changed: they wait, the page is told how many, nothing is sent", (s["status"], s["pending"], s["changes"]) == ("pending", True, 2)
      and s["data"] == want and s["held"]["sleep"] == 1 and s["rev"] != rev and len(kb.sent) == n, str(s))
check("S2 the status says it too, for the page's marks", c.req("GET", "/api/status")[1]["pending"] == ["settings"])
s = c.post("draft", data=dict(want, sleep=1, no_win=False))
check("S2 put back by hand: nothing is waiting any more", (s["status"], s["pending"], s["changes"]) == ("saved", False, 0), str(s))
bad = [c.post("draft", data=d) for d in (dict(want, sleep=4), dict(want, debounce=9), dict(want, no_win="yes"), dict(want, other=1), [1], "x")]
check("S2 a value the keyboard does not know is refused, and changes nothing", bad == ["bad_request"] * 6 and c.state()["status"] == "saved", str(bad))
check("S2 nothing to send: said so", c.post("send") == "bad_request")

# ---------------------------------------------------------------- S3 the keyboard leaves, comes back, or is another one
c.post("draft", data=want)
usb.plug()
s = (c.req("GET", "/api/status"), c.state())[1]
check("S3 unplugged: the change stays, what the keyboard held is forgotten", s["pending"] and s["changes"] is None and s["held"] is None and s["data"] == want, str(s))
usb.plug(kb)
c.req("GET", "/api/status")
s = c.post("read", keep=True)
check("S3 plugged in again and read: compared with it again", (s["status"], s["changes"]) == ("pending", 2) and s["data"] == want, str(s))
other = Refuses(settings=mark(0xB2, sleep=3, no_win=True))
usb.plug(other)
c.req("GET", "/api/status")
s = c.post("read", keep=True)
check("S3 another keyboard that already has these settings: nothing to send to it", (s["status"], s["pending"]) == ("saved", False), str(s))
c.post("draft", data=dict(want, debounce=4))
s = c.post("send")
check("S3 sent: saved, and its own unknown byte is kept", s["status"] == "saved" and not s["pending"] and other.blocks["settings"][20] == 0xB2
      and F.parse(other.blocks["settings"]) == dict(want, debounce=4), "%s %s" % (s, other.blocks["settings"].hex()))
check("S3 the first keyboard got nothing", kb.blocks["settings"] == mark(0xA1, sleep=1))

# ---------------------------------------------------------------- S4 when it goes wrong
c.post("draft", data=dict(want, debounce=5))
other.no_end = True
e = c.post("send")
s = c.state()
check("S4 the keyboard refuses the end of the write: not saved, the change is still waiting, with the reason",
      e == "write_failed" and (s["status"], s["pending"], s["error"]) == ("failed", True, "write_failed") and s["data"]["debounce"] == 5, "%s %s" % (e, s))
other.no_end, panel.session.retry_after = False, 0.0
usb.conf = ["DeviceDriver.exe"]
e = c.post("send")
usb.conf = []
c.req("GET", "/api/status")
s = c.post("send")
check("S4 refused before anything was sent (MSI's software): said so; then sent", e == "conflict" and s["status"] == "saved" and s["error"] is None
      and other.blocks["settings"][8] == 5, "%s %s" % (e, s))
other.no_read = True
usb.plug(other)
c.req("GET", "/api/status")
s = c.post("read")
check("S4 a firmware that cannot give the block back: said so, and what it was sent last is shown", s["readable"] is False and s["held"] is None
      and s["data"]["debounce"] == 5, str(s))
check("S4 the fake keyboards never got anything they did not expect", not kb.faults and not other.faults, str((kb.faults + other.faults)[:3]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
