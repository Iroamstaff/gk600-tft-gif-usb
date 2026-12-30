# SPDX-License-Identifier: MIT
"""errors.py - what can go wrong with the keyboard.

Every error of this layer carries a code. The text is for the log and for the reader: no decision is ever
taken from its words. The panel shows its own sentence for each code ("e_" + code in the page)."""

CODES = {
    "no_keyboard": "no supported keyboard on the cable",
    "several": "more than one keyboard on the cable",
    "incompatible": "a keyboard of the same family, but with another screen and other commands",
    "conflict": "another program that drives the keyboard is running",
    "in_use": "the keyboard is there but cannot be opened",
    "lost": "the keyboard went away in the middle of an exchange",
    "not_idle": "the keyboard is still waiting for the end of an earlier transfer",
    "write_failed": "the keyboard refused a write, or stopped answering during one",
    "check_failed": "what the keyboard holds is not what was sent, or it changes at each read",
    "not_supported": "this firmware cannot read that block",
    "bad_request": "the data is not valid: nothing was sent",
    "failed": "anything else",
    "no_ability": "this firmware does not have that command",
    "occupied": "the screen has not finished something, or a wiring is being tried: to ask again a little later",
    "screen_away": "the screen is off, or shows a menu, a GIF or a write: nothing can be drawn over it",
    "needs_restart": "the screen will not take this before the keyboard is switched off and on",
    "trial_same": "the wiring to try is the one in use",
    "trial_over": "the wiring that was tried is not on trial any more",
}

ANSWERED = {"no_ability", "occupied", "screen_away", "needs_restart", "trial_same", "trial_over"}      # the keyboard said no, properly:
#                                              nothing is left half done, it can be asked something else at once


class HwError(Exception):
    """code: one of CODES (None: raised by older code, which only has a text)."""

    def __init__(self, message="", code=None):
        super().__init__(message)
        self.code = code


class NotSupported(HwError):
    def __init__(self, message="", code="not_supported"):
        super().__init__(message, code)
