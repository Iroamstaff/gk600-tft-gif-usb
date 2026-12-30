# SPDX-License-Identifier: MIT
"""live.py - the life of a "live" feature: what follows the PC from one moment to the next, on the keyboard's screen, in RAM.

    widgets.set(name, data)     its settings: kept on this PC, never in the keyboard, and followed at once. "enabled" turns it on
    widgets.pause(yes)          all of them, until the user takes them up again or the panel stops
    widgets.on                  one of them is turned on, and the keyboard on the cable can do it, or may: the panel then stays when
                                its window is closed (gk600/app/background.py)
    widgets.state(name)         where one stands: (status, error)
    widgets.start(), close()    their threads; what they show goes away with the panel

    status      absent     this keyboard cannot do it (error: no_ability). It never gets a frame
                reading    it has just arrived: nobody knows yet
                off        the user did not turn it on
                running    what there is to show is shown
                paused     turned on, but nothing goes for now. error says why: null (the user), no_keyboard, busy (a long write),
                           trial_open (a wiring of the screen is being tried), screen_away (asleep, a menu, a GIF), occupied
                failed     error: needs_restart (nothing more is sent before the keyboard was switched off and on, or the user turns
                           it off and on), or what goes wrong each time: it is tried again, less and less often

The feature says what it follows, follow(), and what has to be shown, Show: see gk600/features/README.md. It never gets the
keyboard. Here, a thread for each one looks at the PC ten times a second and sends what is due, one frame at a time: there is no
queue. While a frame is on its way, or the keyboard with somebody else, the PC may change twenty times: the next frame only has
the last value. Refused, it is tried again soon when it is new, every two seconds when it is not.

Asking where one stands reads what is known here: not a word to the keyboard."""

import threading
import time
import traceback

from . import schema
from .errors import BadData, CoreError, HwError, code_of

LOOK_S = 0.1                                 # between two looks at the PC, as long as frames can go
WAIT_S = 0.5                                 # between two looks at the panel itself: a long write goes on, the keyboard was not asked yet
PASSING = {"occupied", "screen_away", "trial_open"}      # these refusals end by themselves
AGAIN_S = (0.3, 0.3, 0.6, 1.0, 2.0)          # after one of them; the last one, over and over
FAILED_S = (3.0, 8.0, 15.0, 30.0)            # after anything else


class Widget:
    """One live feature: its settings, its thread once it was turned on, and how its last frame went."""

    def __init__(self, feature, session, widgets):
        self.f, self.session, self.widgets = feature, session, widgets
        self.clock, self.sleep = lambda: time.monotonic(), lambda s: time.sleep(s)       # replaced in tests
        self._data = None
        self.source = None                   # what it follows on this PC. Only its thread opens, reads and closes it
        self.show = None                     # the feature's account of the screen (Show), as long as frames can go
        self.base = None                     # the hw.ff13.Base it is about
        self.told = None                     # what the page was last told of it
        self.status, self.error = "running", None    # how the last frame went. Only means something when still() has nothing to say
        self.said = None, None               # where it stood, the last time somebody was told
        self.stuck = 0                       # the number of a keyboard that has to be restarted
        self._fresh()
        self._wake, self._stop, self._thread = threading.Event(), False, None

    def _fresh(self):
        """Nothing was refused lately."""
        self.refused, self.tries, self.soon, self.again_at = None, 0, 0.0, 0.0

    @property
    def data(self):
        """Its settings."""
        if self._data is None:
            self._data = schema.kept(self.f.settings, self.widgets.load(self.f.id))
        return self._data

    @property
    def able(self):
        """Can the keyboard on the cable do it? None: there is none, or it did not say yet."""
        if not self.session.link.keyboard or self.session.asking("base"):
            return None
        return not self.f.needs - self.session.abilities

    def still(self):
        """Why nothing is sent at all: (status, error, how long before looking again; None: until something happens). None: frames
        can go, and `status` says how."""
        s, able = self.session, self.able
        if able is False:
            return "absent", "no_ability", None
        if able is None and s.link.keyboard and not s.busy:
            return "reading", None, WAIT_S
        if not self.data["enabled"]:
            return "off", None, None
        if self.widgets.paused:
            return "paused", None, None
        if s.busy:
            return "paused", "busy", WAIT_S
        if not s.link.keyboard:
            return "paused", "no_keyboard", None
        if self.stuck == s.link.plug:
            return "failed", "needs_restart", None
        return None

    # ------------------------------------------------------------ one turn, in its own thread
    def turn(self):
        """One look at the PC, and one frame at most. Returns for how many seconds there is nothing to do; None: until something
        happens."""
        still = self.still()
        if still:
            status, error, nap = still
            self._say(status, error, still=True)
            if not error and status in ("off", "paused") and not self._cleared():      # the user's wish: it goes at once
                return WAIT_S
            self._rest(short=nap is not None)
            return nap
        base, now = self.session.base, self.clock()
        if base is None:                                     # it has just left
            return 0.05
        if self.show is None or base is not self.base:       # another keyboard, or the end of a write: everything is told again
            if self.source is None:
                self.source = self.f.code.follow()
            self.base, self.show = base, self.f.code.Show(self._left(base))
            self._fresh()
        self.show.look(self.source.read(), now)
        if self.session.trying:                              # what was shown went away with the trial
            self.show.lost()
        what = self.show.frame(self.data, now, self.widgets.night())
        if what is None:
            self._fresh()
            self._say("running", None)
            nap = LOOK_S
        elif now < (self.again_at if what == self.refused else self.soon):
            nap = LOOK_S
        else:
            nap = self._send(what)
        if self.show and self.show.says() != self.told:
            self.told = self.show.says()
            self.widgets.touch(self.f.id)
        return nap

    def _send(self, what):
        """what: what was due when the keyboard was asked for. What goes is what is due once it is there."""
        sent = [what]

        def send(t, base):
            if base is not self.base:
                return                                       # another one came meanwhile: the next turn is about that one
            now = self.clock()
            self.show.look(self.source.read(), now)
            sent[0] = last = self.show.frame(self.data, now, self.widgets.night())
            if last is not None:
                part = getattr(base, self.f.part)
                answer = part.update(t, **last) if last else part.clear(t)
                self.show.sent(last, self.clock(), answer)
        try:
            self.session.live(send)
        except HwError as e:
            return self._no(sent[0], e)
        self._fresh()
        self._say("running", None)
        return 0.0                                           # it may have changed again while the frame was on its way

    def _no(self, what, e):
        """A frame that did not go through. A refusal takes no number of the keyboard's: the next one is as good."""
        code, now = code_of(e), self.clock()
        if self.still():                                     # a write has just begun, the keyboard has just left: that says it all
            return 0.05
        if code == "needs_restart":
            self.stuck = self.session.link.plug
            self._say("failed", code, e)
            return 0.0
        waits = AGAIN_S if code in PASSING else FAILED_S
        if code in PASSING and what != self.refused:         # it is new: soon first
            self.tries = 0
        wait = waits[min(self.tries, len(waits) - 1)]
        self.refused, self.tries, self.again_at, self.soon = what, self.tries + 1, now + wait, now + min(wait, waits[0])
        if code == "screen_away":
            self.show.lost()
        self._say("paused" if code in PASSING else "failed", code, e)
        return LOOK_S

    def _left(self, base):
        """Is there something on its part of the screen, by the last answer of that keyboard?"""
        state = getattr(base, self.f.part).state
        return bool(state and state.active)

    def _cleared(self):
        """Takes away what it shows, if the keyboard is there and free. False: not yet, try again. Otherwise it goes by itself: the
        keyboard drops it when it falls asleep, opens a menu or takes a write."""
        base = self.session.base if self.able else None
        if not base or not self.show and not self._left(base):
            return True
        for wait in (0.0, 0.2, 0.5):
            self.sleep(wait)
            if self.session.base is not base:
                return True
            try:
                self.session.live(lambda t, base: getattr(base, self.f.part).clear(t))
                return True
            except HwError as e:
                if code_of(e) != "occupied":
                    return code_of(e) != "trial_open"
        return False

    def _rest(self, short=False):
        """Nothing goes any more. short: only for a moment, what it follows stays open."""
        self.show = self.base = self.told = None
        if self.source and not short:
            source, self.source = self.source, None
            try:
                source.close()
            except Exception:
                self._bug()

    def _say(self, status, error, why=None, still=False):
        """still: no frame went, that is what still() says. What was known of the last one does not count any more."""
        self.status, self.error = ("running", None) if still else (status, error)
        if (status, error) == self.said:
            return
        if "failed" in (status, self.said[0]):               # the rest is the ordinary life of a screen
            self.widgets.log("%s: %s%s" % (self.f.id, status, " (%s)" % (why or error) if why or error else ""))
        self.said = status, error
        self.widgets.note(self.f.id)

    def _bug(self):
        self.widgets.log("%s: internal error\n%s" % (self.f.id, traceback.format_exc()))

    # ------------------------------------------------------------ its thread
    def start(self):
        if self._thread is None and not self._stop:
            self._thread = threading.Thread(target=self._work, name="live-" + self.f.id, daemon=True)
            self._thread.start()

    def _work(self):
        while not self._stop:
            self._wake.wait(self._turn())
            self._wake.clear()
        self._end()

    def _turn(self):
        """turn(), whatever happens in it: a bug in a feature stops neither this thread nor the panel."""
        try:
            return self.turn()
        except HwError as e:                                 # it says itself what is wrong: not on this system, for instance
            self._say("failed", code_of(e), e)
        except Exception:
            if self.error != "internal":                     # once, not every half minute
                self._bug()
            self._say("failed", "internal")
        self._end()
        return FAILED_S[-1]

    def _end(self):
        try:
            self._cleared()
        except Exception:
            self._bug()
        self._rest()

    def wake(self):
        self._wake.set()

    def close(self, wait=4.0):
        """The end: what it shows goes away first."""
        self._stop = True
        self._wake.set()
        if self._thread is None:
            self._end()
        elif self._thread is not threading.current_thread():
            self._thread.join(wait)


class Widgets:
    """Every live feature of the panel."""

    def __init__(self, registry, session, touch, log=lambda m: None):
        self.session, self.touch, self.log = session, touch, log
        self.paused = False
        self.load = lambda name: None                # what this PC kept of the settings of one; the panel gives it...
        self.save = lambda name, data: None          # ... and keeps them
        self.night = lambda: False                   # is it the hour of the dark version of the standby clock? The panel knows
        self.on_change = lambda: None                # `on`, `paused` or a status is another one: from whichever thread
        self._all = {f.id: Widget(f, session, self) for f in registry if getattr(f, "kind", None) == "live"}
        self._lock, self._started = threading.RLock(), False
        session.link.on_change(lambda event: self._cable())

    def __contains__(self, name):
        return name in self._all

    def __getitem__(self, name):
        return self._all[name]

    # ------------------------------------------------------------ where they stand
    @property
    def on(self):
        return any(w.data["enabled"] and w.able is not False for w in self._all.values())

    def state(self, name):
        w = self._all[name]
        still = w.still()
        return still[:2] if still else (w.status, w.error)

    def settings(self, name):
        return dict(self._all[name].data)

    def account(self, name):
        """For the page. able: can this keyboard do it (null: nobody knows yet)? follows: what the feature says of the PC, null as long
        as it does not look."""
        w = self._all[name]
        show = w.show
        return {"able": w.able, "follows": show.says() if show else None}

    def note(self, name):
        """Something that the page shows, or the icon beside the clock of Windows, is another one."""
        self.touch(name)
        self.on_change()

    def _cable(self):
        """A keyboard came, or left."""
        for name in self._all:
            self.note(name)
        self.wake()

    # ------------------------------------------------------------ what the user does
    def set(self, name, data):
        """The settings that are given take the place of the ones of before, the others stay. Kept on this PC first: what cannot be
        kept is not done either. A keyboard that cannot do it does not let it be turned on."""
        w = self._all[name]
        if not isinstance(data, dict):
            raise BadData("invalid data")
        with self._lock:
            old, new = w.data, w.f.check(dict(w.data, **data))
            turned = new["enabled"] and not old["enabled"]
            if turned and w.able is False:
                raise CoreError("%s: this firmware cannot do it" % name, "no_ability")
            if new != old:
                self.save(name, new)
                w._data = new
                if new["enabled"] != old["enabled"]:
                    self.log("%s: turned %s" % (name, "on" if new["enabled"] else "off"))
            if turned:
                w.stuck = 0
                if self._started:
                    w.start()
            if not self.on:
                self.paused = False
        w.wake()
        self.note(name)

    def pause(self, yes=True):
        """All of them, whatever was shown. Not kept: they go on when the panel starts again."""
        with self._lock:
            yes = bool(yes) and self.on
            if yes != self.paused:
                self.log("the widgets are paused" if yes else "the widgets go on")
            self.paused = yes
            for w in self._all.values() if not yes else ():
                w.stuck = 0                          # the user asks for another try
        self.wake()
        for name in self._all:
            self.note(name)

    # ------------------------------------------------------------ their threads
    def start(self):
        """Only the ones that are turned on have one."""
        with self._lock:
            self._started = True
            for w in self._all.values():
                if w.data["enabled"]:
                    w.start()

    def wake(self):
        for w in self._all.values():
            w.wake()

    def close(self):
        """All of them at once: each one has something to take away."""
        for w in self._all.values():
            w._stop = True
            w.wake()
        for w in self._all.values():
            w.close()
