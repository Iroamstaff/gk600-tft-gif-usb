#!/usr/bin/env python3
"""
test_audio.py - the microphone and the volume of the PC on the keyboard's screen: what Windows says of them, what is sent and when,
the refusals, the end. And the life of a live feature (gk600/core/live.py), since this is one: a keyboard that cannot do it gets
nothing, a long write and a trial go first, the settings stay on this PC, asking where it stands says nothing to the keyboard.

On a fake keyboard with the modified firmware (panneau/tests/fake_ff13.py), whose time only goes by when the panel sleeps: a minute
takes an instant. The sound of the PC is a fake one too; on Windows the real one is read once, and nothing is changed.

Usage:  python test_audio.py
"""

import collections
import http.client
import io
import json
import os
import sys
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
import fake_ff13 as mod  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
from PIL import Image  # noqa: E402
from gk600 import core, hw  # noqa: E402
from gk600.core import live  # noqa: E402
from gk600.features.audio import feature, sensor  # noqa: E402

results = []
NOW = [100.0]                                                 # the time of everybody here, in seconds
Frame = collections.namedtuple("Frame", "at what mic level muted flags ttl code")
hw.ff13.time = types.SimpleNamespace(monotonic=lambda: NOW[0])


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % (detail,)) if detail and not ok else ""), flush=True)


def raises(fn, *args, **kw):
    """The code of what fn raises, or None."""
    try:
        fn(*args, **kw)
        return None
    except Exception as e:
        return core.code_of(e)


def until(what, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.005)
    return False


class PC:
    """Stands for sensor.Sensor. wheel(t): the volume at that time, when somebody turns it."""

    def __init__(self):
        self.mic, self.output, self.level, self.muted, self.wheel, self.opened, self.reads = 1, "speakers", 40, False, None, 0, 0

    def follow(self):
        self.opened += 1
        return self

    def read(self):
        self.reads += 1
        level = self.wheel(NOW[0]) if self.wheel else self.level
        return sensor.Reading(self.mic, self.output if level is not None else None, level, self.muted)

    def close(self):
        self.opened -= 1


class Keyboard(mod.Modified):
    """Writes down every 04 CE but the STATUS."""

    def __init__(self, *a, **kw):
        self.ce = []
        super().__init__(*a, **kw)

    def sleep(self, seconds):
        NOW[0] += seconds
        super().sleep(seconds)

    def _ce(self, p):
        r = super()._ce(p)
        if p[4] != 3:
            self.ce.append(Frame(NOW[0], {1: "update", 2: "clear"}.get(p[4]), p[12], None if p[13] == 0xFF else p[13], p[14], p[5], p[16] | p[17] << 8, r[10]))
        return r


class Rig:
    """A panel with that keyboard. Its live thread does not run: go() does its work, on the time of the fake keyboard."""

    def __init__(self, kb=None, before=None, **settings):
        self.pc, self.kb = PC(), kb or Keyboard()
        feature.follow = self.pc.follow
        self.usb, self.panel, self.server = fake.new_panel(*([self.kb] if kb is not False else []))
        self.s, self.board, self.widgets = self.panel.session, self.panel.board, self.panel.board.widgets
        self.night, self.widgets.night = self.widgets.night, lambda: False
        self.w = self.widgets["audio"]
        self.w.clock, self.w.sleep = lambda: NOW[0], self.wait
        if before is not None:
            self.panel.state.data["live"] = {"audio": before}
        self.arrive()
        if settings:
            self.set(**settings)

    def arrive(self):
        self.s.look()
        self.s.catch_up()

    def wait(self, seconds):
        self.kb.sleep(seconds)

    def set(self, **data):
        self.board.set("audio", data)

    def go(self, seconds):
        """What the thread does during that time. Returns what was sent meanwhile."""
        n, end = len(self.kb.ce), NOW[0] + seconds
        while NOW[0] < end - 1e-9:
            nap = self.w._turn()
            self.wait(max(0.0005, min(end - NOW[0], 1e9 if nap is None else nap)) if NOW[0] < end else 0)
        return self.kb.ce[n:]

    @property
    def where(self):
        s = self.board.state("audio")
        return s["status"], s["error"]

    def ask(self, method, path, body=None):
        k = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=10)
        k.request(method, path, None if body is None else json.dumps(body), {"Host": "127.0.0.1:%d" % self.server.port, "X-Token": self.server.token})
        r = k.getresponse()
        got = json.loads(r.read())
        k.close()
        return r.status, got

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.panel.close()


def brief(frames):
    return [tuple(f[1:]) for f in frames]


MIC, MUTE = ("update", 1, None, 0, 0, 15000, 0), ("update", 2, None, 0, 0, 15000, 0)
CLEAR = ("clear", 0, 0, 0, 0, 0, 0)
DEFAULTS = {"enabled": False, "show_mic": True, "show_volume": True, "volume_ttl_ms": 2000, "night_dim": "auto"}

# ---------------------------------------------------------------- A1 what it is
r = Rig()
f = r.panel.features["audio"]
check("A1 a live feature, that needs what bit 5 of 04 CC says; its settings, off to begin with", (f.kind, f.group, f.needs, f.part) == ("live", "screen", {"fw.audio"}, "audio")
      and core.schema.defaults(f.settings) == DEFAULTS and (f.settings["volume_ttl_ms"]["min"], f.settings["volume_ttl_ms"]["max"], f.settings["night_dim"]["values"]) == (500, 15000, ["auto", 0, 1, 2, 3]), str(f.settings))
st, got = r.ask("GET", "/api/features")
check("A1 the page gets it apart from the others: none of the two interfaces draws a tab for it yet", st == 200 and [x["id"] for x in got["live"]] == ["audio"] and "audio" not in [x["id"] for x in got["features"]] and len(got["features"]) == 11, str([x["id"] for x in got["features"]]))
check("A1 off: nothing is sent, nothing is opened, nothing is kept, no thread", r.go(60) == [] and r.where == ("off", None) and r.pc.opened == r.pc.reads == 0 and "live" not in r.panel.state.data and r.w._thread is None)
r.close()

# ---------------------------------------------------------------- A2 what Windows says
alive = collections.Counter()


class Sound:
    """An IAudioEndpointVolume, or the device it belongs to."""

    def __init__(self, name, level=0.4, muted=0):
        self.name, self.level, self.muted, self.gone = name, level, muted, False

    def given(self):
        alive[self.name] += 1
        return self

    def ask(self, place, kind):
        if self.gone:
            raise OSError("unplugged")
        return {9: self.level, 15: self.muted}[place]

    def release(self):
        alive[self.name] -= 1


class Windows:
    """The default devices: {MICROPHONE: Sound, OUTPUT: Sound}."""

    def __init__(self, **given):
        self.now, self.looks, self.open = dict(given), 0, True

    def default(self, which):
        self.looks += 1
        if self.now.get(which) is None:
            raise OSError("no such device")
        return self.now[which].name, Sound("a device").given()

    def volume(self, device):
        raise NotImplementedError

    def close(self):
        self.open = False


OUT, MICRO = sensor.OUTPUT, sensor.MICROPHONE
w = Windows()
w.now = {OUT: Sound("speakers", 0.42), MICRO: Sound("webcam")}
w.volume = lambda device: next(x for x in reversed(asked) if x).given()
asked, real_default = [], w.default


def default(which):
    asked.append(w.now.get(which))
    return real_default(which)


w.default = default
s, clock = sensor.Sensor(w), [0.0]
s.clock = lambda: clock[0]
got = [s.read()]
w.now[OUT].level, w.now[MICRO].muted = 0.005, 1
got.append(s.read())
w.now[OUT].level, w.now[OUT].muted = 0.996, 1
got.append(s.read())
check("A2 the microphone and the volume of the devices used by default, as Windows shows them", got == [(1, "speakers", 42, False), (2, "speakers", 0, False), (2, "speakers", 100, True)], str(got))
looks = w.looks
for _ in range(100):
    clock[0] += 0.1
    s.read()
check("A2 a hundred reads in ten seconds: which devices they are is only asked once a second", 18 <= w.looks - looks <= 22, str(w.looks - looks))
w.now[OUT] = Sound("headphones", 0.7)
before = s.read()
clock[0] += 1.0
got = before.output, s.read()[1:]
check("A2 other headphones are used by default: they are followed, within a second", got == ("speakers", ("headphones", 70, False)), str(got))
w.now[OUT].gone, w.now[OUT] = True, Sound("screen", 0.55)
got = s.read()[1:]
check("A2 they are unplugged while it is read, and Windows goes on with another output: it is found in the same look", got == ("screen", 55, False), str(got))
w.now[OUT].gone, w.now[MICRO].gone, w.now[MICRO] = True, True, None
gone = s.read()
w.now[OUT] = Sound("speakers", 0.3)
back = s.read(), (clock.__setitem__(0, clock[0] + 1.0), s.read())[1]
check("A2 unplugged, and nothing in their place: no error, no microphone, no volume; what comes later is found", gone == (0, None, None, False) and back[1] == (0, "speakers", 30, False), str((gone, back)))
s.close()
check("A2 closed: everything Windows gave was given back", not w.open and len(alive) == 5 and not any(alive.values()) and s.held == {}, str(alive))
if os.name != "nt":
    check("A2 elsewhere than on Windows: said, with a code that has its sentence", raises(sensor.Sensor) == "windows_only" and "windows_only" in P.CODES)
else:
    got = []

    def this_pc():
        try:
            real = sensor.Sensor()
            got.extend(real.read() for _ in range(3))
            real.close()
        except Exception as e:
            got.append(e)

    t = threading.Thread(target=this_pc)
    t.start()
    t.join(20)
    check("A2 the real Windows answers", len(got) == 3 and all(isinstance(x, sensor.Reading) and x.mic in (0, 1, 2) and (x.level is None or 0 <= x.level <= 100) for x in got), str(got))
    print("----  A2 this PC, now: %s" % (got[-1:],))

# ---------------------------------------------------------------- A3 keyboards that cannot do it
kinds = {"V1.04": lambda: fake.FakeKeyboard(version=0x0104), "V1.20": lambda: fake.FakeKeyboard(version=0x0120), "V1.22": lambda: fake.FakeKeyboard(version=0x0122),
         "Frieren": lambda: fake.FakeKeyboard(pid=0x54EB), "C4EC, the clock firmware": lambda: Keyboard(None), "0x63FE": lambda: Keyboard("63FE"), "build 5.2": lambda: Keyboard((5, 2), 0x1F)}
got, asked = {}, {}
for name, make in kinds.items():
    kb = make()
    kb.ce = getattr(kb, "ce", [])
    if not isinstance(kb, Keyboard):                          # its time does not matter: nobody asks it anything
        kb.sleep = lambda seconds: NOW.__setitem__(0, NOW[0] + seconds)
    r = Rig(kb, before={"enabled": True})                     # turned on once, for another keyboard
    n = len(kb.sent)
    r.go(30)
    asked[name] = [x for x in kb.sent if x in ("04 CC", "04 CD", "04 CE")]
    got[name] = (r.where, kb.sent[n:], r.widgets.on, r.pc.reads, r.board.full("audio")["live"], kb.faults)
    r.set(enabled=False)
    got[name] += raises(r.set, enabled=True), r.board.full("audio")["data"]["enabled"]
    r.close()
want = (("absent", "no_ability"), [], False, 0, {"able": False, "follows": None}, [], "no_ability", False)
check("A3 GK600s as MSI sells them, a Frieren, the clock firmware (C4EC), an older base: nothing is sent, nothing is read on the PC, and it cannot be turned on", len(got) == 7 and all(v == want for v in got.values()), str({k: v for k, v in got.items() if v != want}))
check("A3 a GK600 as MSI sells it is not even asked what it can do; the others are, and never get a band", asked == {
    "V1.04": [], "V1.20": [], "V1.22": [], "Frieren": [], "C4EC, the clock firmware": ["04 CC"] * 2, "0x63FE": ["04 CC"], "build 5.2": ["04 CC"]}, str(asked))

# ---------------------------------------------------------------- A4 its settings stay on this PC
r = Rig()
r.panel.state.data.update(theme={"id": "studio"}, update={"enabled": False})
r.set(enabled=True, volume_ttl_ms=500)
kept = json.load(open(r.panel.state.path, encoding="utf-8"))
check("A4 kept in state.json, in a place of their own: what was there does not change", kept.pop("live") == {"audio": dict(DEFAULTS, enabled=True, volume_ttl_ms=500)} and {"theme", "update", "keyboard"} <= set(kept) and "audio" not in json.dumps(kept), str(kept))
wrong = [{"enabled": 1}, {"volume_ttl_ms": 499}, {"volume_ttl_ms": 15001}, {"volume_ttl_ms": 2000.0}, {"night_dim": 4}, {"night_dim": True}, {"night_dim": "no"}, {"mic": 1}, [], None, "x"]
codes = [raises(r.board.set, "audio", w) for w in wrong]
check("A4 anything else is refused, and changes nothing", codes == ["bad_request"] * len(wrong) and r.board.full("audio")["data"] == dict(DEFAULTS, enabled=True, volume_ttl_ms=500), str(codes))
codes = [raises(r.board.draft, "audio", dict(DEFAULTS)), raises(r.board.send, "audio"), raises(r.board.act, "audio", "x"), raises(r.board.set, "settings", {}), raises(r.panel.draft, "audio", None)]
check("A4 it is not a change that waits to be sent, and the others are not followed", codes == ["bad_request"] * 5 and r.panel.status()["pending"] == [], str(codes))
save, r.panel.state.save = r.panel.state.save, lambda: (_ for _ in ()).throw(OSError("the disk is full"))
code = raises(r.set, enabled=False)
r.panel.state.save = save
check("A4 what cannot be kept is not done either", code == "failed" and r.where[0] == "running" and r.panel.state.data["live"]["audio"]["enabled"] is True, str((code, r.where)))
folder, r2 = r.panel.state.folder, None
r.close()
again = P.Panel(fake.FakeUsb(), folder, reference=fake.REFERENCE)
again.log_file = os.devnull
check("A4 the next time, they are there; without a keyboard, it waits for one", again.board.full("audio")["data"] == dict(DEFAULTS, enabled=True, volume_ttl_ms=500) and again.board.state("audio")["status"] == "paused"
      and again.board.state("audio")["error"] == "no_keyboard" and again.board.widgets.on)
again.close()
odd = [core.schema.kept(f.settings, x) for x in (None, [], "x", {"enabled": "yes", "show_mic": False, "volume_ttl_ms": 9, "new": 1})]
check("A4 what another version wrote is taken as far as it makes sense", odd == [DEFAULTS] * 3 + [dict(DEFAULTS, show_mic=False)], str(odd))

# ---------------------------------------------------------------- A5 the microphone
r = Rig(enabled=True, show_volume=False)
r.wait(0)
shown, sent, t0 = [], [], NOW[0]
while NOW[0] < t0 + 60:
    sent += r.go(0.1)
    shown.append(r.kb.mic)
apart = [round(b.at - a.at, 1) for a, b in zip(sent, sent[1:])]
check("A5 open: ON AIR for 15 s, told again every 7 s", brief(sent) == [MIC] * len(sent) and len(sent) == 9 and all(7.0 <= x <= 7.2 for x in apart), "%s %s" % (apart, brief(sent)[:3]))
check("A5 it is there all the time, from the first look on", shown == [1] * len(shown), str(shown.count(0)))
r.pc.mic = 2
sent = r.go(0.3)
r.pc.mic = 1
sent += r.go(0.3)
check("A5 muted in Windows, then not: told at once, each time", brief(sent) == [MUTE, MIC], str(brief(sent)))
r.pc.mic = 0
sent = r.go(20)
check("A5 no microphone any more: the band goes, once", brief(sent) == [CLEAR] and r.kb.mic == 0, str(brief(sent)))
r.pc.mic = 1
r.go(5)
r.wait(15.1)                                                  # nobody does anything any more: the panel was killed
check("A5 the panel is killed: nothing is left on the screen after 15 s", r.kb.mic == 0)
r.go(1)
r.set(show_mic=False)
sent = r.go(20)
check("A5 not wanted any more: it goes, and stays away", brief(sent) == [CLEAR] and r.where == ("running", None), str(brief(sent)))
r.close()

# ---------------------------------------------------------------- A6 the volume
r = Rig(enabled=True, show_mic=False)
check("A6 as long as it does not change, nothing: what it is at the beginning is no news", r.go(30) == [])
r.pc.level = 41
sent, seen = r.go(1), r.kb.level
rest = r.go(30)
check("A6 it changes: a bar, for the time that was chosen; it goes by itself, nothing more is sent", brief(sent) == [("update", 0, 41, 0, 2, 2000, 0)] and seen == 41 and rest == [] and r.kb.level == 0xFF, str(brief(sent + rest)))
r.pc.muted = True
sent = r.go(4)
r.pc.muted = False
sent += r.go(4)
check("A6 the sound is muted, then not: a bar too, that keeps the volume", brief(sent) == [("update", 0, 41, 1, 2, 2000, 0), ("update", 0, 41, 0, 2, 2000, 0)], str(brief(sent)))
r.pc.output, r.pc.level = "headphones", 80
sent = r.go(4)
r.pc.level = 81
sent += r.go(4)
r.pc.level = None                                             # no output at all
sent += r.go(4)
r.pc.level = 30
sent += r.go(4)
check("A6 another output has another volume, and that is no change; nor is an output that comes or goes", brief(sent) == [("update", 0, 81, 0, 2, 2000, 0)], str(brief(sent)))
r.set(volume_ttl_ms=15000)
r.pc.level = 0
sent = r.go(1)
r.pc.level = None
sent += r.go(1)
check("A6 the output is unplugged while its bar is there: it goes", brief(sent) == [("update", 0, 0, 0, 2, 15000, 0), CLEAR], str(brief(sent)))
r.pc.level = 100
r.go(1)
r.pc.level = 99
r.go(1)
r.set(show_volume=False)
sent = r.go(1)
r.pc.level = 50
sent += r.go(3)
check("A6 the volume is not wanted any more: its bar goes at once, and nothing follows", brief(sent) == [CLEAR], str(brief(sent)))
r.close()

# ---------------------------------------------------------------- A7 both
r = Rig(enabled=True)
r.go(3)
r.pc.level = 55
sent, t0 = r.go(1.5), NOW[0]
during = r.kb.mic, r.kb.level
sent += r.go(1.5)
after = r.kb.mic, r.kb.level, r.kb.ttl
sent += r.go(8)
check("A7 a bar beside the microphone, that stays when it goes (pin), then the microphone again with its 15 s", brief(sent) == [("update", 1, 55, 0, 3, 2000, 0), MIC, MIC] and during == (1, 55) and after == (1, 0xFF, 15000), "%s %s %s" % (brief(sent), during, after))
check("A7 the microphone without an end does not last: it is told again within a quarter of a second", 2.0 <= sent[1].at - sent[0].at <= 2.25 and 7.0 <= sent[2].at - sent[1].at <= 7.2, str([f.at - sent[0].at for f in sent]))
r.pc.level = 56
r.go(0.5)
r.pc.mic = 2
sent = r.go(0.5)
check("A7 the microphone is muted during the bar: the same bar, for the time it still has", len(sent) == 1 and brief(sent)[0][:5] == ("update", 2, 56, 0, 3) and 1450 <= sent[0].ttl <= 1600, str(brief(sent)))
sent = r.go(3)
check("A7 ... and it ends when it would have", brief(sent) == [MUTE] and r.kb.level == 0xFF, str(brief(sent)))
r.set(volume_ttl_ms=500)
r.pc.level = 57
r.go(0.35)
r.pc.mic = 1
sent = r.go(0.1)
check("A7 never less than half a second: the keyboard would refuse it", len(sent) == 1 and sent[0].ttl == 500 and sent[0].code == 0, str(brief(sent)))
r.go(3)
r.set(volume_ttl_ms=15000)
r.pc.level = 58
r.go(1)
r.set(show_volume=False)
sent = r.go(1)
check("A7 the volume is not wanted any more: the microphone takes the whole band at once", brief(sent) == [MIC] and r.kb.level == 0xFF, str(brief(sent)))
r.set(show_volume=True, show_mic=False)
sent = r.go(1)
check("A7 nor the microphone: nothing is left", brief(sent) == [CLEAR] and r.kb.mic == 0, str(brief(sent)))
r.close()
everything = [f for f in r.kb.ce if f.what == "update"]
check("A7 never a microphone without an end, except beside a bar that has one", len(everything) > 8 and all(500 <= f.ttl <= 15000 and bool(f.flags & 1) == bool(f.mic and f.level is not None) for f in everything))

# ---------------------------------------------------------------- A8 the night
r, dims = Rig(enabled=True), {}
r.go(1)
for dim in (0, 1, 2, 3):
    r.set(night_dim=dim)
    r.pc.level += 1
    sent = r.go(3)
    dims[dim] = {f.flags >> 2 for f in sent}, {f.flags & 3 for f in sent}
check("A8 darker by 0, 1, 2 or 3, whatever the hour: bits 2 and 3, for the bar and for the microphone", dims == {d: ({d}, {0, 3}) for d in range(4)}, str(dims))
r.set(night_dim="auto")
r.go(3)
r.widgets.night = lambda: True
sent = r.go(0.3)
r.widgets.night = lambda: False
sent += r.go(0.3)
check("A8 automatic: the band gets darker when the night comes, and bright again in the morning, at once", [f.flags >> 2 for f in sent] == [1, 0] and all(f.mic == 1 and f.ttl == 15000 for f in sent), str(brief(sent)))
hour, real, got = [0], P.time, {}
P.time = types.SimpleNamespace(**dict(vars(time), localtime=lambda *a: types.SimpleNamespace(tm_hour=hour[0])))
for name, clock in (("no clock", None), ("its clock", {"night_on": 20, "night_off": 6}), ("by day", {"night_on": 9, "night_off": 12}), ("never", {"night_on": 0, "night_off": 0})):
    shown, r.board.shown = r.board.shown, (lambda name, c=clock: dict(on=True, **c)) if clock else r.board.shown
    got[name] = [h for h in range(24) if (hour.__setitem__(0, h), r.panel.night())[1]]
    r.board.shown = shown
P.time = real
check("A8 the hours are the ones of the clock that this keyboard has, or the usual ones, 22 to 7", got == {"no clock": [*range(7), 22, 23], "its clock": [*range(6), *range(20, 24)], "by day": [9, 10, 11], "never": []}, str(got))
check("A8 the panel gives them to the feature", r.night == r.panel.night and r.night() in (True, False))
r.close()

# ---------------------------------------------------------------- A9 a burst: the wheel is turned fast
r = Rig(enabled=True)
r.go(2)
t0 = NOW[0]
r.pc.wheel = lambda t: 40 + min(50, max(0, int((t - t0) / 0.010)))      # fifty steps in half a second
sent = r.go(1.0)
levels = [f.level for f in sent]
check("A9 fifty volumes in half a second: one frame at a time, each with the volume of that moment, and the last one is on the screen", levels[-1] == 90 == r.kb.level and 5 <= len(sent) <= 9
      and all(f.level == r.pc.wheel(f.at - 0.035) for f in sent), "%d %s" % (len(sent), levels))
check("A9 ... at the pace of the keyboard, and the last volume is there a tenth of a second after the wheel stopped", all(0.069 <= b.at - a.at <= 0.08 for a, b in zip(sent, sent[1:-1])) and sent[-1].at - (t0 + 0.5) < 0.15, str([round(b.at - a.at, 3) for a, b in zip(sent, sent[1:])]))
r.pc.wheel, r.pc.level = None, 90
sent = r.go(1.0)
check("A9 then nothing: no old volume is left to be sent", sent == [], str(brief(sent)))
held = r.s.lock.acquire()                                     # somebody else has the keyboard (a block is being read)
r.pc.wheel = lambda t: 40 + int((t - t0) * 100) % 50
worker = threading.Thread(target=lambda: r.go(0.15))
worker.start()
until(r.s._next.locked)
seen = r.pc.wheel(NOW[0])
r.pc.wheel, r.pc.level = None, 7
n = len(r.kb.ce)
r.s.lock.release()
worker.join()
check("A9 a frame that waited for its turn carries the volume of when it leaves, not of when it was asked for", [f.level for f in r.kb.ce[n:n + 1]] == [7], str((seen, brief(r.kb.ce[n:]))))
r.close()

# ---------------------------------------------------------------- A10 refusals
r = Rig(enabled=True)
r.go(1)
seq = r.kb.seq
t0 = NOW[0]
r.kb.busy = lambda k: 0x0E if NOW[0] < t0 + 0.6 else 0
r.pc.level = 60
sent = r.go(1.5)
check("A10 the keyboard is drawing: tried again soon, and the refusals use no number", sent[-1].code == 0 and all(f.code == 4 for f in sent[:-1]) and 1 < len(sent) < 16 and r.kb.seq == seq + 1 and r.kb.level == 60 and r.where == ("running", None), "%d %s" % (len(sent), r.kb.seq - seq))
r.set(volume_ttl_ms=500)
r.kb.busy = lambda k: 0x0E if NOW[0] < t0 + 1.5 else 0
t0, r.pc.level = NOW[0], 61
sent = r.go(3)
check("A10 even when its bar is a short one: it is still news a second and a half later", [f for f in brief(sent) if f[-1] == 0][:1] == [("update", 1, 61, 0, 3, 500, 0)], str(brief(sent)))
r.go(5)
r.kb.busy = 0x20
r.pc.mic = 2
sent = r.go(20)
apart = [round(b.at - a.at, 1) for a, b in zip(sent, sent[1:])]
check("A10 it lasts: less and less often, every 2 s in the end; said", r.where == ("paused", "occupied") and len(sent) <= 14 and apart[0] < 0.5 and min(apart[-3:]) >= 2.0, str(apart))
r.pc.mic, t0 = 1, NOW[0]
sent = r.go(1.5)
check("A10 ... something new is tried soon first, and often", brief(sent)[-1][:2] == ("update", 1) and sent[0].at - t0 < 0.3 and sent[-1].at - t0 > 0.6, str([round(f.at - t0, 1) for f in sent]))
r.kb.busy = None
r.go(2.2)
check("A10 ... then it goes through", r.kb.mic == 1 and r.where == ("running", None))
for why, name in ((0x100, "a menu or a GIF"), (0x200, "the screen asleep")):
    r.go(1)
    r.kb.away(why)
    r.pc.mic = 3 - r.pc.mic
    r.pc.level += 1
    first, calm, where = r.go(10), r.go(60), r.where
    r.pc.level += 1
    last, seq = r.go(4), r.kb.seq
    r.kb.away(None)
    back = r.go(2.2)
    check("A10 %s: a few tries, then one every 2 s; once it is back, what is true now is shown within 2 s, not the volume of a while ago" % name, where == ("paused", "screen_away") and len(first) <= 14 and 25 <= len(calm) <= 30
          and all(f.code == 4 for f in first + calm + last) and [x[:4] for x in brief(back)] == [("update", r.pc.mic, None, 0)] and r.where == ("running", None) and r.kb.seq == seq + 1, "%s %d %d %s" % (where, len(first), len(calm), brief(back)))
r.close()
r = Rig(enabled=True)
r.go(1)
r.kb.away(0x100)
r.pc.level += 1
sent = r.go(3)
r.kb.away(None)
back = r.go(2.2)
check("A10 the volume changed behind a menu: the microphone is there again within 2 s too, not at its next turn", sent and all(f.code == 4 for f in sent) and brief(back) == [MIC], "%s %s" % (brief(sent)[:2], brief(back)))
r.go(1)
r.kb.mode, r.pc.mic = 14, 3 - r.pc.mic                         # a write that another program gave up: until the keyboard is restarted
sent, soon = r.go(2), r.where
sent += r.go(8)
after = r.go(120)
check("A10 a screen that waits for a restart: away at first, then said, and nothing is sent any more", soon == ("paused", "screen_away") and r.where == ("failed", "needs_restart") and len(sent) < 10 and after == [] and any("audio: failed" in x for x in r.panel.lines), "%s %s %d %d" % (soon, r.where, len(sent), len(after)))
check("A10 ... the page can say why, in both languages", all("e_needs_restart" in P.pages.words(lang) for lang in ("fr", "en")) and r.panel.status()["features"]["audio"]["error"] == "needs_restart")
r.kb.mode = 1
r.set(enabled=False)
r.set(enabled=True)
r.go(1)
check("A10 ... turned off and on by the user: it is tried again", r.where == ("running", None) and r.kb.mic == r.pc.mic)
r.kb.mode = 14
r.kb._no_band()
r.pc.mic = 3 - r.pc.mic
r.go(10)
stuck = r.where
r.kb.restart()
r.usb.plug(r.kb)
r.arrive()
r.go(1)
check("A10 ... or the keyboard was switched off and on", stuck == ("failed", "needs_restart") and r.where == ("running", None) and r.kb.mic == r.pc.mic, str((stuck, r.where)))
r.close()

# ---------------------------------------------------------------- A11 what goes wrong
r = Rig(enabled=True)
r.go(1)
r.kb.lost[0xCE] = 99
r.pc.mic = 2
r.s.REST_S = 0.0                                              # its time is the real one: nobody waits for it here
n = len(r.kb.sent)
r.go(1)
said, tries = r.where, len(r.kb.sent) - n
sent = r.go(60)
r.kb.lost.clear()
r.go(31)
check("A11 no answer at all: said, and tried again less and less often, every 30 s in the end", said == ("failed", "not_idle") and tries == hw.ff13.ASKS and len(sent) / hw.ff13.ASKS <= 5 and r.where == ("running", None) and r.kb.mic == 2, "%s %s %s" % (said, tries, len(sent)))
real, feature.Show.frame = feature.Show.frame, lambda *a: 1 / 0
r.go(120)
where, bugs = r.where, sum("ZeroDivisionError" in x for x in r.panel.lines)
feature.Show.frame = real
r.go(31)
check("A11 a bug in the feature: in the log once, what was shown is taken away, and it goes on once it is over", where == ("failed", "internal") and bugs == 1 and r.where == ("running", None) and r.pc.opened == 1, "%s %d %s" % (where, bugs, r.where))
r.pc.read = lambda: (_ for _ in ()).throw(core.CoreError("the sound of the PC: only on Windows", "windows_only"))
r.go(1)
check("A11 the PC does not say anything of its sound: the code of that, and no ON AIR that would be false", r.where == ("failed", "windows_only") and r.kb.mic == 0 and r.pc.opened == 0, str((r.where, r.kb.mic, r.pc.opened)))
r.close()

# ---------------------------------------------------------------- A12 the end
r = Rig(enabled=True)
r.go(3)
r.set(enabled=False)
sent = r.go(30)
check("A12 turned off: the band goes, and nothing follows the PC any more", brief(sent) == [CLEAR] and r.kb.mic == 0 and r.where == ("off", None) and r.pc.opened == 0 and not r.widgets.on, str(brief(sent)))
r.set(enabled=True)
r.go(3)
r.widgets.pause(True)
sent, where = r.go(30), r.where
r.widgets.pause(False)
sent += r.go(1)
check("A12 paused by the user, then taken up again", brief(sent) == [CLEAR, MIC] and where == ("paused", None) and r.where == ("running", None), str((brief(sent), where)))
r.widgets.pause(True)
r.set(enabled=False)
r.set(enabled=True)
check("A12 a pause ends with what was paused", not r.widgets.paused)
r.go(1)
r.kb.busy = 0x20
r.set(enabled=False)
r.go(3)
r.kb.busy = None
sent = r.go(2)
check("A12 the keyboard was occupied: the band goes as soon as it can", sent[-1].what == "clear" and sent[-1].code == 0 and r.kb.mic == 0, str(brief(sent)))
r.set(enabled=True)
r.go(1)
r.s.task = task = core.Task("gif", ["gif"])                    # a write that fails before it touches the keyboard...
r.go(1)
r.s.task = None
r.set(enabled=False)                                          # ... and it is turned off at that very moment
sent = r.go(1)
check("A12 turned off just after a write that did not even begin: what was left there goes too", brief(sent) == [CLEAR] and r.kb.mic == 0, str(brief(sent)))
r.set(enabled=True)
r.go(1)
r.usb.plug()
r.s.look()
sent, where = r.go(20), r.where
check("A12 the keyboard leaves: nothing is sent, and it is waited for", sent == [] and where == ("paused", "no_keyboard") and r.pc.opened == 0 and r.widgets.on, str(where))
r.kb = Keyboard()
r.kb.mic, r.kb.seen, r.kb.seq = 1, 1, 41                      # a panel that was killed had left ON AIR on this one, without an end
r.pc.mic = 0
r.usb.plug(r.kb)
r.s.look()
reading = r.where
r.arrive()
sent = r.go(1)
check("A12 another one comes: asked first; what a killed panel had left there goes when nothing is to be shown", reading == ("reading", None) and brief(sent) == [CLEAR] and (r.kb.mic, r.kb.seq) == (0, 42), str((reading, brief(sent))))
r.pc.mic = 1
r.go(1)
n, seq = len(r.kb.ce), r.kb.seq
r.close()
check("A12 the panel is closed: the band goes first, in the same session", brief(r.kb.ce[n:]) == [CLEAR] and r.kb.mic == 0 and r.pc.opened == 0 and not r.kb.faults, str((brief(r.kb.ce[n:]), r.kb.faults)))

# ---------------------------------------------------------------- A13 the long writes, and the trials
picture = io.BytesIO()
Image.new("RGB", (160, 96), (200, 40, 40)).save(picture, "GIF")
r = Rig(enabled=True)
r.go(3)
item = r.panel.add_file("gif", "red.gif", picture.getvalue())["id"]
seen, page = [], r.kb.write_page
r.kb.write_page = lambda p: (r.w._turn(), seen.append((r.where, len(r.kb.ce))), page(p))
n, k = len(r.kb.ce), len(r.kb.sent)
r.panel.start_job("gif", item)
until(lambda: not r.panel.job.active)
check("A13 a GIF is written: the band goes first, nothing is sent during the pages, and the page is told why", r.panel.job.state == "done" and seen and set(seen) == {(("paused", "busy"), n + 1)} and r.kb.sent[k:][:2] == ["04 CE", "04 18"]
      and not r.kb.over_a_band and not r.kb.faults, "%s %s %s" % (r.panel.job.state, set(seen), r.kb.sent[k:][:4]))
sent = r.go(1)
check("A13 the write is over: what is true now is shown again, by itself", brief(sent) == [MIC] and r.kb.mic == 1 and r.where == ("running", None), str(brief(sent)))
picture = io.BytesIO()
Image.new("RGB", (160, 96), (40, 40, 200)).save(picture, "PNG")
item = r.panel.add_file("home", "blue.png", picture.getvalue())["id"]
r.s.locks.accepted = {"key": hw.devices.device_key(r.kb.info), "level": "risk"}      # V1.17 is not on the list of the validated ones
r.panel.start_job("home", item)
until(lambda: not r.panel.job.active, 60)
done = r.panel.job.state
r.arrive()
r.go(1)
check("A13 the screen is written, with a restart in the middle: the same", done == "done" and r.kb.mic == 1 and r.where == ("running", None) and not r.kb.over_a_band and not r.kb.faults, "%s %s %s" % (r.panel.job.detail, r.where, r.kb.faults))
r.s.try_wiring(2)
sent, where, trial = r.go(3), r.where, r.kb.transaction
r.s.end_trial(keep=True)
back = r.go(2.2)
check("A13 a wiring of the screen is on trial: nothing gets through, and the trial goes on; kept, the band comes back", sent == [] and where == ("paused", "trial_open") and trial == 1 and brief(back) == [MIC] and not r.kb.faults, "%s %s %s" % (brief(sent), where, brief(back)))
r.s.try_wiring(1)
sent = r.go(9)
back = r.go(6)
check("A13 ... nobody answers, the keyboard ends it by itself: found out, and the band comes back", sent == [] and brief(back) == [MIC] and r.kb.profile == 2 and r.where == ("running", None), "%s %s" % (brief(sent), brief(back)))
r.close()

# ---------------------------------------------------------------- A14 what the page asks
r = Rig()
st, got = r.ask("POST", "/api/features/audio/set", {"data": {"enabled": True, "night_dim": 2}})
check("A14 the settings, by the page: followed at once, and where it stands comes back", st == 200 and got["state"]["data"] == dict(DEFAULTS, enabled=True, night_dim=2) and got["state"]["status"] == "running" and got["state"]["plug"] == 1, str(got))
r.go(1)
r.pc.level = 77
r.go(1)
n, reads = len(r.kb.sent), r.pc.reads
rev = r.board.state("audio")["rev"]
paths = ["/api/status", "/api/features", "/api/features/audio", "/api/log", "/api/ping"] * 3
codes = [r.ask("GET", p)[0] for p in paths]
st, got = r.ask("GET", "/api/features/audio")
check("A14 fifteen times where it stands: not one byte to the keyboard, not one look at the PC", codes == [200] * 15 and len(r.kb.sent) == n and r.pc.reads == reads, str((codes, r.kb.sent[n:])))
check("A14 the page is told what Windows says, and what this keyboard can do", got["state"]["live"] == {"able": True, "follows": {"mic": "on", "level": 77, "muted": False}} and set(got["state"]) >= {"status", "error", "data", "rev", "plug", "live"}, str(got))
r.pc.mic = 2
r.go(1)
check("A14 it knows when something has changed", r.board.state("audio")["rev"] != rev)
status = r.ask("GET", "/api/status")[1]
check("A14 /api/status has it among the others, with the same six words, and what the background does", set(status["features"]["audio"]) == set(status["features"]["keys"]) and status["background"] == {"on": True, "paused": False, "tray": False, "lang": status["background"]["lang"]}, str(status["features"]["audio"]))
got = [r.ask("POST", "/api/features/audio/" + verb, body) for verb, body in (("set", {"data": {"enabled": "x"}}), ("set", {}), ("draft", {"data": {}}), ("send", {}), ("act", {"action": "x"}), ("nothing", {}))]
check("A14 anything else is refused, each with its code", [(st, x["error"]) for st, x in got] == [(400, "bad_request")] * 5 + [(404, "not_found")], str(got))
st, got = r.ask("POST", "/api/background", {"paused": True})
sent = r.go(1)
check("A14 the page can pause the widgets too", st == 200 and got["background"]["paused"] is True and brief(sent) == [CLEAR] and r.where == ("paused", None), str((got, brief(sent))))
r.close()

# ---------------------------------------------------------------- A15 its own thread, in real time
pc, kb = PC(), Keyboard()
feature.follow = pc.follow
usb, panel, server = fake.new_panel(kb, thread=True)
until(lambda: panel.session.base)
none = [t for t in threading.enumerate() if t.name == "live-audio"]
panel.board.set("audio", {"enabled": True})
on = until(lambda: kb.mic == 1)
panel.board.widgets.night = lambda: False
levels = []
for v in range(50):
    pc.level = 41 + v
    time.sleep(0.002)
last = until(lambda: kb.level == 90)
sent = sum(f.level is not None for f in kb.ce)
panel.session.run(lambda t: levels.append("somebody else"))
check("A15 no thread before it is turned on; then the same, by itself", not none and on and last and sent <= 50 and levels and not kb.faults, "%s %s %s %d" % (none, on, last, sent))
t0 = time.monotonic()
server.shutdown()
panel.close()
check("A15 closed: the band is gone when the panel stops, its thread too, without waiting", kb.mic == 0 and kb.level == 0xFF and time.monotonic() - t0 < 2 and not [t for t in threading.enumerate() if t.name == "live-audio"], "%.1f s" % (time.monotonic() - t0))

# ---------------------------------------------------------------- A16 the rules
source = {n: open(os.path.join(HERE, n), encoding="utf-8").read() for n in ("feature.py", "sensor.py")}
source["live.py"] = open(live.__file__, encoding="utf-8").read()
bad = [(n, x) for n, text in source.items() for x in ("set_feature", "get_feature", "session.run", "import hid", "0xCE", ".transport") if x in text]
check("A16 the feature never gets the keyboard, and the core sends its frames through session.live() only", not bad and source["live.py"].count("session.live(") == 2 and "session" not in source["feature.py"] + source["sensor.py"], str(bad))
check("A16 nobody else sends a band but the end of a write", core.session.__file__ and open(core.session.__file__, encoding="utf-8").read().count(".audio.clear(") == 1 and "ttl_ms=0" not in source["feature.py"])

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
