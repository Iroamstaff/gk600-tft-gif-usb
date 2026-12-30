# SPDX-License-Identifier: MIT
"""protocol.py - the 04 xx commands: frames, handshake, pages of the screen's flash, time and clock.

`t` is the transport (usb.HidTransport, or a test's): set_feature(64 bytes), get_feature() -> 64 bytes,
write_page(4096 bytes), read_ack(seconds), sleep(seconds).

    04 18               open a transfer; byte 3 of the reply is 01 when the keyboard is ready
    04 <op>, n (LE16 at bytes 8-9)      n packets or pages follow
    04 02               close and store

The sequences were read in MSI's software and in the V1.17 firmware, then confirmed on real keyboards: see
TECHNICAL.md. blocks.py has the ones for the keys, the colours and the settings."""

import datetime
import struct
import time

from . import memmap
from .errors import HwError

OPEN, CLOSE, REFRESH, OPEN_MACROS = 0x18, 0x02, 0xF0, 0x19
WRITE_SCREEN, WRITE_GIF, SET_TIME, CLOCK = 0x38, 0x72, 0x28, 0xCB
PACKET = 64
CMD_DELAY = 0.035             # rgb-keyboard.xml <cmd_delaytime value="35"/>
DATA_DELAY = 0.035            # between data packets (MSI: the same 35 ms)
ACK = bytes([0x01, 0x5A, 0x02])

STATE_HINT = {
    0x01: "idle (ready)",
    0x00: "busy: a previous transfer is still waiting for pages",
    0xFF: "busy: a previous transfer is waiting for its 04 02",
}


# ---------------------------------------------------------------- commands
def build_command(op, b2=0, param16=0):
    b = bytearray(PACKET)
    b[0] = 0x04
    b[1] = op
    b[2] = b2
    b[8] = param16 & 0xFF
    b[9] = (param16 >> 8) & 0xFF
    return bytes(b)


def command(t, op, b2=0, param16=0, log=None):
    payload = build_command(op, b2, param16)
    t.sleep(CMD_DELAY)
    t.set_feature(payload)
    t.sleep(CMD_DELAY)
    resp = bytes(t.get_feature())
    if log:
        log("  -> %s" % payload[:12].hex(" "))
        log("  <- %s" % resp[:12].hex(" "))
    return resp


def acked(r, op):
    return len(r) >= 4 and r[0] == 0x04 and r[1] == op and r[3] == 0x01


def settle(t, op=OPEN):
    """To send after an FF, or the next block read is one packet late, and costs 2.4 s. Reading the FF leaves the keyboard
    with an answer it believes it still owes. A command it accepts, whose answer is not read, takes that away."""
    t.sleep(CMD_DELAY)
    t.set_feature(build_command(op))


def close(t, log=None):
    """04 02, the end of a transfer. Its reply.

    About once in 2000 times the keyboard answers FF without having looked at the command: its main loop reads the frame
    an instant before it arrives. The transfer is still open then, and the same command sent once more closes it. This
    never hides a real failure: the firmware accepts 04 02 only once it has received everything, and answers FF again
    otherwise (read in V1.17, seen on it in emulation, for pages and for blocks)."""
    r = command(t, CLOSE, log=log)
    if r[:2] == bytes([0x04, CLOSE]) and r[3] == 0xFF:
        if log:
            log("  04 02 refused: sent once more")
        r = command(t, CLOSE, log=log)
        settle(t)
    return r


def handshake(t, log=print):
    """04 18 is what the MSI driver sends first. Byte 3 of the reply tells the
    protocol state (verified on the Frieren V1.17 code)."""
    r = command(t, OPEN, log=log)
    if r[0] != 0x04 or r[1] != OPEN:
        raise HwError("unexpected reply to 04 18: %s" % r[:8].hex(" "), "failed")
    if r[3] != 0x01:
        raise HwError("keyboard not idle (%s). Power it OFF and ON again "
                      "(the boot animation must play), then retry."
                      % STATE_HINT.get(r[3], "status 0x%02X" % r[3]), "not_idle")
    return r


# ---------------------------------------------------------------- pages of the screen's flash
class Area:
    """One of the two ways into the screen's flash. echo: the reply repeats the number of pages."""

    def __init__(self, op, slot, start, end, title, again, echo):
        self.op, self.slot, self.start, self.end = op, slot, start, end
        self.title, self.again, self.echo = title, again, echo
        self.name = "04 %02X" % op


AREAS = {
    # always from address 0, on a freshly restarted keyboard, and never into the user's GIF
    "screen": Area(WRITE_SCREEN, 0, 0, memmap.GIF.start, "raw write from 0x000000",
                   "run the same command again (it rewrites everything from the start)", echo=True),
    # slot 1 is the one MSI's software uses
    "gif": Area(WRITE_GIF, 1, memmap.GIF.start, memmap.GIF.end, "GIF upload to 0x%06X" % memmap.GIF.start,
                "send the GIF again", echo=False),
}


def send_pages(t, area, data, ack_timeout=2.0, log=print, progress=None):
    """Writes `data` (whole pages) to an area of the screen's flash. Every page must be acknowledged;
    stops at the first anomaly. Returns the number of pages."""
    a, page = AREAS[area], memmap.PAGE
    if not data or len(data) % page:
        raise HwError("payload must be a non-empty multiple of %d bytes" % page, "bad_request")
    if len(data) > a.end - a.start:
        raise HwError("refusing to write at or beyond 0x%X (%s)" % (
            a.end, "user GIF area" if area == "screen" else "end of the chip"), "bad_request")
    pages = len(data) // page

    log("[1/4] 04 18 handshake")
    handshake(t, log=log)

    log("[2/4] %s %s, %d pages" % (a.name, a.title, pages))
    r = command(t, a.op, a.slot, pages, log=log)
    if not acked(r, a.op):
        raise HwError("%s refused (reply %s). No page was sent. Switch the keyboard off and on before "
                      "using it again." % (a.name, r[:10].hex(" ")), "write_failed")
    if a.echo and r[8] | (r[9] << 8) != pages:
        raise HwError("%s echo carries a different page count: %s. No page was sent. Switch the keyboard "
                      "off and on before using it again." % (a.name, r[:10].hex(" ")), "write_failed")
    if not a.echo:
        early = t.read_ack(0.1)
        if early:
            log("  note: report before the first page: %s" % bytes(early[:8]).hex(" "))

    log("[3/4] sending %d pages (each must be acknowledged with 01 5A 02)" % pages)
    try:
        t0 = time.time()
        for i in range(pages):
            t.write_page(data[i * page:(i + 1) * page])
            got = t.read_ack(ack_timeout)
            if got is None or bytes(got[:3]) != ACK:
                raise HwError("page %d/%d: %s. STOP. Unplug the cable, switch the keyboard OFF and ON, then %s."
                              % (i + 1, pages, "no ACK" if got is None else "bad ACK " + bytes(got[:8]).hex(" "),
                                 a.again), "write_failed")
            if progress:
                progress(i + 1, pages, time.time() - t0)

        log("[4/4] 04 02 close")
        r = close(t, log=log)
    except HwError as e:
        if e.code == "lost":                         # a screen half written: say how to start again
            e.code = "write_failed"
        raise
    if r[3] != 0x01:
        raise HwError("04 02 not acknowledged (reply %s). The pages were written; switch the keyboard off "
                      "and on and check the screen." % r[:8].hex(" "), "write_failed")
    return pages


# ---------------------------------------------------------------- the keyboard's time (04 28)
def set_time(t, when=None, log=print):
    """Sets the keyboard's time, like MSI's "Time Syns" button (RAM 0x200001F3 and the clock chip). MSI's own
    firmware redraws the home screen but has no code to show it; the clock firmware does."""
    now = when or datetime.datetime.now()
    p = bytearray(PACKET)
    p[1] = 1                     # MSI: index of the screen view + 1
    p[2] = 0x5A                  # checked by the firmware
    p[3], p[4], p[5] = now.year % 100, now.month, now.day
    p[6], p[7], p[8] = now.hour, now.minute, now.second
    p[10] = now.isoweekday() % 7  # Sunday = 0, like Windows
    p[62:64] = b"\xAA\x55"
    r = command(t, OPEN, log=log)
    if not acked(r, OPEN):
        raise HwError("the keyboard is busy (reply %s)" % r[:8].hex(" "), "not_idle")
    r = command(t, SET_TIME, 0, 1, log=log)
    if not acked(r, SET_TIME):
        command(t, CLOSE, log=log)
        raise HwError("clock refused (reply %s)" % r[:10].hex(" "), "write_failed")
    t.sleep(DATA_DELAY)
    t.set_feature(bytes(p))
    r = close(t, log=log)
    if not acked(r, CLOSE):
        raise HwError("clock not set: 04 02 refused (reply %s)" % r[:8].hex(" "), "write_failed")
    log("clock set to %s" % now.strftime("%Y-%m-%d %H:%M:%S"))
    return now


# ---------------------------------------------------------------- the standby clock (04 CB, clock firmware only)
CLOCK_FORMAT = 1                                     # the clock resources this firmware reads
STATE, SHOW, HIDE = 0, 1, 2
CLOCK_MODES = {"auto": 0, "day": 1, "night": 2}


def ask_clock(t, action=STATE, mode="auto"):
    """One 04 CB exchange. None when the firmware has no clock, or refuses."""
    p = bytearray(PACKET)
    p[0], p[1], p[4], p[5] = 0x04, CLOCK, action, CLOCK_MODES[mode]
    t.set_feature(bytes(p))
    t.sleep(0.05)
    r = bytes(t.get_feature())
    if len(r) < 27 or r[0] != 0x04 or r[1] != CLOCK or r[3] != 0x01 or r[4] != CLOCK_FORMAT:
        return None
    s = {"resource": bool(r[5] & 1), "shown": bool(r[5] & 2), "screen_off": bool(r[5] & 4), "usb": bool(r[5] & 8),
         "chip": bool(r[5] & 16), "time": None}
    if r[6]:
        try:
            s["time"] = datetime.datetime(2000 + r[8], r[9], r[10], r[11], r[12], r[13])
        except ValueError:
            pass
    if s["resource"]:
        s.update(zip(("idle_s", "off_s", "night_on", "night_off", "lead_s"), struct.unpack_from("<HH3B", r, 20)))
    return s
