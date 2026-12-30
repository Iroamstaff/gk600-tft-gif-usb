# SPDX-License-Identifier: MIT
"""session.py - the keyboard, one operation at a time. This is the only code that opens it.

    session.run(fn)                 one exchange: opens the keyboard, calls fn(t), closes it
    session.send_gif(task, ...)     the long writes, step by step (tasks.py): 04 72, or 04 38 after a restart
    session.send_screen(task, ...)
    session.on_arrival(name, fn)    fn(t) once a keyboard has arrived, then every so often: what has to be asked or
                                    told to a keyboard without waiting for a click (the clock's time, for instance)
    session.live(fn)                fn(t, base), for what follows the PC from one second to the next: a band on the screen, in
                                    RAM. The keyboard stays open between two of them, until anything else needs it
    session.base                    what the modified firmware on the cable can do (hw/ff13.py), None for any other
    session.abilities               what the keyboard on the cable can be asked, in the words of a feature's "needs"
    session.try_wiring(profile)     another wiring of the screen, for ten seconds; end_trial(keep) before they are over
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


class Kept:
    """The keyboard, left open for the next frame of a live feature. at: the last time it was used."""

    def __init__(self, t, plug):
        self.t, self.plug, self.at = t, plug, time.monotonic()


class Session:
    REST_S = 2.5                     # after a failed exchange: the keyboard drops it after 2 s without a command
    LOOK_S = 12.0                    # nobody looked at the cable for that long (the window is minimised): the
    #                                  session's thread does, before hw.Link loses track of the keyboard (SILENCE_S)
    START_S = 2.0                    # a keyboard that has just come plays its boot animation: left alone for so long
    AGAIN_S = (3.0, 8.0, 15.0)       # an errand without an answer: it may still be starting
    RESTART_S = 600                  # how long the user has to switch the keyboard off and on
    KEEP_S = 10.0                    # the keyboard stays open for so long after a live frame: a microphone that is shown for
    #                                  15 s at most is told again every 7 s

    def __init__(self, backend, log=lambda m: None):
        self.backend, self.log = backend, log
        self.locks = Locks(log)
        self.link = hw.Link(backend)                 # which keyboard: link.plug, link.holds(n)
        self.copies = Copies(self.link, log)
        self.lock = threading.Lock()                 # held as long as the keyboard is used
        self._next = threading.Lock()                # whoever waits for its turn: a burst of live frames lets it go first
        self._kept = None                            # Kept, or None. Only touched with the lock held
        self._base = (0, None)                       # the number of a keyboard, and its hw.ff13.Base
        self._trial = None                           # (hw.ff13.Trial, the number of its keyboard)
        self.retry_after = 0.0
        self.task = None                             # the long write going on, or the last one
        self.wait = lambda task, seconds: task.wait(seconds)       # replaced in tests
        self._note = threading.Lock()                # held for an instant, to change `task` or an errand
        self._errands = []
        self._wake, self._stop = threading.Event(), False
        self.link.on_change(self._changed)
        self.on_arrival("base", self._meet, may=hw.devices.may_have_clock)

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
            with self._note:
                if self._trial and self._trial[1] == event.plug:
                    self._trial = None
            if self._kept and self.lock.acquire(blocking=False):       # otherwise whoever has the lock closes it, or the thread
                try:
                    self._close_kept()
                finally:
                    self.lock.release()
            self._wake.set()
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
    def _turn_with_it(self):
        """The lock, each in his turn. Alone, a lock may go to the same thread again and again."""
        with self._next:
            self.lock.acquire()
        try:
            yield
        finally:
            self.lock.release()

    def _open(self, log=None):
        """With the lock held: the keyboard on the cable, open, and its number."""
        info = self.backend.select(log or self.log)
        self.locks.check(info)                       # an untested keyboard: nothing before the user's word
        t = self.backend.open(info)
        try:
            plug = self.link.hold(info)
            self.copies.belong_to(plug)
        except BaseException as e:
            t.close()
            if isinstance(e, HwError):
                self._went_wrong(e)
            raise
        return t, plug

    def _went_wrong(self, e):
        """After an error with the keyboard open. True when an exchange was left half done: the keyboard needs a rest."""
        if e.code == "lost":
            self.present()                           # a look now, while it is away
        if isinstance(e, CoreError) or e.code in hw.ANSWERED:        # it was told no: nothing was left half done
            return False
        self.retry_after = time.monotonic() + self.REST_S
        return True

    @contextlib.contextmanager
    def _opened(self):
        """With the lock held: the keyboard on the cable, open, for one operation. Gives (t, its number)."""
        self._close_kept()
        t, plug = self._open()
        try:
            yield t, plug
        except HwError as e:
            self._went_wrong(e)
            raise
        finally:
            t.close()

    def run(self, fn):
        """fn(t), alone with the keyboard. After a failed exchange, waits until the keyboard has dropped it."""
        if self.busy:
            raise busy(self.task)
        with self._turn_with_it():
            if self.busy:                            # a long write began while this one was waiting for its turn
                raise busy(self.task)
            time.sleep(max(0.0, self.retry_after - time.monotonic()))
            with self._opened() as (t, _):
                return fn(t)

    # ------------------------------------------------------------ what the modified firmware can do
    def _meet(self, t):
        """The first thing asked to a keyboard whose version says that it may have this firmware."""
        plug, kb = self.link.plug, self.link.keyboard
        if kb:                                       # None: it has just left
            base = hw.ff13.discover(t, kb, self.log)
            self._base = plug, base
            self.log("firmware: %s" % ("build %s, %s" % (base.build, ", ".join(sorted(base.abilities))) if base else "no 04 CC, the clock at most"))
        return True

    @property
    def base(self):
        """hw.ff13.Base of the keyboard on the cable. None: it has none, or it has not been asked yet (waiting("base"))."""
        plug, base = self._base
        return base if base and self.link.holds(plug) else None

    @property
    def abilities(self):
        """Without a keyboard, nothing. Before it was asked (asking("base")), what its version says."""
        kb, base = self.link.keyboard, self.base
        return hw.devices.abilities(kb, base.abilities if base else ()) if kb else set()

    def _needs(self, ability):
        base = self.base
        if base is None and self.waiting("base"):
            raise CoreError("the keyboard has just arrived: it has not been asked yet", "occupied")
        if base is None or ability and ability not in base.abilities:
            raise CoreError("this firmware has no %s" % (ability or "04 CC"), "no_ability")
        return base

    # ------------------------------------------------------------ live frames
    def live(self, fn):
        """fn(t, base), for a frame in RAM. Many of them open the keyboard once: neither its description nor the other
        programs of the PC are read again in between. A write or any other exchange closes it, and so does KEEP_S without a
        frame, or the keyboard when it leaves. While a write goes on it is refused, and nothing is sent; during a trial as
        well, once the keyboard has said that it is not over."""
        self._needs(None)
        if self.busy:
            raise busy(self.task)
        with self._turn_with_it():
            if self.busy:
                raise busy(self.task)
            time.sleep(max(0.0, self.retry_after - time.monotonic()))
            if self._kept and not (self.link.holds(self._kept.plug) and self.locks.open_to(self.link.keyboard)):
                self._close_kept()
            opened = not self._kept
            if opened:                               # not a word in the log: a panel that stays for days would fill it
                self._kept = Kept(*self._open(lambda m: None))
            try:
                base = self._needs(None)
                if self._trial and self._still_trying(self._kept.t, base):
                    raise CoreError("a wiring of the screen is being tried", "trial_open")
                return fn(self._kept.t, base)
            except HwError as e:
                if self._went_wrong(e):
                    self._close_kept()
                raise
            except BaseException:
                self._close_kept()
                raise
            finally:
                if self._kept:
                    self._kept.at = time.monotonic()
                    if self.busy or not self.link.holds(self._kept.plug):
                        self._close_kept()
                    elif opened:
                        self._wake.set()             # somebody has to close it later

    def _close_kept(self):
        """With the lock held."""
        kept, self._kept = self._kept, None
        if kept:
            kept.t.close()

    def _tidy(self):
        """Closes the keyboard once it was left open for long enough. Returns for how long it can still stay so."""
        kept = self._kept
        if not kept:
            return self.LOOK_S
        left = self.KEEP_S - (time.monotonic() - kept.at)
        if left > 0 and self.link.holds(kept.plug):
            return left
        if not self.lock.acquire(blocking=False):
            return 0.5
        try:
            if self._kept is kept:
                self._close_kept()
        finally:
            self.lock.release()
        return self.LOOK_S

    # ------------------------------------------------------------ another wiring of the screen, on trial
    def try_wiring(self, profile):
        """Shows the home screen with that wiring (1 GK600, 2 Frieren). Returns once it is there: hw.ff13.State.left_s tells how
        long the user has to say whether he can read it. Without an answer the keyboard goes back by itself."""
        base = self._needs("trial")
        trial = hw.ff13.Trial(base, profile)

        def start(t):
            self._same(base)
            with self._note:                         # at the last moment: a write begins, or a trial does, never both
                if self.busy:
                    raise busy(self.task)
                if self._trial:
                    raise CoreError("another wiring is being tried", "trial_open")
                self._trial = trial, self._base[0]
            try:
                return trial.start(t, self.log)
            finally:
                self._forget_if_over()
        if self._trying():
            raise CoreError("another wiring is being tried", "trial_open")
        return self.run(start)

    def end_trial(self, keep):
        """Keeps the wiring that is being tried until the keyboard is switched off, or takes it back now."""
        trial = self._trial
        if not trial:
            raise CoreError("no wiring is being tried", "trial_over")
        try:
            return self.run(lambda t: self._same(trial[0].base) and (trial[0].keep if keep else trial[0].undo)(t, self.log))
        finally:
            self._forget_if_over()

    @property
    def trying(self):
        """A wiring is on trial, as far as the panel knows. The keyboard ends it by itself: only the next exchange finds that out."""
        return self._trial is not None

    def _same(self, base):
        if self.base is not base:
            raise CoreError("not the same keyboard any more", "risk_changed")
        return True

    def _forget_if_over(self):
        with self._note:
            if self._trial and not self._trial[0].open:
                self._trial = None

    def _trying(self):
        """True while a wiring is being tried, by this panel or by one that was closed since. Asks the keyboard when it may be."""
        base = self.base
        if not base or not (self._trial or base.state.transaction):
            return False
        return self.run(lambda t: self._same(base) and self._still_trying(t, base))

    def _still_trying(self, t, base):
        trial = self._trial
        state = trial[0].look(t, self.log) if trial else base.look(t, self.log)
        self._forget_if_over()
        return not state.still or state.transaction != 0

    # ------------------------------------------------------------ the long writes
    def begin(self, task, plug=None):
        """`task` becomes the one that has the keyboard. An exchange going on ends first: it holds the lock. plug: the
        number of the keyboard the user agreed to write to; another one took its place, even an identical one: refused. So is
        a write while a wiring of the screen is being tried: the keyboard would refuse the pages."""
        if plug is not None:
            self.present()                           # as it is now, not as it was at the last look
        if not self.busy and self._trying():
            raise CoreError("a wiring of the screen is being tried", "trial_open")
        with self._note:
            if self.busy:
                raise busy(self.task)
            if self._trial:
                raise CoreError("a wiring of the screen is being tried", "trial_open")
            if plug is not None and not self.link.holds(plug):
                raise CoreError("not the keyboard that was checked any more: check again", "risk_changed")
            self.task = task
        if self._kept:                               # no live frame from now on: the one going on ends first
            with self._turn_with_it():
                self._close_kept()

    @contextlib.contextmanager
    def _writing(self, info):
        """The keyboard, open for pages. Nothing else of ours stays open on it meanwhile."""
        self._close_kept()
        t = self.backend.open(info)
        try:
            with self.link.alone(info):
                yield t
        finally:
            t.close()

    def _clear_live(self, t, ask):
        """The band goes before the pages come. ask: a keyboard that was not asked yet what it can do is asked now."""
        try:
            if ask and self.base is None and self.waiting("base"):
                self._meet(t)
            if self.base and self.base.audio:
                self.base.audio.clear(t, self.log)
        except HwError as e:                         # build 5.4 opens a write over a band as well: no reason to stop
            if e.code == "lost":
                raise
            self.log("  note: the band was not cleared (%s)" % e)

    def may_write_screen(self, task):
        """Raises when a 04 38 write is locked on this keyboard. To call before the user is asked for anything."""
        self.locks.check_screen(self.backend.select(self.log), task)

    def send_gif(self, task, pages):
        """04 72. The keyboard does not have to be restarted first."""
        with task.step("gif") as step, self.lock:
            info = self.backend.select(self.log)
            self.locks.check(info, task)
            with self._writing(info) as t:
                self._clear_live(t, ask=True)
                hw.protocol.send_pages(t, "gif", pages, log=self.log, progress=step.progress)

    def send_screen(self, task, pages):
        """04 38, from the start of the screen's memory. It needs a keyboard that was just switched off and on."""
        self.may_write_screen(task)
        audio = bool(self.base and self.base.audio)  # known before the restart, which makes a new keyboard of it
        with task.step("restart") as step:
            self._restarted(task, step)
        with task.step("check"):
            info = self._ready(task)
            self.locks.check_screen(info, task)      # still the same keyboard, or one that may be written too
        with task.step("screen") as step, self.lock, self._writing(info) as t:
            self._clear_live(t, ask=audio)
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
                    self._close_kept()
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

    def asking(self, name):
        """True as long as nobody knows what the keyboard on the cable answers: it was not asked yet, or it did not say anything."""
        kb = self.link.keyboard
        return bool(kb) and any(e.name == name and (e.plug != self.link.plug or e.may(kb) and not e.answered) for e in self._errands)

    def catch_up(self):
        """Runs the errands that are due, unless the keyboard is being used. Returns for how many seconds nothing
        more will be due. The session's thread calls it over and over; a test calls it when it wants."""
        nap = self._tidy()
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
            self._close_kept()
            self.lock.release()
        self.link.close()
