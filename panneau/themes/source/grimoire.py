"""Style 2, « Grimoire » : nuit étoilée, or fin, lueurs bleu mana et lavande.

Ambiance de conte (ciel de lune, champ de fleurs lumineuses, tour de mage au loin), entièrement
dessinée ici : aucune image reprise d'ailleurs.
"""
import math
import random

from PIL import ImageFilter

import glyphs as gl
from draw import Layer, hexc, mix, glow, over, stars, W, H
from labels import LABELS, effect_labels

GOLD, GOLD_L, GOLD_D = hexc("e9c46a"), hexc("f8e3a3"), hexc("6d5a2f")
MANA, LAV, ROSE, EMER = hexc("63c9ff"), hexc("b49cff"), hexc("ff7f9e"), hexc("5fe3a1")
AMBER, MOON = hexc("ffb84d"), hexc("eef1ff")
NIGHT, NIGHT2, INK = hexc("0a1130"), hexc("1a2452"), hexc("070b20")
GLYPH_OFF = hexc("5d4d2b")
FONT = "Lora"
NAME = "Grimoire"
ORA = AMBER          # used by the preview for the 'Effets' medallion
ROSE_ = ROSE


# ---------------------------------------------------------------- backgrounds

def background(seed=7):
    L = Layer(W, H)
    L.c.rectangle(0, 0, W, H)
    L.c.set_source(L.lingrad(0, 0, 0, H, [(0, NIGHT), (1, NIGHT2)]))
    L.c.fill()
    img = L.img()
    img.alpha_composite(stars(W, H, 34, seed, (200, 210, 255), big=0.06))
    return img


GROUND0, GROUND1 = hexc("0d1232"), hexc("090d26")


def _flower(L, x, y, r, col, petals=5, rot=0.0):
    """A tiny glowing flower: petals around a bright heart."""
    for k in range(petals):
        a = rot + k * 2 * math.pi / petals
        L.c.new_path()
        L.c.arc(x + math.cos(a) * r, y + math.sin(a) * r, r * 0.62, 0, 2 * math.pi)
        L.fill(col[:3] + (0.85,))
    L.c.new_path()
    L.c.arc(x, y, r * 0.5, 0, 2 * math.pi)
    L.fill(hexc("fff6d8"))


def home_background(seed=5):
    """Full 160 x 96 home screen: its lower part continues the moonlit meadow under the icons."""
    L = Layer(W, H)
    L.c.rectangle(0, 0, W, H)
    L.c.set_source(L.lingrad(0, 64, 0, H, [(0, GROUND0), (1, GROUND1)]))
    L.c.fill()
    img = L.img()
    rnd = random.Random(seed)
    F = Layer(W, H)
    cols = [hexc("6fd0ff"), hexc("b8a2ff"), hexc("8fe8ff")]
    for band in ((65, 70), (92, 96)):
        for _ in range(16):
            x, y = rnd.uniform(2, 158), rnd.uniform(*band)
            F.c.new_path()
            F.c.arc(x, y, rnd.uniform(0.4, 0.8), 0, 2 * math.pi)
            F.fill(rnd.choice(cols)[:3] + (0.75,))
    img.alpha_composite(glow(F.img(), 1.2, 1.0))
    return img


def home_picture(seed=11):
    w, h = 160, 65
    L = Layer(w, h)
    c = L.c
    c.rectangle(0, 0, w, h)
    c.set_source(L.lingrad(0, 0, 0, h, [(0, hexc("050a20")), (0.40, hexc("141d4a")),
                                        (0.72, hexc("2f2866")), (1, hexc("46377a"))]))
    c.fill()
    sky = L.img()

    # aurora: ribbons with vertical curtains
    A = Layer(w, h)
    for (y0, amp, wid, a) in ((17, 5, 8, 0.42), (25, 4, 4, 0.30)):
        A.c.new_path()
        A.c.move_to(-5, y0)
        A.c.curve_to(45, y0 - amp * 2, 85, y0 + amp * 2, 165, y0 - amp)
        A.c.set_source(A.lingrad(0, 0, w, 0, [(0, hexc("4fe0c0", a)), (0.5, hexc("78b6ff", a)),
                                               (1, hexc("b69cff", a))]))
        A.c.set_line_width(wid)
        A.c.stroke()
    rnd = random.Random(seed)
    for x in range(0, w, 3):
        t = x / w
        y0 = 17 + 5 * math.sin(t * 5.2 + 0.6)
        A.c.move_to(x + 0.5, y0 - 2)
        A.c.line_to(x + 0.5, y0 + rnd.uniform(5, 11))
        A.c.set_source_rgba(0.55, 0.85, 0.95, rnd.uniform(0.04, 0.11))
        A.c.set_line_width(1)
        A.c.stroke()
    sky.alpha_composite(A.img().filter(ImageFilter.GaussianBlur(2.4)))
    sky.alpha_composite(stars(w, 42, 80, seed, (215, 225, 255), big=0.10), (0, 0))

    # shooting star
    S = Layer(w, h)
    S.c.move_to(58, 6)
    S.c.line_to(72, 11)
    S.c.set_source(S.lingrad(58, 6, 72, 11, [(0, hexc("ffffff", 0.0)), (1, hexc("ffffff", 0.85))]))
    S.c.set_line_width(0.9)
    S.c.stroke()
    sky.alpha_composite(glow(S.img(), 0.8, 0.8))

    # crescent moon with halo
    M = Layer(w, h)
    M.c.arc(21, 14, 7.5, 0, 2 * math.pi)
    M.fill(hexc("f7f0d6"))
    M.c.set_operator(cairo_clear())
    M.c.arc(25.0, 11.5, 6.8, 0, 2 * math.pi)
    M.c.fill()
    sky.alpha_composite(glow(M.img(), 3.2, 0.9))

    # distant mountains with a moonlit rim
    D = Layer(w, h)
    ridge = [(0, 45), (12, 39), (24, 43), (40, 34), (56, 42), (74, 37), (92, 43), (108, 36),
             (126, 42), (142, 37), (160, 41)]
    D.poly(ridge + [(160, 65), (0, 65)])
    D.c.set_source(D.lingrad(0, 34, 0, 56, [(0, hexc("2a2f66")), (1, hexc("161a44"))]))
    D.c.fill()
    D.c.new_path()
    D.poly(ridge, close=False)
    D.stroke(hexc("8c96d8", 0.35), 0.7)
    sky.alpha_composite(D.img())

    # mist between the layers
    Mi = Layer(w, h)
    Mi.c.rectangle(0, 45, w, 7)
    Mi.fill(hexc("a9a0ff", 0.16))
    sky.alpha_composite(Mi.img().filter(ImageFilter.GaussianBlur(2.5)))

    # the mage's tower on its hill
    T = Layer(w, h)
    T.c.move_to(92, 52)
    T.c.curve_to(104, 41, 128, 39, 142, 50)
    T.c.line_to(142, 65)
    T.c.line_to(92, 65)
    T.c.close_path()
    T.fill(hexc("10143a"))
    tower = hexc("0b0f2e")
    T.c.rectangle(113, 23, 6, 20)
    T.fill(tower)
    T.poly([(111.2, 23.5), (120.8, 23.5), (116, 12.5)])
    T.fill(tower)
    T.c.rectangle(120.5, 31, 4, 12)
    T.fill(tower)
    T.poly([(119.5, 31.5), (125.5, 31.5), (122.5, 24.5)])
    T.fill(tower)
    T.c.move_to(116, 12.5)                        # pennant
    T.c.line_to(116, 9.5)
    T.stroke(tower, 0.8)
    T.poly([(116, 9.5), (119.5, 10.6), (116, 11.6)])
    T.fill(hexc("e9c46a", 0.85))
    sky.alpha_composite(T.img())
    Wn = Layer(w, h)
    for (x, y, ww, hh) in ((115.3, 27, 1.6, 2.2), (115.3, 33.5, 1.4, 1.8), (121.8, 35, 1.2, 1.6)):
        Wn.c.rectangle(x, y, ww, hh)
        Wn.fill(hexc("ffd27a"))
    sky.alpha_composite(glow(Wn.img(), 1.8, 1.6))

    # near meadow with a moonlit path to the tower
    N = Layer(w, h)
    N.c.move_to(0, 53)
    N.c.curve_to(30, 47, 62, 56, 92, 52)
    N.c.curve_to(118, 49, 140, 55, 160, 51)
    N.c.line_to(160, 65)
    N.c.line_to(0, 65)
    N.c.close_path()
    N.c.set_source(N.lingrad(0, 48, 0, 65, [(0, hexc("141a46")), (1, GROUND0)]))
    N.c.fill()
    N.c.move_to(50, 65)
    N.c.curve_to(66, 60, 92, 58, 112, 50)
    N.c.set_source_rgba(0.55, 0.6, 0.95, 0.20)
    N.c.set_line_width(2.2)
    N.c.stroke()
    sky.alpha_composite(N.img())

    # glowing flowers, more and bigger towards the front
    rnd = random.Random(seed + 1)
    F = Layer(w, h)
    cols = [hexc("6fd0ff"), hexc("cfe9ff"), hexc("b8a2ff"), hexc("8fe8ff"), hexc("ffb7d5")]
    for _ in range(70):
        x = rnd.uniform(1, w - 1)
        top = 52 + 3 * math.sin(x / 24)
        y = rnd.uniform(top + 1, h - 1)
        depth = (y - 50) / 15
        col = rnd.choice(cols)
        if depth > 0.5 and rnd.random() < 0.65:
            _flower(F, x, y, 0.8 + depth * 0.7, col, 5, rnd.uniform(0, 6.28))
        else:
            F.c.new_path()
            F.c.arc(x, y, 0.45 + depth * 0.5, 0, 2 * math.pi)
            F.fill(col[:3] + (0.8,))
    sky.alpha_composite(glow(F.img(), 1.3, 1.25))

    # fireflies
    Fl = Layer(w, h)
    for _ in range(10):
        x, y = rnd.uniform(6, 154), rnd.uniform(34, 60)
        Fl.c.new_path()
        Fl.c.arc(x, y, 0.75, 0, 2 * math.pi)
        Fl.fill(hexc("ffeaa0"))
    sky.alpha_composite(glow(Fl.img(), 1.8, 1.7))
    return sky


def cairo_clear():
    import cairocffi
    return cairocffi.OPERATOR_CLEAR


# ---------------------------------------------------------------- small icons

def _frame(L, x, y, w, h, on, col=None):
    L.rrect(x + 0.5, y + 0.5, w - 1, h - 1, 3)
    if on:
        L.fill((col or LAV)[:3] + (0.13,), keep=True)
    L.stroke(GOLD if on else GOLD_D, 1)
    cx = x + w / 2                                  # small diamond on the top edge
    L.poly([(cx, y - 0.6), (cx + 1.6, y + 0.9), (cx, y + 2.4), (cx - 1.6, y + 0.9)])
    L.fill(GOLD_L if on else GOLD_D)


def _lock(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2.5, 3, math.pi, 2 * math.pi)
    c.line_to(cx + 3, cy)
    c.move_to(cx - 3, cy)
    c.line_to(cx - 3, cy - 2.5)
    L.stroke(col, 1.3)
    L.rrect(cx - 4.5, cy - 0.5, 9, 7, 1.2)
    L.fill(col)
    c.arc(cx, cy + 2.3, 1.1, 0, 2 * math.pi)
    L.fill(INK)


def indicator(kind, on):
    L = Layer(21, 20)
    _frame(L, 0, 0, 21, 20, on)
    G = Layer(21, 20)
    g = GOLD_L if on else GLYPH_OFF
    if kind in ("A", "1"):
        G.text_vcenter(kind, 10.5, 11, 12, g, FONT)
    elif kind == "lock":
        _lock(G, 10.5, 10.5, g)
    else:
        G.text_vcenter(kind, 10.5, 11, 7.5, g, "Caladea")
    frame = L.img()
    glyph = G.img()
    if on:
        return over(glow(frame, 1.0, 0.8), glow(glyph, 0.8, 0.6))
    return over(frame, glyph)


def battery(level):
    """A small mana vial: 25 x 13."""
    L = Layer(25, 13)
    body = [(1.5, 6.5), (4.5, 1.5), (19.5, 1.5), (22.5, 6.5), (19.5, 11.5), (4.5, 11.5)]
    L.poly([(23.2, 6.5), (24.6, 5.0), (24.6, 8.0)])
    L.fill(GOLD)
    if level == "charge":
        pts = []
        for k in range(8):
            a = -math.pi / 2 + k * math.pi / 4
            r = 4.6 if k % 2 == 0 else 1.4
            pts.append((12 + math.cos(a) * r, 6.5 + math.sin(a) * r))
        S = Layer(25, 13)
        S.poly(pts)
        S.fill(GOLD_L)
        star = glow(S.img(), 1.0, 1.2)
    else:
        star = None
        for i in range(level):
            if level == 1:
                col = ROSE
            elif level == 2:
                col = AMBER
            else:
                col = mix(MANA, LAV, i / 4)
            x = 5.2 + i * 3.0
            L.poly([(x, 9.8), (x + 1.4, 3.2), (x + 3.4, 3.2), (x + 2.0, 9.8)])
            L.fill(col)
    L.poly(body)
    L.stroke(ROSE if level == 0 else GOLD, 1)
    img = glow(L.img(), 0.8, 0.7)
    return over(img, star) if star else img


def _plug(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.move_to(cx, cy + 6)
    c.line_to(cx, cy + 2.5)
    L.stroke(col, 1.2)
    L.rrect(cx - 3, cy - 2.5, 6, 5, 1.2)
    L.stroke(col, 1.1)
    for dx in (-1.4, 1.4):
        c.move_to(cx + dx, cy - 2.5)
        c.line_to(cx + dx, cy - 5)
    L.stroke(col, 1)


def _waves(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy + 4, 1.2, 0, 2 * math.pi)
    L.fill(col)
    for r in (3.8, 6.8):
        c.new_path()
        c.arc(cx, cy + 4, r, -math.pi * 0.78, -math.pi * 0.22)
        L.stroke(col, 1.2)


def _rune(L, cx, cy, col, s=1.0):
    """Bluetooth's own sign is made of two runes; drawn with gold strokes."""
    p = lambda dx, dy: (cx + dx * s, cy + dy * s)
    L.c.new_path()
    L.poly([p(-2.6, -2.4), p(2.6, 2.4), p(0, 4.8), p(0, -4.8), p(2.6, -2.4), p(-2.6, 2.4)], close=False)
    L.stroke(col, 1.15)


def connection(active, bt):
    L = Layer(64, 20)
    G = Layer(64, 20)
    specs = [("usb", LAV), ("24g", EMER), ("bt", MANA)]
    for k, (mode, col) in enumerate(specs):
        cx = k * 22 + 10
        on = active == mode
        L.c.new_path()
        L.c.arc(cx, 10, 9.2, 0, 2 * math.pi)
        if on:
            L.fill(col[:3] + (0.14,), keep=True)
        L.stroke(GOLD if on else GOLD_D, 1)
        L.c.new_path()
        L.c.arc(cx, 10, 7.4, 0, 2 * math.pi)
        L.stroke((GOLD if on else GOLD_D)[:3] + (0.35,), 0.6)
        g = col if on else GLYPH_OFF
        if mode == "usb":
            _plug(G, cx, 10, g)
        elif mode == "24g":
            _waves(G, cx, 9, g)
        else:
            if bt:
                _rune(G, cx - 2.2, 10, g, 0.85)
                G.text_vcenter(str(bt), cx + 3.6, 11, 7, g, "Caladea")
            else:
                _rune(G, cx, 10, g, 1.0)
    frame, glyph = L.img(), G.img()
    return over(glow(frame, 1.0, 0.9), glow(glyph, 0.8, 0.8 if active else 0.0))


# ---------------------------------------------------------------- menus

def _title(L, s):
    L.text(s, 8, 15, 11.5, GOLD, FONT)
    w = L.text_box(s, 11.5, FONT)[2]
    x0, x1 = 8 + w + 5, 8 + w + 44
    L.c.move_to(x0, 11.5)
    L.c.line_to(x1, 11.5)
    L.c.set_source(L.lingrad(x0, 0, x1, 0, [(0, GOLD[:3] + (0.8,)), (1, GOLD[:3] + (0.0,))]))
    L.c.set_line_width(0.8)
    L.c.stroke()
    L.poly([(x0, 9.6), (x0 + 1.9, 11.5), (x0, 13.4), (x0 - 1.9, 11.5)])
    L.fill(GOLD_L)


def _dots(L, n, cur, y=88):
    x0 = 80 - (n - 1) * 4
    for i in range(n):
        x = x0 + i * 8
        r = 2.0 if i == cur else 1.3
        L.poly([(x, y - r), (x + r, y), (x, y + r), (x - r, y)])
        L.fill(GOLD_L if i == cur else GOLD_D)


def _sun(L, cx, cy, r, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(col)
    for k in range(8):
        a = k * math.pi / 4
        rr = r + (3.2 if k % 2 == 0 else 2.2)
        c.move_to(cx + math.cos(a) * (r + 1.3), cy + math.sin(a) * (r + 1.3))
        c.line_to(cx + math.cos(a) * rr, cy + math.sin(a) * rr)
    L.stroke(col, 0.9)


def _chevrons(L, cx, cy, n, col):
    c = L.c
    c.new_path()
    for i in range(n):
        x = cx - (n - 1) * 2 + i * 4
        c.move_to(x - 1.5, cy - 3)
        c.line_to(x + 1.5, cy)
        c.line_to(x - 1.5, cy + 3)
    L.stroke(col, 1.2)


def _sparkle_pts(cx, cy, r1, r2):
    pts = []
    for k in range(8):
        a = -math.pi / 2 + k * math.pi / 4
        r = r1 if k % 2 == 0 else r2
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def gauge(kind, pct, bg=None):
    """Brightness ('light') or speed ('speed') gauge over the home scene."""
    base = bg or over(scene(), _panel_img())
    L = Layer(W, H)
    c0, c1 = (AMBER, GOLD_L) if kind == "light" else (MANA, LAV)
    if kind == "light":
        _sun(L, 13, 48, 2.0, GOLD)
        _sun(L, 147, 48, 3.2, GOLD_L)
    else:
        _chevrons(L, 13, 48, 1, GOLD)
        _chevrons(L, 147, 48, 3, GOLD_L)
    L.rrect(26.5, 42.5, 107, 11, 5.5)
    L.fill(INK, keep=True)
    L.stroke(GOLD_D, 1)
    fw = max(11, 107 * pct / 100)
    if pct > 0:
        L.rrect(28, 44, fw - 3, 8, 4)
        L.c.set_source(L.lingrad(28, 0, 133, 0, [(0, c0), (1, c1)]))
        L.c.fill()
        L.poly(_sparkle_pts(26.5 + fw - 2, 48, 4.2, 1.2))
        L.fill(MOON)
    lights = glow(L.img(), 1.4, 1.0)
    T = Layer(W, H)
    label = f"{pct} %"
    if fw >= 36:
        T.text_vcenter(label, 26 + fw / 2 - 2, 48.5, 8, INK, FONT)
    else:
        T.text_vcenter(label, 26 + fw + 15, 48.5, 8, MOON, FONT)
    return over(over(base, lights), T.img())


GEMS = [MANA, ROSE, LAV, EMER, AMBER, hexc("7fe0ff")]


def effects(page, titled=True, labels=None, bg=None, lang="fr"):
    base = bg or background()
    labels = labels or effect_labels(lang)
    L = Layer(W, H)
    T = Layer(W, H)
    if titled:
        _title(T, LABELS[lang]["effects"])
    y0 = 26 if titled else 18
    for k in range(4):
        n = page * 4 + k
        x, y = (7 if k % 2 == 0 else 83), (y0 if k < 2 else y0 + 25)
        L.rrect(x + 0.5, y + 0.5, 69, 16, 4)
        L.c.set_source(L.lingrad(0, y, 0, y + 16, [(0, hexc("26326a")), (1, hexc("141c44"))]))
        L.c.fill_preserve()
        L.stroke(GOLD if n < 19 else GOLD_D, 1)
        gem = GEMS[n % len(GEMS)] if n < 19 else GLYPH_OFF
        L.poly([(x + 9, y + 5), (x + 12.5, y + 8.5), (x + 9, y + 12), (x + 5.5, y + 8.5)])
        L.fill(gem)
        T.text_vcenter(labels[n], x + 39, y + 9, 8.5, GOLD_L if n < 19 else MOON, FONT)
    _dots(T, 5, page, 88 if titled else 84)
    return over(over(base, glow(L.img(), 1.0, 0.6)), T.img())


def colours(titled=True, bg=None, title=None, lang="fr"):
    title = title or LABELS[lang]["colours"]
    base = bg or background()
    L = Layer(W, H)
    T = Layer(W, H)
    if titled:
        _title(T, title)
    cols = [("RGB", None), ("R", hexc("ff4d6a")), ("O", hexc("ff9a3c")), ("Y", hexc("ffe066")),
            ("G", hexc("4fe08a")), ("C", hexc("4fe0ff")), ("B", hexc("4d7dff")),
            ("P", hexc("b46dff")), ("W", hexc("f4f2ff"))]
    y1, y2 = (40, 66) if titled else (32, 60)
    pos = [(18 + i * 31, y1) for i in range(5)] + [(33 + i * 31, y2) for i in range(4)]
    for (lab, col), (cx, cy) in zip(cols, pos):
        c = L.c
        if col is None:
            rainbow = [hexc(h) for h in ("ff4d6a", "ffe066", "4fe08a", "4fe0ff", "4d7dff", "c46dff")]
            for k, rc in enumerate(rainbow):
                c.new_path()
                c.move_to(cx, cy)
                c.arc(cx, cy, 8.5, k * math.pi / 3, (k + 1) * math.pi / 3)
                c.close_path()
                L.fill(rc)
        else:
            c.new_path()
            c.arc(cx, cy, 8.5, 0, 2 * math.pi)
            c.set_source(L.radgrad(cx - 2.5, cy - 2.5, 0, 10, [(0, mix(col, MOON, 0.55)), (1, col)]))
            c.fill()
        c.new_path()
        c.arc(cx, cy, 9.6, 0, 2 * math.pi)
        L.stroke(GOLD, 1)
        if col is None:
            T.text_outline("RGB", cx, cy + 0.5, 6.5, MOON, INK, "Caladea", 1.8)
        else:
            T.text_vcenter(lab, cx, cy + 0.5, 8.5, INK, FONT)
    return over(over(base, glow(L.img(), 1.2, 0.6)), T.img())


def _bulb(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2, 5, math.pi * 0.8, math.pi * 2.2)
    c.line_to(cx + 2.2, cy + 4)
    c.line_to(cx - 2.2, cy + 4)
    c.close_path()
    L.stroke(col, 1.2)
    c.move_to(cx - 2, cy + 6)
    c.line_to(cx + 2, cy + 6)
    L.stroke(col, 1.2)
    L.poly(_sparkle_pts(cx, cy - 2, 2.6, 0.8))
    L.fill(col)


def _sparkle(L, cx, cy, col):
    L.poly(_sparkle_pts(cx, cy, 7, 2.0))
    L.fill(col)
    for dx, dy, r in ((6, -5, 1.0), (-6, 5, 0.9), (6.5, 5.5, 0.6)):
        L.c.new_path()
        L.c.arc(cx + dx, cy + dy, r, 0, 2 * math.pi)
        L.fill(col)


GLYPHS = {"bulb": _bulb, "sparkle": _sparkle}


def config(left, right, page, titled=True, bg=None, title=None, lang="fr"):
    base = bg or background()
    title = title or LABELS[lang]["config"]
    L = Layer(W, H)
    G = Layer(W, H)
    T = Layer(W, H)
    if titled:
        _title(T, title)
    cy = 45 if titled else 40
    pairs = ((left, 52), (right, 108)) if right else ((left, 80),)
    for (glyph, col, lab), cx in pairs:
        _medallion(L, cx, cy, 13.5)
        GLYPHS[glyph](G, cx, cy, col)
        if titled:
            T.text_vcenter(lab, cx, cy + 23, 8.5, MOON, FONT)
    _dots(T, 4, page, 88 if titled else 84)
    return over(over(over(base, glow(L.img(), 1.0, 0.6)), glow(G.img(), 1.2, 1.0)), T.img())


def _medallion(L, cx, cy, r):
    L.c.new_path()
    L.c.arc(cx, cy, r, 0, 2 * math.pi)
    L.c.set_source(L.radgrad(cx, cy - r * 0.3, 0, r + 1, [(0, hexc("2b3874")), (1, hexc("121a40"))]))
    L.c.fill_preserve()
    L.stroke(GOLD, 1)
    L.c.new_path()
    L.c.arc(cx, cy, r - 2.2, 0, 2 * math.pi)
    L.stroke(GOLD[:3] + (0.35,), 0.6)


# ---------------------------------------------------------------- the other screens

def scene():
    """The home screen without its icons: the background behind the gauges."""
    return over(home_background(), home_picture(), (0, 0))


def _panel_img():
    P = Layer(W, H)
    P.rrect(5.5, 34.5, 149, 29, 5)
    P.fill(hexc("070b20", 0.80), keep=True)
    P.stroke(GOLD_D, 1)
    for x in (5.5, 154.5):
        P.poly([(x, 46.8), (x + 2.2, 49), (x, 51.2), (x - 2.2, 49)])
        P.fill(GOLD)
    return P.img()


GLYPHS.update({
    "link": lambda L, x, y, c: gl.link(L, x, y, c, 1.2),
    "cycle": lambda L, x, y, c: gl.cycle(L, x, y, c, 1.2),
    "sun_ring": lambda L, x, y, c: gl.sun_ring(L, x, y, c, 1.1),
    "dial": lambda L, x, y, c: gl.dial(L, x, y, c, 1.2),
    "speaker": lambda L, x, y, c: gl.speaker(L, x + 1.5, y, c, None, 1.15),
    "lang": lambda L, x, y, c: gl.lang(L, x, y, c),
})

CONFIG_PAGES = [
    (("link", ROSE, "connect"), ("cycle", MANA, "layout")),
    (("bulb", AMBER, "effects"), ("sparkle", ROSE, "colours")),
    (("sun_ring", GOLD_L, "brightness"), ("dial", LAV, "speed")),
    (("speaker", AMBER, "volume"), ("lang", LAV, "language")),
]


def config_page(page, titled, lang="fr"):
    (g1, c1, k1), (g2, c2, k2) = CONFIG_PAGES[page]
    left = (g1, c1, LABELS[lang][k1])
    right = (g2, c2, LABELS[lang][k2])
    if page == 3 and not titled:
        right = None
    return config(left, right, page, titled, lang=lang)


def connect(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    if titled:
        _title(T, LABELS[lang]["connect"])
    rows = (39, 65) if titled else (31, 59)
    items = [("usb", LAV), ("24g", EMER), ("bt1", MANA), ("bt2", MANA), ("bt3", MANA), ("back", GOLD_L)]
    for k, (what, col) in enumerate(items):
        cx, cy = (48, 80, 112)[k % 3], rows[k // 3]
        _medallion(L, cx, cy, 10.5)
        if what == "usb":
            gl.plug(G, cx, cy, col, 1.1)
        elif what == "24g":
            gl.dongle(G, cx, cy + 0.5, col, 1.0)
        elif what == "back":
            gl.back(G, cx + 0.5, cy - 0.5, col, 1.1)
        else:
            gl.rune(G, cx - 2.2, cy, col, 0.85)
            G.text_vcenter(what[-1], cx + 3.6, cy + 1, 7, col, "Caladea")
    return over(over(over(base, glow(L.img(), 1.0, 0.6)), glow(G.img(), 0.9, 0.8)), T.img())


def pairing(mode, waves):
    base = background()
    col = MANA if mode == "bt" else EMER
    L, G = Layer(W, H), Layer(W, H)
    cx, cy = 80, 33
    _medallion(L, cx, cy, 15)
    for i in range(waves):
        r = 21 + i * 5
        for a0, a1 in ((math.pi * 0.80, math.pi * 1.20), (-math.pi * 0.20, math.pi * 0.20)):
            G.c.new_path()
            G.c.arc(cx, cy, r, a0, a1)
            G.stroke(col, 1.5)
    if mode == "bt":
        gl.rune(G, cx, cy, col, 1.55, 1.5)
    else:
        G.c.save()
        G.c.translate(cx, cy)
        G.c.scale(1.3, 1.3)
        gl.dongle(G, 0, 0, col, 1.1)
        G.c.restore()
    return over(over(base, glow(L.img(), 1.0, 0.6)), glow(G.img(), 1.3, 1.1))


def check(ok):
    base = background()
    col = EMER if ok else ROSE
    L, G = Layer(W, H), Layer(W, H)
    _medallion(L, 80, 46, 18)
    (gl.check if ok else gl.cross)(G, 80, 46, col, 1.3, 2.4)
    return over(over(base, glow(L.img(), 1.0, 0.6)), glow(G.img(), 1.4, 1.2))


def system(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    if titled:
        _title(T, LABELS[lang]["system"])
    cy = 49 if titled else 44
    for txt, cx in (("WIN", 52), ("MAC", 108)):
        L.rrect(cx - 15.5, cy - 11.5, 31, 23, 4)
        L.c.set_source(L.lingrad(0, cy - 11, 0, cy + 11, [(0, hexc("26326a")), (1, hexc("141c44"))]))
        L.c.fill_preserve()
        L.stroke(GOLD, 1)
        G.text_vcenter(txt, cx, cy + 0.5, 9.5, GOLD_L, "Caladea")
    return over(over(over(base, glow(L.img(), 1.0, 0.6)), glow(G.img(), 0.8, 0.5)), T.img())


def language(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    t = LABELS[lang]
    if titled:
        _title(T, t["language"])
    cy = 43 if titled else 38
    for glyph, cx, lab in (("中", 52, t["chinese"]), ("En", 108, t["english"])):
        L.rrect(cx - 12.5, cy - 11.5, 25, 23, 4)
        L.c.set_source(L.lingrad(0, cy - 11, 0, cy + 11, [(0, hexc("26326a")), (1, hexc("141c44"))]))
        L.c.fill_preserve()
        L.stroke(GOLD, 1)
        if glyph == "中":
            G.text_vcenter(glyph, cx, cy, 12, GOLD_L, "Noto Serif CJK SC")
        else:
            G.text_vcenter(glyph, cx, cy + 0.5, 11, GOLD_L, FONT)
        T.text_vcenter(lab, cx, cy + 21, 8.5, MOON, FONT)
    return over(over(over(base, glow(L.img(), 1.0, 0.6)), glow(G.img(), 0.8, 0.5)), T.img())


def volume(titled, lang="fr", minus=True, plus=True):
    base = over(scene(), _panel_img())
    L, T = Layer(W, H), Layer(W, H)
    if titled:
        w = T.text_box(LABELS[lang]["volume"], 11.5, FONT)[2]
        R = Layer(W, H)
        R.rrect(2.5, 2.5, w + 56, 18, 4)
        R.fill(hexc("070b20", 0.82), keep=True)
        R.stroke(GOLD_D[:3] + (0.8,), 0.8)
        base = over(base, R.img())
        _title(T, LABELS[lang]["volume"])
    L.rrect(40.5, 45.5, 65, 10, 5)
    L.c.set_source(L.lingrad(40, 0, 106, 0, [(0, MANA), (1, LAV)]))
    L.c.fill_preserve()
    L.stroke(GOLD, 1)
    if minus:
        gl.speaker(L, 18, 51, MOON, "-", 1.15)
    if plus:
        gl.speaker(L, 124, 51, MOON, "+", 1.15)
    return over(over(base, glow(L.img(), 1.0, 0.7)), T.img())
