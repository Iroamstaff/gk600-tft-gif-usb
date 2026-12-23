"""Clock screen of the « Grimoire » style: illuminated fine-gold numerals on an ink night sky."""
import math

import cairocffi as cairo
from PIL import ImageFilter

from draw import Layer, W, H, glow, mix, over, stars
from grimoire import (
    AMBER, FONT, GOLD, GOLD_D, GOLD_L, INK, LAV, MANA, MOON, NIGHT, NIGHT2, cairo_clear,
)

# Day gilded accents derived from the Grimoire palette
DAY_GOLD_BOT = mix(GOLD, AMBER, 0.28)
DAY_MOON = mix(GOLD_L, MOON, 0.35)
DAY_COLON_CORE = mix(MOON, MANA, 0.25)

# Night palette: aged antique gold on near-black ink (every RGB channel <= 116)
BLACK = (0.0, 0.0, 0.0, 1.0)
N_SKY, N_GROUND = mix(BLACK, INK, 0.22), mix(BLACK, INK, 0.14)
N_RULE, N_STAR, N_MOON = mix(BLACK, GOLD_D, 0.42), mix(BLACK, GOLD, 0.30), mix(BLACK, GOLD, 0.44)
N_GOLD_CORE, N_GOLD_RIM = mix(BLACK, GOLD, 0.49), mix(BLACK, GOLD_D, 0.72)
N_GOLD_DIM, N_DATE = mix(BLACK, GOLD_D, 0.34), mix(BLACK, GOLD_L, 0.44)
N_BAR_EMPTY, N_FLOWER_LO = mix(BLACK, GOLD_D, 0.26), mix(BLACK, GOLD_D, 0.46)

HORIZON_Y, DIVIDER_Y = 64, 63.5
DIGIT_FONT_SIZE, WORD_FONT_SIZE, MSG_FONT_SIZE, DATE_BASELINE = 39, 10.0, 9.5, 11

CLOCK = {
    "digit_size": (31, 40),
    "digits": ((10, 20), (42, 20), (87, 20), (119, 20)),
    "colon_size": (12, 40),
    "colon": (74, 20),
    "date": {"cx": 80, "y": 66, "h": 16, "gap": 2},
    "seconds": (22, 85, 116, 5),
    "ornament": {"pos": (139, 4), "size": (14, 14), "frames": 6, "ms": 240},
}


def _diamond(L, cx, cy, rx, ry=None):
    ry = rx if ry is None else ry
    L.poly([(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)])


def _crescent(L, cx, cy, r, col, dx, dy, cut_r):
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(col)
    c.save()
    c.set_operator(cairo_clear())
    c.new_path()
    c.arc(cx + dx, cy + dy, cut_r, 0, 2 * math.pi)
    c.fill()
    c.restore()


def _blossom(L, cx, cy, r, pet_col, heart_col, heart_r, rot, pr_ratio=0.58):
    for k in range(5):
        a = rot + k * 2.0 * math.pi / 5.0
        L.c.new_path()
        L.c.arc(cx + math.cos(a) * r, cy + math.sin(a) * r, r * pr_ratio, 0, 2 * math.pi)
        L.fill(pet_col)
    L.c.new_path()
    L.c.arc(cx, cy, heart_r, 0, 2 * math.pi)
    L.fill(heart_col)


def _day_background():
    """Deep ink sky, soft upper aurora, crescent moon and gilded horizon divider."""
    L = Layer(W, H)
    sky = L.lingrad(0, 0, 0, HORIZON_Y, [(0.0, INK), (0.55, NIGHT), (1.0, mix(NIGHT, NIGHT2, 0.45))])
    L.c.rectangle(0, 0, W, HORIZON_Y)
    L.c.set_source(sky)
    L.c.fill()
    L.c.rectangle(0, HORIZON_Y, W, H - HORIZON_Y)
    L.c.set_source(L.lingrad(0, HORIZON_Y, 0, H, [(0.0, NIGHT), (1.0, INK)]))
    L.c.fill()
    img = L.img()

    # Soft mana-lavender aurora confined strictly to the upper sky above the numerals
    au = Layer(W, H)
    au.c.move_to(28, 10)
    au.c.curve_to(62, 5, 96, 13, 132, 8)
    au.c.set_source(au.lingrad(28, 0, 132, 0, [
        (0.0, MANA[:3] + (0.0,)), (0.35, MANA[:3] + (0.19,)),
        (0.70, LAV[:3] + (0.17,)), (1.0, LAV[:3] + (0.0,)),
    ]))
    au.c.set_line_width(4.0)
    au.c.stroke()
    au_img = au.img().filter(ImageFilter.GaussianBlur(1.8))
    a_ch = au_img.getchannel("A")
    a_ch.paste(0, (0, 19, W, H))
    au_img.putalpha(a_ch)
    img.alpha_composite(au_img)

    # Sparse stars strictly in the upper margin, clear of moon, digits and ornament
    img.alpha_composite(stars(W, 17, 9, seed=13, col=(215, 224, 255), big=0.0, area=(30, 5, 130, 16)))

    # Crescent moon on the upper-left balancing the breathing flower on the right
    moon = Layer(W, H)
    _crescent(moon, 15.5, 10.5, 4.4, DAY_MOON, 2.1, -1.1, 3.9)
    img.alpha_composite(glow(moon.img(), 1.4, 0.65))

    # Fine illuminated gold rule with central diamond separating hour and date
    ru = Layer(W, H)
    ru.c.move_to(14, DIVIDER_Y)
    ru.c.line_to(146, DIVIDER_Y)
    ru.c.set_source(ru.lingrad(14, 0, 146, 0, [
        (0.0, GOLD[:3] + (0.0,)), (0.15, GOLD[:3] + (0.55,)),
        (0.50, GOLD_L[:3] + (0.85,)), (0.85, GOLD[:3] + (0.55,)), (1.0, GOLD[:3] + (0.0,)),
    ]))
    ru.c.set_line_width(1.0)
    ru.c.stroke()
    _diamond(ru, 80.0, DIVIDER_Y, 2.3, 1.8)
    ru.fill(GOLD_L)
    for dx in (-9.0, 9.0):
        _diamond(ru, 80.0 + dx, DIVIDER_Y, 1.0)
        ru.fill(GOLD[:3] + (0.75,))
    img.alpha_composite(glow(ru.img(), 0.9, 0.45))
    return img


def _night_background():
    """Minimal flat dark-room backdrop with thin moon, three stars and aged-gold rule."""
    L = Layer(W, H)
    L.c.rectangle(0, 0, W, HORIZON_Y)
    L.fill(N_SKY)
    L.c.rectangle(0, HORIZON_Y, W, H - HORIZON_Y)
    L.fill(N_GROUND)
    for sx, sy in ((46, 9), (80, 11), (114, 8)):
        L.c.rectangle(sx, sy, 1, 1)
        L.fill(N_STAR)
    L.c.move_to(16, DIVIDER_Y)
    L.c.line_to(144, DIVIDER_Y)
    L.stroke(N_RULE, 1.0)
    _diamond(L, 80.0, DIVIDER_Y, 2.0, 1.5)
    L.fill(N_RULE)
    moon = Layer(W, H)
    _crescent(moon, 15.5, 10.5, 4.3, N_MOON, 1.7, -0.9, 4.0)
    return over(L.img(), moon.img())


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
        cy = h / 2.0
        L.rrect(8.5, cy - 1.5, w - 17.0, 3.0, 1.5)
        L.fill(N_GOLD_DIM if mode == "night" else GOLD_D, keep=True)
        L.stroke(N_GOLD_RIM if mode == "night" else GOLD, 0.85)
        _diamond(L, w / 2.0, cy, 2.3 if mode == "night" else 2.4)
        L.fill(N_GOLD_RIM if mode == "night" else GOLD_L)
        return L.img() if mode == "night" else glow(L.img(), 0.8, 0.40)

    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(ch, DIGIT_FONT_SIZE, FONT, True)
    _, ref_yb, _, ref_th, _, _ = probe.text_box("8", DIGIT_FONT_SIZE, FONT, True)
    x = round((w - tw) / 2.0 - xb)
    y = round((h - ref_th) / 2.0 - ref_yb)

    if mode == "night":
        L = Layer(w, h)
        _digit_path(L, ch, x, y)
        L.fill(N_GOLD_CORE, keep=True)
        L.stroke(N_GOLD_RIM, 0.8)
        return L.img()

    # Day mode: warm tight halo beneath chased fine-gold serif numerals
    halo, ink = Layer(w, h), Layer(w, h)
    _digit_path(halo, ch, x, y)
    halo.fill(GOLD, keep=True)
    halo.stroke(AMBER, 0.9)
    _digit_path(ink, ch, x, y)
    top_y = y + ref_yb
    ink.c.set_source(
        ink.lingrad(0, top_y, 0, top_y + ref_th, [(0.0, GOLD_L), (0.55, GOLD), (1.0, DAY_GOLD_BOT)])
    )
    ink.c.fill_preserve()
    ink.stroke(GOLD_L[:3] + (0.80,), 0.7)
    return over(glow(halo.img(), 0.9, 0.45), ink.img())


def clock_colon(on, mode):
    w, h = CLOCK["colon_size"]
    cx, ys = w / 2.0, (h / 2.0 - 6.5, h / 2.0 + 6.5)

    if mode == "night":
        L = Layer(w, h)
        for cy in ys:
            _diamond(L, cx, cy, 2.6 if on else 2.0)
            if on:
                L.fill(N_GOLD_CORE, keep=True)
                L.stroke(N_GOLD_RIM, 0.7)
            else:
                L.stroke(N_GOLD_DIM, 0.9)
        return L.img()

    if not on:
        L = Layer(w, h)
        for cy in ys:
            _diamond(L, cx, cy, 2.2)
            L.fill(INK[:3] + (0.65,), keep=True)
            L.stroke(GOLD_D, 1.0)
        return L.img()

    halo, gem = Layer(w, h), Layer(w, h)
    for cy in ys:
        _diamond(halo, cx, cy, 2.8)
        halo.fill(MANA)
        _diamond(gem, cx, cy, 2.6)
        gem.fill(MANA, keep=True)
        gem.stroke(GOLD_L, 0.8)
        _diamond(gem, cx, cy, 1.2)
        gem.fill(DAY_COLON_CORE)
    return over(glow(halo.img(), 1.0, 0.55), gem.img())


def _word(text, mode, size):
    h = CLOCK["date"]["h"]
    xb, _, tw, _, _, _ = Layer(4, 4).text_box(text, size, FONT, True)
    x = math.ceil(2.0 - xb)
    w = math.ceil(x + xb + tw) + 2
    L = Layer(w, h)
    L.text(text, x, DATE_BASELINE, size, N_DATE if mode == "night" else MOON, FONT, bold=True)
    return L.img()


def clock_word(text, mode):
    return _word(text, mode, WORD_FONT_SIZE)


def clock_message(text, mode):
    return _word(text, mode, MSG_FONT_SIZE)


def clock_seconds(full, mode):
    _, _, w, h = CLOCK["seconds"]
    cy, quarters = h / 2.0, (0.25, 0.5, 0.75)
    L = Layer(w, h)

    if not full:
        L.c.move_to(1.5, cy)
        L.c.line_to(w - 1.5, cy)
        L.stroke(N_BAR_EMPTY if mode == "night" else GOLD_D, 1.0)
        for q in quarters:
            _diamond(L, round(w * q), cy, 1.0 if mode == "night" else 1.5)
            L.fill(N_GOLD_DIM if mode == "night" else GOLD_D)
        if mode == "day":
            for tx in (1.5, w - 1.5):
                _diamond(L, tx, cy, 1.3)
                L.fill(GOLD_D)
        return L.img()

    if mode == "night":
        L.rrect(0.5, cy - 1.0, w - 1.0, 2.0, 1.0)
        L.fill(N_GOLD_CORE)
        for q in quarters:
            _diamond(L, round(w * q), cy, 1.6)
            L.fill(N_GOLD_CORE)
        return L.img()

    # Illuminated thread of fine gold with glowing quarter-minute diamonds
    L.rrect(0.0, 0.5, w, h - 1.0, (h - 1.0) / 2.0)
    L.c.set_source(L.lingrad(0, 0, w, 0, [(0.0, GOLD[:3] + (0.30,)), (1.0, GOLD_L[:3] + (0.38,))]))
    L.c.fill()
    L.rrect(0.5, cy - 1.0, w - 1.0, 2.0, 1.0)
    L.c.set_source(L.lingrad(0, 0, w, 0, [(0.0, GOLD), (0.65, GOLD_L), (1.0, MOON)]))
    L.c.fill()
    L.rrect(1.5, cy - 0.5, w - 3.0, 1.0, 0.5)
    L.fill(MOON[:3] + (0.65,))
    for q in quarters:
        tx = round(w * q)
        _diamond(L, tx, cy, 2.0)
        L.fill(GOLD_L)
        _diamond(L, tx, cy, 1.0)
        L.fill(MOON)
    return L.img()


def clock_ornament(i, mode):
    w, h = CLOCK["ornament"]["size"]
    cx, cy = w / 2.0, h / 2.0
    t = 0.5 - 0.5 * math.cos(i * 2.0 * math.pi / CLOCK["ornament"]["frames"])

    L = Layer(w, h)
    if mode == "night":
        _blossom(L, cx, cy, 2.0 + 0.45 * t, mix(N_FLOWER_LO, N_GOLD_CORE, t),
                 N_GOLD_CORE, 1.1 + 0.25 * t, -math.pi / 2.0, 0.56)
        return L.img()

    # Breathing 5-petal luminous meadow flower (Grimoire signature motif)
    pet_col = mix(LAV, MANA, 0.35 + 0.65 * t)[:3] + (0.82 + 0.14 * t,)
    heart_col = mix(GOLD_L, MOON, 0.35 + 0.50 * t)
    _blossom(L, cx, cy, 2.1 + 0.60 * t, pet_col, heart_col, 1.2 + 0.35 * t, -math.pi / 2.0 + 0.12 * t)
    return glow(L.img(), 0.85, 0.45 + 0.40 * t)
