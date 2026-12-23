# SPDX-License-Identifier: MIT
"""blocks.py - the six blocks a GK600 keeps in its own flash, read and written the way MSI's software does.

    04 18  (04 19 for macros)        open                acknowledged: byte 3 = 01
    04 <block>, byte 8 = packets     select the block    acknowledged
    packets x 64 bytes               data                not acknowledged one by one
    04 02                            store and close     acknowledged; bytes 4-7 = sum of the bytes
                                                         the keyboard read back from its own flash
    04 F0                            refresh, after keys, colours and lighting (as MSI does)

A write only counts as done when the keyboard read back exactly what was sent (MSI's software ignores that
sum). If the sum does not match, the block is read back and compared instead. Reads follow MSI's own read
(04 F5): select, read the acknowledgement, then one GET_FEATURE per packet, then 04 02. Each read is done
twice and compared. Only raw bytes go through here: what they mean is up to the callers."""

from .errors import HwError, NotSupported
from .protocol import CLOSE, DATA_DELAY, OPEN, OPEN_MACROS, PACKET, REFRESH, acked, command

READ_DELAY = 0.02           # between read packets (MSI: 3 ms)
TABLE = 576                 # keys and colours: 144 entries x 4 bytes, AA 55 at 574
MACRO_PACKETS = 48          # never more: the firmware takes 49, but the 49th erases the start of the Fn layer


class Block:
    def __init__(self, name, write, read, packets, open_op=OPEN, select_b2=0, refresh=False):
        self.name, self.write, self.read, self.packets = name, write, read, packets
        self.open_op, self.select_b2, self.refresh = open_op, select_b2, refresh


BLOCKS = {
    "keys": Block("keys", 0x11, 0x10, 9, refresh=True),
    "fnkeys": Block("fnkeys", 0x27, 0x26, 9, refresh=True),
    "lighting": Block("lighting", 0x13, 0x12, 1, refresh=True),
    "colours": Block("colours", 0x23, 0x22, 9, refresh=True),
    "settings": Block("settings", 0x17, 0x16, 1, select_b2=1),
    "macros": Block("macros", 0x15, 0x14, MACRO_PACKETS, open_op=OPEN_MACROS),
}
ORDER = ("macros", "keys", "fnkeys", "colours", "lighting", "settings")     # MSI's order


def trailer_ok(name, data):
    """The right size, and the AA 55 end mark in its place."""
    if name in ("keys", "fnkeys", "colours"):
        return len(data) == TABLE and data[574:576] == b"\xAA\x55"
    if name == "lighting":
        return len(data) == PACKET and data[14:16] == b"\xAA\x55"
    if name in ("settings", "clock"):
        return len(data) == PACKET and data[62:64] == b"\xAA\x55"
    if name == "macros":
        return 0 < len(data) <= MACRO_PACKETS * PACKET and data[-2:] == b"\xAA\x55"
    return False


def _busy(r):
    return HwError("the keyboard is busy (reply %s): switch it off and on, then try again" % r[:8].hex(" "), "not_idle")


def write_block(t, name, data, log=print):
    """Writes one block and checks the keyboard's read-back sum. Raises HwError."""
    data = bytes(data)
    blk = BLOCKS[name]
    if len(data) % PACKET or not trailer_ok(name, data):
        raise HwError("invalid %s block (size %d or end mark)" % (name, len(data)), "bad_request")
    n = len(data) // PACKET
    if n > blk.packets:
        raise HwError("invalid %s block: %d packets, %d at most" % (name, n, blk.packets), "bad_request")
    log("write %s: %d bytes, %d packets" % (name, len(data), n))
    r = command(t, blk.open_op, log=log)
    if not acked(r, blk.open_op):
        raise _busy(r)
    r = command(t, blk.write, blk.select_b2, n, log=log)
    if not acked(r, blk.write) or (r[8] | (r[9] << 8)) != n:
        command(t, CLOSE, log=log)
        raise HwError("%s block refused (reply %s)" % (name, r[:10].hex(" ")), "write_failed")
    for i in range(n):
        t.sleep(DATA_DELAY)
        t.set_feature(data[i * PACKET:(i + 1) * PACKET])
    r = command(t, CLOSE, log=log)
    if not acked(r, CLOSE):
        raise HwError("%s not stored: 04 02 refused (reply %s)" % (name, r[:8].hex(" ")), "write_failed")
    got, want = int.from_bytes(r[4:8], "little"), sum(data)
    if blk.refresh:
        r = command(t, REFRESH, log=log)
        if not acked(r, REFRESH):
            log("  note: 04 F0 not acknowledged (%s)" % r[:8].hex(" "))
    if got == want:
        log("write %s: done, checked (sum %d)" % (name, got))
        return
    # MSI's software ignores this sum. A firmware that does not give it (or gives another one) is
    # checked by reading the block back instead; a corrupted write fails both checks.
    log("  note: the keyboard's sum is %d, sent %d: reading the block back" % (got, want))
    t.sleep(0.2)
    try:
        back = read_block(t, name, packets=n, log=log)
    except NotSupported:
        raise HwError("%s check failed: sum %d, sent %d, and this firmware cannot read it back"
                      % (name, got, want), "check_failed")
    if back[:len(data)] != data:
        raise HwError("%s check failed: the keyboard holds different data" % name, "check_failed")
    log("write %s: done, checked by reading it back" % name)


def _read_once(t, blk, n, log):
    r = command(t, OPEN, log=log)
    if not acked(r, OPEN):
        raise _busy(r)
    r = command(t, blk.read, 0, n, log=log)
    if not acked(r, blk.read):
        command(t, CLOSE, log=log)
        raise NotSupported("reading %s is not supported by this firmware (reply %s)" % (blk.name, r[:10].hex(" ")))
    pages = []
    for _ in range(n):
        t.sleep(READ_DELAY)
        p = bytes(t.get_feature())
        if len(p) < PACKET:
            raise HwError("short read packet", "lost")
        pages.append(p[:PACKET])
    r = command(t, CLOSE, log=log)
    if not acked(r, CLOSE):
        raise HwError("read %s: 04 02 refused (reply %s)" % (blk.name, r[:8].hex(" ")), "not_idle")
    return b"".join(pages)


def read_block(t, name, packets=None, log=print):
    """Reads one block twice and returns it when both reads agree."""
    blk = BLOCKS[name]
    n = packets or blk.packets
    if not 1 <= n <= blk.packets:
        raise HwError("invalid read size", "bad_request")
    try:
        first = _read_once(t, blk, n, log)
    except NotSupported:
        # A transfer left unfinished (by another program) is dropped by the keyboard after 2 s
        # without a command: wait for that once, then ask again.
        t.sleep(2.2)
        first = _read_once(t, blk, n, log)
    for _ in range(2):
        again = _read_once(t, blk, n, log)
        if again == first:
            log("read %s: %d bytes, read twice, identical" % (name, len(first)))
            return first
        log("read %s: the two reads differ, reading again" % name)
        first = again
    raise HwError("read %s: the keyboard gave different data each time" % name, "check_failed")
