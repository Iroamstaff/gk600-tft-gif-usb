# SPDX-License-Identifier: MIT
"""The macros (block 04 15, opened with 04 19, read with 04 14): 100 slots, that the keys call by their number.

    0       100 x [where it is, 2 bytes, 00 00], FF FF FF FF for a slot without a macro
    400     each macro: how many steps, 2 bytes, 6 bytes at 0, then its steps, 4 bytes each (steps.py)

A macro keeps its slot: taking one away leaves a hole (None), and no other one moves. MSI's software writes FF FF FF FF for a macro without
steps, and leaves the slots after its last one at 0: here every slot without a macro gets the FF. The keyboard does not look whether
there is one in a slot (Frieren V1.17: an empty one makes it start again, or plays the others): the page warns before a macro that
a key still plays is taken away.

48 packets at most, AA 55 at the end of the last one: the firmware takes a 49th, but it goes over the start of the Fn layer.

The keyboard does not keep their names. The panel does, for this keyboard, as long as the macro is still the same: see recall()."""

from ...core import BadData, TooLong, changes
from ...hw.actions import MACRO_SLOTS as SLOTS
from ...hw.blocks import MACRO_PACKETS as PACKETS
from ...hw.protocol import PACKET
from . import steps

DIRECTORY, HEAD = SLOTS * 4, 8
CAPACITY = (PACKETS - 1) * PACKET                    # MSI's way of counting: there is always room for AA 55 in another packet
NONE, END = b"\xFF" * 4, b"\xAA\x55"
NAME = 40                                            # letters in a name, at most


def _packed(macros):
    """[{"name", "steps"} or None...] -> [the steps of each one, packed]"""
    if not isinstance(macros, list) or any(m is not None and not (isinstance(m, dict) and isinstance(m.get("steps") or [], list)) for m in macros):
        raise BadData("invalid macros")
    return [steps.pack((m or {}).get("steps") or []) for m in macros]


def _size(packed):
    return DIRECTORY + sum(HEAD + 4 * len(p) for p in packed if p)


def size(macros):
    """How many bytes they take, the directory included."""
    return _size(_packed(macros))


def packets(used):
    """How many packets these bytes make."""
    return -(-used // PACKET) + 1


def pack(macros):
    """The macros, by their slot -> the block. Never more than what the keyboard has room for: TooLong."""
    packed = _packed(macros)
    used = _size(packed)
    if len(packed) > SLOTS:
        raise TooLong("too many macros (%d at most)" % SLOTS)
    if used > CAPACITY:
        raise TooLong("macros too long: %d bytes, %d at most" % (used, CAPACITY))
    out, at = bytearray(packets(used) * PACKET), DIRECTORY
    out[:DIRECTORY] = NONE * SLOTS
    for slot, p in enumerate(packed):
        if p:
            out[slot * 4:slot * 4 + 4] = at.to_bytes(2, "little") + bytes(2)
            out[at:at + HEAD + 4 * len(p)] = len(p).to_bytes(2, "little") + bytes(HEAD - 2) + b"".join(p)
            at += HEAD + 4 * len(p)
    out[-2:] = END
    return bytes(out)


def _named(name, slot):
    """A name in one line, or the one of a macro that has none."""
    return " ".join(str(name or "").split())[:NAME].strip() or "Macro %d" % (slot + 1)


def unpack(raw):
    """The block -> the macros, by their slot. None: there is none, or nothing that makes sense."""
    out = []
    for slot in range(SLOTS):
        entry, at = raw[slot * 4:slot * 4 + 4], int.from_bytes(raw[slot * 4:slot * 4 + 2], "little")
        n = int.from_bytes(raw[at:at + 2], "little")
        there = len(entry) == 4 and entry not in (NONE, bytes(4)) and at >= DIRECTORY and n and at + HEAD + 4 * n <= len(raw)
        out.append({"name": _named("", slot), "steps": steps.unpack(raw[at + HEAD:at + HEAD + 4 * n])} if there else None)
    return _whole(out)


def _whole(table):
    """The same without the empty slots at the end. More than the keyboard has are left as they are: they are refused, not cut."""
    while table and table[-1] is None and len(table) <= SLOTS:
        table.pop()
    return table


# ---------------------------------------------------------------- what the core asks
def build(data):
    return pack(data.get("macros"))


def parse(raw):
    return {"macros": unpack(raw)}


def count(new, old):
    """How many macros change, whatever their names."""
    return changes(new["macros"], old["macros"])


def check(data):
    """The same macros the way the keyboard gives them back, so that two of them can be compared, and their names. Too long, they are still
    what the user is at work on: they are kept, and pack() refuses them."""
    packed = _packed(data["macros"])
    return {"macros": _whole([m if m is None else {"name": _named(m.get("name"), slot), "steps": steps.unpack(b"".join(packed[slot]))}
                              for slot, m in enumerate(data["macros"])])}


def _gestures(m):
    """What is pressed and released, pauses aside. None: no macro, or one that cannot be read."""
    try:
        return [p for p in steps.pack(m["steps"]) if not steps.is_pause(p)] or None
    except (TypeError, KeyError, ValueError):
        return None


def recall(held, last):
    """What the keyboard holds, with the names of the macros it got last from this panel: the ones that are still the same."""
    known = last.get("macros") if isinstance(last, dict) else None
    known = known if isinstance(known, list) else []

    def back(slot, m):
        old = known[slot] if m and slot < len(known) else None
        return dict(m, name=_named(old.get("name"), slot)) if isinstance(old, dict) and _gestures(old) == _gestures(m) else m
    return {"macros": [back(slot, m) for slot, m in enumerate(held["macros"])]}
