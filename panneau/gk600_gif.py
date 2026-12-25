#!/usr/bin/env python3
"""
gk600_gif.py - EXPERIMENTAL - sends your GIF to the screen of the MSI Forge GK600 TKL Wireless
over USB, the way MSI's software does it, without MSI's software.

Where it goes: the GIF slot at 0x3C0000 (command 04 72, slot 1, the one MSI's software uses):
  a 256-byte header, then the frames, 160 x 96, RGB565 little-endian. Header (playback checked
  by running the real Frieren V1.17 code in emulation): byte 0 = number of frames N (1 to 255);
  byte k = how long frame k stays on screen, for k from 1 to N-1, and byte N = how long frame 0
  stays each time the GIF starts over, in 2 ms steps (16 to 255, i.e. 32 to 510 ms; 15 or less
  means 50 ms). Right after a reload, frame 0 stays 50 ms. MSI's driver writes the time of frame
  i at byte 1 + i, so on the keyboard each time comes one frame late; this tool does not.
Only that area is written: menus, home picture and boot animation are not touched. 255 frames at
most, like MSI's software: a GIF of about 420 frames or more would run past the end of the chip
and wipe the menus.

Animation: GIF, animated PNG / WebP, or a single PNG / JPG (needs Pillow). Each frame is fitted
into 160 x 96 on black (aspect ratio kept); --fill crops it to fill the screen. Frame times come
from the file (--delay forces one value). A frame longer than 510 ms is sent several times in a
row, so it keeps its time (a 2 s picture = 4 x 500 ms); a frame shorter than 32 ms lasts 32 ms.
More than 255 frames once split: frames are picked evenly, the total time is kept.

The GIF is a feature of its own now: how it is kept is in gk600/features/gif/stream.py. Its names are
repeated here for the scripts that use them; this file is the command line.

Usage (gk600_restore.py in ../restauration):
  python gk600_gif.py anim.gif --preview preview.gif    the GIF as the screen will play it
  python gk600_gif.py anim.gif                          dry run, nothing sent
  python gk600_gif.py anim.gif --write
"""

import argparse
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "restauration"))
import gk600_restore as g  # noqa: E402
from gk600.core.pictures import load_animation  # noqa: E402
from gk600.features.gif.stream import CHIP_END, FIRST_MS, FRAME_SIZE, HDR_SIZE, MAX_FRAMES, MAX_TICKS, MIN_TICKS, SLOT_ADDR, TICK_MS  # noqa: E402,F401,E501
from gk600.features.gif.stream import build_stream, check_stream, plan, playback, save_preview, split, ticks  # noqa: E402,F401
from gk600.hw import protocol  # noqa: E402

__version__ = "0.2-experimental"

SLOT_NUMBER = protocol.AREAS["gif"].slot   # byte 2 of 04 72: 1, as sent by MSI's driver


def gif_write(t, stream, ack_timeout=2.0, log=print, progress=None):
    """Writes `stream` to the GIF slot with 04 72. Stops at the first anomaly."""
    check_stream(stream)
    return protocol.send_pages(t, "gif", stream, ack_timeout, log=log, progress=progress)


def main(argv=None):
    ap = argparse.ArgumentParser(description="GK600 TKL: send a GIF to the screen (experimental)")
    ap.add_argument("animation", help="GIF, animated PNG / WebP, or a PNG / JPG picture")
    ap.add_argument("--fill", action="store_true", help="crop to fill the screen instead of fitting")
    ap.add_argument("--delay", type=int, metavar="MS", help="same time for every frame (32 to 10000)")
    ap.add_argument("--preview", metavar="GIF", help="only save the GIF as it will play, send nothing")
    ap.add_argument("--write", action="store_true", help="really send (default: dry run)")
    ap.add_argument("--ack-timeout", type=float, default=2.0)
    ap.add_argument("--log", default="gk600_panel.log")
    args = ap.parse_args(argv)
    log = g.Logger(args.log)
    log("gk600_gif %s (gk600_restore %s)" % (__version__, g.__version__))
    try:
        if args.delay is not None and not 32 <= args.delay <= 10000:
            raise g.RestoreError("--delay must be between 32 and 10000 ms", "bad_request")
        frames = load_animation(args.animation, args.fill, args.delay)
        slots, used = plan(frames)
        stream = build_stream(slots)
        total = sum(ms for _, ms in playback(stream))
        log("GIF      : %s, %d frame(s)%s%s, %.1f s per loop, %d pages"
            % (os.path.basename(args.animation), len(frames),
               " (%d kept)" % len(used) if len(used) != len(frames) else "",
               ", %d on the keyboard (long frames repeated)" % len(slots) if len(slots) != len(used) else "",
               total / 1000.0, len(stream) // g.PAGE))
        if args.preview:
            save_preview(stream, args.preview)
            log("Preview  : %s (nothing was sent)" % args.preview)
            return 0
        info = g.select_keyboard(log)
        log("Payload  : %d pages, SHA-256 %s" % (len(stream) // g.PAGE, hashlib.sha256(stream).hexdigest()))
        if not args.write:
            log("\nDRY RUN: nothing was sent. Add --write to do it.")
            return 0
        t = g.HidTransport(info)
        try:
            gif_write(t, stream, args.ack_timeout, log=log, progress=g.progress_bar)
        finally:
            t.close()
        log("\nDone. The screen now plays your GIF (Fn + left / right switches with the home screen).")
        return 0
    except g.RestoreError as e:
        log("\nERROR: %s" % e)
        return 2
    except KeyboardInterrupt:
        log("\nINTERRUPTED. If pages were being sent: unplug the cable, switch the keyboard off and on, "
            "then send the GIF again.")
        return 3


if __name__ == "__main__":
    sys.exit(main())
