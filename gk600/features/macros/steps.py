# SPDX-License-Identifier: MIT
"""steps.py - what a macro does, step by step: 4 bytes for each one, the way MSI's software writes them (DeviceDriver.exe of its
driver 1.0.0.8).

    00 00 usage B0        a key goes down               {"t": "down", "code": 4}
    00 00 usage 30        it is released                {"t": "up", "code": 4}
    00 00 button 90       the same, for the mouse       {"t": "mdown", "button": "left"}
    00 00 button 10                                     {"t": "mup", "button": "left"}
    low high 00 50        a pause, 10 to 65535 ms       {"t": "delay", "ms": 20}
    anything else         kept as it is                 {"t": "raw", "bytes": "000001a0"}

The keyboard takes them two by two: an event, and how long to wait after it (0x263C of the Frieren V1.17 firmware, run in an
emulator). So each event has its pause, the last one too: pack() adds the ones that are missing. A pause without an event
before it, at the very beginning, puts all of them out of step: the first event is taken for a pause of several minutes, and
nothing is played. It is written as it is given; the page never makes one, and warns when there is one."""

from ...core.errors import BadData
from ...core.schema import number
from ...hw.actions import USAGE_CODES

BUTTONS = {"left": 1, "right": 2, "middle": 4}
SHORTEST, LONGEST = 10, 65535
PAUSE, MOST = 0x50, 0x0FFFFFFF                      # the keyboard counts on 28 bits; MSI's software never writes more than 16
_KINDS = {"down": 0xB0, "up": 0x30, "mdown": 0x90, "mup": 0x10}
_NAMES = {kind: name for name, kind in _KINDS.items()}
_BUTTONS = {mask: name for name, mask in BUTTONS.items()}


def is_pause(step):
    return step[3] & 0xF0 == PAUSE


def _length(step):
    """Of a pause, in ms."""
    return int.from_bytes(step, "little") & MOST


def _pause(ms):
    return (PAUSE << 24 | ms).to_bytes(4, "little")


def _one(s):
    """A step, as the page and the profiles say it -> its 4 bytes. BadData when it is none."""
    kind = s.get("t") if isinstance(s, dict) else None
    if kind == "delay":
        return _pause(min(LONGEST, max(SHORTEST, number(s.get("ms", SHORTEST), 0, 10 ** 7, "delay"))))
    if kind in ("down", "up"):
        code = number(s.get("code"), 1, 0xFF, "macro key")
        if code not in USAGE_CODES:
            raise BadData("invalid macro key")
        return bytes((0, 0, code, _KINDS[kind]))
    if kind in ("mdown", "mup"):
        mask = BUTTONS.get(str(s.get("button")))
        if mask is None:
            raise BadData("invalid macro mouse button")
        return bytes((0, 0, mask, _KINDS[kind]))
    if kind == "raw":
        try:
            raw = bytes.fromhex(s.get("bytes", ""))
        except (TypeError, ValueError):
            raise BadData("invalid macro step")
        if len(raw) == 4:
            return raw
    raise BadData("invalid macro step")


def pack(steps):
    """Steps -> [4 bytes, 4 bytes...]: after each event its pause, the shortest one when none was given; two in a row are one."""
    out = []
    for step in map(_one, steps):
        after = is_pause(out[-1]) if out else None           # None: nothing before it
        if is_pause(step) and after:
            two = _length(out[-1]), _length(step)
            out[-1] = _pause(min(sum(two), MOST if max(two) > LONGEST else LONGEST))
            continue
        if not is_pause(step) and after is False:
            out.append(_pause(SHORTEST))
        out.append(step)
    if out and not is_pause(out[-1]):
        out.append(_pause(SHORTEST))
    return out


def _said(step):
    """4 bytes -> what the page and the profiles call it. What this project does not write itself comes back as it was."""
    low, code, kind = step[0] | step[1] << 8, step[2], step[3]
    if kind == PAUSE and not code and low >= SHORTEST:
        return {"t": "delay", "ms": low}
    name = None if low else _NAMES.get(kind)
    if name in ("down", "up") and code in USAGE_CODES:
        return {"t": name, "code": code}
    if name in ("mdown", "mup") and code in _BUTTONS:
        return {"t": name, "button": _BUTTONS[code]}
    return {"t": "raw", "bytes": step.hex()}


def unpack(raw):
    """The bytes of a macro -> its steps."""
    return [_said(bytes(raw[i:i + 4])) for i in range(0, len(raw) - 3, 4)]
