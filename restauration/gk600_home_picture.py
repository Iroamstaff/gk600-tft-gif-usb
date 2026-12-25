#!/usr/bin/env python3
"""
gk600_home_picture.py - EXPERIMENTAL - replaces the picture of the GK600 TKL home screen
(the dragon in front of the laptop) with your own 160 x 65 picture.

Where it lives (GK600 dump, checked on a real keyboard, firmware V1.20):
  0x17A1CE, 160 px wide, drawn from the top-left corner of the screen. Rows 0 to 64 are
  shown (160 x 65); below them the screen shows the background, then the bottom bar.
  The battery icon is drawn on top of the picture at x 131-155, y 10-22.

How: 04 38 always writes from 0x000000, so the tool rewrites [0x000000, 0x180000)
(384 pages, about one minute) with the reference dump, your picture in place of the
dragon. Menus and icons come from the dump, exactly as with `gk600_restore.py restore`.
Your GIF and the boot animation are not touched. On a Frieren Edition (PID 54EB) this would
replace its Frieren menus and icons with the GK600 ones (same for a Womier SK80): refused unless
--replace-screen-art.

Picture: raw RGB565 little-endian, 160 x 65 (20 800 bytes), or a PNG / JPG when Pillow is
installed. An exact 160 x 65 picture is used as it is; any other size has its plain margins
trimmed, then is fitted into 160 x 65 on black (aspect ratio kept, transparency becomes black).

Back to the dragon:  python gk600_restore.py restore --write

The picture is a feature of the panel now: what becomes of a file is in gk600/features/home/picture.py.
Its names are repeated here for the scripts that use them; this file is the command line.

Usage (gk600_restore.py and the reference dump in the same folder):
  python gk600_home_picture.py my_picture.png --preview preview.png   picture of the result
  python gk600_home_picture.py my_picture.png                         dry run, nothing sent
  python gk600_home_picture.py my_picture.png --write
"""

import argparse
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gk600_restore as g  # noqa: E402
from gk600.core.pictures import image, pil  # noqa: E402
from gk600.features.home.picture import load, trim_borders  # noqa: E402,F401
from gk600.hw import memmap  # noqa: E402

__version__ = "0.4-experimental"

PIC_ADDR = memmap.HOME.start  # 0x17A1CE, right after the last small icon (0x179E6E, 27 x 16)
PIC_W, PIC_H = memmap.HOME_W, memmap.HOME_H
PIC_SIZE = memmap.HOME.size   # 20 800 bytes, ends at 0x17F30E
END = memmap.page_end(memmap.HOME.end)   # 0x180000, next page boundary: 384 pages from 0x000000

# home-screen icons drawn over / under the picture (address, w, h, x, y), from the dump: a full battery, the cable
OVERLAYS = [(memmap.ICONS[name].at[which],) + tuple(memmap.ICONS[name][1:]) for name, which in (
    ("battery", 5), ("WIN", 0), ("usb", 2), ("lock", 0), ("A", 0), ("1", 0))]


def load_picture(path):
    return load(path)[0]


def home_screen(reference, picture):
    """The home screen as the keyboard will draw it: picture, then the icons from the dump."""
    scr = pil().new("RGB", (memmap.SCREEN_W, memmap.SCREEN_H))
    scr.paste(image(picture, PIC_W, PIC_H), (0, 0))
    for addr, w, h, x, y in OVERLAYS:
        scr.paste(image(reference[addr:addr + w * h * 2], w, h), (x, y))
    return scr


def save_preview(reference, picture, path, scale=4):
    scr = home_screen(reference, picture)
    scr.resize((scr.width * scale, scr.height * scale), pil().NEAREST).save(path)


def build_payload(reference, picture):
    if len(picture) != PIC_SIZE:
        raise g.RestoreError("picture must be %d bytes" % PIC_SIZE, "internal")
    if not (PIC_ADDR + PIC_SIZE <= END <= g.MENUS_END and END % g.PAGE == 0):
        raise g.RestoreError("internal layout check failed", "internal")
    payload = bytearray(reference[:END])
    payload[PIC_ADDR:PIC_ADDR + PIC_SIZE] = picture
    return bytes(payload)


def main(argv=None):
    ap = argparse.ArgumentParser(description="GK600 TKL home-screen picture (experimental)")
    ap.add_argument("picture", help="160x65 raw RGB565 LE file, or PNG/JPG with Pillow installed")
    ap.add_argument("--image", help="full 16 MiB public dump or the 0x1A0000-byte menus image")
    ap.add_argument("--preview", metavar="PNG", help="only save a picture of the result, send nothing")
    ap.add_argument("--write", action="store_true", help="really send (default: dry run)")
    ap.add_argument("--yes", action="store_true", help="skip the typed confirmation")
    ap.add_argument("--replace-screen-art", "--replace-frieren-art", dest="replace_frieren_art",
                    action="store_true", help=g.FRIEREN_HELP)
    ap.add_argument("--ack-timeout", type=float, default=2.0)
    ap.add_argument("--log", default="gk600_restore.log")
    args = ap.parse_args(argv)
    log = g.Logger(args.log)
    log("gk600_home_picture %s (gk600_restore %s)" % (__version__, g.__version__))

    try:
        picture = load_picture(args.picture)
        src, ref = g.find_reference(args.image, g.MENUS_END)
        payload = build_payload(ref, picture)
        log("Picture  : %s, 160 x 65 at 0x%06X, SHA-256 %s"
            % (os.path.basename(args.picture), PIC_ADDR, hashlib.sha256(picture).hexdigest()))
        if args.preview:
            save_preview(ref, picture, args.preview)
            log("Preview  : %s (nothing was sent)" % args.preview)
            return 0
        info = g.select_keyboard(log)
        g.check_screen_write(info, args.replace_frieren_art, log)
        log("Payload  : %d pages, SHA-256 %s" % (len(payload) // g.PAGE,
                                                  hashlib.sha256(payload).hexdigest()))
        what = ("HOME PICTURE: %s in place of the dragon; menus and icons from %s; [0, 0x%X), "
                "%d pages" % (os.path.basename(args.picture), os.path.basename(src), END,
                              END // g.PAGE))
        if not g.confirm(args, what, log):
            return 0
        t = g.HidTransport(info)
        try:
            g.raw_write(t, payload, args.ack_timeout, log=log, progress=g.progress_bar)
        finally:
            t.close()
        log("\nDone. The keyboard redraws its home screen: your picture should be there.")
        log("Back to the dragon:  python gk600_restore.py restore --write")
        return 0
    except g.RestoreError as e:
        log("\nERROR: %s" % e)
        return 2
    except KeyboardInterrupt:
        log("\nINTERRUPTED. If pages were being sent: unplug the cable, switch the keyboard OFF and ON,"
            " then run the same command again (it rewrites everything from the start).")
        return 3


if __name__ == "__main__":
    sys.exit(main())
