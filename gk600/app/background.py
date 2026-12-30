# SPDX-License-Identifier: MIT
"""background.py - the panel without its window: only as long as a live feature is turned on (gk600/core/live.py).

    background.start(...)       from now on there may be an icon beside the clock of Windows. The server says so, once it is there
    background.look()           something changed: the icon comes, goes, or says something else. From any thread, without waiting
    background.stays            the icon is really there: the panel goes on without a page
    background.info()           what the page may show of it
    background.close()          the end

When no live feature is turned on, nothing of this exists: the panel stops a few seconds after its window was closed. It is the same
on another system than Windows, and when the taskbar does not take the icon: a panel that nobody can see nor close never stays."""

import threading
import traceback

from ..core import BadData, CoreError
from . import page, windows

OPEN, PAUSE, QUIT = "open", "pause", "quit"              # what the menu of the icon offers
KEPT = "background"                                      # in state.json: the language of the interface, once the page has said it


class Background:
    def __init__(self, panel):
        self.panel, self.widgets = panel, panel.board.widgets
        self.icon = None
        self.make = windows.Tray if windows.HERE else None           # replaced in tests
        self.open = self.leave = lambda: None
        self._started, self._lock = False, threading.Lock()
        self.widgets.on_change = self.look

    def start(self, open, leave):
        """open(): the window of the panel, or a new one. leave(): the user closes the panel; a CoreError: not now."""
        self.open, self.leave, self._started = open, leave, True
        self.look()

    @property
    def stays(self):
        icon = self.icon
        return bool(icon and icon.shown)

    @property
    def lang(self):
        kept = self.panel.state.data.get(KEPT)
        lang = kept.get("lang") if isinstance(kept, dict) else None
        return lang if lang in page.LANGS else windows.language()

    def info(self):
        """on: a live feature is turned on, and this keyboard can do it, or may. paused: the user wants nothing on the screen for now.
        tray: the icon is there, and closing the window does not stop the panel. lang: the one of its menu."""
        return {"on": self.widgets.on, "paused": self.widgets.paused, "tray": self.stays, "lang": self.lang}

    def set(self, paused=None, lang=None):
        """What the page asks. What is not said does not change."""
        if not isinstance(paused, (bool, type(None))) or lang not in (None, *page.LANGS):
            raise BadData("invalid data")
        if lang is not None and lang != self.lang:
            self.panel.state.data[KEPT] = {"lang": lang}
            self.panel.state.save()
        if paused is not None:
            self.widgets.pause(paused)
        self.look()

    def look(self):
        with self._lock:
            wanted = self._started and self.make and self.widgets.on
            if wanted and not self.icon:
                self.icon = self.make(page.ICON, self.title, self.menu, self.choose, self.finish)
                windows.when_closed(self.finish)
                self.panel.log("in the background: the icon beside the clock")
            elif self.icon and not wanted:
                self._take_away()
            elif self.icon:
                self.icon.tell()

    def _take_away(self):
        """With the lock held. The icon that goes away, or None."""
        icon, self.icon = self.icon, None
        if icon:
            windows.when_closed(None)
            icon.close()
            self.panel.log("in the background: over")
        return icon

    def close(self):
        with self._lock:
            self._started, icon = False, self._take_away()
        if icon:                                                     # not with the lock: it may be waiting for it
            icon.close(wait=2.0)

    # ------------------------------------------------------------ what the icon says, and what is done with it
    def _word(self, name):
        return page.words(self.lang)["tray." + name]

    def title(self):
        return "%s\n%s" % (windows.NAME, self._word("paused" if self.widgets.paused else "on"))

    def menu(self):
        return [(OPEN, self._word("open"), True), None,
                (PAUSE, self._word("resume" if self.widgets.paused else "pause"), True), None,
                (QUIT, self._word("quit"), not self.panel.session.busy)]

    def choose(self, name):
        """In the icon's own thread: whatever happens, the icon stays."""
        try:
            if name == PAUSE:
                self.widgets.pause(not self.widgets.paused)
            else:
                {OPEN: self.open, QUIT: self.leave}[name]()
        except CoreError as e:                                       # a long write has just begun
            self.panel.log("the icon beside the clock: %s" % e)
        except Exception:
            self.panel.log("the icon beside the clock: internal error\n%s" % traceback.format_exc())

    def finish(self):
        """Windows ends this program in a few seconds: its black window was closed by hand, or the user leaves. What is on the
        keyboard's screen goes first."""
        if self.panel.session.busy:                                  # a long write is cut whatever we do
            self.close()
        else:
            self.panel.close()
