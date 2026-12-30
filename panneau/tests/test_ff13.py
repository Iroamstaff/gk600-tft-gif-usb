#!/usr/bin/env python3
"""
test_ff13.py - the modified firmware (gk600/hw/ff13.py) and what the session does with it: the end of a transfer that the
keyboard did not look at (04 02), what it can do (04 CC), a wiring of the screen on trial (04 CD), a band on the screen (04 CE),
and the keyboard that stays open from one live frame to the next. A keyboard without that firmware must never get any of it.
On a fake keyboard written from the specifications (fake_ff13.py): no hardware, no firmware image.

Usage:  python test_ff13.py
"""

import os
import struct
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_ff13 as mod  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
from gk600 import core, hw  # noqa: E402
from gk600.hw import blocks, ff13, protocol  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % (detail,)) if detail and not ok else ""))


def quiet(*_):
    pass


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


def only(kb, *ops):
    return [s for s in kb.sent if s[:5] in ops]


# ---------------------------------------------------------------- M1 the end of a transfer that was not looked at
PAGES = bytes(range(256)) * 32                                # two pages
KEYS = cfg.build_keys({"13": {"type": "media", "code": 0xE2}})


def ends(kb):
    return kb.sent.count("04 02")


kb = mod.Modified(None)
kb.blind[2] = 1
n = protocol.send_pages(kb, "gif", PAGES, log=quiet)
check("M1 04 02 not looked at once, then accepted: the GIF is written, and nothing is asked to the user", n == 2 and ends(kb) == 2
      and kb.flash[fake.GIF_SLOT:fake.GIF_SLOT + 8192] == PAGES and not kb.job and not kb.faults, "%s %s" % (kb.sent, kb.faults))
check("M1 ... and a block can be read at once: nothing is left behind", not kb.late and blocks._read_once(kb, blocks.BLOCKS["keys"], 9, quiet) == kb.blocks["keys"]
      and not kb.faults, "%s %s" % (kb.sent, kb.faults))
kb = mod.Modified(None)
kb.blind[2] = 2
check("M1 refused twice: an error, and it is not sent a third time", raises(protocol.send_pages, kb, "gif", PAGES, log=quiet) == "write_failed" and ends(kb) == 2, str(kb.sent))
kb = mod.Modified(None)
kb.blind[2] = 1
blocks.write_block(kb, "keys", KEYS, log=quiet)
check("M1 the same for a block: written, and its sum is checked on the second answer", kb.blocks["keys"] == KEYS and ends(kb) == 2 and "04 10 x9" not in kb.sent
      and not kb.faults, str(kb.sent))
kb.blind[2] = 1
check("M1 the same in the first of the two reads of a block", blocks.read_block(kb, "keys", log=quiet) == KEYS and kb.sent.count("04 10 x9") == 2 and not kb.faults, str(kb.sent))
kb.blind[2] = 1
protocol.set_time(kb, log=quiet)
check("M1 the same for the time", kb.time_off is not None and not kb.faults, str(kb.faults))


class Short(fake.FakeKeyboard):
    """Loses the last packet of a block."""

    def set_feature(self, payload):
        if self.job and self.job["packets"] == 1 and payload[0] != 0x04:
            return
        super().set_feature(payload)


kb = Short()
check("M1 a packet was lost: sending 04 02 again does not make a success of it", raises(blocks.write_block, kb, "keys", KEYS, log=quiet) in ("write_failed", "check_failed")
      and kb.blocks["keys"] != KEYS, str(kb.sent))
kb = fake.FakeKeyboard()
protocol.send_pages(kb, "gif", PAGES, log=quiet)
blocks.write_block(kb, "keys", KEYS, log=quiet)
check("M1 when all goes well, one 04 02 each, as before", ends(kb) == 2 and kb.sent == ["04 18", "04 72 x2", "04 02", "04 18", "04 11 x9", "04 02", "04 F0"], str(kb.sent))

# ---------------------------------------------------------------- M2 who is asked, and what 04 CC says
sent = {}
for version in (0x0104, 0x0120, 0x0122, 0x0999):
    kb = fake.FakeKeyboard(version=version)
    got = ff13.discover(kb, kb.info, quiet)
    sent[version] = got, kb.sent
for pid in (0x54EB, 0x024F):
    kb = fake.FakeKeyboard(pid=pid, vid=0x05AC if pid == 0x024F else 0x0DB0, clock=True)
    sent[pid] = ff13.discover(kb, kb.info, quiet), kb.sent
check("M2 V1.04, V1.20, V1.22, another firmware, a Frieren, a Womier: not one frame", len(sent) == 6 and all(v == (None, []) for v in sent.values()), str(sent))
kb = mod.Modified((5, 4))
kb.profile, kb.expired = 2, 1
base = ff13.discover(kb, kb.info, quiet)
s = base.state
check("M2 build 5.4: every field where the specification has it", (base.build, s.build, s.bits, s.profile, s.id_state, s.screen_id, s.boot_profile, s.boot_reason, s.phase, s.transaction,
      s.trial_s, s.expired, s.left, s.token, s.busy) == ("5.4", 0x00050004, 0x3F, 2, 3, b"\x7C\x89\xF0", 1, 3, 0, 0, 10, True, 0, 0, 0) and base.abilities == set(ff13.ABILITIES)
      and base.audio and kb.sent == ["04 CC", "04 CE"] and not kb.faults, "%s %s" % (s, kb.sent))
kb = mod.Modified((5, 2), 0x1F)
base = ff13.discover(kb, kb.info, quiet)
check("M2 build 5.2: a trial, no band, and 04 CE is not even sent", base.build == "5.2" and "trial" in base.abilities and base.audio is None and kb.sent == ["04 CC"], str(kb.sent))
kb = mod.Modified((6, 1), 0xFFFFFFE5)
base = ff13.discover(kb, kb.info, quiet)
check("M2 a later build with bits that mean nothing yet: those that are known are read one by one", base.abilities == {"clock", "trial", "audio"}, str(base.abilities))
got = {}
for name, build in (("clock firmware", None), ("0x63FE", "63FE")):
    kb = mod.Modified(build)
    got[name] = ff13.discover(kb, kb.info, quiet), kb.sent, kb.faults, kb.late
check("M2 the clock firmware and the 0x63FE build do not have it: seen as such, their screen is not restarted, the next block read is right",
      got == {"clock firmware": (None, ["04 CC", "04 CC", "04 18"], [], False), "0x63FE": (None, ["04 CC"], [], False)}, str(got))
kb = mod.Modified()
kb.blind[0xCC] = 1
check("M2 an 04 CC that was not looked at is sent again", ff13.discover(kb, kb.info, quiet) and kb.sent[:2] == ["04 CC"] * 2 and not kb.late and not kb.faults, str(kb.sent))
kb = mod.Modified()
kb.lost[0xCC] = 3
check("M2 no answer yet (00): asked again, never read again", ff13.discover(kb, kb.info, quiet) and kb.sent.count("04 CC") == 4 and not kb.faults, "%s %s" % (kb.sent, kb.faults))
kb.lost[0xCC] = 99
check("M2 no answer at all: said, after less than half a second", raises(ff13.ask_state, kb) == "not_idle" and kb.sent.count("04 CC") == 4 + ff13.ASKS and 2 * ff13.ASKS * protocol.CMD_DELAY < 0.5)


class Says(mod.Modified):
    """Changes some bytes of its answers."""
    change = {}

    def _command(self, p):
        r = bytearray(super()._command(p))
        for i, v in self.change.items():
            r[i] = v
        return bytes(r)


got = {}
for name, change in (("another tag", {2: 0xEE}), ("another command", {1: 0xCB}), ("no signature", {4: 0}), ("another major version", {8: 2}), ("yes and no", {10: 4}), ("a strange byte 3", {3: 7})):
    kb = Says()
    kb.change = change
    try:
        got[name] = ff13.ask_state(kb)
    except hw.HwError as e:
        got[name] = e.code
check("M2 an answer that is not quite right proves nothing", got == {"another tag": "not_idle", "another command": "not_idle", "no signature": None, "another major version": None,
      "yes and no": "failed", "a strange byte 3": None}, str(got))
times = []


class Clocked(mod.Modified):
    def sleep(self, seconds):
        times.append(seconds)
        super().sleep(seconds)

    def set_feature(self, payload):
        times.append("SET")
        super().set_feature(payload)

    def get_feature(self):
        times.append("GET")
        return super().get_feature()


ff13.discover(Clocked(), Clocked().info, quiet)
check("M2 35 ms before each request, 35 ms before its answer, one read each", times == [0.035, "SET", 0.035, "GET"] * 2, str(times))


# ---------------------------------------------------------------- M3 a wiring on trial
def bench(**kw):
    kb = mod.Modified(**kw)
    return kb, ff13.discover(kb, kb.info, quiet)


kb, base = bench()
t = ff13.Trial(base, 2, token=0x1234ABCD)
f = [t.frame(a) for a in (1, 2, 3)]
check("M3 the frames of the specification, the wiring tried in all three", [x[:2] + x[3:] for x in f] == [
    (bytes.fromhex("04CD00%02X020100CDAB3412" % a).ljust(59, b"\0") + b"GKSC") for a in (1, 2, 3)], f[0].hex(" "))
state = t.start(kb)
check("M3 tried: it comes back once the home screen is drawn, with ten seconds left", t.open and kb.profile == 2 and state.phase == 0 and state.transaction == 1
      and 9.8 < state.left_s <= 10 and state.token == 0x1234ABCD and not kb.faults, str(state))
state = t.keep(kb)
check("M3 kept", t.outcome == "kept" and not t.open and (kb.profile, kb.transaction, state.expired) == (2, 0, False) and not kb.faults)
t = ff13.Trial(base, 1)
t.start(kb)
state = t.undo(kb)
check("M3 taken back: it comes back once the wiring of before is there", t.outcome == "undone" and (kb.profile, state.phase, state.transaction) == (2, 0, 0), str(state))
check("M3 each trial has a token of its own, never zero", len({ff13.Trial(base, 1).token for _ in range(50)}) == 50 and raises(ff13.Trial, base, 1, token=-1) == "bad_request")
check("M3 the wiring already in use, a wiring that does not exist, a firmware without 04 CD", (raises(ff13.Trial(base, 2).start, kb), raises(ff13.Trial, base, 3),
      raises(ff13.Trial, bench(build=(5, 4), bits=0x23)[1], 1)) == ("trial_same", "bad_request", "no_ability"))
t, other = ff13.Trial(base, 1), ff13.Trial(base, 1)
t.start(kb)
check("M3 another trial is open: refused, and the first one goes on", raises(other.start, kb) == "occupied" and not other.open and t.look(kb).token == t.token and t.open)
other.sent = True
check("M3 the token of another trial (code 6) closes nothing", raises(other.keep, kb) == "trial_over" and other.outcome == "gone" and kb.transaction == 1, str(other.outcome))
t.undo(kb)

# the three moments of an answer that comes too late
got = []
for when in ("before the loop sees it", "while it goes back", "after"):
    kb, base = bench()
    t = ff13.Trial(base, 2)
    t.start(kb)
    if when == "before the loop sees it":                   # code 7, byte 31 still 0: the specification says that it is possible
        real = kb._state
        kb._state = lambda p, code, why=0, once=[0]: real(p, 7 if p[1] == 0xCD and not once[0] and not once.__setitem__(0, 1) else code, why)
    else:
        kb.sleep(10.1 if when == "while it goes back" else 12)
    answers = len(kb.sent)
    got.append((raises(t.keep, kb), t.outcome, len(kb.faults)))
    if when != "before the loop sees it":
        got[-1] += (kb.profile, kb.phase, kb.transaction)
check("M3 too late: said so whether the answer is 7, 4 or 5, and the wiring of before is there", got == [("trial_over", "expired", 0)] + [("trial_over", "expired", 0, 1, 0, 0)] * 2, str(got))
kb, base = bench()
t = ff13.Trial(base, 2)
t.start(kb)
kb.sleep(12)
check("M3 too late to take it back: that is no error, it is what was wanted", t.undo(kb).profile == 1 and t.outcome == "expired")
kb, base = bench()
t = ff13.Trial(base, 2)
t.start(kb)
kb.sleep(12)
t.look(kb)
check("M3 looking at it is enough to know that it is over", t.outcome == "expired" and not t.open)


# answers that do not come, or commands that are not looked at
def through(kind, action):
    """One 04 CD is not looked at, or is done without an answer."""
    kb, base = bench()
    t = ff13.Trial(base, 2)
    if action != "start":
        t.start(kb)
    getattr(kb, kind)[0xCD] = 1
    try:
        getattr(t, action)(kb)
        return t.outcome, kb.profile, kb.transaction, kb.faults, kb.late
    except hw.HwError as e:
        return e.code, str(e)


want = {"start": (None, 2, 1, [], False), "keep": ("kept", 2, 0, [], False), "undo": ("undone", 1, 0, [], False)}
got = {(k, a): through(k, a) for k in ("blind", "lost") for a in want}
check("M3 a command that was not looked at, or whose answer was lost: the trial goes on as if nothing had happened", all(got[k, a] == want[a] for k, a in got), str(got))


# why it can be occupied
def occupied(mask, seconds=None, action="start"):
    """TEST or CONFIRM while this mask lasts. (what came out, seconds spent, 04 CD sent)"""
    kb, base = bench()
    t = ff13.Trial(base, 2)
    if action != "start":
        t.start(kb)
    began, n = kb.ticks, len(kb.sent)
    kb.busy = lambda k: mask if seconds is None or k.ticks - began < seconds * 2000 else 0
    code = raises(getattr(t, action), kb)
    return code or t.outcome or "open", round((kb.ticks - began) / 2000, 2), kb.sent[n:].count("04 CD"), t.open


got = {m: occupied(m, 0.3) for m in (0x02, 0x04, 0x08, 0x0E, 0x10, 0x20, 0x100, 0x200, 0x33E)}
check("M3 occupied for a moment, whatever the reason: tried again every 50 ms in the same exchange", all(v[0] == "open" and v[2] in (3, 4) for v in got.values()), str(got))
got = {m: occupied(m) for m in (0x02, 0x0E, 0x20)}
check("M3 ... and given up after 3 s", all(v[0] == "occupied" and 3.0 <= v[1] < 3.3 and not v[3] for v in got.values()), str(got))
got = {m: occupied(m) for m in (0x100, 0x102, 0x33E)}
check("M3 a mode that lasts more than 3 s: the keyboard has to be restarted", all(v[0] == "needs_restart" and 3.0 < v[1] < 3.3 for v in got.values()), str(got))
check("M3 ... but not when the screen only sleeps", occupied(0x200)[0] == "screen_away", str(occupied(0x200)))
got = {m: occupied(m) for m in (0x00010000, 0x00020000, 0x01000000, 0x0103033E)}
check("M3 what lasts until a restart: said at once, one try", all(v[0] == "needs_restart" and v[2] == 1 and v[1] <= 0.12 and not v[3] for v in got.values()), str(got))
kept = occupied(0x02, 0.2, "keep")
check("M3 the bus is busy at the moment of keeping it: tried again too", kept[0] == "kept" and kept[2] > 1, str(kept))
kb, base = bench()
first, second = ff13.Trial(base, 2), ff13.Trial(base, 2)
first.start(kb)
kb.sleep(10.05)
second.start(kb)
check("M3 while a wiring is being changed (bit 0): followed with 04 CC, then tried", second.open and kb.profile == 2 and kb.token == second.token and not kb.faults, str(kb.sent[-9:]))
kb, base = bench()
t = ff13.Trial(base, 2)
odd, codes = kb._cd, {}
for code in (1, 2, 3, 6):
    kb._cd = lambda p, code=code: kb._state(p, code)
    codes[code] = raises(t.start, kb), t.open
check("M3 the other codes: an error, and no trial", codes == {c: ("failed", False) for c in (1, 2, 3, 6)}, str(codes))


# ---------------------------------------------------------------- M4 the band: frames, and what may be asked
def spec(mic, level, muted, ttl, pin, dim):
    """The table of the specification, line by line."""
    timed = 500 <= ttl <= 15000
    if ttl and not timed or muted and level is None:
        return False
    if level is None:
        return bool(mic) and (ttl == 0 or timed and not pin) or not mic and not ttl and not pin and not dim
    return 0 <= level <= 100 and timed and (bool(mic) or not pin)


wrong, n = [], 0
for mic in (0, 1, 2):
    for level in (None, 0, 50, 100, 101, 255):
        for muted in (False, True):
            for ttl in (0, 1, 499, 500, 2000, 15000, 15001, 65535):
                for pin in (False, True):
                    for dim in (0, 1, 3):
                        n += 1
                        what = dict(mic=mic, level=level, muted=muted, ttl_ms=ttl, pin=pin, dim=dim)
                        good = raises(ff13.band, **what) is None
                        if good != spec(mic, level, muted, ttl, pin, dim):
                            wrong.append(what)
                        if good:                            # and the fake keyboard, written apart, takes it
                            r = mod.Modified()._ce(ff13.Audio.frame(1, 1, *ff13.band(**what)))
                            if r[10] or r[33] != (0xFF if level is None else level):
                                wrong.append(("fake", what, r[10]))
check("M4 %d requests: those of the table of the specification are built, all the others are refused before anything is sent" % n, n > 1500 and not wrong, str(wrong[:4]))
bad = [w for w in ({"mic": 3}, {"mic": True}, {"mic": -1}, {"level": 5.0, "ttl_ms": 500}, {"level": True, "ttl_ms": 500}, {"mic": 1, "dim": 4}, {"mic": 1, "ttl_ms": "500"}, {"mic": 1, "ttl_ms": False})
       if raises(ff13.band, **w) != "bad_request"]
check("M4 a value of another kind is refused as well", not bad, str(bad))
f = ff13.Audio.frame(1, 0x12345678, *ff13.band(mic=2, level=50, ttl_ms=2000, pin=True))
want = bytearray(bytes.fromhex("04CE2A0001030100785634120232000 0D007".replace(" ", "")).ljust(60, b"\0") + b"GKSC")
want[2] = f[2]
check("M4 the frame of the specification, byte for byte", f == bytes(want), f.hex(" "))
f = [ff13.Audio.frame(2, 7), ff13.Audio.frame(3)]
check("M4 CLEAR and STATUS: zeros from 12 to 59, even in 13, and no number for STATUS", all(not any(x[12:60]) and x[60:] == b"GKSC" and len(x) == 64 and x[5] == 0 for x in f)
      and f[0][8] == 7 and not any(f[1][8:12]))
r = bytearray(64)
r[0:12], r[12:20] = bytes.fromhex("04CE2A01474B354101010001"), bytes.fromhex("040005003F000000")
r[20:40] = bytes.fromhex("01010101785634 12A00F0000 02320003D0070100".replace(" ", ""))
struct.pack_into("<III", r, 40, 0, 0x1BDA, 0x1BDB)
s = ff13._audio_state(bytes(r))
check("M4 the answer of the specification, field by field", (s.active, s.seen, s.effect, s.pending_draw, s.last_seq, s.rem_ticks, s.mic, s.level, s.muted, s.flags, s.ttl_ms, s.mode, s.sleep,
      s.busy_mask, s.changed_at, s.now, s.build) == (True, True, 1, True, 0x12345678, 4000, 2, 50, False, 3, 2000, 1, False, 0, 0x1BDA, 0x1BDB, 0x00050004), str(s))

# ---------------------------------------------------------------- M5 the band: numbers, refusals
kb, base = bench()
a = base.audio
check("M5 nothing was ever shown: the first number is 1", a.seq == 1 and a.state.seen is False)
s = a.update(kb, mic=1, ttl_ms=15000)
check("M5 a microphone is shown", (s.active, s.mic, s.effect, kb.seq, a.seq) == (True, 1, 1, 1, 2), str(s))
kb.seen, kb.seq = 1, 0xFFFFFFFE
again = ff13.discover(kb, kb.info, quiet).audio
check("M5 the panel was closed meanwhile: it goes on from the number the keyboard has", again.seq == 0xFFFFFFFF)
numbers = [(again.update(kb, level=v, ttl_ms=1000).last_seq, kb.level) for v in (10, 20, 30)]
check("M5 FFFFFFFF, then 00000000, then 1", numbers == [(0xFFFFFFFF, 10), (0, 20), (1, 30)] and again.seq == 2, str(numbers))
n = len(kb.sent)
kb.blind[0xCE] = 1
s = again.update(kb, level=40, ttl_ms=1000)
check("M5 FF without a signature: the same one once more, with the same number", (s.last_seq, s.effect, kb.level, len(kb.sent) - n) == (2, 1, 40, 3) and not kb.late and not kb.faults, str(kb.sent[n:]))
kb.lost[0xCE] = 1
s = again.update(kb, level=50, ttl_ms=1000)
check("M5 it was done and the answer was lost: asked again, understood, and the number is used once", (s.last_seq, s.effect, kb.level, again.seq) == (3, 2, 50, 4), str(s))
kb.seq = 90
s = again.update(kb, level=60, ttl_ms=1000)
check("M5 another program went further: its number is taken over, and the change goes through", (s.last_seq, kb.level, again.seq) == (91, 60, 92), str(s))
kb.seq = 92
s = again.update(kb, level=70, ttl_ms=1000)
check("M5 ... even when it used the very number that was next", (s.last_seq, kb.level) == (93, 70), str(s))
s = again.clear(kb)
check("M5 cleared, and once more without a band", not s.active and not again.clear(kb).active and kb.mic == 0 and not kb.faults)


def meets(mask, times=None):
    kb, base = bench()
    left, n, t0 = [times], len(kb.sent), kb.ticks

    def why(k):
        if left[0] is not None:
            left[0] -= 1
            return mask if left[0] >= 0 else 0
        return mask
    kb.busy = why
    code = raises(base.audio.update, kb, mic=1, ttl_ms=9000)
    return code, kb.sent[n:].count("04 CE"), base.audio.seq, kb.seq, (kb.ticks - t0) / 2000


got = {m: meets(m, 2) for m in (0x02, 0x04, 0x08, 0x0E)}
check("M5 the clock is being drawn: a few tries, 10 ms further each, and the number is not lost", all(v[:4] == (None, 3, 2, 1) and v[4] < 0.35 for v in got.values()), str(got))
got = {m: meets(m) for m in (0x0E, 0x01, 0x20, 0x00030000, 0x100, 0x200, 0x302, 0x01000100)}
check("M5 it does not end: given up, never for long, and nothing is used up", {m: v[:4] for m, v in got.items()} == {
    0x0E: ("occupied", 5, 1, 0), 0x01: ("occupied", 1, 1, 0), 0x20: ("occupied", 1, 1, 0), 0x00030000: ("occupied", 1, 1, 0), 0x100: ("screen_away", 1, 1, 0),
    0x200: ("screen_away", 1, 1, 0), 0x302: ("screen_away", 1, 1, 0), 0x01000100: ("screen_away", 1, 1, 0)}, str(got))
kb, base = bench()
kb.mode, real, now = 14, time.monotonic, [1000.0]
ff13.time.monotonic = lambda: now[0]
try:
    got = [raises(base.audio.update, kb, mic=1)]
    now[0] += 2.9
    got.append(raises(base.audio.update, kb, mic=1))
    now[0] += 0.2
    got.append(raises(base.audio.update, kb, mic=1))
    kb.mode = 1
    got.append(raises(base.audio.update, kb, mic=1))
    kb.mode = 14
    got.append(raises(base.audio.update, kb, mic=1))
finally:
    ff13.time.monotonic = real
check("M5 the screen of a write that was given up: away at first, then, after 3 s, the keyboard has to be restarted", got == ["screen_away", "screen_away", "needs_restart", None, "screen_away"], str(got))
kb, base = bench()
kb.seen, kb.seq, kb.busy = 1, 41, 0x100
check("M5 a menu is open when the keyboard arrives: the number is read all the same", ff13.discover(kb, kb.info, quiet).audio.seq == 42)
kb.busy = 0x100
raises(base.audio.update, kb, mic=1)
check("M5 after a refusal, the next block read is right", blocks._read_once(kb, blocks.BLOCKS["keys"], 9, quiet) == kb.blocks["keys"] and not kb.faults, str(kb.faults))


# ---------------------------------------------------------------- M6 the session: which keyboard, which number
class Rig:
    """A session on a fake cable. hidapi: through the real USB code, on a fake hidapi."""

    def __init__(self, *kbs, hidapi=False, thread=False):
        self.lines = []
        if hidapi:
            self.usb = sys.modules["hid"] = fake.fake_hid.FakeHid()
            for kb in kbs:
                self.usb.plug(kb)
            backend = fake.RealBackend()
            usb = self.usb

            class Transport(hw.HidTransport):
                def sleep(self, seconds):
                    for s in list(usb.stays.values()):
                        s.keyboard.sleep(seconds)
            backend.open = Transport
        else:
            self.usb = backend = fake.FakeUsb(*kbs)
        self.s = core.Session(backend, self.lines.append)
        self.s.START_S, self.s.wait = 0.0, fake.no_wait
        self.usb.panel = self
        self.job = None
        self.s.look()
        if thread:
            self.s.start()

    def arrive(self):
        self.s.look()
        self.s.catch_up()
        return self


kb = mod.Modified()
kb.seen, kb.seq = 1, 0xFFFFFFFF
r = Rig(kb)
check("M6 nothing is known, and nothing was sent, before the keyboard is asked", r.s.base is None and r.s.waiting("base") and not kb.sent and raises(r.s.live, quiet) == "occupied")
r.arrive()
check("M6 asked when it arrives: what it can do, and the number after FFFFFFFF", r.s.base and r.s.base.build == "5.4" and r.s.base.audio.seq == 0 and kb.sent == ["04 CC", "04 CE"]
      and any("build 5.4" in x for x in r.lines), str(r.lines))
base = r.s.base
r.arrive()
check("M6 once, not at every look", r.s.base is base and len(kb.sent) == 2)
r.usb.plug()
check("M6 unplugged: forgotten at once, before anybody looks", r.s.base is None and raises(r.s.live, quiet) == "no_ability", str(raises(r.s.live, quiet)))
two = mod.Modified((5, 2), 0x1F)
r.usb.plug(two)
r.arrive()
check("M6 another one, that can do less: it is not taken for the first", r.s.base.build == "5.2" and r.s.base.audio is None and two.sent == ["04 CC"])
stock = {}
for version in (0x0104, 0x0120, 0x0122):
    kb = fake.FakeKeyboard(version=version)
    r = Rig(kb).arrive()
    r.s.run(lambda t: blocks.read_block(t, "keys", log=quiet))
    task = core.Task("gif", [("gif", 2)])
    r.s.begin(task, r.s.link.plug)
    r.s.send_gif(task, PAGES)
    task.state = "done"
    stock[version] = (only(kb, "04 CC", "04 CD", "04 CE", "04 CB"), raises(r.s.live, quiet), raises(r.s.try_wiring, 2), len(kb.sent) > 5)
check("M6 a GK600 as MSI sells it: neither its arrival, nor a GIF, nor a live frame, nor a trial sends it one of these commands",
      stock == {v: ([], "no_ability", "no_ability", True) for v in stock} and len(stock) == 3, str(stock))
kb = mod.Modified(None)
r = Rig(kb).arrive()
check("M6 the clock firmware: asked once, no base, no pause afterwards, and the next block read is right", r.s.base is None and not r.s.waiting("base") and r.s.retry_after == 0.0
      and r.s.run(lambda t: blocks._read_once(t, blocks.BLOCKS["keys"], 9, quiet)) == kb.blocks["keys"] and not kb.faults, "%s %s" % (kb.sent, kb.faults))
kb = mod.Modified()
kb.lost[0xCC] = 99
r = Rig(kb).arrive()
check("M6 no answer when it arrives: asked again later", r.s.base is None and r.s._errands[0].tries == 1 and r.s._errands[0].at is not None)


# ---------------------------------------------------------------- M7 live frames: the keyboard stays open
def mic(t, base):
    return base.audio.update(t, mic=1, ttl_ms=15000)


asked = [0]
real = hw.usb.other_programs_running
hw.usb.other_programs_running = lambda: asked.__setitem__(0, asked[0] + 1) or []
kb = mod.Modified()
r = Rig(kb, hidapi=True).arrive()
opened, programs = r.usb.opened, asked[0]
for v in range(60):
    r.s.live(lambda t, base, v=v: base.audio.update(t, mic=1, level=v, ttl_ms=2000, pin=True))
check("M7 sixty frames in a row, through the real USB code: the keyboard is opened once, the other programs of the PC are looked for once",
      (r.usb.opened - opened, asked[0] - programs) == (2, 1) and (kb.level, kb.seq) == (59, 60) and not kb.faults, "%s %s %s" % (r.usb.opened - opened, asked[0] - programs, kb.faults))
handles = len(r.usb.handles)
r.s.run(lambda t: blocks.read_block(t, "settings", log=quiet))
check("M7 another exchange closes it first", handles == 3 and r.s._kept is None and len(r.usb.handles) == 1 and not kb.faults, "%s %s" % (handles, len(r.usb.handles)))
r.s.live(mic)
early = r.s.catch_up()
r.s._kept.at -= r.s.KEEP_S
r.s.catch_up()
check("M7 without a frame for ten seconds, it is closed; the session's thread knows when to come", 9 < early <= r.s.KEEP_S and r.s._kept is None and len(r.usb.handles) == 1, str(early))
r.s.live(mic)
r.usb.unplug()
check("M7 unplugged: closed by itself, and nothing is sent any more", until(lambda: r.s._kept is None and not r.usb.handles) and r.s.base is None and raises(r.s.live, mic) == "no_ability", str(r.usb.handles))
twin = mod.Modified()
r.usb.plug(twin)
r.arrive()
r.s.live(mic)
other = mod.Modified()
r.usb.swap(other)
until(lambda: r.s.base is None)
code = raises(r.s.live, mic)
r.arrive()
r.s.live(mic)
check("M7 an identical one in the same port: it is asked first, and its band is its own", code in ("occupied", "no_ability") and other.seq == 1 and other.sent[:2] == ["04 CC", "04 CE"] and twin.seq == 1, "%s %s" % (code, other.sent))
n = len(other.sent)
other.busy = 0x100
code = raises(r.s.live, mic)
check("M7 a refusal is no failure: the keyboard stays open, and the next frame does not wait", code == "screen_away" and r.s._kept and r.s.retry_after <= time.monotonic(), str(code))
other.busy = None
r.s.live(mic)
code = raises(r.s.live, lambda t, base: (r.usb.fail(), mic(t, base)))
rest = r.s.retry_after - time.monotonic()
check("M7 the cable failed in the middle of a frame: closed, and the keyboard gets its rest", code == "lost" and r.s._kept is None and 2 < rest <= 2.5, "%s %s" % (code, rest))
r.s.close()
until(lambda: not r.usb.handles)
hw.usb.other_programs_running = real
check("M7 closing the session leaves nothing open", not r.usb.handles and not [t for t in threading.enumerate() if t.name == "gk600-watch"], str(r.usb.handles))

kb = mod.Modified()
r = Rig(kb, thread=True)
until(lambda: r.s.base)
r.s.KEEP_S = 0.2
r.s.live(mic)
check("M7 the session's own thread closes it", r.s._kept and until(lambda: r.s._kept is None, 3))
r.s.KEEP_S, stop, order, log = 10.0, threading.Event(), [], []


def burst():
    while not stop.is_set():
        r.s.live(lambda t, base: (time.sleep(0.004), order.append("live"), mic(t, base)))


worker = threading.Thread(target=burst)
worker.start()
until(lambda: len(order) > 5)
for _ in range(10):
    n = len(order)
    r.s.run(lambda t: order.append("run"))
    log.append(order[n:].index("run"))
stop.set()
worker.join()
r.s.lock.acquire()
worker = threading.Thread(target=r.s.run, args=(quiet,))
worker.start()
first = until(r.s._next.locked)                               # whoever comes after it waits there, not for the lock: a lock may go
r.s.lock.release()                                            # to the last one who asked
worker.join()
check("M7 each in his turn", first and not r.s._next.locked() and not r.s.lock.locked())
check("M7 a burst never keeps the others waiting: they come after one frame, two at most", max(log) <= 2, str(log))
r.s.close()

# ---------------------------------------------------------------- M8 the long writes, and the trials
kb = mod.Modified()
r = Rig(kb).arrive()


def task_of(kind="gif"):
    return core.Task(kind, [("gif", 2)] if kind == "gif" else ["restart", "check", ("screen", 2)])


def write(rig, kind="gif", pages=PAGES):
    task = rig.job = task_of(kind)
    rig.s.locks.accepted = {"key": hw.devices.device_key(kb.info), "level": "risk"}
    rig.s.begin(task, rig.s.link.plug)
    task.run(lambda job: (rig.s.send_gif if kind == "gif" else rig.s.send_screen)(job, pages), rig.lines.append)
    return task


class Phase:
    """What FakeUsb looks at to switch the keyboard off and on."""


core.Task.phase = property(lambda self: "cycle_off" if self.current and self.current.wait == "off" and self.active else None)
r.s.live(lambda t, base: base.audio.update(t, mic=2))
n, seq = len(kb.sent), kb.seq
task = write(r)
check("M8 a GIF over a band: it is cleared first, in the same exchange, then the pages come", task.state == "done" and kb.sent[n:] == ["04 CE", "04 18", "04 72 x2", "04 02"] and not kb.over_a_band
      and kb.seq == seq + 1 and r.s.base.audio.seq == seq + 2 and not kb.faults, "%s %s %s" % (task.detail, kb.sent[n:], kb.faults))
r.s.live(lambda t, base: base.audio.update(t, mic=2))
n = len(kb.sent)
task = write(r, "screen")
check("M8 a write of the screen: the keyboard was restarted, so it is asked again, cleared, then written", task.state == "done" and kb.sent[n:] == ["04 18", "04 CC", "04 CE", "04 CE", "04 18", "04 38 x2", "04 02"]
      and not kb.over_a_band and not kb.faults, "%s %s %s" % (task.detail, kb.sent[n:], kb.faults))
r.arrive()
kb.busy = 0x100
n = len(kb.sent)
task = write(r)
check("M8 the band cannot be cleared: the write goes on, build 5.4 allows it", task.state == "done" and "04 72 x2" in kb.sent[n:], task.detail)
kb.busy = None
seen, page = [], kb.write_page
kb.write_page = lambda p: (seen.append((raises(r.s.live, mic), raises(r.s.try_wiring, 2), raises(r.s.run, quiet))), page(p))
write(r)
kb.write_page = page
check("M8 while pages are written, neither a live frame nor a trial gets through", seen == [("busy", "busy", "busy")] * 2 and not kb.faults, str(seen))
r.s.live(mic)
task = task_of()
r.s.begin(task, r.s.link.plug)
check("M8 as soon as a write begins, the keyboard that was left open is closed", r.s._kept is None and raises(r.s.live, mic) == "busy")
task.state = "done"
kb = mod.Modified(None)
r = Rig(kb).arrive()
n = len(kb.sent)
write(r)
write(r, "screen")
check("M8 the clock firmware: a write sends exactly what it sent before", kb.sent[n:] == ["04 18", "04 72 x2", "04 02", "04 18", "04 18", "04 38 x2", "04 02"], str(kb.sent[n:]))
kb = mod.Modified()
r = Rig(kb)
kb.mic = 1                                                  # a panel that was closed left a band, and this one starts with a GIF
write(r)
check("M8 a keyboard that was not asked yet: asked before the pages", kb.sent == ["04 CC", "04 CE", "04 CE", "04 18", "04 72 x2", "04 02"] and not kb.over_a_band, str(kb.sent))

kb = mod.Modified()
r = Rig(kb).arrive()
state = r.s.try_wiring(2)
n = len(kb.sent)
got = [raises(r.s.begin, task_of(), r.s.link.plug), raises(r.s.live, mic), raises(r.s.try_wiring, 1), raises(r.s.begin, task_of("screen"))]
check("M8 a wiring is on trial: no write can begin, no live frame, no other trial, and only 04 CC was sent", state.left_s > 9.8 and got == ["trial_open"] * 4 and set(kb.sent[n:]) == {"04 CC"}
      and not r.s.busy and not kb.faults, "%s %s" % (got, kb.sent[n:]))
r.s.end_trial(keep=True)
check("M8 kept: a write can begin", kb.profile == 2 and raises(r.s.begin, task_of(), r.s.link.plug) is None)
r.s.task = None
r.s.try_wiring(1)
kb.sleep(12)
check("M8 nobody answered, the keyboard went back by itself: the next write finds it out", raises(r.s.begin, task_of()) is None and kb.profile == 2 and r.s._trial is None)
r.s.task = None
r.s.try_wiring(1)
kb.sleep(12)
check("M8 ... and so does the next live frame", raises(r.s.live, mic) is None and r.s._trial is None and kb.mic == 1 and not kb.faults, str(kb.faults))
r.s.try_wiring(1)
kb.sleep(12)
got = raises(r.s.end_trial, True), raises(r.s.end_trial, False)
check("M8 kept too late: said so, without a pause of 2.5 s", got == ("trial_over", "trial_over") and r.s.retry_after <= time.monotonic() and r.s._trial is None, str(got))
r.s.try_wiring(1)
new = Rig(kb).arrive()                                      # the panel was closed and opened again within the ten seconds
got = raises(new.s.begin, task_of())
kb.sleep(12)
check("M8 a trial left by a panel that was closed counts as well, until it is over", got == "trial_open" and raises(new.s.begin, task_of()) is None, str(got))
r.usb.plug(mod.Modified())
r.arrive()
check("M8 the keyboard left during its trial: nothing of it holds for the next one", r.s._trial is None and raises(r.s.begin, task_of()) is None and raises(r.s.end_trial, True) == "trial_over")
r.s.task = None
kb = mod.Modified()
r = Rig(kb).arrive()
r.s.lock.acquire()                                          # an exchange is going on: a trial, then a write, are asked for meanwhile
codes, job = [], task_of()
worker = threading.Thread(target=lambda: codes.append(raises(r.s.try_wiring, 2)))
worker.start()
until(r.s._next.locked)
began = raises(r.s.begin, job)
r.s.lock.release()
worker.join()
check("M8 a write and a trial at the same moment: one of them, never both", (began, codes, kb.transaction) == (None, ["busy"], 0), "%s %s" % (began, codes))
r.s.task = None
kb.busy = 0x00020000
got = raises(r.s.try_wiring, 2), r.s._trial
check("M8 a trial that was refused is not one", got == ("needs_restart", None) and raises(r.s.begin, task_of()) is None, str(got))

# ---------------------------------------------------------------- M9 the rules
source = open(os.path.join(HERE, "..", "..", "gk600", "hw", "ff13.py"), encoding="utf-8").read()
check("M9 one place reads an answer, right after its request", source.count("get_feature()") == 1 and source.count("set_feature(") == 1)
check("M9 04 CF and 04 C7 to 04 CA are not known to it", not [x for x in ("0xCF", "0xC7", "0xC8", "0xC9", "0xCA") if x in source])
check("M9 what was refused properly has a code of its own", hw.ANSWERED <= set(hw.CODES) and "trial_open" in core.CODES)

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
