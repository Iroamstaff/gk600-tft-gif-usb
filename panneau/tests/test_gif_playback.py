#!/usr/bin/env python3
"""
test_gif_playback.py - the GIF slot as the panel builds it, played by the real Frieren V1.17
firmware code (emulated: user animation start 0xFE20, 2 ms tick 0x11428, screen task 0xFE7E).
Each frame must stay on screen exactly as gk600_gif.playback() announces: frame k for byte k,
frame 0 for byte N when the GIF starts over, 50 ms right after a reload; long frames repeated,
short ones 32 ms. Also shows why the layout changed: with the time of frame i at byte 1 + i (what
MSI's driver writes), every time comes one frame late.

Usage (from this folder; unicorn, Pillow needed):
  python -I test_gif_playback.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>" <anim.gif>
"""

import hashlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

import gk600_restore as g  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_boot_animation as ba  # noqa: E402
import gk600_fw_emu as fe  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0  # noqa: E402

fw_path, dump_path, anim_path = sys.argv[1:4]
fw = open(fw_path, "rb").read()
ref = open(dump_path, "rb").read()
assert hashlib.sha256(ref).hexdigest() == g.DUMP_SHA256, "not the reference dump"

fails = total = 0


def check(name, cond, detail=""):
    global fails, total
    total += 1
    fails += 0 if cond else 1
    print(("PASS " if cond else "FAIL ") + name + ((" - " + detail) if detail else ""))


# This test runs the user animation code itself, so 0xFE20 is not stubbed here.
fe.STUBS.pop(0xFE20, None)
fe.STUBS.update({0x7822: "LCD reset", 0x7836: "LCD init", 0x7BF4: "blit", 0xF850: "draw element",
                 0x6EE0: "wdt delay"})
SCR, FPTR = 0x200001FC, 0x200001E8
FRAMES_AT = g.USER_GIF + gif.HDR_SIZE


def emulate(stream, ms):
    """[(frame index, ms on screen)] from the reload (0xFE20), over `ms` milliseconds."""
    img = bytearray(ref)
    img[g.USER_GIF:g.USER_GIF + len(stream)] = stream
    emu = fe.FirmwareEmu(fw, fe.SpiFlash(init=bytes(img)))

    def spi_send(uc, addr, size, _):            # 0x8F64: command / address bytes of a read
        emu.flash.xfer(uc.reg_read(UC_ARM_REG_R0) & 0xFF)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
    emu.uc.hook_add(UC_HOOK_CODE, spi_send, begin=0x8F64, end=0x8F64)
    emu.calls.clear()
    emu.call(0xFE20)
    seq = [(0, emu.u32(FPTR))]
    for tick in range(1, ms // gif.TICK_MS + 1):
        emu.call(0x11428)
        guard = 0
        while emu.u8(SCR + 1) != emu.u8(SCR + 2) and guard < 20:
            guard += 1
            emu.calls.clear()
            emu.call(0xFE7E)
            if any(n == "draw element" and r0 == 0x48 for (_, n, r0) in emu.calls):
                seq.append((tick, emu.u32(FPTR)))
    return [((a - FRAMES_AT) // gif.FRAME_SIZE, (seq[k + 1][0] - t) * gif.TICK_MS)
            for k, (t, a) in enumerate(seq[:-1])]


def expected(stream, loops):
    """What gk600_gif announces: frame 0 for 50 ms after the reload, then the loop, `loops` times."""
    pb = gif.playback(stream)
    cycle = [(i, pb[i][1]) for i in range(1, len(pb))] + [(0, pb[0][1])]
    return [(0, gif.FIRST_MS)] + cycle * loops


def solid(colour):
    return bytes([colour & 0xFF, colour >> 8]) * (ba.W * ba.H)


def run_case(name, frames, loops):
    slots, used = gif.plan(frames)
    stream = gif.build_stream(slots)
    want = expected(stream, loops)
    got = emulate(stream, sum(ms for _, ms in want) + 40)[:len(want)]
    check("%-44s %3d slot(s), %5d ms per loop" % (name, len(slots), sum(ms for _, ms in gif.playback(stream))),
          got == want, "" if got == want else "emulated %s / announced %s" % (got[:8], want[:8]))
    return slots, used, stream, got


t0 = time.time()
anim = ba.load_animation(anim_path)
run_case("your GIF (%d frames)" % len(anim), anim, 1)
run_case("mixed times 100 / 200 / 300 / 60 ms", [(solid(0x1000 + i), ms) for i, ms in
                                                  enumerate((100, 200, 300, 60))], 2)

show = [(solid(c), 2000) for c in (0xF800, 0x07E0, 0x001F)]            # a 3-picture slideshow, 2 s each
slots, used, stream, got = run_case("slideshow 3 x 2 s (long frames repeated)", show, 2)
on_screen, last = [], None
for i, ms in got:
    pic = next(k for k, (d, _) in enumerate(show) if d == slots[i][0])
    if on_screen and pic == last:
        on_screen[-1] += ms
    else:
        on_screen.append(ms)
    last = pic
check("  each picture stays 2 s once the GIF loops (4 x 500 ms), 3 pictures kept",
      len(used) == 3 and len(slots) == 12 and on_screen[1:4] == [2000, 2000, 2000], str(on_screen))

slots, used, stream, got = run_case("20 ms frames", [(solid(0x2000 + i), 20) for i in range(5)], 1)
check("  shown 32 ms each, not the firmware's 50 ms for 15 ticks or less",
      all(ms == 32 for _, ms in got[1:]) and all(stream[k] == 16 for k in range(1, 6)))

frames = [(solid(0x1000 + i), ms) for i, ms in enumerate((100, 200, 300, 60))]
old = bytearray(gif.build_stream(frames))
for i, (_, ms) in enumerate(frames):                                 # MSI's driver: frame i at byte 1 + i
    old[1 + i] = gif.ticks(ms)
got = emulate(bytes(old), 50 + 2 * 660 + 40)[:9]
late = [(0, 50), (1, 100), (2, 200), (3, 300), (0, 60), (1, 100), (2, 200), (3, 300), (0, 60)]
check("time of frame i at byte 1 + i (MSI's driver): every time comes one frame late",
      got == late, str(got))

print("\n%d/%d checks passed in %.1f s" % (total - fails, total, time.time() - t0))
sys.exit(1 if fails else 0)
