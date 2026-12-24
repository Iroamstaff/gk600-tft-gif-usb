# SPDX-License-Identifier: MIT
"""tasks.py - the long writes (the pages of the screen's memory): what they are doing, and how far they are.

A task is a list of steps, done one after the other:

    gif        04 72, the pages of the GIF
    restart    the user switches the keyboard off ("wait": "off"), then on ("wait": "on")
    check      04 18, until the keyboard is ready
    screen     04 38, the pages of the screen's memory

Each step counts its own pages: `done` goes up when the keyboard acknowledges one, `total` is what this step has to
send. All of them acknowledged is not a success yet: the keyboard must also accept the end of the transfer. A step
is only "done" once its work came back without an error, and the task once its last step is."""

import contextlib
import secrets
import threading
import time
import traceback

from .errors import CoreError, HwError, code_of

ENDS = ("done", "error", "cancelled")


class Cancelled(Exception):
    """The user gave up, before anything was written."""


class Step:
    def __init__(self, name, total=0):
        self.name, self.total = name, total
        self.state, self.done, self.wait, self.t0 = "waiting", 0, None, None

    def progress(self, done, total, elapsed=None):
        """What hw.protocol.send_pages calls after each page acknowledged."""
        self.done, self.total = done, total

    def info(self):
        out = {"id": self.name, "state": self.state}
        if self.total:
            out.update(done=self.done, total=self.total)
        if self.wait and self.state == "running":
            out["wait"] = self.wait
        return out


class Task:
    def __init__(self, kind, steps):
        """steps: [name or (name, pages)]."""
        self.id, self.kind = secrets.token_hex(4), kind
        self.steps = [Step(*((s,) if isinstance(s, str) else s)) for s in steps]
        self.current = None                          # the Step being done, or the last one
        self.state = "running"
        self.error, self.detail = None, ""
        self.keyboard, self.risk, self.told = None, None, False      # set by locks.py
        self.cancel = threading.Event()
        self._lock = threading.Lock()                # a cancel is accepted, or a step begins: never both

    @property
    def active(self):
        return self.state not in ENDS

    def __getitem__(self, name):
        return next(s for s in self.steps if s.name == name)

    def finished(self, name):
        """True when this step was there and went to its end."""
        return any(s.name == name and s.state == "done" for s in self.steps)

    @contextlib.contextmanager
    def step(self, name):
        """Around the work of a step. Leaving it without an error is what makes it done."""
        s = self[name]
        with self._lock:
            if self.cancel.is_set():
                raise Cancelled()
            self.current, s.state, s.t0 = s, "running", time.monotonic()
        try:
            yield s
        except Cancelled:
            s.state = "cancelled"
            raise
        except BaseException:
            s.state = "failed"
            raise
        s.state = "done"

    def run(self, work, log):
        """work(task), from start to end, in the caller's thread. Never raises: the page reads `error`."""
        log("job %s started: %s" % (self.id, self.kind))
        try:
            work(self)
            state = "done"
            log("job %s done" % self.id)
        except Cancelled:
            state = "cancelled"
            log("job %s cancelled" % self.id)
        except HwError as e:
            self.error, self.detail, state = code_of(e), str(e), "error"
            log("job %s error: %s" % (self.id, e))
        except Exception as e:                       # a bug: keep the panel alive, show the cause
            self.error, self.detail, state = "internal", "%s: %s" % (type(e).__name__, e), "error"
            log("job %s internal error:\n%s" % (self.id, traceback.format_exc()))
        self.state = state                           # last: whoever sees the end sees all the rest

    def wait(self, seconds):
        """Sleeps, unless the user cancels meanwhile."""
        if self.cancel.wait(seconds):
            raise Cancelled()

    def ask_cancel(self):
        """Only as long as no page is on its way: a write cut in the middle would leave half a screen."""
        with self._lock:
            if self.active and (self.current is None or self.current.name in ("restart", "check")):
                self.cancel.set()
            return self.cancel.is_set()

    def snapshot(self):
        """For the page. done, total and eta are those of the current step."""
        s = self.current
        spent = time.monotonic() - s.t0 if s and s.t0 is not None else 0.0
        return {"id": self.id, "kind": self.kind, "state": self.state, "step": s.name if s else None,
                "steps": [x.info() for x in self.steps], "done": s.done if s else 0, "total": s.total if s else 0,
                "eta": round(spent / s.done * (s.total - s.done)) if s and s.done and self.active else None,
                "error": self.error, "detail": self.detail, "risk": self.risk}


def busy(task):
    """The error of whoever wants the keyboard while a task has it."""
    return CoreError("a write is in progress (%s)" % task.kind, "busy")
