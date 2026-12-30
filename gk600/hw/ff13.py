# SPDX-License-Identifier: MIT
"""ff13.py - what only the modified firmware knows (protocol 1.1, builds 5.2 and 5.4). No other keyboard gets these commands.

    04 CC    what this firmware can do, and what its screen is doing. Read only.
    04 CD    another wiring of the screen, tried for ten seconds, then kept or taken back
    04 CE    a band over the home screen or the clock: the microphone, the volume. In RAM: no flash is worn

One frame of 64 bytes each way, no 04 18 before and no 04 02 after. Byte 3 of the reply is 00 as long as the keyboard has not
looked at the request, then 01 or FF; a reply it built itself holds "GK5A". Two rules come from the firmware it is made from:

  - one GET_FEATURE for each SET_FEATURE, whatever it gave. A second one, even after a 00, shifts the next block read by one
    packet. So a request without an answer is asked again, it is never read again;
  - FF without "GK5A" means that the request was not looked at: the same one is sent again, with the same number.

Nothing here opens the keyboard. A `Base` belongs to one keyboard, from the moment it arrives until it leaves: see core/session.py."""

import collections
import os
import struct
import time

from . import devices
from .errors import ANSWERED, HwError
from .protocol import CMD_DELAY, OPEN, PACKET, settle

STATE, TRIAL, AUDIO = 0xCC, 0xCD, 0xCE
MAJOR = 1
SIGNED, ORDER = b"GK5A", b"GKSC"             # in the replies; at the end of the requests of 04 CD and 04 CE
ABILITIES = {"clock": 1 << 0,                # 04 CB
             "auto_screen": 1 << 1,          # finds the wiring of its screen by itself
             "trial": 1 << 2,                # 04 CD
             "macro_check": 1 << 3,          # looks at the macros before it plays them
             "repeat_delay": 1 << 4,         # the delay at the end of a macro that repeats
             "audio": 1 << 5}                # 04 CE
OK, FORMAT, ACTION, PROFILE, OCCUPIED, WRONG_STATE, TOKEN, EXPIRED = range(8)              # byte 10
TICKS_S = 2000                               # the keyboard counts half milliseconds
M32 = 0xFFFFFFFF

ASKS = 6                                     # for one answer. In a transfer left open by another program there is none
LOOKED_AT = 2                                # FF without a signature, as often: this firmware does not know the command

# why the keyboard says it is occupied (bytes 40-43)
CHANGING, DRAWING = 0x00000001, 0x0000000E   # the wiring is being changed; the screen, or an event, has not finished
TRANSFER, ELSEWHERE, ASLEEP = 0x00000010, 0x00000100, 0x00000200
STUCK = 0x01030000                           # stays until the keyboard is restarted
TRANSFER_MODE = 14                           # the screen while pages are written, and after a write that was given up: until a restart
RETRY_S, RETRY_AUDIO_S = 0.05, 0.01
GIVE_UP_S = 3.0                              # still occupied after that
CHANGE_S = 5.0                               # to change the wiring and draw the home screen again (0.34 s at least)
AUDIO_TRIES = 5

_tag = 0


def _next_tag():
    global _tag
    _tag = (_tag + 1) & 0xFF
    return _tag


# ---------------------------------------------------------------- one exchange
class Talk:
    """The requests of one operation. At its end, puts right what an FF leaves behind (protocol.settle)."""

    def __init__(self, t, log=None):
        self.t, self.log = t, log or (lambda m: None)
        self.spent = 0.0                     # seconds asked to the transport: a test does not really wait
        self.refused, self.known, self.transfer = False, False, False

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if self.refused and not self.transfer and getattr(error, "code", None) != "lost" and (error is None or isinstance(error, HwError)):
            settle(self.t, STATE if self.known else OPEN)
        return False

    def sleep(self, seconds):
        self.t.sleep(seconds)
        self.spent += seconds

    def ask(self, request):
        """(the reply, how many times it was asked). None instead of the reply: this firmware does not know the command."""
        unseen = 0
        for n in range(1, ASKS + 1):
            self.sleep(CMD_DELAY)
            self.t.set_feature(request)
            self.sleep(CMD_DELAY)
            r = bytes(self.t.get_feature())
            if len(r) != PACKET or r[:3] != request[:3] or r[3] == 0x00:
                continue                     # no answer yet, or the one of an older request
            self.refused |= r[3] == 0xFF
            if r[4:8] == SIGNED and r[8] == MAJOR and r[3] in (0x01, 0xFF):
                if (r[3] == 0x01) != (r[10] == OK):
                    raise HwError("04 %02X: a reply that contradicts itself: %s" % (r[1], r[:12].hex(" ")), "failed")
                self.known = True
                self.transfer = r[10] == OCCUPIED and bool(_u32(r, 40) & TRANSFER)
                return r, n
            unseen += 1
            if r[3] != 0xFF or r[4:8] == SIGNED or unseen == LOOKED_AT:
                return None, n               # another protocol, or nobody there who knows the command
            self.log("  04 %02X was not looked at: sent again" % r[1])
        raise HwError("no answer to 04 %02X" % request[1], "not_idle")


def _u32(r, at):
    return struct.unpack_from("<I", r, at)[0]


def _able(r):
    bits = _u32(r, 16)
    return frozenset(name for name, bit in ABILITIES.items() if bits & bit)      # one by one: more may come


def _whole(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise HwError("%s: %r, from %d to %d" % (name, value, low, high), "bad_request")
    return value


# ---------------------------------------------------------------- 04 CC, and what 04 CD answers
class State(collections.namedtuple("State", "code build abilities bits profile id_state screen_id boot_profile boot_reason previous "
                                            "phase transaction trial_s expired left token busy")):
    """profile: how the screen is wired, 1 GK600, 2 Frieren. id_state, screen_id: what the screen said when the keyboard
    started (3: sure). phase: 0, or how far a change of wiring is. transaction: 1 a wiring is being tried, 2 it is being taken
    back. expired: the last trial ran out of time; stays so until the next one. left: ticks. token: whose trial it is."""

    __slots__ = ()

    @property
    def left_s(self):
        return self.left / TICKS_S

    @property
    def still(self):
        """Nothing is being changed."""
        return self.phase == 0 and self.transaction != 2


def _state(r):
    return State(code=r[10], build=_u32(r, 12), abilities=_able(r), bits=_u32(r, 16), profile=r[20], id_state=r[21],
                 screen_id=r[22:25], boot_profile=r[25], boot_reason=r[26], previous=r[27], phase=r[28], transaction=r[29],
                 trial_s=r[30], expired=r[31] == 1, left=_u32(r, 32), token=_u32(r, 36), busy=_u32(r, 40))


def _ask_state(talk):
    r, _ = talk.ask(bytes([0x04, STATE, _next_tag()]) + bytes(PACKET - 3))
    return r and _state(r)


def ask_state(t, log=None):
    """One 04 CC. None: this firmware does not have it (the clock firmware refuses it, the 0x63FE build answers without a
    signature). To send only to a keyboard that devices.may_have_clock accepts: discover() checks that."""
    with Talk(t, log) as talk:
        return _ask_state(talk)


class Base:
    """What one keyboard can do, learnt when it arrived. state: the last answer to 04 CC or 04 CD. audio: None without 04 CE."""

    def __init__(self, state):
        self.state, self.abilities = state, state.abilities
        self.audio = Audio() if "audio" in state.abilities else None

    @property
    def build(self):
        return "%d.%d" % (self.state.build >> 16, self.state.build & 0xFFFF)

    def look(self, t, log=None):
        """Asks 04 CC again. When a wiring is being taken back, returns once it is."""
        with Talk(t, log) as talk:
            state = self.ask(talk)
            return self.settled(talk) if state.transaction == 2 else state

    def ask(self, talk):
        state = _ask_state(talk)
        if state is None:
            raise HwError("04 CC is not answered any more", "failed")
        self.state = state
        return state

    def settled(self, talk):
        """Follows a change of wiring until the home screen is drawn."""
        until = talk.spent + CHANGE_S
        while True:
            state = self.ask(talk)
            if state.still:
                return state
            if talk.spent > until:
                raise HwError("the change of wiring does not end (phase %d)" % state.phase, "failed")
            talk.sleep(RETRY_S)


def discover(t, keyboard, log=None):
    """The Base of the keyboard that has just arrived, or None. Sends nothing to a firmware that cannot have one."""
    if not devices.may_have_clock(keyboard):
        return None
    state = ask_state(t, log)
    if state is None:
        return None
    base = Base(state)
    if base.audio:
        base.audio.sync(t, log)
    return base


# ---------------------------------------------------------------- 04 CD
class Trial:
    """A wiring of the screen, tried for ten seconds. The keyboard takes it back by itself, unless it is kept: whatever happens
    to this PC, it ends with a screen that works.

    outcome: None as long as it is open, then "kept", "undone", "expired" (it ran out of time) or "gone" (the keyboard does not
    know this trial). The three commands repeat the wiring that was tried, even the one that takes it back: it is kept here."""

    BEGIN, KEEP, UNDO = 1, 2, 3

    def __init__(self, base, profile, token=None):
        if "trial" not in base.abilities:
            raise HwError("this firmware has no 04 CD", "no_ability")
        self.base, self.profile = base, _whole("wiring", profile, 1, 2)
        self.token = _whole("token", token or int.from_bytes(os.urandom(4), "little") or 1, 1, M32)
        self.sent, self.outcome = False, None

    @property
    def open(self):
        return self.sent and self.outcome is None

    def frame(self, action):
        return (bytes([0x04, TRIAL, _next_tag(), 0, action, self.profile, MAJOR, 0]) + struct.pack("<I", self.token)).ljust(60, b"\0") + ORDER

    # ------------------------------------------------------------ the three commands
    def start(self, t, log=None):
        """Returns once the other wiring is in place and its ten seconds have begun: State.left_s says how many are left."""
        with Talk(t, log) as talk:
            self.sent = True                 # from now on it may be open, even if nothing comes back
            try:
                state = self._order(talk, self.BEGIN)
            except HwError as e:
                self.sent = e.code not in ANSWERED
                raise
            mine = state.token == self.token and state.transaction == 1
            if state.code != OK and not mine:              # mine: an earlier request went through, its answer was lost
                self.sent = False
                if state.code != WRONG_STATE:
                    raise HwError("04 CD: refused, code %d" % state.code, "failed")
                if state.transaction:
                    raise HwError("another trial is open", "occupied")
                raise HwError("this wiring is already the one in use", "trial_same")
            state = self.base.settled(talk)
            if state.transaction != 1 or state.token != self.token:
                self._ended(state)
                raise HwError("the trial ended at once", "trial_over")
            return state

    def keep(self, t, log=None):
        with Talk(t, log) as talk:
            state = self._order(talk, self.KEEP)
            if state.code == OK:
                self.outcome = "kept"
                return state
            if state.code == EXPIRED and not state.expired:       # the keyboard is about to notice
                state = state._replace(expired=True)
            self._ended(state)
            if self.outcome == "kept":
                return state                 # the first request went through, its answer was lost
            if not state.still:
                self.base.settled(talk)
            raise HwError("too late: the trial is over (%s)" % self.outcome, "trial_over")

    def undo(self, t, log=None):
        """Back to the wiring of before. No error when the keyboard did it first."""
        with Talk(t, log) as talk:
            state = self._order(talk, self.UNDO)
            if state.code == OK:
                self.outcome = "undone"
            else:
                self._ended(state)
                if self.outcome == "kept":
                    raise HwError("the trial is over, and its wiring was kept", "trial_over")
            return self.base.settled(talk)

    def look(self, t, log=None):
        """Where it is, without changing anything."""
        state = self.base.look(t, log)
        if self.open and not state.transaction:
            self._ended(state)
        return state

    # ------------------------------------------------------------ what is behind
    def _ended(self, state):
        """Byte 31 is what counts: the code 7 only exists for an instant, then it is a 4, then a 5."""
        self.outcome = ("expired" if state.expired else "gone" if state.transaction == 1 and state.token != self.token else
                        "kept" if not state.transaction and state.profile == self.profile else "undone")

    def _order(self, talk, action):
        """Sends it until the keyboard is free to look at it. Its answer, which is never "occupied"."""
        until, elsewhere, request = talk.spent + GIVE_UP_S, None, self.frame(action)
        while True:
            r, _ = talk.ask(request)
            if r is None:
                raise HwError("04 CD was not looked at", "failed")
            state = self.base.state = _state(r)
            if state.code != OCCUPIED:
                return state
            if state.expired and action != self.BEGIN:
                return state                 # it is being taken back
            why = state.busy
            if why & STUCK:
                raise HwError("04 CD refused until the keyboard is restarted (0x%08X)" % why, "needs_restart")
            elsewhere = (talk.spent if elsewhere is None else elsewhere) if why & ELSEWHERE else None
            if elsewhere is not None and talk.spent - elsewhere > GIVE_UP_S:
                raise HwError("the screen is still waiting for the pages of a write that was given up", "needs_restart")
            if why & CHANGING:
                self.base.settled(talk)
                until = talk.spent + GIVE_UP_S
            elif elsewhere is None and talk.spent > until:
                raise HwError("the screen is still occupied (0x%08X)" % why, "screen_away" if why & ASLEEP else "occupied")
            else:
                talk.sleep(RETRY_S)


# ---------------------------------------------------------------- 04 CE
MIC_OFF, MIC_ON, MIC_MUTED = 0, 1, 2         # nothing shown, "ON AIR", "MUET"
PIN, BAR = 0x01, 0x02
TTL_MS = (500, 15000)

AudioState = collections.namedtuple("AudioState", "code action build abilities active seen effect pending_draw last_seq rem_ticks mic level "
                                                  "muted flags ttl_ms mode sleep busy_mask changed_at now")


def _audio_state(r):
    """effect: 0 nothing, 1 done, 2 not done, the number was too old. level: None without a bar. mode: 1 home, 8 clock, 14 pages."""
    return AudioState(code=r[10], action=r[11], build=_u32(r, 12), abilities=_able(r), active=r[20] == 1, seen=r[21] == 1, effect=r[22],
                      pending_draw=r[23] == 1, last_seq=_u32(r, 24), rem_ticks=_u32(r, 28), mic=r[32], level=None if r[33] == 0xFF else r[33],
                      muted=r[34] == 1, flags=r[35], ttl_ms=r[36] | r[37] << 8, mode=r[38], sleep=r[39] == 1, busy_mask=_u32(r, 40),
                      changed_at=_u32(r, 44), now=_u32(r, 48))


def band(mic=MIC_OFF, level=None, muted=False, ttl_ms=0, pin=False, dim=0):
    """Bytes 5 and 12 to 17 of an update: (flags, what follows). HwError for whatever the firmware would refuse.

    mic: MIC_OFF, MIC_ON or MIC_MUTED. level: 0 to 100, or None without a bar. muted: the sound of the PC. ttl_ms: 0 (stays) or
    500 to 15000. pin: the microphone stays once the bar is over. dim: 0 to 3, for the night."""
    _whole("microphone", mic, 0, 2)
    _whole("dim", dim, 0, 3)
    if ttl_ms != 0 or type(ttl_ms) is not int:
        _whole("duration", ttl_ms, *TTL_MS)
    bar = level is not None
    if bar:
        _whole("volume", level, 0, 100)
    wrong = ("a volume needs a duration" if bar and not ttl_ms else "nothing to keep without a microphone" if pin and not mic else
             "only a volume can be muted" if muted and not bar else "a microphone alone is kept, or has a duration" if pin and ttl_ms and not bar else
             "nothing to show has neither duration nor dimming" if not bar and not mic and (ttl_ms or dim) else None)
    if wrong:
        raise HwError("04 CE: %s" % wrong, "bad_request")
    return PIN * bool(pin) | BAR * bar | dim << 2, struct.pack("<4BH", mic, level if bar else 0xFF, bool(muted), 0, ttl_ms)


class Audio:
    """The band of one keyboard. Every update replaces all of it. seq: the number of the next change; a refusal does not use it."""

    UPDATE, CLEAR, STATUS = 1, 2, 3

    def __init__(self):
        self.seq, self.state, self._stuck_at = 1, None, None

    @staticmethod
    def frame(action, seq=0, flags=0, body=b""):
        return (bytes([0x04, AUDIO, _next_tag(), 0, action, flags, MAJOR, 0]) + struct.pack("<I", seq) + body).ljust(60, b"\0") + ORDER

    def sync(self, t, log=None):
        """What is shown, and which number comes next. Even a keyboard that is occupied says it."""
        with Talk(t, log) as talk:
            return self._heard(self._ask(talk, self.frame(self.STATUS))[0])

    def update(self, t, log=None, **what):
        """See band(). Its state once the keyboard took it: the pixels follow by themselves."""
        flags, body = band(**what)
        return self._change(t, log, self.UPDATE, flags, body)

    def clear(self, t, log=None):
        """Takes the band away. Without an effect, and without an error, when there is none."""
        return self._change(t, log, self.CLEAR)

    # ------------------------------------------------------------ what is behind
    def _ask(self, talk, request):
        r, asked = talk.ask(request)
        if r is None:
            raise HwError("04 CE was not looked at", "failed")
        return _audio_state(r), asked

    def _heard(self, state):
        self.state = state
        self.seq = (state.last_seq + 1) & M32 if state.seen else 1
        if state.mode != TRANSFER_MODE:
            self._stuck_at = None
        return state

    def _change(self, t, log, action, flags=0, body=b""):
        tries, renumbered = 0, False
        with Talk(t, log) as talk:
            while True:
                seq = self.seq
                state, asked = self._ask(talk, self.frame(action, seq, flags, body))
                self._heard(state)
                if state.code == OK:
                    if state.effect == 1 or (state.last_seq == seq and asked > 1):       # or its first answer was lost
                        return state
                    if renumbered:
                        raise HwError("04 CE: number %d is not taken" % seq, "failed")
                    renumbered = True        # another program changed the band: start again from its number
                elif state.code != OCCUPIED:
                    raise HwError("04 CE refused, code %d" % state.code, "bad_request" if state.code == FORMAT else "failed")
                elif state.busy_mask & (ELSEWHERE | ASLEEP):
                    raise self._away(state)
                else:
                    tries += 1
                    if state.busy_mask & ~DRAWING or tries == AUDIO_TRIES:
                        raise HwError("the screen is occupied (0x%08X)" % state.busy_mask, "occupied")
                    talk.sleep(RETRY_AUDIO_S)

    def _away(self, state):
        """No screen for the band right now. The mode of a write that was given up lasts until the keyboard is restarted."""
        if state.mode == TRANSFER_MODE:
            now = time.monotonic()
            self._stuck_at = now if self._stuck_at is None else self._stuck_at
            if now - self._stuck_at > GIVE_UP_S:
                return HwError("the screen is still waiting for the pages of a write that was given up", "needs_restart")
        return HwError("asleep, or a menu, a GIF or a write is on the screen (mode %d)" % state.mode, "screen_away")
