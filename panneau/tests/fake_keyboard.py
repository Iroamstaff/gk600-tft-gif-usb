"""fake_keyboard.py - a GK600 made of memory, for the tests: no hardware, no MSI file.

It speaks the part of the protocol the panel uses (see TECHNICAL.md): the blocks of keys, colours,
lighting, macros and settings (04 1x / 2x, 64-byte packets, the sum of 04 02), the pages of the
screen's flash (04 72 and 04 38, 4096 bytes, one ACK each) and, when asked for, the clock firmware
(04 28, 04 CB). It is stricter than a real keyboard wherever a mistake would hurt one: every frame
that a GK600 would not expect is written down in `faults`, which must stay empty.

Everything it receives goes into `sent`, one line per command, and into a SHA-256: two runs that
send the same bytes have the same fingerprint (test_reference.py).

new_panel() plugs it into a panel, either directly (FakeUsb) or, with hidapi=True, through the real
gk600/hw code and a fake hidapi (fake_hid.py).

The tests that check the firmware itself keep using its real code (emu_backend.py, emu_flash.py).
"""

import datetime
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (PANEL, RESTO):
    if p not in sys.path:
        sys.path.insert(0, p)

import gk600_boot_animation as ba  # noqa: E402
import gk600_clock as gc  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_panel as P  # noqa: E402
import gk600_restore as g  # noqa: E402
import gk600_theme as th  # noqa: E402
import fake_hid  # noqa: E402
from gk600 import core, hw  # noqa: E402

READ = {b.read: b for b in cfg.BLOCKS.values()}
WRITE = {b.write: b for b in cfg.BLOCKS.values()}
REFERENCE = bytes(range(256)) * (1 << 16)              # stands in for the 16 MiB dump of a real screen
GIF_SLOT = 0x3C0000


def empty_gallery(folder):
    """A gallery of the community with nothing in it yet: the maintainer's tool and an empty list. The one of the repository holds
    what is published, and changes with it."""
    os.makedirs(folder)
    shutil.copy(os.path.join(PANEL, "..", "community-themes", "add_theme.py"), folder)
    with open(os.path.join(folder, "index.json"), "w", encoding="utf-8") as f:
        f.write('{"format": 1, "items": []}\n')


def drawn_reference(theme="sakura", lang="fr"):
    """Another stand-in for that dump, with something to look at in it: menus, icons, a home picture and a boot animation. They
    are those of a theme of this project: MSI's are not in it."""
    t = th.find(theme)
    boot = ba.build_boot_area(ba.plan(ba.load_animation(t.file("boot")))[0])
    return (th.compose(REFERENCE, t, lang)[:hw.memmap.BOOT.start] + boot).ljust(len(REFERENCE), b"\xff")


class FakeKeyboard:
    """vid, pid, version: what USB shows. blocks: what it already holds. clock: the clock firmware."""

    def __init__(self, vid=0x0DB0, pid=0xEA47, version=0x0120, clock=False, **blocks):
        self.info = {"vid": vid, "pid": pid, "family": g.family(vid, pid), "name": g.device_name(vid, pid),
                     "product": "Fake GK600", "version": 0x0117 if clock else version}
        blank = bytes(cfg.TABLE - 2) + b"\xAA\x55"
        self.blocks = {"keys": blank, "fnkeys": blank, "colours": blank, "lighting": bytes(64),
                       "settings": cfg.build_settings({}), "macros": cfg.build_macros([])}
        self.blocks.update(blocks)
        self.flash = bytearray(16 << 20)               # the screen's memory
        self.clock_fw, self.time_off, self.showing = clock, None, None
        self.sent, self.faults = [], []
        self._sum = hashlib.sha256()
        self.restart()

    # ------------------------------------------------------------ what a test looks at
    @property
    def fingerprint(self):
        return self._sum.hexdigest()

    def set_time(self, when):
        """The time the keyboard believes it is (None: never set)."""
        self.time_off = when - datetime.datetime.now() if when else None

    def restart(self):
        """Switched off and on: nothing pending, and a 04 38 write is possible again."""
        self.fresh, self.opened, self.job, self.reply, self.queue, self.acks = True, None, None, None, [], 0

    # ------------------------------------------------------------ the transport's methods
    def sleep(self, seconds):
        pass

    def close(self):
        if self.job:
            self.faults.append("closed in the middle of %s" % self.job["what"])

    def set_feature(self, payload):
        p = bytes(payload)
        if len(p) != 64:
            self.faults.append("frame of %d bytes" % len(p))
        job = self.job
        if job and job["packets"]:                     # data packets: no answer to each of them
            job["packets"] -= 1
            job["data"] += p
            self._sum.update(b"D" + (b"\0" * 64 if job["what"] == "clock" else p))      # the time changes at each run
            return
        self._sum.update(b"C" + p)
        self.reply = self._command(p)

    def get_feature(self):
        if self.reply is not None:
            r, self.reply = self.reply, None
            return r
        if self.queue:
            return self.queue.pop(0)
        self.faults.append("read without a question")
        return bytes(64)

    def write_page(self, page):
        page, job = bytes(page), self.job
        self._sum.update(b"P" + page)
        if len(page) != 4096 or not job or not job.get("pages"):
            self.faults.append("page not expected")
            return
        self.flash[job["at"]:job["at"] + 4096] = page
        job["at"] += 4096
        job["pages"] -= 1
        self.acks += 1

    def read_ack(self, timeout):
        if not self.acks:
            return None
        self.acks -= 1
        return b"\x01\x5A\x02" + bytes(61)

    # ------------------------------------------------------------ commands
    def _command(self, p):
        op, n = p[1], p[8] | p[9] << 8
        r = bytearray(64)
        r[0], r[1], r[2], r[8], r[9] = 0x04, op, p[2], p[8], p[9]        # what a real one repeats
        ok = getattr(self, "_op_%02x" % op, None)
        if ok is None and (op in READ or op in WRITE):
            ok = self._read if op in READ else self._write
        self.sent.append("04 %02X%s" % (op, " x%d" % n if n else ""))
        if p[0] != 0x04 or ok is None:
            r[3] = 0xFF
            return bytes(r)
        r[3] = 0x01 if ok(p, n, r) is not False else 0xFF
        return bytes(r)

    def _op_18(self, p, n, r):
        if self.job:                                   # a transfer was left open
            self.faults.append("04 18 in the middle of %s" % self.job["what"])
            return False
        self.opened = p[1]

    _op_19 = _op_18

    def _need_open(self, op, block=None):
        want = block.open_op if block else cfg.OPEN
        if self.opened != want:
            self.faults.append("04 %02X without 04 %02X" % (op, want))

    def _read(self, p, n, r):
        blk = READ[p[1]]
        self._need_open(p[1])                          # 04 18 for every read, macros included
        if not 1 <= n <= blk.packets:
            return False
        data = self.blocks[blk.name].ljust(blk.packets * 64, b"\xFF")
        self.queue = [data[i * 64:i * 64 + 64] for i in range(n)]
        self.job = {"what": "read " + blk.name, "packets": 0}

    def _write(self, p, n, r):
        blk = WRITE[p[1]]
        self._need_open(p[1], blk)
        if not 1 <= n <= blk.packets:                  # one more macro packet would erase the Fn layer
            self.faults.append("%s: %d packets" % (blk.name, n))
            return False
        if p[2] != blk.select_b2:
            self.faults.append("%s: byte 2 is %d" % (blk.name, p[2]))
        self.job = {"what": blk.name, "packets": n, "data": b""}
        self.fresh = False

    def _pages(self, what, at, n, end):
        if not 1 <= n or at + n * 4096 > end:
            self.faults.append("%s: %d pages" % (what, n))
            return False
        self.job = {"what": what, "packets": 0, "at": at, "pages": n}
        self.fresh = False

    def _op_38(self, p, n, r):
        self._need_open(0x38)
        if not self.fresh:
            self.faults.append("04 38 without a restart first")
        return self._pages("screen", 0, n, GIF_SLOT)

    def _op_72(self, p, n, r):
        self._need_open(0x72)
        return self._pages("GIF", GIF_SLOT, n, len(self.flash))

    def _op_02(self, p, n, r):
        job, self.job, self.opened = self.job, None, None
        if not job:
            return False                               # nothing to close: FF, as V1.17 does. No fault: MSI's software closes twice too
        if job["packets"] or job.get("pages") or self.queue:
            self.faults.append("04 02 before the end of %s" % job["what"])
            self.queue = []
            return False
        if job["what"] == "clock":
            y, mo, d, h, mi, s = job["data"][3:9]
            self.set_time(datetime.datetime(2000 + y, mo, d, h, mi, s))
        elif "data" in job:
            self.blocks[job["what"]] = job["data"]
            r[4:8] = struct.pack("<I", sum(job["data"]))

    def _op_f0(self, p, n, r):
        pass

    def _op_28(self, p, n, r):
        self._need_open(0x28)
        self.job = {"what": "clock", "packets": 1, "data": b""}

    def _op_cb(self, p, n, r):
        if not self.clock_fw:
            return False
        action, mode = p[4], p[5]
        blob = bytes(self.flash[gc.BASE:gc.BASE + gc.ROOM])
        try:
            c = gc.Clock(blob)
        except ValueError:
            c = None
        if action == gc.SHOW:
            if not c:
                return False
            self.showing = mode
        elif action == gc.HIDE:
            self.showing = None
        r[4] = gc.VERSION
        r[5] = (1 if c else 0) | (2 if self.showing is not None else 0) | 8 | 16
        if self.time_off is not None:
            t = datetime.datetime.now() + self.time_off
            r[6] = 1
            r[8:14] = bytes((t.year % 100, t.month, t.day, t.hour, t.minute, t.second))
        if c:
            struct.pack_into("<HH3B", r, 20, c.idle_s, c.off_s, c.night_on, c.night_off, c.lead_s)


class FakeWatch:
    """hw.usb.Watch without its thread: FakeUsb ends it when the keyboard leaves."""

    def __init__(self, on_end):
        self.gone, self.false_alarm, self.closed, self._on_end = False, False, False, on_end

    def close(self, wait=0.0):
        self.closed = True

    def end(self, false_alarm=False):
        if not self.closed:
            self.gone, self.false_alarm = True, false_alarm
            self._on_end(self)


class FakeUsb:
    """The keyboards on the cable, as gk600.hw.UsbBackend shows them. `restarts`: the user switches the
    keyboard off and on when a job asks for it."""

    def __init__(self, *keyboards, restarts=True):
        self.plugged, self.conf, self.restarts, self.panel = list(keyboards), [], restarts, None
        self.watches = []

    def plug(self, *keyboards):
        """Whatever was on the cable leaves, these keyboards take its place."""
        self.plugged = list(keyboards)
        gone, self.watches = self.watches, []
        for w in gone:
            w.end()

    def watch(self, info, on_end):
        self.watches.append(FakeWatch(on_end))
        return self.watches[-1]

    def keyboards(self):
        job = self.panel.job if self.panel else None
        if self.restarts and job and job.phase == "cycle_off":
            for kb in self.plugged:
                kb.restart()
            self.plug(*self.plugged)
            return []
        return [dict(kb.info, ctrl_path=b"fake-%d" % i) for i, kb in enumerate(self.plugged)]

    def conflicts(self):
        return self.conf

    def select(self, log):
        if self.conf:
            raise g.RestoreError("close %s first (also from the system tray)" % ", ".join(self.conf), "conflict")
        found = self.keyboards()
        if len(found) != 1:
            raise g.RestoreError("more than one matching keyboard" if found else
                                 "no GK600 / Frieren / Womier SK80 keyboard found in wired USB mode",
                                 "several" if found else "no_keyboard")
        return found[0]

    def open(self, info):
        return self.plugged[0]


def no_wait(task, seconds):
    """Session.wait without the waiting: the fake keyboard is always ready."""
    if task.cancel.is_set():
        raise core.Cancelled()


class Transport(hw.HidTransport):
    def sleep(self, seconds):
        pass


class RealBackend(hw.UsbBackend):
    """The real one, without the waiting, and with its watch on Linux too."""

    def open(self, info):
        return Transport(info)

    def watch(self, info, on_end):
        return hw.usb.Watch(info, on_end)


def new_panel(*keyboards, hidapi=False, thread=False, reference=REFERENCE, **options):
    """(usb, panel, server): a panel never used before, on its own port, with these keyboards plugged in.
    hidapi: usb is a fake hidapi, driven by the real gk600/hw code. thread: the session's own thread runs, as in the
    real panel; without it, a test calls panel.session.catch_up() when it wants its work done."""
    if hidapi:
        usb = sys.modules["hid"] = fake_hid.FakeHid()
        for i, kb in enumerate(keyboards):
            usb.plug(kb, port=i + 1)
    else:
        usb = FakeUsb(*keyboards, **options)
    panel = P.Panel(RealBackend() if hidapi else usb, tempfile.mkdtemp(prefix="gk600_state_"), reference=reference)
    panel.log_file = os.devnull
    usb.panel = panel
    panel.session.wait, panel.session.START_S = no_wait, 0.0
    if thread:
        panel.start()
    server = P.Server(panel, 0)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    return usb, panel, server
