# SPDX-License-Identifier: MIT
"""The standby clock of a theme. Only the clock firmware (a modified V1.17) draws it.

Its pictures come with the theme (resource.py). Here the user chooses after how long it shows, when the screen turns
off and between which hours it is dark. The panel asks that firmware for its state (04 CB) when the keyboard arrives,
then once an hour, and sets its time when it is wrong (04 28: RAM and clock chip, no flash is worn)."""

import datetime

from ...core.errors import CoreError
from ...hw import protocol
from . import resource

KEYS = ("idle_s", "off_s", "night_on", "night_off")
OFF = {"on": False}
LATE_S = 5                      # further than that from the PC's time, it is set again


def check(data):
    """feature.json checks the settings one by one; this, that they go together."""
    resource.check_options(dict(resource.DEFAULTS, **{k: data[k] for k in KEYS}))
    return data


def layer(data, ctx):
    """The theme's clock with these settings. None: the theme has no clock, or the user does not want it."""
    art = ctx.asset("clock") if data["on"] else None
    return None if art is None else resource.with_options(art, **{k: data[k] for k in KEYS})


def verify_asset(data):
    """The clock of a theme made by someone else: ValueError when it cannot be drawn safely."""
    resource.with_options(resource.verify(data).b)


def held(answer):
    """The settings of the clock the keyboard holds. None: it holds none."""
    return dict({k: answer[k] for k in KEYS}, on=True) if answer["resource"] else None


def means(data):
    """No clock is no clock, whatever its settings."""
    return data if data and data["on"] else OFF


def picture(blob, name):
    """What the screen will show right now, from the very bytes that are ready to be written."""
    return resource.Clock(blob).image(datetime.datetime.now(), night=name == "night")


def _answer(s):
    return dict(s, time=s["time"].strftime("%H:%M:%S") if s["time"] else None) if s else None


def greet(t, log, set_time=False):
    """What the clock firmware says of itself, once its time is right. None: this firmware has no clock."""
    s = protocol.ask_clock(t)
    if s:
        late = (datetime.datetime.now() - s["time"]).total_seconds() if s["time"] else None
        log("clock: %s, clock chip: %s, pictures: %s" % (
            "the keyboard has no time" if late is None else "the keyboard is %.1f s %s" % (abs(late), "late" if late > 0 else "early"),
            "yes" if s["chip"] else "no", "yes" if s["resource"] else "none written"))
        if set_time or late is None or abs(late) > LATE_S:
            protocol.set_time(t, log=log)
            s = protocol.ask_clock(t) or s
    return _answer(s)


def act(t, action, log):
    if action == "sync":
        answer = greet(t, log, set_time=True)
    elif action == "hide":
        answer = _answer(protocol.ask_clock(t, protocol.HIDE))
    else:
        greet(t, log)
        answer = _answer(protocol.ask_clock(t, protocol.SHOW, action))
    log("clock: %s%s" % (action, "" if answer else " refused"))
    if not answer:
        raise CoreError("the keyboard refused: no clock written yet, a menu is open or the screen is off", "clock")
    return answer
