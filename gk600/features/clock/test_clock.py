#!/usr/bin/env python3
"""
test_clock.py - the standby clock of the themes: the pictures of the six built-in clocks, damaged or
hostile ones refused, the 04 CB command only sent to the clock firmware, the time set when a keyboard
arrives with a wrong one (never because the page asked for something), the clock written with the theme
and its buttons. On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_clock.py
"""

import datetime
import http.client
import io
import json
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_keyboard as fake  # noqa: E402
import gk600_clock as gc  # noqa: E402
import gk600_panel as P  # noqa: E402
import gk600_theme as th  # noqa: E402
from PIL import Image  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def refused(blob):
    try:
        gc.verify(blob)
        return False
    except ValueError:
        return True


def sealed(blob):
    """The same bytes with right sums: only the strict checks can refuse it."""
    b = bytearray(blob)
    struct.pack_into("<I", b, 12, sum(b[gc.HEAD:-4]) & 0xFFFFFFFF)
    struct.pack_into("<H", b, 94, sum(b[:94]) & 0xFFFF)
    return bytes(b)


# ---------------------------------------------------------------- H1 the six clocks
when = [datetime.datetime(2026, 1, 1), datetime.datetime(2026, 12, 30, 23, 59, 59), datetime.datetime(2028, 2, 29, 8, 8, 8),
        datetime.datetime(2026, 9, 23, 20, 40, 31), None]
for t in th.list_themes():
    ok, bad = True, ""
    for lang in th.LANGS:
        blob = open(t.file("clock", lang), "rb").read()
        try:
            c = gc.verify(blob)
            pictures = [c.draw(w, night=n) for w in when for n in (False, True)]
            day = sum(sum((v >> 11, (v >> 5 & 63) / 2, v & 31)) for v in pictures[2]) / len(pictures[2])
            dark = sum(sum((v >> 11, (v >> 5 & 63) / 2, v & 31)) for v in pictures[3]) / len(pictures[3])
            good = (len(blob) <= gc.ROOM and c.lang == (lang == "en") and all(len(p) == 160 * 96 for p in pictures)
                    and len({tuple(p) for p in pictures}) == len(pictures) and dark < 6)
        except ValueError as e:
            good, bad = False, str(e)
        ok = ok and good
        bad = bad or "%s: day %.1f, night %.1f, %d bytes" % (lang, day, dark, len(blob))
    check("H1 %s: valid in both languages, every date fits, the night version is dark" % t.id, ok, bad)
neon = open(th.find("neon").file("clock", "fr"), "rb").read()
c = gc.Clock(gc.with_options(neon, idle_s=30, off_s=0, night_on=0, night_off=0))
check("H2 delays and night hours changed, the pictures kept", (c.idle_s, c.off_s, c.night_on, c.night_off) == (30, 0, 0, 0)
      and c.b[gc.HEAD:] == neon[gc.HEAD:] and not c.is_night(3))
wrong = [{"idle_s": 1}, {"off_s": 30}, {"night_on": 25}, {"idle_s": 4000}, {"lead_s": 0}]
ok = True
for o in wrong:
    try:
        gc.with_options(neon, **o)
        ok = False
    except ValueError:
        pass
check("H2 settings out of range refused", ok)

# ---------------------------------------------------------------- H3 clocks made by someone else
check("H3 a changed byte, a cut file, another file: refused", refused(neon[:3000] + bytes([neon[3000] ^ 1]) + neon[3001:])
      and refused(neon[:-10]) and refused(neon[:96]) and refused(b"GK6C" + bytes(200)) and refused(b""))
rnd, crashes, passed = random.Random(600), [], 0
for _ in range(400):
    b = bytearray(neon)
    for _ in range(rnd.randint(1, 4)):
        b[rnd.choice([rnd.randrange(4, 94), rnd.randrange(gc.HEAD, gc.HEAD + 28), rnd.randrange(gc.HEAD, len(b) - 4)])] = rnd.randrange(256)
    b = sealed(b)
    try:
        k = gc.verify(b)
    except ValueError:
        continue
    except Exception as e:                                    # anything else would be a bug
        crashes.append("verify %s: %s" % (type(e).__name__, e))
        continue
    passed += 1
    if passed <= 40:                                          # what it lets through can always be drawn
        try:
            for w in (when[0], when[1], None):
                k.draw(w, frame=7, night=True)
                k.draw(w, frame=7, night=False)
        except Exception as e:
            crashes.append("draw %s: %s" % (type(e).__name__, e))
check("H3 400 clocks with random changes and right sums: refused cleanly, or safe to draw (%d drawn)" % min(passed, 40),
      not crashes and passed > 5, "%d, %s" % (passed, crashes[:3]))


# ---------------------------------------------------------------- H4 a keyboard with MSI's own firmware
class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None):
        h = {"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token, "Content-Type": "application/json"}
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=None if body is None else json.dumps(body).encode(), headers=h)
        r = k.getresponse()
        data = r.read()
        k.close()
        return r.status, (json.loads(data) if "json" in (r.getheader("Content-Type") or "") else data)


    def clock(self):
        """Where the clock stands: the light state of the status, then everything about it."""
        return self.req("GET", "/api/status")[1]["features"]["clock"], self.req("GET", "/api/features/clock")[1]["state"]

    def act(self, action):
        return self.req("POST", "/api/features/clock/act", {"action": action})


CLOCK = {"idle_s": 120, "off_s": 900, "night_on": 23, "night_off": 7}
kb = fake.FakeKeyboard()
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.clock()
panel.session.catch_up()
light, full = c.clock()
check("H4 MSI's firmware: no clock on this keyboard, 04 CB never sent", light["status"] == "absent" and not full["live"] and not kb.sent,
      "%s %s" % (light, kb.sent))
st, r = c.act("day")
check("H4 the clock buttons are refused, nothing sent", st == 400 and r["error"] == "not_supported" and not kb.sent, str(r))
st, r = c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "gif": False})
check("H4 a theme is prepared without its clock", st == 200 and not r["layers"], str(r))
server.shutdown()
panel.close()

# ---------------------------------------------------------------- H5 the clock firmware
kb = fake.FakeKeyboard(clock=True)
kb.set_time(datetime.datetime.now() - datetime.timedelta(hours=3))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
light, full = c.clock()
check("H5 asking for the state of the panel sends nothing: the keyboard has not been asked yet", light["status"] == "reading"
      and not kb.sent and not full["live"], "%s %s" % (light, kb.sent))
panel.session.catch_up()                                   # what the session's thread does once a keyboard has arrived
light, full = c.clock()
check("H5 clock firmware recognised, its wrong time set right", light["status"] == "saved" and full["live"] and not full["live"]["resource"]
      and abs(kb.time_off.total_seconds()) < 3 and kb.sent.count("04 28 x1") == 1, "%s %s" % (light, kb.sent))
n = len(kb.sent)
for _ in range(5):
    c.clock()
    panel.session.catch_up()
check("H5 then left alone (asked again after an hour)", len(kb.sent) == n, str(kb.sent[n:]))
st, r = c.act("day")
check("H5 nothing to show yet: said so", st == 400 and r["error"] == "clock", str(r))
draft = dict(full["data"], **CLOCK)
st, r = c.req("POST", "/api/features/clock/draft", {"data": dict(draft, idle_s=2)})
st2, r2 = c.req("POST", "/api/features/clock/draft", {"data": dict(draft, idle_s=600, off_s=300)})
check("H6 settings out of range, or that do not go together, refused", (st, st2) == (400, 400) and not c.clock()[0]["pending"], "%s %s" % (r, r2))
st, r = c.req("POST", "/api/features/clock/draft", {"data": draft})
check("H6 settings chosen: they wait for the theme", st == 200 and r["state"]["pending"] and r["state"]["status"] == "pending"
      and r["state"]["data"] == draft and "clock" in c.req("GET", "/api/status")[1]["pending"], str(r))
st, r = c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "gif": False})
views = [c.req("GET", "/api/features/clock/picture?view=" + v) for v in ("day", "night")]
check("H6 theme prepared with its clock, day and night pictures shown", st == 200 and r["layers"] == ["clock"]
      and all(v[0] == 200 and Image.open(io.BytesIO(v[1])).size == (480, 288) for v in views) and views[0][1] != views[1][1], str(r))
panel.accept_risk("RISQUE", P.device_key(kb.info))
job = panel.job = P.Job("theme", panel.items[r["id"]])
panel._run(job)
on_kb = gc.Clock(bytes(kb.flash[gc.BASE:gc.BASE + gc.ROOM]))
check("H6 written with the theme, with the chosen delays", job.phase == "done" and
      (on_kb.idle_s, on_kb.off_s, on_kb.night_on, on_kb.night_off) == (120, 900, 23, 7), "%s %s" % (job.phase, job.detail))
sent = len(kb.sent)
panel.session.catch_up()                                   # the write restarted the keyboard: it is asked again
light, full = c.clock()
check("H6 the panel reads those choices back from the keyboard, nothing is waiting any more", full["held"] == draft and not light["pending"]
      and light["status"] == "saved" and c.req("GET", "/api/status")[1]["theme"]["clock"] == CLOCK, "%s %s" % (light, full))
c.req("POST", "/api/features/clock/draft", {"data": dict(draft, idle_s=60)})
one = c.clock()[0]
c.req("POST", "/api/features/clock/draft", {"data": draft})
check("H6 another delay: one change is waiting; the same as the keyboard's again: none", (one["pending"], one["changes"]) == (True, 1)
      and not c.clock()[0]["pending"], str(one))
shown = []
for action in ("day", "night", "hide", "sync"):
    st, r = c.act(action)
    shown.append((st, kb.showing))
check("H7 buttons: day, night, back, set the time", [x[0] for x in shown] == [200] * 4
      and [x[1] for x in shown] == [1, 2, None, None], str(shown))
check("H7 an unknown button is refused", c.act("x")[0] == 400)
n = kb.sent.count("04 28 x1")
c.act("sync")
check("H7 the button sets the time even when it looks right", kb.sent.count("04 28 x1") == n + 1)
st, r = c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "gif": False, "layers": {"attic": {}}})
check("H8 a layer that does not exist is refused", (st, r["error"]) == (400, "bad_request"), str(r))
c.req("POST", "/api/features/clock/draft", {"data": dict(draft, on=False)})
light = c.clock()[0]
st, r = c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "gif": False, "boot": False})
job = panel.job = P.Job("theme", panel.items[r["id"]])
panel._run(job)
panel.session.catch_up()
after, full = c.clock()
check("H8 a theme without its clock: one change is waiting, then the old clock is gone from the keyboard", light["changes"] == 1 and r["layers"] == []
      and job.phase == "done" and bytes(kb.flash[gc.BASE:gc.BASE + 4]) != gc.MAGIC and not full["live"]["resource"] and not after["pending"]
      and full["data"]["on"] is False, "%s %s %s" % (light, after, full))
check("H7 the fake keyboard never got anything it did not expect", not kb.faults, str(kb.faults[:3]))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
