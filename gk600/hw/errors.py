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
}


class HwError(Exception):
    """code: one of CODES (None: raised by older code, which only has a text)."""

    def __init__(self, message="", code=None):
        super().__init__(message)
        self.code = code


class NotSupported(HwError):
    def __init__(self, message="", code="not_supported"):
        super().__init__(message, code)
