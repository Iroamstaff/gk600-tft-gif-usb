# SPDX-License-Identifier: MIT
"""session.py - the keyboard, one operation at a time. This is the only code that opens it.

    session.run(fn)                 one exchange: opens the keyboard, calls fn(t), closes it
    session.send_gif(task, ...)     the long writes, step by step (tasks.py): 04 72, or 04 38 after a restart
    session.send_screen(task, ...)
    session.on_arrival(name, fn)    fn(t) once a keyboard has arrived, then every so often: what has to be asked or
                                    told to a keyboard without waiting for a click (the clock's time, for instance)
    session.start()                 the session's own thread, for on_arrival. It also keeps an eye on the cable when
                                    nobody else does

Reading the state of the panel never comes here: a web request that only asks for something sends nothing to the
keyboard. What it shows is what the last exchange learnt."""

import contextlib
import threading
import time
import traceback

from .. import hw
from .copies import Copies
from .errors import CoreError, HwError
from .locks import Locks
from .tasks import busy


class Errand:
    """Something to do once a keyboard has arrived: see Session.on_arrival."""

    def __init__(self, name, fn, every_s, may):
        self.name, self.fn, self.every_s, self.may = name, fn, every_s, may
        self.plug, self.at, self.tries, self.answered = 0, None, 0, False

    def note(self, plug, kb, rest):
        """Another keyboard is on the cable. at: when to do it, `rest` seconds from now (None: not for this one)."""
        self.plug, self.at = plug, time.monotonic() + rest if self.may(kb) else None
        self.tries, self.answered = 0, False


class Session:
    REST_S = 2.5                     # after a failed exchange: the keyboard drops it after 2 s without a command
    LOOK_S = 12.0                    # nobody looked at the cable for that long (the window is minimised): the
    #                                  session's thread does, before hw.Link loses track of the keyboard (SILENCE_S)
    START_S = 2.0                    # a keyboard that has just come plays its boot animation: left alone for so long
    AGAIN_S = (3.0, 8.0, 15.0)       # an errand without an answer: it may still be starting
    RESTART_S = 600                  # how long the user has to switch the keyboard off and on

    def __init__(self, backend, log=lambda m: None):
        self.backend, self.log = backend, log
        self.locks = Locks(log)
        self.link = hw.Link(backend)                 # which keyboard: link.plug, link.holds(n)
        self.copies = Copies(self.link, log)
        self.lock = threading.Lock()                 # held as long as the keyboard is open
        self.retry_after = 0.0
        self.task = None                             # the long write going on, or the last one
        self.wait = lambda task, seconds: task.wait(seconds)       # replaced in tests
        self._note = threading.Lock()                # held for an instant, to change `task` or an errand
        self._errands = []
        self._wake, self._stop = threading.Event(), False
        self.link.on_change(self._changed)

    # ------------------------------------------------------------ which keyboard
    def look(self):
        """The keyboards on the cable. Only lists what USB shows: nothing is sent to them."""
        return self.link.look()

    def present(self):
        try:
            return bool(self.link.look())
        except HwError:
            return False

    def _changed(self, event):
        """From whichever thread noticed: only takes note. What there is to say to the keyboard waits its turn."""
        kb = event.keyboard
        if event.kind != "plugged":
            self.log("keyboard no. %d gone (%s): %s" % (event.plug, event.reason, hw.link.REASONS[event.reason]))
            return
        self.log("keyboard no. %d on the cable: %s, firmware %s" % (
            event.plug, kb.get("name"), hw.devices.firmware_name(kb.get("version") or 0)))
        if not self.link.holds(event.plug):          # old news: two threads noticed two things at the same time
            return
        self.locks.arrived(kb)
        rest = self.START_S if event.plug > 1 else 0.0       # the first one was on the cable before the panel started
        with self._note:
            for e in self._errands:
                e.note(event.plug, kb, rest)
        self._wake.set()

    # ------------------------------------------------------------ one exchange
    @property
    def busy(self):
        return bool(self.task and self.task.active)

    @contextlib.contextmanager
    def _opened(self):
        """With the lock held: the keyboard on the cable, open. Gives (t, its number)."""
        info = self.backend.select(self.log)
        self.locks.check(info)                       # an untested keyboard: nothing before the user's word
        t = self.backend.open(info)
        try:
            plug = self.link.hold(info)
            self.copies.belong_to(plug)
            yield t, plug
        except HwError as e:
            if e.code == "lost":
                self.present()                       # a look now, while it is away
            if not isinstance(e, CoreError):         # a feature that was told no: nothing was left half done
                self.retry_after = time.monotonic() + self.REST_S
            raise
        finally:
            t.close()

    def run(self, fn):
        """fn(t), alone with the keyboard. After a failed exchange, waits until the keyboard has dropped it."""
        if self.busy:
            raise busy(self.task)
        with self.lock:
            if self.busy:                            # a long write began while this one was waiting for its turn
                raise busy(self.task)
            time.sleep(max(0.0, self.retry_after - time.monotonic()))
            with self._opened() as (t, _):
                return fn(t)

    # ------------------------------------------------------------ the long writes
    def begin(self, task, plug=None):
        """`task` becomes the one that has the keyboard. An exchange going on ends first: it holds the lock. plug: the
        number of the keyboard the user agreed to write to; another one took its place, even an identical one: refused."""
        if plug is not None:
            self.present()                           # as it is now, not as it was at the last look
        with self._note:
            if self.busy:
                raise busy(self.task)
            if plug is not None and not self.link.holds(plug):
                raise CoreError("not the keyboard that was checked any more: check again", "risk_changed")
            self.task = task

    @contextlib.contextmanager
    def _writing(self, info):
        """The keyboard, open for pages. Nothing else of ours stays open on it meanwhile."""
        t = self.backend.open(info)
        try:
            with self.link.alone(info):
                yield t
        finally:
            t.close()

    def may_write_screen(self, task):
        """Raises when a 04 38 write is locked on this keyboard. To call before the user is asked for anything."""
        self.locks.check_screen(self.backend.select(self.log), task)

    def send_gif(self, task, pages):
        """04 72. The keyboard does not have to be restarted first."""
        with task.step("gif") as step, self.lock:
            info = self.backend.select(self.log)
            self.locks.check(info, task)
            with self._writing(info) as t:
                hw.protocol.send_pages(t, "gif", pages, log=self.log, progress=step.progress)

    def send_screen(self, task, pages):
        """04 38, from the start of the screen's memory. It needs a keyboard that was just switched off and on."""
        self.may_write_screen(task)
        with task.step("restart") as step:
            self._restarted(task, step)
        with task.step("check"):
            info = self._ready(task)
            self.locks.check_screen(info, task)      # still the same keyboard, or one that may be written too
        with task.step("screen") as step, self.lock, self._writing(info) as t:
            hw.protocol.send_pages(t, "screen", pages, log=self.log, progress=step.progress)

    def _restarted(self, task, step):
        deadline = time.monotonic() + self.RESTART_S
        for step.wait, there in (("off", False), ("on", True)):
            while self.present() is not there:
                if time.monotonic() > deadline:
                    raise CoreError("the keyboard was not restarted" if step.wait == "off" else
                                    "the keyboard did not come back", "timeout")
                self.wait(task, 0.4)
        self.wait(task, self.START_S)

    def _ready(self, task, tries=5):
        """04 18 until the keyboard answers that it is waiting for a command."""
        for attempt in range(1, tries + 1):
            try:
                with self.lock:
                    info = self.backend.select(self.log)
                    self.locks.check(info, task)     # it may be another one now: nothing before the user's word
                    t = self.backend.open(info)
                    try:
                        hw.protocol.handshake(t, log=self.log)
                    finally:
                        t.close()
                return info
            except HwError as e:
                if e.code == "risk_needed" or attempt == tries:
                    raise
                self.log("check %d/%d: %s" % (attempt, tries, e))
                self.wait(task, 3.0)

    # ------------------------------------------------------------ what waits for a keyboard to arrive
    def on_arrival(self, name, fn, every_s=None, may=lambda kb: True):
        """fn(t), once for each keyboard that arrives and that may(keyboard) accepts, then every every_s seconds.
        It returns False when the keyboard did not answer as it should: it is then asked again a little later."""
        self._errands.append(Errand(name, fn, every_s, may))

    def waiting(self, name):
        """True as long as the keyboard on the cable has not been asked yet."""
        return any(e.name == name and e.at is not None and self.link.holds(e.plug) and not e.answered and not e.tries
                   for e in self._errands)

    def catch_up(self):
        """Runs the errands that are due, unless the keyboard is being used. Returns for how many seconds nothing
        more will be due. The session's thread calls it over and over; a test calls it when it wants."""
        nap = self.LOOK_S
        for e in self._errands:
            plug, at, now = e.plug, e.at, time.monotonic()
            if at is None or not self.link.holds(plug) or not self.locks.open_to(self.link.keyboard):
                continue                             # not for this keyboard, or it left: the next one is asked anew
            if at <= now:
                if self.busy or now < self.retry_after or not self.lock.acquire(blocking=False):
                    nap = min(nap, 0.5)
                    continue
                try:
                    if not self.busy:                # a long write may have begun meanwhile
                        self._run(e, plug)
                finally:
                    self.lock.release()
                at = e.at                            # when to do it again
            if at is not None:
                nap = min(nap, max(0.0, at - now))
        return nap

    def _run(self, e, plug):
        """One errand, with the lock held. Whatever happens in it, the session's thread goes on."""
        try:
            with self._opened() as (t, now_on_the_cable):
                if now_on_the_cable != plug:
                    return                           # it was changed meanwhile: that one is already noted
                answered = bool(e.fn(t))
        except HwError as err:
            answered = False
            self.log("%s: %s" % (e.name, err))
        except Exception:
            answered = False
            self.log("%s: internal error\n%s" % (e.name, traceback.format_exc()))
        with self._note:
            if e.plug != plug:
                return
            e.tries, e.answered = 0 if answered else e.tries + 1, answered
            again = self.AGAIN_S[e.tries - 1] if 0 < e.tries <= len(self.AGAIN_S) else e.every_s
            e.at = None if again is None else time.monotonic() + again

    # ------------------------------------------------------------ the session's own thread
    def start(self):
        threading.Thread(target=self._work, name="session", daemon=True).start()

    def _turn(self):
        """What the thread does each time it wakes up. Returns for how many seconds it can sleep."""
        silence = time.monotonic() - self.link.seen_at
        if silence >= self.LOOK_S and not self.busy:
            self.present()
            silence = 0.0
        return min(self.catch_up(), max(0.5, self.LOOK_S - silence))

    def _work(self):
        while not self._stop:
            try:
                nap = self._turn()
            except Exception:                        # a bug: the errands stop, the panel does not
                self.log("session: internal error\n%s" % traceback.format_exc())
                nap = self.LOOK_S
            self._wake.wait(max(0.05, nap))
            self._wake.clear()

    def wake(self):
        """Something may have to be done right now."""
        self._wake.set()

    def close(self):
        self._stop = True
        self._wake.set()
        if self.lock.acquire(timeout=3.0):           # an exchange going on is finished first
            self.lock.release()
        self.link.close()
