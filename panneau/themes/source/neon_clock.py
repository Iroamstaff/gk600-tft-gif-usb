"""Clock screen of the « Néon » style: glowing cyan/magenta neon tubes over a calm synthwave horizon."""
import math

import cairocffi as cairo
from PIL import Image

from draw import Layer, W, H, glow, hexc, mix, over, stars
from glyphs import sparkle_pts
from neon import (
    BG0,
    BG1,
    CYAN,
    DIM,
    DIMG,
    FONT,
    MAG,
    ORA,
    VIO,
    WHITE,
    background as neon_background,
)

# Day neon tube tones derived from the Néon palette
DAY_CORE = mix(WHITE, CYAN, 0.12)
DAY_COLON_CORE = mix(WHITE, MAG, 0.25)

# Night palette: deep unlit/ember magenta derived from MAG, BG0 and BG1 (every RGB channel <= 121)
BLACK = (0.0, 0.0, 0.0, 1.0)
N_BG = mix(BLACK, BG0, 0.35)
N_GROUND = mix(BLACK, BG1, 0.20)
N_HORIZON = mix(BLACK, MAG, 0.24)
N_STAR_BG = mix(BLACK, MAG, 0.14)
N_STAR_LO = mix(BLACK, MAG, 0.26)
N_DIM = mix(BLACK, MAG, 0.18)
N_DIM_EDGE = mix(BLACK, MAG, 0.28)
N_BAR_EMPTY = mix(BLACK, MAG, 0.12)
N_MAG_RIM = mix(BLACK, mix(MAG, WHITE, 0.15), 0.45)
N_MAG_CORE = mix(BLACK, mix(MAG, WHITE, 0.34), 0.48)
N_DATE = mix(BLACK, mix(MAG, WHITE, 0.38), 0.47)

HORIZON_Y = 64
DIGIT_FONT_SIZE = 40
WORD_FONT_SIZE = 10.0
MSG_FONT_SIZE = 9.5
DATE_BASELINE = 11

CLOCK = {
    "digit_size": (31, 40),
    "digits": ((10, 20), (42, 20), (87, 20), (119, 20)),
    "colon_size": (10, 40),
    "colon": (75, 20),
    "date": {"cx": 80, "y": 66, "h": 16, "gap": 1},
    "seconds": (22, 85, 116, 4),
    "ornament": {"pos": (139, 5), "size": (13, 13), "frames": 6, "ms": 220},
}


def _day_background():
    """Synthwave twilight sky with a low muted sliced sun, dark ridges and subtle perspective grid."""
    img = neon_background(grid=False)

    # Sparse stars above the digits only, clear of the animated star
    img.alpha_composite(stars(W, 20, 11, seed=19, col=(215, 210, 255), big=0.0, area=(4, 4, 134, 18)))

    # Low muted synthwave sun behind the horizon, sliced by horizontal scan bands
    sun = Layer(W, H)
    sc = sun.c
    sc.save()
    sc.rectangle(0, 0, W, HORIZON_Y)
    sc.clip()
    sc.arc(80, HORIZON_Y, 20, 0, 2 * math.pi)
    sc.set_source(
        sun.lingrad(
            0,
            HORIZON_Y - 20,
            0,
            HORIZON_Y,
            [
                (0.0, mix(ORA, MAG, 0.35)[:3] + (0.34,)),
                (0.5, mix(ORA, MAG, 0.65)[:3] + (0.34,)),
                (1.0, MAG[:3] + (0.34,)),
            ],
        )
    )
    sc.fill()
    sc.set_operator(cairo.OPERATOR_CLEAR)
    for sy, sh in ((53.0, 1.0), (56.0, 1.3), (59.0, 1.6), (61.5, 1.8)):
        sc.rectangle(58, sy, 44, sh)
        sc.fill()
    sc.restore()
    img.alpha_composite(sun.img())

    # Dark mountain silhouettes hugging the horizon to frame the sun and protect digit contrast
    mt = Layer(W, H)
    left_ridge = [(0, 58), (16, 53), (30, 57), (46, 52), (62, 60), (72, HORIZON_Y)]
    right_ridge = [(88, HORIZON_Y), (98, 59), (114, 52), (132, 57), (146, 53), (160, 58)]
    mt.poly([(0, HORIZON_Y)] + left_ridge)
    mt.fill(BG0[:3] + (0.92,))
    mt.poly(right_ridge + [(160, HORIZON_Y)])
    mt.fill(BG0[:3] + (0.92,))
    for ridge in (left_ridge, right_ridge):
        mt.c.new_path()
        mt.poly(ridge, close=False)
        mt.stroke(VIO[:3] + (0.28,), 0.8)
    img.alpha_composite(mt.img())

    # Lower perspective grid kept dim so the date line stays crisp and high-contrast
    gr = Layer(W, H)
    gc = gr.c
    gc.rectangle(0, HORIZON_Y, W, H - HORIZON_Y)
    gc.set_source(
        gr.lingrad(
            0,
            HORIZON_Y,
            0,
            H,
            [(0.0, hexc("120726", 0.55)), (1.0, BG0[:3] + (0.45,))],
        )
    )
    gc.fill()
    gc.set_line_width(1.0)
    for k in range(-9, 10):
        gc.move_to(80 + k * 4, HORIZON_Y)
        gc.line_to(80 + k * 26, H + 2)
    for y in (68.5, 74.5, 82.5, 92.5):
        gc.move_to(0, y)
        gc.line_to(W, y)
    gc.set_source_rgba(*MAG[:3], 0.11)
    gc.stroke()

    # Crisp magenta horizon line with a soft subtle bloom
    gc.move_to(0, HORIZON_Y + 0.5)
    gc.line_to(W, HORIZON_Y + 0.5)
    gc.set_source_rgba(*MAG[:3], 0.14)
    gc.set_line_width(3.0)
    gc.stroke()
    gc.move_to(0, HORIZON_Y + 0.5)
    gc.line_to(W, HORIZON_Y + 0.5)
    gc.set_source_rgba(*MAG[:3], 0.50)
    gc.set_line_width(1.0)
    gc.stroke()
    img.alpha_composite(gr.img())
    return img


def _night_background():
    """Minimal flat dark-room backdrop (<= 5 colours) with the horizon line alone."""
    L = Layer(W, H)
    c = L.c
    c.rectangle(0, 0, W, HORIZON_Y)
    L.fill(N_BG)
    c.rectangle(0, HORIZON_Y, W, H - HORIZON_Y)
    L.fill(N_GROUND)

    # A few quiet pixel stars in the upper sky, clear of the ornament and digits
    for sx, sy in ((18, 10), (49, 8), (82, 11), (112, 9)):
        c.rectangle(sx, sy, 1, 1)
        L.fill(N_STAR_BG)

    # Single horizon line in muted deep magenta
    c.move_to(0, HORIZON_Y + 0.5)
    c.line_to(W, HORIZON_Y + 0.5)
    L.stroke(N_HORIZON, 1.0)
    return L.img()


def clock_background(mode):
    return _night_background() if mode == "night" else _day_background()


def _digit_path(L, ch, x, y):
    c = L.c
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(DIGIT_FONT_SIZE)
    c.new_path()
    c.move_to(x, y)
    c.text_path(ch)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)


def clock_digit(ch, mode):
    w, h = CLOCK["digit_size"]
    if ch == "-":
        L = Layer(w, h)
        L.rrect(8, h / 2 - 2, w - 16, 4, 2)
        if mode == "night":
            L.fill(N_DIM, keep=True)
            L.stroke(N_DIM_EDGE, 1.0)
            return L.img()
        L.fill(DIM, keep=True)
        L.stroke(DIMG, 1.2)
        return glow(L.img(), 0.8, 0.45)

    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(ch, DIGIT_FONT_SIZE, FONT, True)
    _, ref_yb, _, ref_th, _, _ = probe.text_box("8", DIGIT_FONT_SIZE, FONT, True)
    x = round((w - tw) / 2 - xb)
    y = round((h - ref_th) / 2 - ref_yb)

    if mode == "night":
        L = Layer(w, h)
        _digit_path(L, ch, x, y)
        L.fill(N_MAG_CORE, keep=True)
        L.stroke(N_MAG_RIM, 1.4)
        return L.img()

    # Day mode: tight cyan halo under a white-hot core wrapped in a cyan neon glass rim
    halo = Layer(w, h)
    _digit_path(halo, ch, x, y)
    halo.fill(CYAN, keep=True)
    halo.stroke(CYAN, 1.4)

    tube = Layer(w, h)
    _digit_path(tube, ch, x, y)
    tube.fill(DAY_CORE, keep=True)
    tube.stroke(CYAN, 1.4)

    return over(glow(halo.img(), 1.1, 0.55), tube.img())


def clock_colon(on, mode):
    w, h = CLOCK["colon_size"]
    cx = w / 2
    ys = (h / 2 - 6, h / 2 + 6)

    if mode == "night":
        L = Layer(w, h)
        for cy in ys:
            L.c.new_path()
            L.c.arc(cx, cy, 2.1 if on else 1.8, 0, 2 * math.pi)
            if on:
                L.fill(N_MAG_CORE, keep=True)
                L.stroke(N_MAG_RIM, 1.0)
            else:
                L.fill(N_DIM)
        return L.img()

    if not on:
        L = Layer(w, h)
        for cy in ys:
            L.c.new_path()
            L.c.arc(cx, cy, 1.9, 0, 2 * math.pi)
            L.fill(DIM[:3] + (0.60,), keep=True)
            L.stroke(DIMG, 0.9)
        return L.img()

    halo = Layer(w, h)
    tube = Layer(w, h)
    for cy in ys:
        halo.c.new_path()
        halo.c.arc(cx, cy, 2.3, 0, 2 * math.pi)
        halo.fill(MAG)
        tube.c.new_path()
        tube.c.arc(cx, cy, 2.1, 0, 2 * math.pi)
        tube.fill(DAY_COLON_CORE, keep=True)
        tube.stroke(MAG, 1.1)
    return over(glow(halo.img(), 1.0, 0.55), tube.img())


def _word(text, mode, size):
    h = CLOCK["date"]["h"]
    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(text, size, FONT, True)
    x = math.ceil(2.0 - xb)
    w = math.ceil(x + xb + tw) + 2
    L = Layer(w, h)
    col = N_DATE if mode == "night" else WHITE
    L.text(text, x, DATE_BASELINE, size, col, FONT, bold=True)
    return L.img() if mode == "night" else glow(L.img(), 0.6, 0.35)


def clock_word(text, mode):
    return _word(text, mode, WORD_FONT_SIZE)


def clock_message(text, mode):
    return _word(text, mode, MSG_FONT_SIZE)


def clock_seconds(full, mode):
    _, _, w, h = CLOCK["seconds"]
    L = Layer(w, h)

    if mode == "night":
        if full:
            L.rrect(0.5, 1.0, w - 1.0, 2.0, 1.0)
            L.fill(N_MAG_CORE)
        else:
            L.rrect(0.5, 1.5, w - 1.0, 1.0, 0.5)
            L.fill(N_BAR_EMPTY)
        return L.img()

    if not full:
        L.rrect(0.5, 1.0, w - 1.0, 2.0, 1.0)
        L.fill(DIM)
        for frac in (0.25, 0.5, 0.75):
            tx = round(w * frac) + 0.5
            L.c.move_to(tx, 0.5)
            L.c.line_to(tx, h - 0.5)
            L.stroke(DIMG, 1.0)
        return L.img()

    # Soft outer glow strip + solid cyan-to-magenta neon bar + bright inner core
    L.rrect(0.0, 0.0, w, h, h / 2)
    L.c.set_source(
        L.lingrad(
            0,
            0,
            w,
            0,
            [
                (0.0, CYAN[:3] + (0.38,)),
                (0.5, VIO[:3] + (0.38,)),
                (1.0, MAG[:3] + (0.38,)),
            ],
        )
    )
    L.c.fill()

    L.rrect(0.5, 1.0, w - 1.0, 2.0, 1.0)
    L.c.set_source(L.lingrad(0, 0, w, 0, [(0.0, CYAN), (0.55, VIO), (1.0, MAG)]))
    L.c.fill()

    L.rrect(1.5, 1.5, w - 3.0, 1.0, 0.5)
    L.fill(WHITE[:3] + (0.65,))
    return L.img()


def clock_ornament(i, mode):
    w, h = CLOCK["ornament"]["size"]
    frames = CLOCK["ornament"]["frames"]
    cx, cy = w / 2, h / 2
    t = 0.5 - 0.5 * math.cos(i * 2.0 * math.pi / frames)

    L = Layer(w, h)
    if mode == "night":
        col = mix(N_STAR_LO, N_MAG_CORE, t)
        L.poly(sparkle_pts(cx, cy, 2.5 + 1.3 * t, 0.75 + 0.20 * t))
        L.fill(col)
        return L.img()

    # Subtle magenta diagonal cross behind a breathing cyan-white synthwave star
    d = 1.6 + 0.8 * t
    L.c.move_to(cx - d, cy - d)
    L.c.line_to(cx + d, cy + d)
    L.c.move_to(cx - d, cy + d)
    L.c.line_to(cx + d, cy - d)
    L.stroke(MAG[:3] + (0.45 + 0.35 * t,), 0.8)

    star_col = mix(CYAN, WHITE, 0.35 + 0.45 * t)
    L.poly(sparkle_pts(cx, cy, 3.0 + 1.8 * t, 0.85 + 0.35 * t))
    L.fill(star_col)

    L.c.new_path()
    L.c.arc(cx, cy, 0.9, 0, 2 * math.pi)
    L.fill(WHITE)
    return glow(L.img(), 0.85, 0.50 + 0.35 * t)
