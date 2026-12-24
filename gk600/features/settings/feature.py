# SPDX-License-Identifier: MIT
"""The settings a GK600 keeps in its own memory (block 04 17, read with 04 16): 64 bytes.

    byte 2  Alt + Tab off       byte 5  Fn: 0 hold, 1 toggle          byte 8       key response, 1 to 5
    byte 3  Alt + F4 off        byte 6  sleep: 0 never, 1, 2, 3 =     bytes 62-63  AA 55
    byte 4  Windows key off             1, 5 and 30 minutes

The other bytes are not known. They stay what this keyboard holds."""

from ...core.errors import BadData

SIZE = 64
END = b"\xAA\x55"
SLEEP = (0, 1, 2, 3)            # never, 1 min, 5 min, 30 min


def _number(settings, name, low, high, what):
    """Profiles come from files: a number may be written as a text there."""
    try:
        n = int(settings.get(name, 2))
    except (TypeError, ValueError):
        raise BadData("invalid %s" % what)
    if not low <= n <= high:
        raise BadData("invalid %s" % what)
    return n


def build(settings, base=None):
    """The block to write. base: the one this keyboard holds. Without it, MSI's own block (byte 1 = 1)."""
    if base and len(base) >= SIZE and base[62:64] == END:
        p = bytearray(base[:SIZE])
    else:
        p = bytearray(SIZE)
        p[1] = 1
    p[2] = 1 if settings.get("no_alt_tab") else 0
    p[3] = 1 if settings.get("no_alt_f4") else 0
    p[4] = 1 if settings.get("no_win") else 0
    p[5] = 1 if settings.get("fn_toggle") else 0
    p[6] = _number(settings, "sleep", SLEEP[0], SLEEP[-1], "sleep time")
    p[8] = _number(settings, "debounce", 1, 5, "key response")
    p[62:64] = END
    return bytes(p)


def parse(raw):
    """What the block means, or None when the keyboard holds nothing valid."""
    if len(raw) < SIZE or raw[62:64] != END:
        return None
    return {"no_alt_tab": bool(raw[2]), "no_alt_f4": bool(raw[3]), "no_win": bool(raw[4]),
            "fn_toggle": bool(raw[5]), "sleep": raw[6] if raw[6] in SLEEP else 2,
            "debounce": raw[8] if 1 <= raw[8] <= 5 else 2}
