# SPDX-License-Identifier: MIT
"""lights.py - the block that says how the keyboard is lit (written with 04 13, read with 04 12): 64 bytes.

    byte 0      the effect: 0 (off) to 19, or 80 (hex): each key has its own colour, from the block of the colours
    bytes 1-3   red, green, blue          byte 8    1: all the colours instead of that one
    byte 9      brightness, 1 to 5        byte 10   speed, 1 to 5        byte 11   direction, 0 to 3
    bytes 14-15 AA 55

It is what a program sent last. An effect chosen on the keyboard itself (with Fn) is not written there: nobody can read
it over USB."""

from .protocol import PACKET

EFFECTS = 20                    # 0 to 19, in the order of MSI's software
PER_KEY = 0x80                  # each key in its own colour
END = b"\xAA\x55"


def pack(effect, colour=(0, 0, 0), multicolour=False, brightness=0, speed=0, direction=0):
    p = bytearray(PACKET)
    p[0:4] = bytes((effect,)) + bytes(colour)
    p[8:12] = bytes((bool(multicolour), brightness, speed, direction))
    p[14:16] = END
    return bytes(p)


def unpack(raw):
    """What pack() was given, by name, or None when the keyboard holds nothing valid there: no program ever sent it any."""
    if len(raw) < 16 or raw[14:16] != END:
        return None
    return {"effect": raw[0], "colour": tuple(raw[1:4]), "multicolour": bool(raw[8]), "brightness": raw[9], "speed": raw[10], "direction": raw[11]}
