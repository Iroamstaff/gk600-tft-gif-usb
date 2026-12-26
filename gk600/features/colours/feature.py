# SPDX-License-Identifier: MIT
"""A colour for each key (block 04 23, read with 04 22): 576 bytes, [number, red, green, blue] at the number of the key x 4,
AA 55 at 574. An entry without its number: no program ever gave a colour to that key. It is as dark as a black one, but black
was asked for.

These colours only show in one mode of the lighting (block 04 13, effect 80), which also holds their brightness. So both
blocks are sent, in the order of MSI's software: the colours, then the mode. Whatever the lighting was doing is over."""

from ...core.errors import BadData
from ...core.schema import number, rgb
from ...hw import keys, lights
from ...hw.blocks import TABLE, trailer_ok

END = b"\xAA\x55"
BRIGHTNESS = 5


def pack(table):
    """{number of a key: colour} -> its block."""
    out = bytearray(TABLE)
    for n, colour in table.items():
        n, three = number(n, 1, keys.LAST, "key number"), rgb(colour)
        for i in keys.both(n):
            out[i * 4:i * 4 + 4] = bytes((i,) + three)
    out[574:576] = END
    return bytes(out)


def unpack(raw):
    """The block -> {number of a key: "#rrggbb"}."""
    return keys.fold({n: "#%02x%02x%02x" % tuple(raw[n * 4 + 1:n * 4 + 4]) for n in range(1, keys.LAST + 1) if raw[n * 4] == n})


def build(data):
    if not isinstance(data.get("colours"), dict):
        raise BadData("invalid colours")
    return {"colours": pack(data["colours"]),
            "lighting": lights.pack(lights.PER_KEY, brightness=number(data.get("brightness", BRIGHTNESS), 1, 5, "brightness"))}


def parse(raw):
    """shown: showing them is the last thing a program asked for. The brightness is theirs then; otherwise it is the one the
    keyboard has now, for them to start with."""
    mode = lights.unpack(raw["lighting"]) or {"effect": None, "brightness": 0}
    table = unpack(raw["colours"]) if trailer_ok("colours", raw["colours"]) else {}
    return {"colours": {str(n): c for n, c in table.items()}, "shown": mode["effect"] == lights.PER_KEY,
            "brightness": mode["brightness"] if 1 <= mode["brightness"] <= 5 else BRIGHTNESS}


def count(new, old):
    """How many keys change, and the brightness. That the keyboard will show them again goes without saying, unless it is all
    there is to send."""
    a, b = new["colours"], old["colours"]
    n = sum(a.get(k) != b.get(k) for k in {**a, **b}) + (old["shown"] and new["brightness"] != old["brightness"])
    return n or int(not old["shown"])
