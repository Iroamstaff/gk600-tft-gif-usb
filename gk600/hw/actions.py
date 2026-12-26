# SPDX-License-Identifier: MIT
"""actions.py - what a key does, in one layer of the keyboard: 4 bytes for each key, at its number x 4 in the block of the
layer (blocks.py: "keys" is written with 04 11, "fnkeys" with 04 27).

    00 00 00 00           what it did at the factory            {"type": "default"}
    05 03 00 00           nothing any more                      {"type": "disabled"}
    02 mods usage 00      a key, alone or with others           {"type": "key", "mods": 10, "code": 22}
    02 mods 00 00         one of Ctrl, Shift, Alt, Win alone    {"type": "key", "mods": 0, "code": 224}
                          or several of them                    {"type": "key", "mods": 3, "code": 0}
    03 low high 00        a media key                           {"type": "media", "code": 205}
    01 01 mask 00         a button of the mouse                 {"type": "mouse", "button": "left"}
    01 03 step 00         its wheel, one notch                  {"type": "wheel", "dir": "up"}
    06 slot mode times    a macro, by its slot (0 to 99)        {"type": "macro", "index": 1, "mode": 0, "count": 1}
    anything else         kept as it is                         {"type": "raw", "bytes": "07112233"}

It is how MSI's software writes them, checked on the Frieren V1.17 firmware in an emulator. actions.json lists everything that can
be given to a key, with its names: the pages offer these lists, and nothing else is written, except what was read (raw)."""

import json
import os

DEFAULT = {"type": "default"}
MACRO_SLOTS = 100               # in the directory of their block
TIMES = 1                       # the one way of playing a macro that has a count
CTRL = 0xE0                     # Ctrl, Shift, Alt and Win as keys: the usages from here on, in the order of their bits

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "actions.json"), encoding="utf-8") as _f:
    _LISTS = json.load(_f)


def _entries(name):
    return [tuple(int(x, 16) if isinstance(x, str) and x.startswith("0x") else x for x in entry) for entry in _LISTS[name]]


# (code, name, name) for each of them; mouse and wheel: (this project's name for it, code, name, name); shortcuts: (mods, usage, name, name)
USAGES, MODS, MEDIA, MACRO_MODES = (_entries(n) for n in ("usages", "mods", "media", "macro_modes"))
MOUSE, WHEEL, SHORTCUTS = (_entries(n) for n in ("mouse", "wheel", "shortcuts"))
USAGE_CODES, MEDIA_CODES = ({entry[0] for entry in entries} for entries in (USAGES, MEDIA))
_BUTTONS, _STEPS = ({entry[0]: entry[1] for entry in entries} for entries in (MOUSE, WHEEL))
_NAMES = {(0x01, 0x01): ("mouse", "button", {code: name for name, code in _BUTTONS.items()}),
          (0x01, 0x03): ("wheel", "dir", {code: name for name, code in _STEPS.items()})}


def _number(a, name, low, high, default=None):
    """A number, even written as a text: profiles are files."""
    try:
        n = int(a.get(name, default))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("invalid %s" % name)
    if not low <= n <= high:
        raise ValueError("invalid %s" % name)
    return n


def pack(a):
    """What a key does -> its 4 bytes. ValueError when it is nothing a key can do."""
    kind = a.get("type") if isinstance(a, dict) else None
    if kind == "default":
        return bytes(4)
    if kind == "disabled":
        return b"\x05\x03\x00\x00"
    if kind == "key":
        mods, code = _number(a, "mods", 0, 0xFF, 0), _number(a, "code", 0, 0xFF, 0)
        if code and code not in USAGE_CODES or not code and not mods:
            raise ValueError("invalid key")
        if code >= CTRL and not mods:
            return bytes((0x02, 1 << code - CTRL, 0, 0))
        return bytes((0x02, mods, code, 0))
    if kind == "media":
        code = _number(a, "code", 1, 0xFFFF)
        if code not in MEDIA_CODES:
            raise ValueError("invalid media key")
        return bytes((0x03, code & 0xFF, code >> 8, 0))
    if kind in ("mouse", "wheel"):
        second, field, codes = (0x01, "button", _BUTTONS) if kind == "mouse" else (0x03, "dir", _STEPS)
        code = codes.get(str(a.get(field)))
        if code is None:
            raise ValueError("invalid %s" % kind)
        return bytes((0x01, second, code, 0))
    if kind == "macro":
        slot, mode = _number(a, "index", 0, MACRO_SLOTS - 1), _number(a, "mode", 0, len(MACRO_MODES) - 1, 0)
        return bytes((0x06, slot, mode, _number(a, "count", 1, 255, 1) if mode == TIMES else 1))
    if kind == "raw":
        try:
            entry = bytes.fromhex(a.get("bytes", ""))
        except (TypeError, ValueError):
            raise ValueError("invalid raw entry")
        if len(entry) == 4:
            return entry
    raise ValueError("invalid key setting")


def unpack(entry):
    """Its 4 bytes -> what a key does. Whatever this project does not know comes back as it was."""
    kind, b1, b2, b3 = entry = bytes(entry)
    code = b1 | b2 << 8
    if entry == bytes(4):
        return dict(DEFAULT)
    if entry == b"\x05\x03\x00\x00":
        return {"type": "disabled"}
    if kind == 0x02 and not b3 and b1 and not b2:
        alone = not b1 & b1 - 1
        return {"type": "key", "mods": 0 if alone else b1, "code": CTRL + b1.bit_length() - 1 if alone else 0}
    if kind == 0x02 and not b3 and b2 in USAGE_CODES:
        return {"type": "key", "mods": b1, "code": b2}
    if kind == 0x03 and not b3 and code in MEDIA_CODES:
        return {"type": "media", "code": code}
    if (kind, b1) in _NAMES and not b3:
        name, field, names = _NAMES[kind, b1]
        if b2 in names:
            return {"type": name, field: names[b2]}
    if kind == 0x06 and b1 < MACRO_SLOTS and b2 < len(MACRO_MODES) and (b3 or b2 != TIMES):      # 0 times: nobody writes that
        return {"type": "macro", "index": b1, "mode": b2, "count": b3 if b2 == TIMES else 1}
    return {"type": "raw", "bytes": entry.hex()}
