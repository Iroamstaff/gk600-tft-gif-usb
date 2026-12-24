#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
gk600_restore.py - restore the TFT screen resources (menus, icons) of an
MSI Forge GK600 TKL Wireless over USB, without opening the keyboard.

STATUS: EXPERIMENTAL.  The command sequence below was first verified by running
the real Frieren V1.17 firmware code (same platform, same protocol) in an
emulator, then confirmed on real GK600 keyboards (VID 0DB0 / PID EA47): full
repair on firmware V1.04; probe, unprobe, home picture and boot animation on
V1.20; full repair, home picture and boot animation on V1.22 (MARS edition).
On any other firmware, run `probe` first: it only touches the home-screen icons
and background (first 68 KB) and is easy to undo.

Frieren Edition (PID 54EB) and Womier SK80 / SK80 PRO (05AC:024F, same board and
same commands): their screens hold their own artwork and no dump of it is public.
Every write below copies the standard GK600 artwork from the public dump, so it
would replace theirs for good: refused unless --replace-screen-art is given
(--replace-frieren-art is the older name of the same option).

What it does (same transport as the official MSI driver, one command differs):
    04 18                -> open transaction          (identical to the driver)
    04 38 .. pages(LE)   -> raw write from SPI address 0x000000
                            (the driver's GIF upload uses 04 72 -> 0x3C0000)
    N x 4096-byte pages  -> each one ACKed by the keyboard with 01 5A 02
    04 02                -> close transaction         (identical to the driver)

Default image: the first 0x1A0000 bytes (416 pages) of the public GK600 dump,
i.e. every menu and icon, stopping right before the boot animation (0x1A0000)
and far below the user GIF (0x3C0000).

Commands:
    list        show matching HID devices (read-only)
    check       identify the keyboard and send the 04 18 handshake (no write)
    probe       first 68 KB (17 pages): every home-screen icon (battery, WIN/MAC,
                connection, lock indicators) becomes magenta/yellow stripes, and the
                black background at 0x000000 gets colour bars
    unprobe     put those 17 pages back from the reference dump
    restore     write the reference resources [0, 0x1A0000) (416 pages)
                --with-boot: also the boot animation area, [0, 0x3C0000) (960 pages,
                full 16 MiB dump needed)

Nothing is written unless --write is given.  Target: Windows; Linux/macOS are untested.

Requirements: Python 3.8+, `pip install hidapi`, and the gk600/ folder of the repository next to
this one (USB, commands and memory map: gk600/hw). The other scripts and the panel use this file as
a library, so every name it had before gk600/hw is still here.
"""

import argparse
import hashlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
try:
    from gk600.hw import devices, memmap, protocol, usb
except ImportError as e:
    if (e.name or "").split(".")[0] != "gk600":
        raise
    sys.exit("The gk600 folder is missing in %s: extract the whole ZIP (or clone the whole repository), "
             "then start again.\nIl manque le dossier gk600 : extrais tout le ZIP, puis relance." % ROOT)
from gk600.hw.devices import USAGE_PAGE_CTRL, USAGE_PAGE_DATA, VID, device_name, family  # noqa: E402,F401
from gk600.hw.errors import HwError  # noqa: E402
from gk600.hw.memmap import PAGE  # noqa: E402
from gk600.hw.protocol import ACK, CMD_DELAY, STATE_HINT, build_command, command, handshake  # noqa: E402,F401
from gk600.hw.usb import HidTransport, enumerate_keyboards, incompatible_present, key_ids  # noqa: E402,F401
from gk600.hw.usb import select_keyboard, win_caps  # noqa: E402,F401

__version__ = "0.10.0-experimental"

# ---------------------------------------------------------------- constants
RestoreError = HwError                            # the older name of the project's error
KNOWN_DEVICES = {ids: (k["family"], k["name"]) for ids, k in devices.KEYBOARDS.items()}
KNOWN_PIDS = {pid: name for (_, pid), (_, name) in KNOWN_DEVICES.items()}
KNOWN_VIDS = devices.VENDORS
FRIEREN_PIDS = {pid for (_, pid), (fam, _) in KNOWN_DEVICES.items() if fam == "frieren"}
FOREIGN_ART = devices.OWN_ART                     # screens with their own artwork: a 04 38 write replaces it for good
INCOMPATIBLE = devices.REFUSED
CONFLICTING = devices.OTHER_PROGRAMS
other_software_running = usb.other_programs_running
FRIEREN_HELP = ("Frieren Edition or Womier SK80: accept that its screen artwork is replaced for good by "
                "the standard GK600 one (no backup of those screens is public)")
MENUS_END = memmap.BOOT.start                     # 0x1A0000: the boot animation header lives here
USER_GIF = memmap.GIF.start                       # 0x3C0000: the user's GIF (04 72), never touched by this tool
BOOT_END = memmap.BOOT.end                        # --with-boot: menus + boot animation, up to the user's GIF
PROBE_END = 0x11000                               # 17 pages: background + every home-screen icon
CARD_END = 0x7000                                 # colour bars inside the black background (160x96 at 0x000000)
ICONS = memmap.HOME_ICONS                         # battery x7, connection strips x10, A/1/WIN/MAC/lock

DUMP_SIZE = memmap.SIZE
DUMP_SHA256 = "d3a7359a69692e2d25994b8c886cdd87444342b509eaf505cb197664ab671b50"
MENUS_SHA256 = "d8b28e550239611ae82d628fd4766bdb0e797e8ca54b3d420aed40cb8bde30d5"


# ---------------------------------------------------------------- images
def rgb565le(r, g, b):
    v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    return bytes((v & 0xFF, v >> 8))


def test_card():
    """Test card for the background area: 8 colour bars, then a checkerboard.
    160 px wide, RGB565 little-endian (the byte order used in the flash)."""
    bars = [(255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0),
            (255, 0, 255), (255, 0, 0), (0, 0, 255), (0, 0, 0)]
    out = bytearray()
    row = 0
    while len(out) < CARD_END:
        for x in range(160):
            if row < 44:
                c = bars[x // 20]
            else:
                c = (255, 255, 255) if ((x // 10) + ((row - 44) // 10)) % 2 == 0 else (255, 0, 0)
            out += rgb565le(*c)
        row += 1
    return bytes(out[:CARD_END])


def probe_image(reference):
    """First 17 pages of the reference, with the colour bars in the background and every
    home-screen icon replaced by magenta/yellow stripes (2 pixels each)."""
    img = bytearray(reference[:PROBE_END])
    img[:CARD_END] = test_card()
    a, b = ICONS
    stripes = bytearray()
    for i in range((b - a) // 2):
        stripes += rgb565le(255, 0, 255) if (i // 2) % 2 == 0 else rgb565le(255, 255, 0)
    img[a:b] = stripes
    return bytes(img)


def unprobe_image(reference):
    return bytes(reference[:PROBE_END])


def load_reference(path, end):
    """Accepts the full public dump (16 MiB) or the 0x1A0000-byte menus extract.
    Returns the [0, end) slice after checking SHA-256."""
    data = open(path, "rb").read()
    h = hashlib.sha256(data).hexdigest()
    if len(data) == DUMP_SIZE:
        if h != DUMP_SHA256:
            raise RestoreError("%s: unknown 16 MiB dump (SHA-256 %s)" % (path, h), "no_reference")
        return data[:end]
    if len(data) == MENUS_END:
        if end != MENUS_END:
            raise RestoreError("%s holds the menus only: --with-boot needs the full 16 MiB dump" % path, "no_reference")
        if h != MENUS_SHA256:
            raise RestoreError("%s: unknown menus image (SHA-256 %s)" % (path, h), "no_reference")
        return data
    raise RestoreError("%s: expected the 16 MiB dump or the %d-byte menus image, got %d bytes"
                       % (path, MENUS_END, len(data)), "no_reference")


def find_reference(explicit, end):
    candidates = [explicit] if explicit else []
    candidates += [os.path.join(HERE, n) for n in
                   ("Forge gk600 tkl wireless.bin", "RESSOURCES_0_1A0000.bin",
                    "RESSOURCES_0_1A0000_EXPERIMENTAL.bin")]
    for c in candidates:
        if c and os.path.isfile(c):
            return c, load_reference(c, end)
    raise RestoreError("reference image not found: pass --image <file> (full dump or menus extract)", "no_reference")


# ---------------------------------------------------------------- the 04 38 write
def raw_write(t, payload, ack_timeout=2.0, log=print, progress=None):
    """Writes `payload` from SPI address 0 with 04 38. Stops at the first anomaly."""
    return protocol.send_pages(t, "screen", payload, ack_timeout, log=log, progress=progress)


def screen_family(info):
    fam = info.get("family")
    if fam:
        return fam
    return "frieren" if info.get("pid") in FRIEREN_PIDS else "gk600"


def check_screen_write(info, replace_frieren_art=False, log=None):
    """Every 04 38 write copies the standard GK600 artwork from the public dump. On a Frieren
    Edition or a Womier SK80 that replaces its own artwork for good: refused unless the user
    accepts it."""
    fam = screen_family(info)
    if fam not in FOREIGN_ART:
        return
    what = FOREIGN_ART[fam]
    if not replace_frieren_art:
        raise RestoreError(
            "this is a %s (USB %04X:%04X). The only public backup comes from a standard GK600: this "
            "write would replace the artwork of its screen (menus, icons, pictures) with the GK600 one, "
            "with no way back. Nothing was sent. Only if your screen is damaged and you accept that, add "
            "--replace-screen-art (older name, still accepted: --replace-frieren-art). Your GIF (04 72) is a "
            "different area and stays safe."
            % (what, info.get("vid", VID), info.get("pid", 0)), "frieren" if fam == "frieren" else "foreign_art")
    if log:
        log("WARNING  : %s: its screen artwork is replaced by the standard GK600 one "
            "(--replace-screen-art)" % what)


# ---------------------------------------------------------------- CLI
class Logger:
    def __init__(self, path):
        self.f = open(path, "a", encoding="utf-8") if path else None

    def __call__(self, msg):
        print(msg)
        if self.f:
            self.f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
            self.f.flush()


def confirm(args, what, log):
    if not args.write:
        log("\nDRY RUN: nothing was sent. Add --write to do it.")
        return False
    if args.yes:
        return True
    log("\n%s" % what)
    log("Before going on: unplug the cable, switch the keyboard OFF, wait 10 s, switch it ON,")
    log("plug the cable (wired mode). The boot animation must have played (if yours is broken:")
    log("just keep the keyboard off for those 10 s).")
    ans = input('Type  WRITE  to continue: ').strip()
    if ans != "WRITE":
        log("Cancelled.")
        return False
    return True


def progress_bar(done, total, elapsed):
    width = 30
    fill = int(width * done / total)
    eta = elapsed / done * (total - done) if done else 0
    sys.stdout.write("\r  [%s%s] %d/%d pages  %ds left " % ("#" * fill, "." * (width - fill),
                                                             done, total, eta))
    sys.stdout.flush()
    if done == total:
        sys.stdout.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="GK600 TKL screen resource restore (experimental)")
    ap.add_argument("action", choices=["list", "check", "probe", "unprobe", "restore"])
    ap.add_argument("--image", help="full 16 MiB public dump or the 0x1A0000-byte menus image")
    ap.add_argument("--write", action="store_true", help="really send (default: dry run)")
    ap.add_argument("--with-boot", action="store_true",
                    help="restore: also rewrite the boot animation area (960 pages, full dump needed)")
    ap.add_argument("--yes", action="store_true", help="skip the typed confirmation")
    ap.add_argument("--replace-screen-art", "--replace-frieren-art", dest="replace_frieren_art",
                    action="store_true", help=FRIEREN_HELP)
    ap.add_argument("--ack-timeout", type=float, default=2.0)
    ap.add_argument("--log", default="gk600_restore.log")
    args = ap.parse_args(argv)
    log = Logger(args.log)
    log("gk600_restore %s - %s" % (__version__, args.action))

    try:
        if args.action == "list":
            for key, entries in enumerate_keyboards().items():
                vid, pid = key_ids(key, entries)
                log("%04X:%04X %s" % (vid, pid, device_name(vid, pid)))
                for e in sorted(entries, key=lambda e: (e["interface_number"], e["usage_page"])):
                    log("   if %s  usage page %04X  version %04X  %s"
                        % (e["interface_number"], e["usage_page"], e["release_number"],
                           e.get("product_string")))
            return 0

        if args.action == "probe":
            src, ref = find_reference(args.image, MENUS_END)
            payload, what = probe_image(ref), "PROBE: home-screen icons and background, [0, 0x11000)"
        elif args.action == "unprobe":
            src, ref = find_reference(args.image, MENUS_END)
            payload, what = unprobe_image(ref), "UNPROBE: original icons and background, [0, 0x11000)"
        elif args.action == "restore":
            src, payload = find_reference(args.image, BOOT_END if args.with_boot else MENUS_END)
            what = "RESTORE: %s -> [0, 0x%X) (%d pages)" % (os.path.basename(src), len(payload),
                                                             len(payload) // PAGE)
        else:
            payload, what = None, None

        info = select_keyboard(log)
        if payload is not None:
            check_screen_write(info, args.replace_frieren_art, log)
            log("Payload  : %d pages, SHA-256 %s" % (len(payload) // PAGE,
                                                      hashlib.sha256(payload).hexdigest()))
            if not confirm(args, what, log):
                return 0
        t = HidTransport(info)
        try:
            if payload is None:
                handshake(t, log=log)
                log("Handshake OK: the keyboard answers and is idle. Nothing was written.")
                return 0
            raw_write(t, payload, args.ack_timeout, log=log, progress=progress_bar)
        finally:
            t.close()
        log("\nDone. The keyboard redraws its status screen at the end of the transfer.")
        if args.action == "probe":
            log("Expected on the home screen (dragon + laptop): the battery icon and the whole")
            log("bottom bar (WIN/MAC, connection, lock indicators) turn into magenta/yellow stripes.")
            log("Press Caps Lock or Num Lock to force a redraw. The dragon may hide the background.")
            log("Undo with:  python gk600_restore.py unprobe --write")
        elif args.action == "restore":
            log("Check every menu (knob / Fn keys), then power-cycle and check again.")
        return 0
    except RestoreError as e:
        log("\nERROR: %s" % e)
        return 2
    except KeyboardInterrupt:
        log("\nINTERRUPTED. If pages were being sent: unplug the cable, switch the keyboard OFF and ON,"
            " then run the same command again (it rewrites everything from the start).")
        return 3


if __name__ == "__main__":
    sys.exit(main())
