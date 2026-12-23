"""Clock screen for the « Studio » theme: matte-carbon precision audio counter."""
import math

from draw import H, Layer, W, mix
from studio import (
    ALU,
    ALU_DIM,
    BG0,
    DOCK,
    FONT,
    LINE,
    MONO,
    ORANGE,
    TILE_OFF,
    WHITE,
)

# Day silkscreen tone derived from the Studio palette (softer than pure white digits)
DAY_DATE = mix(ALU, WHITE, 0.35)

# Night standby palette: cool slate carbon with one muted ember-orange accent (all channels <= 121)
BLACK = (0.0, 0.0, 0.0, 1.0)
N_BG0 = mix(BLACK, BG0, 0.25)                           # ~(4, 4, 5)     upper carbon backdrop
N_DOCK = mix(BLACK, DOCK, 0.30)                         # ~(7, 8, 11)    lower standby dock
N_LINE = mix(BLACK, LINE, 0.45)                         # ~(21, 24, 30)  hairlines, ticks, off colon
N_DIM = mix(BLACK, ALU_DIM, 0.55)                       # ~(45, 50, 59)  dash & quiet VU bars
N_SEC = mix(BLACK, ALU, 0.46)                           # ~(66, 70, 77)  seconds bar & peak VU bar
N_DATE = mix(BLACK, ALU, 0.58)                          # ~(83, 89, 97)  standby date & message
N_DIGIT = mix(BLACK, ALU, 0.68)                         # ~(97, 104, 114) standby slate digits
N_ORANGE = mix(BLACK, mix(ORANGE, WHITE, 0.18), 0.48)   # ~(121, 57, 34) single muted orange trace

CLOCK = {
    "digit_size": (31, 42),
    "digits": ((10, 19), (42, 19), (87, 19), (119, 19)),
    "colon_size": (10, 42),
    "colon": (75, 19),
    "date": {"cx": 80, "y": 65, "h": 15, "gap": 2},
    "seconds": (20, 83, 120, 4),
    "ornament": {"pos": (139, 5), "size": (15, 9), "frames": 6, "ms": 240},
}

# Symmetric ruler tick positions underneath the 120 px fader (x = 20..139)
MAJOR_TICKS = (20, 50, 79, 80, 109, 139)
MINOR_TICKS = (30, 40, 60, 70, 89, 99, 119, 129)

# 6-frame breathing heights (px) for the 4-bar mini VU meter (1 px step max, seamless loop)
VU_BARS = (
    (3, 4, 5, 4, 3, 2),
    (5, 6, 7, 6, 5, 4),
    (4, 5, 4, 3, 4, 5),
    (2, 3, 4, 5, 4, 3),
)

_DIGIT_CACHE = None
_DATE_CACHE = None


def _digit_metrics():
    """Return a shared (font_size, baseline_y) keeping >= 2 px margin around every digit."""
    global _DIGIT_CACHE
    if _DIGIT_CACHE is not None:
        return _DIGIT_CACHE
    w, h = CLOCK["digit_size"]
    probe = Layer(4, 4)
    size = 44.0
    while size > 24.0:
        boxes = [probe.text_box(d, size, FONT, True) for d in "0123456789"]
        max_tw = max(b[2] for b in boxes)
        min_yb = min(b[1] for b in boxes)
        max_bot = max(b[1] + b[3] for b in boxes)
        span_h = max_bot - min_yb
        if max_tw <= w - 5 and span_h <= h - 4:
            baseline = round((h - span_h) / 2.0 - min_yb)
            _DIGIT_CACHE = (size, baseline)
            return _DIGIT_CACHE
        size -= 0.5
    _DIGIT_CACHE = (36.0, 34)
    return _DIGIT_CACHE


def _date_metrics():
    """Return a shared (font_size, baseline_y) for accented words and descenders."""
    global _DATE_CACHE
    if _DATE_CACHE is not None:
        return _DATE_CACHE
    h = CLOCK["date"]["h"]
    probe = Layer(4, 4)
    sample = "HJTfgjpyéû."
    size = 9.0
    while size > 6.5:
        _, yb, _, th, _, _ = probe.text_box(sample, size, MONO, True)
        if th <= h - 4:
            baseline = round((h - th) / 2.0 - yb)
            _DATE_CACHE = (size, baseline)
            return _DATE_CACHE
        size -= 0.25
    _DATE_CACHE = (8.0, 11)
    return _DATE_CACHE


def _day_background():
    """Matte carbon readout bay above the graphite dock, header badge and fader scale."""
    L = Layer(W, H)
    c = L.c

    # Upper matte carbon backdrop & lower instrument dock
    c.rectangle(0, 0, W, H)
    L.fill(BG0)
    c.rectangle(0, 63, W, H - 63)
    L.fill(DOCK)

    # Outer structural hairline, matching studio.background()
    L.rrect(1.5, 1.5, W - 3.0, H - 3.0, 3.0)
    L.stroke(LINE[:3] + (0.65,), 0.8)

    # Industrial top-left header badge (no digits or colons)
    c.rectangle(6, 6, 3, 7)
    L.fill(ORANGE)
    L.text("STUDIO", 12, 12.0, 7.0, WHITE, MONO, bold=True)
    L.text("CLK", 42, 12.0, 6.0, ALU, MONO, bold=False)

    # Header divider with left orange index dash, matching studio._title()
    c.move_to(6, 16.5)
    c.line_to(W - 6, 16.5)
    L.stroke(LINE, 1.0)
    c.move_to(6, 16.5)
    c.line_to(24, 16.5)
    L.stroke(ORANGE, 1.0)

    # Side centre-index hairlines in the margins (clear of all digit boxes)
    c.rectangle(5, 40, 2, 1)
    c.rectangle(153, 40, 2, 1)
    L.fill(LINE)

    # Dock divider with signature orange accent dash, matching studio.home_background()
    c.move_to(0, 63.5)
    c.line_to(W, 63.5)
    L.stroke(LINE, 1.0)
    c.rectangle(6, 63, 18, 1)
    L.fill(ORANGE)

    # Fader track end-stops and graduated bottom ruler ticks
    c.rectangle(17, 83, 1, 4)
    c.rectangle(142, 83, 1, 4)
    for tx in MINOR_TICKS:
        c.rectangle(tx, 88, 1, 2)
    L.fill(LINE)
    for tx in MAJOR_TICKS:
        c.rectangle(tx, 88, 1, 3)
    L.fill(ALU)

    return L.img()


def _night_background():
    """Standby dark-room chassis: 3 exact flat colours, no gradients, mean luma <= 7."""
    L = Layer(W, H)
    c = L.c

    c.rectangle(0, 0, W, 63)
    L.fill(N_BG0)
    c.rectangle(0, 63, W, H - 63)
    L.fill(N_DOCK)

    # Minimal pixel-aligned safe-frame corners, dock divider and major fader ticks
    for x, y, w, h in (
        (4, 4, 4, 1), (4, 4, 1, 4),
        (152, 4, 4, 1), (155, 4, 1, 4),
        (4, 91, 4, 1), (4, 88, 1, 4),
        (152, 91, 4, 1), (155, 88, 1, 4),
        (6, 63, 148, 1),
    ):
        c.rectangle(x, y, w, h)
    for tx in MAJOR_TICKS:
        c.rectangle(tx, 88, 1, 2)
    L.fill(N_LINE)

    return L.img()


def clock_background(mode):
    return _night_background() if mode == "night" else _day_background()


def clock_digit(ch, mode):
    w, h = CLOCK["digit_size"]
    L = Layer(w, h)
    if ch == "-":
        L.c.rectangle(7, h // 2 - 2, w - 14, 4)
        L.fill(ALU_DIM if mode == "day" else N_DIM)
        return L.img()

    size, baseline = _digit_metrics()
    xb, _, tw, _, _, _ = L.text_box(ch, size, FONT, True)
    x = round((w - tw) / 2.0 - xb)
    L.text(ch, x, baseline, size, WHITE if mode == "day" else N_DIGIT, FONT, bold=True)
    return L.img()


def clock_colon(on, mode):
    w, h = CLOCK["colon_size"]
    L = Layer(w, h)
    c = L.c
    rects = ((3, 11, 4, 4), (3, 27, 4, 4))

    if mode == "night":
        for rx, ry, rw, rh in rects:
            c.rectangle(rx, ry, rw, rh)
        L.fill(N_ORANGE if on else N_LINE)
        return L.img()

    if on:
        for rx, ry, rw, rh in rects:
            c.rectangle(rx, ry, rw, rh)
        L.fill(ORANGE)
        return L.img()

    # Unlit recessed square LED windows
    for rx, ry, rw, rh in rects:
        c.rectangle(rx, ry, rw, rh)
    L.fill(LINE)
    for rx, ry, rw, rh in rects:
        c.rectangle(rx + 1, ry + 1, rw - 2, rh - 2)
    L.fill(TILE_OFF)
    return L.img()


def _word(text, col):
    """Render a silkscreen date token or status message on a shared baseline."""
    h = CLOCK["date"]["h"]
    size, baseline = _date_metrics()
    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(text, size, MONO, True)
    x = math.ceil(2.0 - xb)
    w = math.ceil(x + xb + tw) + 2
    L = Layer(w, h)
    L.text(text, x, baseline, size, col, MONO, bold=True)
    return L.img()


def clock_word(text, mode):
    return _word(text, DAY_DATE if mode == "day" else N_DATE)


def clock_message(text, mode):
    return _word(text, ORANGE if mode == "day" else N_DATE)


def clock_seconds(full, mode):
    _, _, w, h = CLOCK["seconds"]
    L = Layer(w, h)
    c = L.c

    if mode == "night":
        if full:
            c.rectangle(0, 1, w, 2)
            L.fill(N_SEC)
        else:
            c.rectangle(0, 2, w, 1)
            L.fill(N_LINE)
        return L.img()

    if full:
        c.rectangle(0, 0, w, h)
        L.fill(ORANGE)
        return L.img()

    # Recessed precision fader slot with subtle quarter-minute notches
    c.rectangle(0, 0, w, h)
    L.fill(LINE)
    c.rectangle(1, 1, w - 2, h - 2)
    L.fill(TILE_OFF)
    for nx in (30, 59, 60, 89):
        c.rectangle(nx, 1, 1, h - 2)
    L.fill(LINE)
    return L.img()


def clock_ornament(i, mode):
    """4-bar miniature audio VU meter in whole pixels, gently breathing in a 6-frame loop."""
    w, h = CLOCK["ornament"]["size"]
    frame = i % CLOCK["ornament"]["frames"]
    L = Layer(w, h)
    c = L.c

    # Base rail on the bottom row
    c.rectangle(1, h - 1, w - 2, 1)
    L.fill(LINE if mode == "day" else N_LINE)

    for idx, seq in enumerate(VU_BARS):
        bh = seq[frame]
        bx = 2 + idx * 3
        c.rectangle(bx, h - 1 - bh, 2, bh)
        if mode == "night":
            L.fill(N_SEC if idx == 1 else N_DIM)
        elif idx == 1:
            L.fill(ORANGE)
        elif idx == 3:
            L.fill(ALU_DIM)
        else:
            L.fill(ALU)

    return L.img()
