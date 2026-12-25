# SPDX-License-Identifier: MIT
"""stream.py - the user's GIF as the keyboard keeps it, in the GIF slot at 0x3C0000 (04 72, the slot MSI's software uses).

A 256-byte header, then the frames, 160 x 96, RGB565 little-endian. Header (playback checked by running the real
Frieren V1.17 code in emulation): byte 0 = number of frames N (1 to 255); byte k = how long frame k stays on screen,
for k from 1 to N-1, and byte N = how long frame 0 stays each time the GIF starts over, in 2 ms steps (16 to 255, i.e.
32 to 510 ms; 15 or less means 50 ms). Right after a reload, frame 0 stays 50 ms. MSI's driver writes the time of
frame i at byte 1 + i, so on the keyboard each time comes one frame late; this one does not.

255 frames at most: a GIF of about 420 frames or more would run past the end of the chip and wipe the menus. A frame
longer than 510 ms is sent several times in a row, so it keeps its time (a 2 s picture = 4 x 500 ms); a frame shorter
than 32 ms lasts 32 ms. More than 255 frames once split: frames are picked evenly, the total time is kept."""

from ...core import pictures
from ...core.errors import CoreError
from ...hw import memmap

SLOT_ADDR = memmap.GIF.start            # 0x3C0000
HDR_SIZE = memmap.GIF.header            # 256 bytes
FRAME_SIZE = memmap.FRAME               # 160 x 96 x 2
MAX_FRAMES = 255                        # byte 0 of the header; MSI's gif_maxframes
CHIP_END = memmap.GIF.end               # 16 MiB
TICK_MS = 2                             # firmware animation tick (0x11428, every 2 ms)
MIN_TICKS, MAX_TICKS = 16, 255          # the firmware plays 15 or less as 25 ticks (50 ms)
FIRST_MS = 50                           # frame 0 right after a reload


def ticks(ms):
    return max(MIN_TICKS, min(MAX_TICKS, int(round(ms / TICK_MS))))


def split(frames):
    """Slots of 32 to 510 ms: a longer frame is repeated, evenly, so it keeps its time."""
    slots = []
    for data, ms in frames:
        t = max(MIN_TICKS, int(round(ms / TICK_MS)))
        k = -(-t // MAX_TICKS)
        base, extra = divmod(t, k)
        slots += [(data, (base + (1 if j < extra else 0)) * TICK_MS) for j in range(k)]
    return slots


def plan(frames, max_frames=MAX_FRAMES):
    """(slots, frames used): at most `max_frames` slots. Beyond that, frames are picked evenly
    and the total time is kept; a loop longer than 255 x 510 ms is cut to 510 ms per frame."""
    count = min(len(frames), max_frames)
    while count >= 1:
        used = pictures.pick(frames, count)
        slots = split(used)
        if len(slots) <= max_frames:
            return slots, used
        count -= max(1, len(slots) - max_frames)
    used = pictures.pick(frames, min(len(frames), max_frames))
    return [(data, min(ms, MAX_TICKS * TICK_MS)) for data, ms in used], used


def build_stream(slots):
    n = len(slots)
    if not 1 <= n <= MAX_FRAMES:
        raise CoreError("1 to %d frames, got %d" % (MAX_FRAMES, n), "internal")
    if any(len(data) != FRAME_SIZE for data, _ in slots):
        raise CoreError("internal error: frame size", "internal")
    hdr = bytearray(HDR_SIZE)
    hdr[0] = n
    for k in range(1, n):
        hdr[k] = ticks(slots[k][1])
    hdr[n] = ticks(slots[0][1])          # frame 0, each time the GIF starts over
    stream = bytes(hdr) + b"".join(data for data, _ in slots)
    stream += bytes(-len(stream) % memmap.PAGE)
    if SLOT_ADDR + len(stream) > CHIP_END:
        raise CoreError("internal layout check failed (would run past the end of the chip)", "internal")
    return stream


def check_stream(stream):
    """Last check before anything reaches the keyboard. Returns the number of pages."""
    if not stream or len(stream) % memmap.PAGE:
        raise CoreError("the GIF data must be a non-empty multiple of 4096 bytes", "internal")
    n = stream[0]
    if not 1 <= n <= MAX_FRAMES:
        raise CoreError("frame count must be 1 to %d (header says %d)" % (MAX_FRAMES, n), "internal")
    if len(stream) != -(-(HDR_SIZE + n * FRAME_SIZE) // memmap.PAGE) * memmap.PAGE:
        raise CoreError("GIF data size does not match its %d frames" % n, "internal")
    if any(stream[1 + i] == 0 for i in range(n)):
        raise CoreError("a frame time of 0 is not allowed", "internal")
    return len(stream) // memmap.PAGE


def playback(stream):
    """[(frame, ms)] for one loop, as the firmware plays it from the header."""
    n = stream[0]
    out = []
    for i in range(n):
        v = stream[n] if i == 0 else stream[i]
        out.append((stream[HDR_SIZE + i * FRAME_SIZE:HDR_SIZE + (i + 1) * FRAME_SIZE],
                    (v if v > 15 else 25) * TICK_MS))
    return out


def save_preview(stream, path, scale=3):
    """Animated GIF of what the screen will play, looping like the keyboard does."""
    size, near = (pictures.W * scale, pictures.H * scale), pictures.pil().NEAREST
    seq = [(pictures.image(data).resize(size, near), ms) for data, ms in playback(stream)]
    seq[0][0].save(path, "GIF", save_all=True, append_images=[im for im, _ in seq[1:]],
                   duration=[ms for _, ms in seq], loop=0, optimize=False, disposal=1)
