# SPDX-License-Identifier: MIT
"""pictures.py - pictures and animations, the way the keyboard's screen wants them: 160 x 96, RGB565 little-endian.

What the GIF, the themes and the boot animation all need. The only file of the core that uses Pillow, and only once a
picture is asked for: without Pillow, the rest of the panel works."""

from ..hw import memmap
from .errors import CoreError

W, H = memmap.SCREEN_W, memmap.SCREEN_H
FRAME = memmap.FRAME                   # 160 x 96 x 2 = 30 720 bytes
DEFAULT_MS = 100                       # frames without a usable time (0 to 10 ms), as web browsers play them
TURNED = 0x0112                        # Exif: how the camera was held


def pil():
    try:
        from PIL import Image
    except ImportError as e:
        raise CoreError("Pillow is needed for GIF / PNG / JPG files and previews (pip install pillow)", "bad_file") from e
    return Image


# ---------------------------------------------------------------- one picture
def rgb565(im):
    """Picture -> the screen's format, row by row."""
    data = im.convert("RGB").tobytes()
    r, g, b = data[0::3], data[1::3], data[2::3]
    out = bytearray(len(r) * 2)
    out[0::2] = bytes(((gg & 0x1C) << 3) | (bb >> 3) for gg, bb in zip(g, b))
    out[1::2] = bytes((rr & 0xF8) | (gg >> 5) for rr, gg in zip(r, g))
    return bytes(out)


def image(data, w=W, h=H):
    """The screen's format -> picture."""
    return pil().frombytes("RGB", (w, h), bytes(data), "raw", "BGR;16")


def flatten(im):
    """RGB on black, whatever the mode and the transparency of the picture."""
    im = im.convert("RGBA")
    flat = pil().new("RGB", im.size)
    flat.paste(im, mask=im.split()[3])
    return flat


def upright(im):
    """The way it was taken: a phone writes beside the picture that it has to be turned, and Pillow does not do it."""
    if im.getexif().get(TURNED, 1) == 1:
        return im
    from PIL import ImageOps
    return ImageOps.exif_transpose(im)


def fit(im, fill=False, size=(W, H)):
    """The size of the screen, on black: the whole picture, or cropped to fill it. Its proportions are kept."""
    if im.size == size:
        return im
    Image, (width, height) = pil(), size
    w, h = im.size
    s = max(width / w, height / h) if fill else min(width / w, height / h)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    im = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGB", size)
    canvas.paste(im, ((width - nw) // 2, (height - nh) // 2))         # negative offsets crop (fill)
    return canvas


# ---------------------------------------------------------------- an animation
def load_animation(path, fill=False, delay_ms=None):
    """[(frame, ms)...], in the order they are shown: a GIF, an animated PNG or WebP, or a picture (one frame)."""
    Image = pil()
    from PIL import ImageSequence
    try:
        im = Image.open(path)
        im.load()
    except Exception as e:
        raise CoreError("%s: not a picture or animation Pillow can read (%s)" % (path, e), "bad_file")
    frames = []
    for fr in ImageSequence.Iterator(im):
        ms = delay_ms if delay_ms else fr.info.get("duration", 0) or 0
        if ms <= 10:
            ms = DEFAULT_MS
        frames.append((rgb565(fit(flatten(upright(fr)), fill)), int(ms)))
    if not frames:
        raise CoreError("%s: no frame found" % path, "bad_file")
    return frames


def pick(frames, count):
    """`count` frames picked evenly; each keeps the time of the frames it stands for."""
    n = len(frames)
    if count >= n:
        return list(frames)
    idx = [k * n // count for k in range(count)]
    out = []
    for k, i in enumerate(idx):
        j = idx[k + 1] if k + 1 < count else n
        out.append((frames[i][0], sum(ms for _, ms in frames[i:j])))
    return out


def save_film(frames, out, scale=1):
    """An animated GIF of [(picture, ms)], to be looked at. out: a path or a file. A GIF counts in hundredths of a second:
    what one frame loses, the next one gets back, and the whole lasts what it should."""
    size, times, at, told = (frames[0][0].width * scale, frames[0][0].height * scale), [], 0, 0
    for _, ms in frames:
        at += ms
        times.append(max(1, round(at / 10) - told) * 10)
        told += times[-1] // 10
    big = [im.resize(size, pil().NEAREST) for im, _ in frames]
    big[0].save(out, "GIF", save_all=True, append_images=big[1:], duration=times, loop=0, optimize=False, disposal=1)
