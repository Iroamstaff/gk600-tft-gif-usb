# SPDX-License-Identifier: MIT
"""area.py - the boot animation as the keyboard keeps it, in the region "boot" of the screen's memory (0x1A0000).

A 256-byte header, then the frames, 160 x 96, RGB565 little-endian. Header (playback checked by running the real
Frieren V1.17 code in emulation): byte 0 = number of slots N (1 to 72); byte i, for i from 1 to N-2, = how long slot i
stays on screen, in 2 ms steps (16 to 255, i.e. 32 to 510 ms; 15 or less means 50 ms). Slot 0 always stays 50 ms and
the last one 1 s, whatever the header says; a single one stays 3 s. Then comes the home screen.

A frame longer than 510 ms takes several slots. The backlight only comes on about half a second after power-on: the first
frame is held during that time, so that the animation starts when the screen lights up. More than 72 slots: frames are
picked evenly, the total time is kept, as long as 72 slots can last that long (about 36 s)."""

from ...core import pictures
from ...core.errors import CoreError
from ...hw import memmap

ADDR = memmap.BOOT.start               # 0x1A0000
HDR_SIZE = memmap.BOOT.header          # 256 bytes
FRAME_SIZE = memmap.FRAME              # 160 x 96 x 2 = 30 720 bytes (0x7800)
MAX_SLOTS = (memmap.BOOT.size - HDR_SIZE) // FRAME_SIZE      # 72: the last one ends at 0x3BC100
TICK_MS = 2                            # firmware animation tick (0x11428, every 2 ms)
MIN_TICKS, MAX_TICKS = 16, 255         # 15 or less is replaced by 25 ticks by the firmware
FIRST_MS = 50                          # slot 0: initial period, 25 ticks
LAST_MS = 1000                         # last slot: 500 ticks (0xFE74(500))
SINGLE_MS = 3000                       # N = 1: 1500 ticks
LEAD_IN_MS = 500                       # backlight comes on about 0.5 s after power-on
DARK_MS = 500                          # what a preview shows as a dark screen
HOME_MS = 2000                         # ... and how long it shows the home screen after that


# ---------------------------------------------------------------- from the frames to the memory
def _chunks(ms):
    """Splits a time into slot times the header can hold (32 to 510 ms each)."""
    out = []
    while ms > MAX_TICKS * TICK_MS:
        out.append(MAX_TICKS * TICK_MS)
        ms -= MAX_TICKS * TICK_MS
    if ms >= MIN_TICKS * TICK_MS:
        out.append(ms)
    elif ms >= 16:                           # 16-31 ms: rounded up to the shortest slot
        out.append(MIN_TICKS * TICK_MS)
    return out


def slots_for(frames, lead_in_ms):
    """Firmware slots [(frame, ms)] giving, as closely as possible: the first picture held
    `lead_in_ms` + its own time, then each frame for its time. Slot 0 always lasts 50 ms and
    the last slot 1 s (both fixed by the firmware)."""
    if len(frames) == 1:
        return [(frames[0][0], SINGLE_MS)]
    first, ms0 = frames[0]
    slots = [(first, FIRST_MS)]
    slots += [(first, t) for t in _chunks(lead_in_ms + ms0 - FIRST_MS)]
    for data, ms in frames[1:-1]:
        parts = _chunks(ms) or [MIN_TICKS * TICK_MS]
        slots += [(data, t) for t in parts]
    slots.append((frames[-1][0], LAST_MS))
    return slots


def plan(frames, lead_in_ms=LEAD_IN_MS):
    """Fits the animation into the 72 slots of the region. Returns (slots, frames used). Longer than 72 slots can last: as
    many frames as there is room for, one slot each."""
    for longest in (None, MAX_TICKS * TICK_MS):
        count = len(frames)
        while count >= 1:
            used = pictures.pick(frames, count)
            if longest:
                used = [(data, min(ms, longest)) for data, ms in used]
            slots = slots_for(used, lead_in_ms)
            if len(slots) <= MAX_SLOTS:
                return slots, used
            count -= max(1, len(slots) - MAX_SLOTS)
    raise CoreError("animation cannot fit in %d frames" % MAX_SLOTS, "internal")


def ticks(ms):
    return max(MIN_TICKS, min(MAX_TICKS, int(round(ms / TICK_MS))))


def build(slots):
    """The bytes of the region: header and frames."""
    n = len(slots)
    if not 1 <= n <= MAX_SLOTS:
        raise CoreError("1 to %d frames, got %d" % (MAX_SLOTS, n), "internal")
    hdr = bytearray(HDR_SIZE)
    hdr[0] = n
    for i in range(1, n - 1):                # slot 0 and the last slot: fixed by the firmware
        hdr[i] = ticks(slots[i][1])
    if any(len(data) != FRAME_SIZE for data, _ in slots):
        raise CoreError("internal error: frame size", "internal")
    return bytes(hdr) + b"".join(data for data, _ in slots)


def encode(path, fill=False, lead_in_ms=LEAD_IN_MS):
    """(the bytes of the region, what to say about them). The animation of a theme goes through here too. seconds: how long the
    screen will take to play it, the wait for the backlight and the last second included; file_s: how long the file lasts;
    cut: is that more than 72 slots can last?"""
    frames = pictures.load_animation(path, fill)
    slots, used = plan(frames, lead_in_ms)
    area = build(slots)
    return area, {"frames_in": len(frames), "frames": len(used), "slots": len(slots), "max": MAX_SLOTS,
                  "seconds": round(sum(ms for _, ms in playback(area)) / 1000, 1),
                  "file_s": round(sum(ms for _, ms in frames) / 1000, 1), "cut": sum(ms for _, ms in used) < sum(ms for _, ms in frames)}


# ---------------------------------------------------------------- and back
def playback(area):
    """[(frame, ms)], as the firmware plays it from these very bytes. More than 72 slots, or fewer bytes than the
    header says: refused, the keyboard would show what comes after them."""
    n = area[0] if area else 0
    if not 1 <= n <= MAX_SLOTS or len(area) < HDR_SIZE + n * FRAME_SIZE:
        raise CoreError("boot animation: %d slots do not go in %d bytes" % (n, len(area)), "check_failed")
    out = []
    for i in range(n):
        ms = (area[i] if area[i] > 15 else 25) * TICK_MS
        ms = SINGLE_MS if n == 1 else FIRST_MS if i == 0 else LAST_MS if i == n - 1 else ms
        out.append((area[HDR_SIZE + i * FRAME_SIZE:HDR_SIZE + (i + 1) * FRAME_SIZE], ms))
    return out


def film(area):
    """[(picture, ms)]: the same, each picture once however many slots it takes."""
    out = []
    for data, ms in playback(area):
        if out and out[-1][0] == data:
            out[-1][1] += ms
        else:
            out.append([data, ms])
    return [(pictures.image(data), ms) for data, ms in out]


def save_preview(area, path, home=None, scale=3):
    """Animated GIF of what the screen shows once it is switched on: dark until the backlight comes on, the animation with
    its real times, then the home screen (`home`, a picture of it)."""
    seq, t = [], 0
    for data, ms in playback(area):
        dark = max(0, min(ms, DARK_MS - t))
        if dark:
            seq.append((pictures.pil().new("RGB", (pictures.W, pictures.H)), dark))
        if ms - dark:
            seq.append((pictures.image(data), ms - dark))
        t += ms
    if home is not None:
        seq.append((home, HOME_MS))
    pictures.save_film(seq, path, scale)
