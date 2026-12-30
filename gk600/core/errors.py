# SPDX-License-Identifier: MIT
"""errors.py - what can go wrong above the keyboard.

Same rule as in gk600/hw/errors.py: a decision is taken from the code, never from the words, which are for the
log. The page shows its own sentence for each code ("e_" + code). A feature may have codes of its own: their
sentences are in its fr.json and en.json."""

from ..hw.errors import CODES as HW_CODES, HwError

CODES = dict(HW_CODES, **{
    "busy": "a long write is going on",
    "timeout": "the keyboard was not switched off and on in time",
    "risk_needed": "an untested keyboard, and the user has not accepted the risk",
    "risk_word": "not the word the warning asks for",
    "risk_changed": "not the keyboard the warning was about any more",
    "not_validated": "this screen write was never confirmed with this firmware",
    "frieren": "the write would replace the Frieren Edition's artwork",
    "foreign_art": "the write would replace the artwork of another keyboard",
    "no_reference": "the backup of a GK600's screen is missing, damaged or too short",
    "bad_file": "a picture or an animation that cannot be read",
    "too_long": "more than the keyboard can hold",
    "trial_open": "a wiring of the screen is being tried: it has to be kept or taken back first",
    "internal": "a bug: the panel's log has the details",
})

NOT_SENT = {"no_keyboard", "several", "incompatible", "conflict", "in_use", "busy", "risk_needed", "not_validated", "frieren",
            "foreign_art", "no_reference", "no_ability", "trial_open"}           # refused before anything was sent: it can be tried again as it is


class CoreError(HwError):
    """An error of the core, of a feature or of the panel. It always has a code."""

    def __init__(self, message, code):
        super().__init__(message, code)


class BadData(ValueError):
    """Something the page or a file gave is not valid. Nothing was sent."""

    code = "bad_request"


class TooLong(BadData):
    code = "too_long"


def code_of(error):
    """The code of any exception: its own, or a general one."""
    return getattr(error, "code", None) or ("bad_request" if isinstance(error, ValueError) else "failed")
