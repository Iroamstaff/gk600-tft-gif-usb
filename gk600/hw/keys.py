# SPDX-License-Identifier: MIT
"""keys.py - the numbers of the keys, which are also those of their lights.

A block with something for each key (keys, Fn layer, colours: blocks.TABLE bytes) has 4 bytes for each of them, at its
number x 4. The numbers are the ones of MSI's software; where each key is, and what is written on it, is in
panneau/gk600_layout.py.

Two keys have two numbers, depending on the firmware and on the layout: Home (117 in MSI's file, 113 in the key matrix of
the Frieren V1.17), and the ISO key left of Enter (110 there, while MSI's own French profile lights it through the US
backslash, 67). The same thing is written under both; the one that has no key behind it is never used. Above this
layer, a key only has the first one."""

LAST = 142                      # entry 143 holds the AA 55 end mark
FN = 96                         # it opens the other layer: the keyboard needs it, and nothing else can be given to it
SECOND = {117: 113, 67: 110}    # number -> the other one of the same key
_FIRST = {v: k for k, v in SECOND.items()}


def first(n):
    """The number the panel uses for this key."""
    return _FIRST.get(n, n)


def both(n):
    """Every number to write for this key."""
    n = first(n)
    return (n, SECOND[n]) if n in SECOND else (n,)


def fold(table):
    """{number: value} read from the keyboard -> the same with first numbers only."""
    out = dict(table)
    for n, other in SECOND.items():
        if other in out and n not in out:
            out[n] = out[other]
        out.pop(other, None)
    return out
