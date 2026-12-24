# SPDX-License-Identifier: MIT
"""Demonstration, for the tests only: one switch for the three locks a player wants (Windows, Alt + F4, Alt + Tab)."""

END = b"\xAA\x55"


def build(data, base=None):
    p = bytearray(base or bytes(62) + END)
    p[2:5] = bytes([1 if data["on"] else 0]) * 3
    p[8] = data["response"]
    return bytes(p)


def parse(raw):
    return {"on": all(raw[2:5]), "response": min(5, max(1, raw[8]))} if raw[62:64] == END else None
