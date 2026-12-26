# SPDX-License-Identifier: MIT
"""keymap.py - what the keys do, in one layer of the keyboard. Two features have one each, the main layer and the Fn one, written the
same way in two blocks: what they have in common is here, with the names registry.py looks for in a feature.py.

    {"actions": {"6": {"type": "key", "mods": 10, "code": 22}}}

by the number of the key (hw/keys.py); what a key can do is in hw/actions.py. A key that is not in it does what it did at the
factory. Its block: 576 bytes, 4 for each key at its number x 4, AA 55 at 574. A layer is always written whole: what is not in
the table is lost, so a table nobody read from this keyboard is never sent."""

from ..hw import actions, keys
from ..hw.blocks import TABLE, trailer_ok
from .errors import BadData
from .registry import changes
from .schema import number

END = b"\xAA\x55"


def pack(table):
    """{number of a key: what it does} -> its block."""
    out = bytearray(TABLE)
    for n, action in table.items():
        n, entry = number(n, 1, keys.LAST, "key number"), actions.pack(action)
        if n == keys.FN and any(entry):
            raise BadData("the Fn key cannot be changed")
        for i in keys.both(n):
            out[i * 4:i * 4 + 4] = entry
    out[574:576] = END
    return bytes(out)


def unpack(raw):
    """The block -> {number of a key: what it does}, for the keys that were given something. Never Fn: nothing can be."""
    entries = {n: raw[n * 4:n * 4 + 4] for n in range(1, keys.LAST + 1) if n != keys.FN}
    return keys.fold({n: actions.unpack(e) for n, e in entries.items() if any(e)})


def build(data):
    if not isinstance(data.get("actions"), dict):
        raise BadData("invalid keys")
    return pack(data["actions"])


def parse(raw):
    """A block without its end mark was never written: every key does what it did at the factory."""
    return {"actions": {str(n): a for n, a in unpack(raw).items()} if trailer_ok("keys", raw) else {}}


def count(new, old):
    """How many keys change."""
    return changes(new["actions"], old["actions"])


def check(data):
    """The same table the way the keyboard gives it back, so that two of them can be compared: without the keys that were given
    nothing, and each one under its first number."""
    return parse(build(data))
