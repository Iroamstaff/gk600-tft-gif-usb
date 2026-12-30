"""fake_ff13.py - the fake keyboard with a modified firmware: 04 CC, 04 CD and 04 CE as the specifications of builds 5.2 and 5.4
describe them, written from their text. No hardware, no firmware image.

It has a time of its own: `ticks`, half milliseconds, which go by when the panel sleeps. It is as strict as the real one about
the way it is asked, and adds what was seen of it in emulation:

    blind = {0xCE: 1}    the next 04 CE is not looked at: FF, no signature, nothing done
    lost = {0xCE: 1}     the next 04 CE is done, but its answer is not there yet: 00
    late                 an FF that was read, or a second read of the same answer, leaves an answer owed: the next block read
                         comes one packet late. 2 s without a command, or a command whose answer is not read, end that
    away(0x100)          a menu or a GIF is on the screen, 0x200: it sleeps. The band is gone, even once it is back: away(None)"""

import struct

import fake_keyboard as fake

M32 = 0xFFFFFFFF
PHASES = (40, 40, 300, 300, 400)             # how long each step of a change of wiring lasts, in ticks
TRIAL = 20000


class Modified(fake.FakeKeyboard):
    """build: None for the clock firmware alone, "63FE", or (major, minor) with its abilities in bits."""

    def __init__(self, build=(5, 4), bits=0x3F, **kw):
        self.build, self.bits, self.ticks = build, bits, 0
        self.blind, self.lost, self.busy, self.late = {}, {}, None, False
        super().__init__(clock=True, **kw)

    def restart(self):
        super().restart()
        self.profile = self.boot_profile = 1
        self.phase_at, self.target, self.previous, self.transaction, self.expired, self.token, self.trial_at = None, 0, 0, 0, 0, 0, 0
        self.seen, self.seq, self.changed_at, self.mode = 0, 0, 0, 1
        self.late, self.read, self.quiet, self.through = False, True, 0.0, False
        self.over_a_band = []                # the writes opened while a band was on the screen
        self._no_band()

    def _no_band(self):
        self.mic, self.level, self.muted, self.flags, self.ttl = 0, 0xFF, 0, 0, 0

    # ------------------------------------------------------------ time
    def sleep(self, seconds):
        self.ticks += round(seconds * 2000)
        self.quiet += seconds
        if self.quiet >= 2.0:
            self.late = False
        self._go_on()

    def _go_on(self):
        if self.phase_at is not None and self.ticks - self.phase_at >= sum(PHASES):
            self.phase_at = None
            if self.transaction == 1:
                self.trial_at = self.ticks
            else:
                self.transaction = self.token = self.previous = 0
        if self.transaction == 1 and self.phase_at is None and self.ticks - self.trial_at >= TRIAL:
            self.expired = 1
            self._back()
        if self.ttl and self.ticks - self.changed_at >= 2 * self.ttl:
            if self.flags & 1:
                self.level, self.muted, self.ttl, self.flags = 0xFF, 0, 0, self.flags & ~2
            else:
                self._no_band()

    def _back(self):
        self.profile, self.transaction, self.phase_at = self.previous, 2, self.ticks

    def away(self, why):
        self.busy = why
        self._no_band()

    @property
    def phase(self):
        if self.phase_at is None:
            return 0
        gone = self.ticks - self.phase_at
        return next((i + 1 for i in range(5) if gone < sum(PHASES[:i + 1])), 5)

    # ------------------------------------------------------------ one answer for each command
    def set_feature(self, payload):
        data, self.quiet = bool(self.job and self.job["packets"]), 0.0
        super().set_feature(payload)
        if data:
            return
        self.read, self.through = False, False
        if self.late and self.reply[3] == 0x01:
            self.late, self.through = False, True
            if self.queue:                       # the first packet comes instead of the answer
                self.reply = None

    def get_feature(self):
        if self.queue and self.reply is None:
            r = super().get_feature()
            if not self.queue and self.through:
                self.queue = [b"\xFF" * 64]
            return r
        if self.read:
            self.faults.append("the same answer read twice")
            self.late = True
            return bytes(64)
        self.read = True
        if self.reply[3] == 0xFF or self.through:
            self.late = True
        return super().get_feature()

    def _command(self, p):
        op = p[1]
        if self.blind.get(op):
            self.blind[op] -= 1
            self.sent.append("04 %02X" % op)
            return bytes([4, op, p[2], 0xFF]) + bytes(60)
        r = {0xCC: self._cc, 0xCD: self._cd, 0xCE: self._ce}[op](p) if op in (0xCC, 0xCD, 0xCE) else super()._command(p)
        if op in (0xCC, 0xCD, 0xCE):
            self.sent.append("04 %02X" % op)
        if self.lost.get(op):
            self.lost[op] -= 1
            return r[:3] + b"\0" + r[4:]
        return bytes(r)

    def _pages(self, what, at, n, end):
        if self.transaction or self.phase:
            self.faults.append("%s while a wiring is being tried" % what)
            return False
        if self.mic or self.level != 0xFF:
            self.over_a_band.append(what)
        ok = super()._pages(what, at, n, end)
        if ok is not False:
            self.mode = 14
            self._no_band()
        return ok

    def _op_02(self, p, n, r):
        ok = super()._op_02(p, n, r)
        self.mode = 1 if ok is not False and self.mode == 14 else self.mode
        return ok

    def _why(self):
        return self.busy(self) if callable(self.busy) else self.busy or 0

    def _signed(self, p, code):
        r = bytearray(p[:3] + bytes([0xFF if code else 1]) + b"GK5A" + bytes([1, 1, code, 0]) + bytes(52))
        struct.pack_into("<HHI", r, 12, self.build[1], self.build[0], self.bits)
        return r

    def _known(self, op):
        return isinstance(self.build, tuple) and (op == 0xCC or self.bits & {0xCD: 4, 0xCE: 32}[op])

    # ------------------------------------------------------------ 04 CC and 04 CD
    def _cc(self, p):
        if self.build == "63FE":
            if any(p[4:]):
                self.faults.append("04 CC restarted the screen of the 0x63FE build")
            return p[:3] + bytes.fromhex("01010103003e44f800007c89f0") + bytes(48)
        if not self._known(0xCC):
            return p[:3] + b"\xFF" + bytes(60)
        if self.job and "pages" in self.job:
            return p[:3] + bytes(61)
        return self._state(p, 1 if any(p[3:]) else 0)

    def _state(self, p, code, why=0):
        r = self._signed(p, code)
        r[11] = p[4] if p[1] == 0xCD else 0
        left = max(0, TRIAL - (self.ticks - self.trial_at)) if self.transaction == 1 and not self.phase else 0
        r[20:32] = bytes([self.profile, 3, 0x7C, 0x89, 0xF0, self.boot_profile, 3, self.previous, self.phase, self.transaction, 10, self.expired])
        struct.pack_into("<III", r, 32, left, self.token, why)
        return r

    def _cd(self, p):
        if not self._known(0xCD):
            return p[:3] + b"\xFF" + bytes(60)
        action, target, token = p[4], p[5], struct.unpack_from("<I", p, 8)[0]
        if p[3] or p[6] != 1 or p[7] or any(p[12:60]) or p[60:] != b"GKSC":
            return self._state(p, 1)
        why = (1 if self.phase else 0) | (self._why() if action == 1 else self._why() & 2)
        code = (2 if action not in (1, 2, 3) else 3 if target not in (1, 2) else 6 if not token else 4 if why else
                (5 if self.transaction or target == self.profile else 0) if action == 1 else
                5 if self.transaction != 1 or target != self.profile else 6 if token != self.token else 0)
        if code == 0 and action == 1:
            self.previous, self.profile, self.token, self.transaction, self.expired, self.phase_at = self.profile, target, token, 1, 0, self.ticks
            self._no_band()
        elif code == 0 and action == 2:
            self.transaction = self.token = self.previous = 0
        elif code == 0:
            self._back()
        return self._state(p, code, why if code == 4 else 0)

    # ------------------------------------------------------------ 04 CE
    def _ce(self, p):
        if not self._known(0xCE):
            return p[:3] + b"\xFF" + bytes(60)
        action, flags, seq, (mic, level, muted) = p[4], p[5], struct.unpack_from("<I", p, 8)[0], p[12:15]
        ttl, writing = p[16] | p[17] << 8, bool(self.job and "pages" in self.job)
        why = 0x110 if writing else (1 if self.phase or self.transaction else 0) | (0x100 if self.mode == 14 else 0) | self._why()
        effect, code = 0, 0
        if p[3] or p[6] != 1 or p[7] or p[15] or any(p[18:60]) or p[60:] != b"GKSC":
            code = 1
        elif action not in (1, 2, 3):
            code = 2
        elif action != 1:
            code = 1 if flags or any(p[12:60]) or action == 3 and seq else 0
        else:
            timed = 500 <= ttl <= 15000
            row = {(0xFF, 0): mic and (ttl == 0 or timed and not flags & 1) or not mic and not flags and not ttl,
                   (0, 2): timed and (mic or not flags & 1)}.get((0xFF if level == 0xFF else 0, flags & 2))
            code = 0 if row and not flags & 0xF0 and mic < 3 and muted < 2 and (level <= 100 or level == 0xFF) and (flags & 2 or not muted) else 1
        code = code or (4 if why else 0)
        if not code and action != 3:
            if self.seen and not 1 <= (seq - self.seq) & M32 <= 0x7FFFFFFF:
                effect = 2
            else:
                effect, self.seen, self.seq, self.changed_at = 1, 1, seq, self.ticks
                self._no_band()
                if action == 1:
                    self.mic, self.level, self.muted, self.flags, self.ttl = mic, level, muted, flags, ttl
        r = self._signed(p, code)
        shown = bool(self.mic or self.level != 0xFF)
        r[11], r[20:24] = action, bytes([shown, self.seen, effect, effect == 1])
        struct.pack_into("<II", r, 24, self.seq, max(0, 2 * self.ttl - (self.ticks - self.changed_at)) if self.ttl else 0)
        r[32:36] = bytes([self.mic, self.level, self.muted, self.flags if shown else 0])
        struct.pack_into("<HBBIII", r, 36, self.ttl, self.mode, 1 if why & 0x200 else 0, why if code == 4 else 0, self.changed_at, self.ticks & M32)
        return r
