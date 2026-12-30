# SPDX-License-Identifier: MIT
"""board.py - where each feature stands: what the keyboard holds, what was changed and not sent yet, how the last
write went. It is the only source of what the page shows about them.

    status      absent     this keyboard cannot do it
                unread     the panel does not know what the keyboard holds
                reading    it is being read
                saved      nothing is waiting: what the page shows is what the keyboard holds
                pending    something was changed and not sent yet
                sending    it is being written
                failed     the last write went wrong: what was changed is still waiting
    pending     true as long as something is waiting, whatever the status
    changes     how many settings, keys, colours or macros are waiting. null: it cannot be told yet
    error       the code of what went wrong, or of what will prevent it from being sent
    locked      "risk" or "replace": the user has to accept something first (locks.py). null: nothing to accept
    rev         another text as soon as anything above, or the data itself, has changed

A live feature has nothing to send: its status says how it goes (live.py), nothing of it ever waits, and its settings stay on this PC.

A change not sent yet (a draft) belongs to the user: it stays when the keyboard leaves. What the keyboard holds
belongs to that very keyboard: it is forgotten as soon as it leaves (hw.Link), then compared again once read."""

import contextlib
import threading

from ..hw import devices
from . import schema
from .errors import NOT_SENT, BadData, CoreError, code_of
from .live import Widgets
from .tasks import Cancelled


class Board:
    def __init__(self, registry, session, log=lambda m: None):
        self.registry, self.session, self.log = registry, session, log
        self._lock = threading.RLock()               # for the four tables below; never held during an exchange
        self._drafts, self._errors, self._doing = {}, {}, {}
        self._live = {}                              # id -> (link.plug, what that keyboard answered)
        self._count = {}
        self.sent = lambda name, data: None          # called after each successful send(): the panel keeps it
        self.noted = lambda name, data: None         # ... and when only what this PC knows of it has changed: a name
        self.last_sent = lambda name: None           # ... and gives it back, when a keyboard cannot tell by itself
        self.widgets = Widgets(registry, session, self.touch, log)       # the live features
        for f in registry:
            if f.greets:
                session.on_arrival(f.id, lambda t, f=f: self._greet(f, t), f.every_s,
                                   lambda kb, f=f: not f.needs - devices.abilities(kb))

    def touch(self, name):
        """Something the page shows about this feature has changed: its `rev` does too."""
        self._count[name] = self._count.get(name, 0) + 1

    # ------------------------------------------------------------ what the keyboard says of itself
    def live(self, name):
        """The last answer of the keyboard on the cable to this feature, or None."""
        plug, answer = self._live.get(name, (0, None))
        return answer if self.session.link.holds(plug) else None

    def _keep_live(self, name, answer):
        """Only during an exchange: copies.plug is then the keyboard that has just answered."""
        with self._lock:
            self._live[name] = (self.session.copies.plug, answer)
            self.touch(name)
            self._settle(name)

    def _greet(self, f, t):
        answer = f.greet(t, self.log)
        self._keep_live(f.id, answer)
        return bool(answer)

    def _absent(self, f):
        kb = self.session.link.keyboard
        return bool(kb) and (bool(f.needs - self.session.abilities) or
                             f.greets and not self.session.waiting(f.id) and not self.live(f.id))

    def _known(self, f):
        """What the feature compares a change with: the keyboard's blocks, and its answer or what it got last."""
        return self.session.copies, self.live(f.id) if f.greets else self.last_sent(f.id)

    # ------------------------------------------------------------ where a feature stands
    def state(self, name):
        f, kb = self.registry[name], self.session.link.keyboard
        if name in self.widgets:
            status, error = self.widgets.state(name)
            return {"status": status, "pending": False, "changes": 0, "error": error, "locked": None,
                    "rev": "%d.%d.%s.%s" % (self.session.link.plug if kb else 0, self._count.get(name, 0), status, error)}
        known = self._known(f)
        with self._lock:
            draft, failure, doing, count = (t.get(name) for t in (self._drafts, self._errors, self._doing, self._count))
        changes, error = 0, failure
        if draft is not None:
            try:
                changes = f.difference(draft, *known)
            except ValueError as e:                  # it cannot be sent as it is
                changes, error = None, failure or code_of(e)
        pending, absent = changes != 0, self._absent(f)
        locked = self.session.locks.missing(kb, "screen.write" in f.needs) if kb and not absent else None
        status = (doing or ("reading" if f.greets and self.session.waiting(name) else
                            "absent" if absent else
                            "failed" if pending and failure else
                            "pending" if pending else
                            "saved" if f.known(*known) else "unread"))
        return {"status": status, "pending": pending, "changes": changes, "error": error if pending else None, "locked": locked,
                "rev": "%d.%d.%d.%s.%s" % (self.session.link.plug if kb else 0, self.session.copies.count, count or 0, status, locked)}

    def states(self):
        """All of them at one and the same moment: what goes in one write is over in all of them, or in none."""
        with self._lock:
            return {f.id: self.state(f.id) for f in self.registry}

    def full(self, name):
        """The same, with the data. data: what the page shows; held: what the keyboard holds (null: not known, or nothing that
        means something); unread, for a block: the panel does not know what it holds. That is never the same as an empty table.
        A live feature: data is its settings, live what it shows (live.py)."""
        f, out = self.registry[name], self.state(name)
        if name in self.widgets:
            return dict(out, data=self.widgets.settings(name), held=None, live=self.widgets.account(name), unread=False, readable=True)
        copies, live = self._known(f)
        with self._lock:
            draft = self._drafts.get(name)
        return dict(out, data=self._shown(f) if draft is None else dict(schema.defaults(f.settings), **draft),
                    held=f.held(copies, live), live=live if f.greets else None, unread=f.kind == "block" and not f.known(copies, live),
                    readable=not any(copies.cannot(b) for b in f.reads()))

    def _shown(self, f):
        """The data the page shows when the user has not changed anything: what the keyboard holds, or what it got
        last from the panel, or the default settings. A block that was read and means nothing never got anything."""
        known = self._known(f)
        data = f.held(*known)
        if data is None and not (f.kind == "block" and f.known(*known)):
            data = self.last_sent(f.id)
        return dict(schema.defaults(f.settings), **{k: v for k, v in (data or {}).items() if k in f.settings or not f.settings})

    def shown(self, name):
        """What this keyboard has, as far as the panel knows; the default settings otherwise. Never a change that waits."""
        return self._shown(self.registry[name])

    def wanted(self, name):
        """What a write of this feature would send now: the change that is waiting, or what the page shows."""
        return self.full(name)["data"]

    # ------------------------------------------------------------ changes not sent yet
    def draft(self, name, data):
        """Keeps what the user changed. None forgets it. What is put back by hand as it was shown without any change is not one
        any more, whatever else a write of this feature would do. During an exchange about it, it is too early to say."""
        f = self.registry[name]
        if name in self.widgets:
            raise BadData("nothing of it waits: its settings are followed at once, see set()")
        data = None if data is None else f.check(data)
        with self._lock:
            still = name not in self._doing
            if data is None or still and f.kind == "block" and data == self._shown(f):
                self._drafts.pop(name, None)
            else:
                self._drafts[name] = data
            self._errors.pop(name, None)
            self.touch(name)
            if still:
                self._settle(name)

    def drop(self, names):
        """Forgets what was changed in all of them. Whoever looks sees them all waiting, or none."""
        with self._lock:
            for name in names:
                self.draft(name, None)

    def _settle(self, name):
        """A change that ends up being what the keyboard holds is not one any more. It is still kept when the page
        would show something else without it: no clock wanted, on a keyboard that has none but could have one. What only this
        PC knows (the name of a macro) never waits: there is nothing to send, and the panel keeps it at once."""
        f, draft = self.registry[name], self._drafts.get(name)
        try:
            if draft is None or f.difference(draft, *self._known(f)) != 0 or not f.same(draft, self._shown(f)):
                return
        except ValueError:                           # not valid yet: the user is still at it
            return
        if f.recalls and draft != self._shown(f):
            self.noted(name, draft)
        self._drafts.pop(name)
        self._errors.pop(name, None)
        self.touch(name)

    # ------------------------------------------------------------ the settings that this PC keeps
    def set(self, name, data):
        """The settings of a live feature that the user has just changed: kept, then followed at once. Nothing to send."""
        if name not in self.widgets:
            raise BadData("the keyboard keeps its settings: draft(), then send()")
        self.widgets.set(name, data)

    # ------------------------------------------------------------ exchanges with the keyboard
    @contextlib.contextmanager
    def working(self, names, what="sending", forget=True, over=()):
        """Around an exchange about these features. If it ends well, what was waiting when it began is forgotten;
        if it does not, it stays, with the code of the error when it was being sent. over: the features whose own block goes
        with theirs. What was waiting for them would undo what was just sent: it is forgotten too, at the same moment."""
        with self._lock:
            before = {n: self._drafts.get(n) for n in [*names, *over]}
            for n in names:
                self._doing[n] = what
                self.touch(n)
        well, error = False, None
        try:
            yield
            well = True
        except Cancelled:                            # nothing was sent, and nothing went wrong
            raise
        except Exception as e:
            error = code_of(e)
            raise
        finally:
            with self._lock:
                for n in names:
                    self._doing.pop(n, None)
                    if what == "sending" and (well or error):
                        self._errors.pop(n, None)
                        if error and error not in NOT_SENT:
                            self._errors[n] = error
                for n in before if well and forget else ():
                    if self._drafts.get(n) is before[n]:             # not changed again meanwhile
                        self._drafts.pop(n, None)
                        self._errors.pop(n, None)
                for n in before:
                    self.touch(n)
                for n in [n for n in self._drafts if n not in self._doing]:      # other features may be about the same blocks
                    self._settle(n)

    def read(self, names, keep=False):
        """Reads what the keyboard holds, in one exchange: {block: bytes, or None if it cannot give it}. keep: the
        changes not sent yet are kept, and compared with it; otherwise what the keyboard holds takes their place."""
        blocks = list(dict.fromkeys(b for n in names for b in self.registry[n].reads()))         # each one once
        with self.working(names, "reading", forget=not keep):
            return self.session.run(lambda t: {b: self.session.copies.read(t, b) for b in blocks})

    def send(self, name, data=None, again=False):
        """Writes what is waiting, or `data`, into the keyboard's own memory. A layer of the screen does not go
        this way: it is written with the rest of the screen. again: when nothing is waiting, what the page shows goes once
        more, because a keyboard may be doing something else without a word (an effect chosen with Fn). Never before it was
        read: what the page shows is not this keyboard's own until then."""
        f = self.registry[name]
        with self._lock:
            data = self._drafts.get(name) if data is None else data
            if data is None and again and f.reads() and self._sure(f):
                data = self.wanted(name)
        if data is None or not f.reads():
            raise BadData("nothing to send")
        f.verify(data)                               # before the keyboard is opened
        if again:
            with self._lock:
                self._drafts.setdefault(name, data)  # it waits until it went through, like any change
        over = [g.id for g in self.registry if set(g.reads()[:1]) & set(f.reads()[1:])]
        with self.working([name], over=over):
            self.session.run(lambda t: f.write(t, self.session.copies, data))
        self.sent(name, data)

    def _sure(self, f):
        """Is what the page shows really what this keyboard should hold: read from it, or, when its firmware cannot give it back,
        what it got last from the panel?"""
        return f.known(*self._known(f)) or any(self.session.copies.cannot(b) for b in f.reads()) and self.last_sent(f.id) is not None

    def act(self, name, action):
        """A button that does something at once, on a keyboard that knows this feature."""
        f = self.registry[name]
        if action not in f.actions:
            raise BadData("invalid action")

        def allowed():
            if self._absent(f) or f.greets and not self.live(name):
                raise CoreError("%s: this keyboard cannot do it" % name, "not_supported")

        def run(t):
            allowed()                                # another keyboard may have come just now
            self._keep_live(name, f.code.act(t, action, self.log))
        allowed()
        self.session.run(run)
