# SPDX-License-Identifier: MIT
"""link.py - which keyboard is on the cable, and since when.

A GK600 has no serial number. Two of them look the same from here, and in the same USB port they even get the
same HID path. So what is learnt from a keyboard is tied to a number, never to a name:

    link.plug            goes up each time a keyboard arrives. Whatever was learnt under another number may
                         come from another keyboard: it must not be used any more.
    link.on_change(fn)   fn(Event) when the keyboard leaves, then when one arrives.

A keyboard counts as a new one after any of these (REASONS): the number would rather go up once too often.

The number is what counts: keep it next to what you store, and ask link.holds(number) before you use it. The
event is only the news of it, given by the thread that noticed, once the number is right."""

import collections
import contextlib
import threading
import time

from . import devices
from .errors import HwError

REASONS = {
    "left": "unplugged, switched off or in wireless mode",             # USB did not list it at the last look
    "ended": "it left the cable, even if only for a moment",           # the handle kept open on it ended: seen even
    #                                    when an identical keyboard takes its place at once in the same port
    "other": "another USB port, model or firmware",
    "unseen": "nobody looked for a while",                             # another program may have changed it meanwhile
    "program": "another program is driving it",
    "several": "more than one keyboard on the cable",
    "stopped": "a screen write stopped in the middle",
}

Event = collections.namedtuple("Event", "kind plug keyboard reason")      # kind: "plugged" or "unplugged"


class Link:
    SILENCE_S = 15.0                 # no look at the USB bus for longer: what happened meanwhile is not known
    REST_S = 30.0                    # after a watch that does not open, or that ended for nothing: none for that long

    def __init__(self, backend):
        self.backend = backend
        self.plug = 0
        self.keyboard = None         # the one on the cable; None: none, several, or another program has it
        self.seen_at = 0.0
        self._who = None
        self._watch, self._watch_after = None, 0.0
        self._ended_watch, self._ended_at = None, 0.0  # the last one that ended by itself: was it for nothing?
        self._lock = threading.Lock()                 # never held while calling anybody
        self._listeners = []

    def on_change(self, fn):
        self._listeners.append(fn)
        return fn

    # ------------------------------------------------------------ looking
    def look(self):
        """One look at the USB bus: the keyboards on the cable. To call often: the page does, every few seconds."""
        other, found = self.backend.conflicts(), self.backend.keyboards()
        self._seen(found[0] if len(found) == 1 and not other else None,
                   "left" if not found else "program" if other else "several")
        return found

    def holds(self, plug):
        """True as long as what was learnt under this number can be used."""
        return self.keyboard is not None and self.plug == plug

    def hold(self, info):
        """To call with the keyboard just opened, before using anything known about it. Returns its number.
        From then on a watch tells when it leaves (usb.Watch), however short that is.

        On a PC where watches end for nothing, none is opened for a while: every operation would otherwise bring a
        new number, and the page would read everything again and again.

        The order matters. A keyboard needs a tenth of a second at least to come back on the bus, and the watch
        ends as soon as it leaves: if the watch is still alive once the keyboard is open, it is the same one."""
        self._seen(info)
        with self._lock:
            plug, opener = self.plug, getattr(self.backend, "watch", None)
            if self._ended_watch and self._ended_watch.false_alarm:
                self._watch_after, self._ended_watch = self._ended_at + self.REST_S, None
            if self._watch or not opener or time.monotonic() < self._watch_after:
                return plug
        try:
            watch = opener(info, self._ended)
        except HwError:
            watch = None
        events = []
        with self._lock:
            if watch is None:
                self._watch_after = time.monotonic() + self.REST_S
            elif self._who is None or self.plug != plug:                # it left while the watch was opening
                watch.close()
            else:
                self._watch = watch
                if watch.gone:
                    events = self._leave("ended")
        self._tell(events)
        return plug

    @contextlib.contextmanager
    def alone(self, info):
        """Around the writing of pages, with the keyboard open: the watch lets go, so that nothing else is open
        on the keyboard, and comes back at the end while the keyboard is still open. If the write stops in the
        middle, nobody was watching: whatever answers next counts as a new keyboard."""
        self._seen(info)
        self._let_go()
        try:
            yield
        except BaseException:
            with self._lock:
                events = self._leave("stopped")
            self._tell(events)
            raise
        self.hold(info)

    def close(self):
        self._let_go()

    def _let_go(self):
        """No watch any more, and the last one that ended opens nothing either to find out why."""
        with self._lock:
            watches = [w for w in (self._watch, self._ended_watch) if w]
            self._watch = None
        for w in watches:
            w.close(wait=2.0)

    # ------------------------------------------------------------ what follows from it
    def _seen(self, kb, reason=None):
        who, now, events = (devices.device_key(kb), kb.get("ctrl_path")) if kb else None, time.monotonic(), []
        with self._lock:
            if self._watch and self._watch.gone:
                events += self._leave("ended")
            if who != self._who:
                events += self._leave(reason if not who else "other")
            elif who and now - self.seen_at > self.SILENCE_S:
                events += self._leave("unseen")
            self.seen_at = now
            if who and not self._who:
                self.plug, self._who, self.keyboard = self.plug + 1, who, dict(kb)
                events.append(Event("plugged", self.plug, self.keyboard, None))
        self._tell(events)

    def _ended(self, watch):
        """From the watch's own thread: the keyboard left just now."""
        with self._lock:
            events = self._leave("ended") if watch is self._watch else []
        self._tell(events)

    def _leave(self, reason):
        """With the lock held."""
        if not self._who:
            return []
        gone, self.keyboard, self._who = self.keyboard, None, None
        if self._watch:
            if self._watch.gone:
                self._ended_watch, self._ended_at = self._watch, time.monotonic()
            else:
                self._watch.close()
            self._watch = None
        return [Event("unplugged", self.plug, gone, reason)]

    def _tell(self, events):
        for e in events:
            for fn in list(self._listeners):
                fn(e)
