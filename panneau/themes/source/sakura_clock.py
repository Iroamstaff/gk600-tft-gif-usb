"""Clock screen of the « Sakura » style: sumi-e ink on cream washi paper by day,
faded sakura rose and pale crescent moon on near-black ink paper by night.
"""
import math

import cairocffi as cairo

from draw import Layer, hexc, mix, over, W, H
from sakura import (
    CRIMSON, FONT, GOLD, PAPER0, PAPER1, SAKURA, SAKURA_HI,
    SUMI, SUMI_MID, WASH, _blossom, _branch, _hanko_seal, _petal, _washi_base,
)

# Night palette derived strictly from sakura's colours, every channel <= 115
NIGHT_BG = hexc("050406")
NIGHT_INK = mix(NIGHT_BG, mix(SAKURA, SAKURA_HI, 0.55), 0.46)
NIGHT_ROSE = mix(NIGHT_BG, SAKURA, 0.44)
NIGHT_CRIMSON = mix(NIGHT_BG, CRIMSON, 0.52)
NIGHT_GOLD = mix(NIGHT_BG, GOLD, 0.42)
NIGHT_MOON = mix(NIGHT_BG, PAPER0, 0.38)
NIGHT_DIM = mix(NIGHT_BG, SUMI_MID, 0.42)
NIGHT_DASH = mix(NIGHT_BG, NIGHT_INK, 0.55)
NIGHT_FRAME = mix(NIGHT_BG, WASH, 0.14)
NIGHT_BRANCH = mix(NIGHT_BG, SUMI_MID, 0.24)
NIGHT_BLOSSOM = mix(NIGHT_BG, SAKURA, 0.22)

CLOCK = {
    "digit_size": (28, 41),
    "digits": ((14, 21), (43, 21), (89, 21), (118, 21)),
    "colon_size": (12, 41),
    "colon": (74, 21),
    "date": {"cx": 80, "y": 65, "h": 16, "gap": 4},
    "seconds": (26, 85, 108, 4),
    "ornament": {"pos": (130, 4), "size": (20, 16), "frames": 8, "ms": 220},
}

_DIGIT_METRICS = None
_DATE_METRICS = None


# ---------------------------------------------------------------- metrics helpers

def _digit_metrics():
    """Shared font size and baseline so every digit fits cleanly with >= 2.5 px margin."""
    global _DIGIT_METRICS
    if _DIGIT_METRICS is not None:
        return _DIGIT_METRICS
    w, h = CLOCK["digit_size"]
    probe = Layer(4, 4)
    for size in range(44, 24, -1):
        boxes = [probe.text_box(d, size, FONT, True) for d in "0123456789"]
        _, yb0, _, th0, _, _ = boxes[0]
        by = round(h / 2 - (yb0 + th0 / 2))
        if all(tw <= w - 5 and by + yb >= 2.5 and by + yb + th <= h - 2.5
               for _, yb, tw, th, _, _ in boxes):
            _DIGIT_METRICS = (size, by)
            return _DIGIT_METRICS
    _DIGIT_METRICS = (34, round(h * 0.78))
    return _DIGIT_METRICS


def _date_metrics():
    """Shared font size and baseline for all date words and unset messages."""
    global _DATE_METRICS
    if _DATE_METRICS is not None:
        return _DATE_METRICS
    h = CLOCK["date"]["h"]
    probe = Layer(4, 4)
    sample = "HgéûàçpfjqyM1."
    for half in range(22, 13, -1):
        size = half / 2.0
        _, yb, _, th, _, _ = probe.text_box(sample, size, FONT, True)
        msg_w = probe.text_box("Heure non réglée", size, FONT, True)[2]
        by = round((h - (2 * yb + th)) / 2)
        if by + yb >= 2.0 and by + yb + th <= h - 2.0 and msg_w + 6 <= 148:
            _DATE_METRICS = (size, by)
            return _DATE_METRICS
    _DATE_METRICS = (8.5, h - 4)
    return _DATE_METRICS


# ---------------------------------------------------------------- drawing helpers

def _corners(L, col, inset=4.5, arm=4.5, lw=0.9):
    """Delicate L-shaped corner accents matching sakura's menu frame."""
    c = L.c
    for x, y, dx, dy in (
        (inset, inset, arm, arm),
        (W - inset, inset, -arm, arm),
        (inset, H - inset, arm, -arm),
        (W - inset, H - inset, -arm, -arm),
    ):
        c.new_path()
        c.move_to(x + dx, y)
        c.line_to(x, y)
        c.line_to(x, y + dy)
        L.stroke(col, lw)


def _scroll_caps(L, col):
    """Tiny vertical scroll-rod end ticks flanking the seconds bar."""
    sx, sy, sw, sh = CLOCK["seconds"]
    for x in (sx - 2.5, sx + sw + 2.5):
        L.c.move_to(x, sy - 0.5)
        L.c.line_to(x, sy + sh + 0.5)
        L.stroke(col, 1.1)


def _night_blossom(L, cx, cy, r, rot=0.0):
    """Five-petal sakura silhouette for night mode without bright highlights."""
    for k in range(5):
        a = rot + k * 2 * math.pi / 5
        _petal(L, cx + math.cos(a) * (r * 0.54), cy + math.sin(a) * (r * 0.54),
               r * 0.54, a - math.pi / 2, NIGHT_BLOSSOM, 1.0)
    L.c.new_path()
    L.c.arc(cx, cy, max(0.7, r * 0.24), 0, 2 * math.pi)
    L.fill(NIGHT_GOLD)


def _night_hanko(L, x, y, size=7):
    """Hushed crimson seal for night mode using dark ink-paper inner dots."""
    L.rrect(x + 0.5, y + 0.5, size - 1, size - 1, 1.4)
    L.fill(NIGHT_CRIMSON)
    cx, cy = x + size / 2, y + size / 2
    r = size * 0.24
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        L.c.new_path()
        L.c.arc(cx + math.cos(a) * r, cy + math.sin(a) * r, size * 0.11, 0, 2 * math.pi)
        L.fill(NIGHT_BG)


def _diamond(L, cx, cy, r, col):
    L.poly([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)])
    L.fill(col)


# ---------------------------------------------------------------- clock interface

def clock_background(mode):
    if mode == "night":
        L = Layer(W, H)
        L.c.rectangle(0, 0, W, H)
        L.fill(NIGHT_BG)
        _corners(L, NIGHT_FRAME, inset=4.5, arm=4.0, lw=0.9)

        # Quiet cherry twig silhouette leading toward the swaying petal
        _branch(L, [(76, -1), (94, 7), (112, 9), (127, 8)], [1.8, 1.3, 0.9], NIGHT_BRANCH)
        _branch(L, [(96, 7), (105, 3)], [0.9], NIGHT_BRANCH)
        for bx, by, br, brot in ((93, 7, 3.1, 0.4), (110, 9, 3.3, 1.2), (123, 8, 2.8, 0.8)):
            _night_blossom(L, bx, by, br, brot)

        # Three quiet stars in the upper-left sky
        for sx, sy, col in ((36, 8, NIGHT_MOON), (52, 13, NIGHT_GOLD), (66, 7, NIGHT_MOON)):
            L.c.rectangle(sx, sy, 1, 1)
            L.fill(col)

        # Thin flat rule separating time and date, plus scroll ticks and hushed seal
        L.c.move_to(34, 63.5)
        L.c.line_to(126, 63.5)
        L.stroke(NIGHT_GOLD, 0.8)
        _diamond(L, 80, 63.5, 1.3, NIGHT_GOLD)
        _scroll_caps(L, NIGHT_GOLD)
        _night_hanko(L, 145, 83, size=7)
        img = L.img()

        # Pale crescent moon in upper-left sky, cleanly above the digits
        M = Layer(W, H)
        M.c.arc(16, 11, 5.2, 0, 2 * math.pi)
        M.fill(NIGHT_MOON)
        M.c.set_operator(cairo.OPERATOR_CLEAR)
        M.c.arc(19.0, 9.2, 4.6, 0, 2 * math.pi)
        M.c.fill()
        return over(img, M.img())

    # Day mode: warm cream washi paper with brightened centre for crisp ink contrast
    img = _washi_base(W, H, seed=41)
    Glow = Layer(W, H)
    Glow.c.rectangle(0, 0, W, H)
    Glow.c.set_source(Glow.radgrad(80, 44, 8, 86, [
        (0.0, hexc("fffaf2", 0.48)),
        (0.7, hexc("fbf4e8", 0.18)),
        (1.0, PAPER0[:3] + (0.0,)),
    ]))
    Glow.c.fill()
    img = over(img, Glow.img())

    L = Layer(W, H)
    L.rrect(2.5, 2.5, W - 5, H - 5, 2)
    L.stroke(WASH, 0.8)
    _corners(L, SUMI_MID[:3] + (0.65,), inset=4.5, arm=4.5, lw=0.9)

    # Overhanging cherry branch along the upper margin and left edge, clear of all digits
    _branch(L, [(-2, 8), (18, 9), (42, 7), (68, 10), (95, 8), (118, 11), (128, 9)],
            [2.5, 2.0, 1.6, 1.3, 1.0, 0.8], SUMI)
    _branch(L, [(30, 8), (40, 3), (50, 2)], [1.1, 0.7], SUMI)
    _branch(L, [(10, 8.5), (7, 16), (6, 24)], [1.2, 0.8], SUMI)
    for bx, by, br, brot, bcol in (
        (8, 14, 3.3, 0.5, SAKURA_HI),
        (19, 8, 4.0, 0.2, SAKURA),
        (37, 5, 3.5, 1.1, SAKURA_HI),
        (59, 9, 3.8, 0.6, SAKURA_HI),
        (83, 8, 3.7, 1.6, SAKURA),
        (106, 9, 3.5, 0.4, SAKURA_HI),
        (122, 10, 3.1, 1.2, SAKURA),
    ):
        _blossom(L, bx, by, br, brot, bcol, CRIMSON)
    for bx, by in ((6, 24), (49, 2.5), (94, 6), (128, 8.5)):
        L.c.new_path()
        L.c.arc(bx, by, 1.2, 0, 2 * math.pi)
        L.fill(CRIMSON)

    # Delicate ink-and-gold hairline separating time and date
    L.c.move_to(24, 63.5)
    L.c.line_to(136, 63.5)
    L.c.set_source(L.lingrad(24, 0, 136, 0, [
        (0.0, GOLD[:3] + (0.0,)),
        (0.2, GOLD[:3] + (0.65,)),
        (0.5, SUMI_MID[:3] + (0.55,)),
        (0.8, GOLD[:3] + (0.65,)),
        (1.0, GOLD[:3] + (0.0,)),
    ]))
    L.c.set_line_width(0.8)
    L.c.stroke()
    _diamond(L, 80, 63.5, 1.3, GOLD)

    _scroll_caps(L, GOLD)
    _hanko_seal(L, 145, 83, size=7, col=CRIMSON)
    return over(img, L.img())


def clock_digit(ch, mode):
    w, h = CLOCK["digit_size"]
    L = Layer(w, h)
    if ch == "-":
        col = SUMI_MID if mode == "day" else NIGHT_DASH
        L.rrect(6, h / 2 - 1.8, w - 12, 3.6, 1.8)
        L.fill(col)
        return L.img()
    size, by = _digit_metrics()
    col = SUMI if mode == "day" else NIGHT_INK
    L.text(ch, w / 2, by, size, col, FONT, bold=True, align="center")
    return L.img()


def clock_colon(on, mode):
    w, h = CLOCK["colon_size"]
    L = Layer(w, h)
    if mode == "day":
        col = CRIMSON if on else CRIMSON[:3] + (0.28,)
    else:
        col = NIGHT_ROSE if on else NIGHT_DIM
    r = 2.6 if on else 2.1
    for cy in (h / 2 - 6.5, h / 2 + 6.5):
        _diamond(L, w / 2, cy, r, col)
    return L.img()


def _render_date_text(text, col):
    h = CLOCK["date"]["h"]
    size, by = _date_metrics()
    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(text, size, FONT, True)
    w = math.ceil(tw) + 6
    L = Layer(w, h)
    L.text(text, 3 - xb, by, size, col, FONT, bold=True)
    return L.img()


def clock_word(text, mode):
    return _render_date_text(text, SUMI if mode == "day" else NIGHT_INK)


def clock_message(text, mode):
    return _render_date_text(text, CRIMSON if mode == "day" else NIGHT_ROSE)


def clock_seconds(full, mode):
    _, _, w, h = CLOCK["seconds"]
    L = Layer(w, h)
    if mode == "day":
        if full:
            L.rrect(0, 0, w, h, h / 2)
            L.fill(CRIMSON)
            L.rrect(1, 0.8, w - 2, 1.2, 0.6)
            L.fill(SAKURA)
        else:
            L.rrect(0, 1.0, w, 2.0, 1.0)
            L.fill(WASH)
            for frac in (0.25, 0.5, 0.75):
                tx = round(w * frac) + 0.5
                L.c.move_to(tx, 0.5)
                L.c.line_to(tx, h - 0.5)
                L.stroke(SUMI_MID, 0.8)
    else:
        if full:
            L.rrect(0, 0, w, h, h / 2)
            L.fill(NIGHT_ROSE)
            L.rrect(1, 0.8, w - 2, 1.2, 0.6)
            L.fill(NIGHT_INK)
        else:
            L.rrect(0, 1.0, w, 2.0, 1.0)
            L.fill(NIGHT_DIM)
            for frac in (0.25, 0.5, 0.75):
                tx = round(w * frac) + 0.5
                L.c.move_to(tx, 0.5)
                L.c.line_to(tx, h - 0.5)
                L.stroke(NIGHT_GOLD, 0.8)
    return L.img()


def clock_ornament(i, mode):
    w, h = CLOCK["ornament"]["size"]
    frames = CLOCK["ornament"]["frames"]
    phase = 2 * math.pi * (i % frames) / frames
    px = w / 2 + 3.2 * math.sin(phase)
    py = h / 2 + 1.1 * math.cos(2 * phase)
    angle = -0.45 * math.sin(phase) + 0.15

    L = Layer(w, h)
    if mode == "day":
        body, vein = mix(SAKURA, SAKURA_HI, 0.25), CRIMSON[:3] + (0.70,)
    else:
        body, vein = NIGHT_INK, NIGHT_BG[:3] + (0.60,)
    # One solid petal with a short vein from its base: readable at this size, unlike a pale core
    _petal(L, px, py, 5.6, angle, body, 1.0)
    L.c.new_path()
    L.c.move_to(px + 4.6 * math.sin(angle), py - 4.6 * math.cos(angle))
    L.c.line_to(px + 0.6 * math.sin(angle), py - 0.6 * math.cos(angle))
    L.stroke(vein, 1.2)
    return L.img()
