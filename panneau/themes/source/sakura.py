"""Style: « Sakura » — Japanese sumi-e ink on cream washi paper, cherry blossoms and gold leaf."""
import math
import random

import cairocffi as cairo
from PIL import Image, ImageFilter

import glyphs as gl
import layout as LY
from draw import Layer, hexc, mix, over, W, H
from labels import LABELS, effect_labels

# Palette: warm washi cream, sumi ink, sakura blossom pink, hanko crimson and gold leaf
PAPER0, PAPER1 = hexc("f7f0e2"), hexc("ebe0cc")
WASH = hexc("cfc2ab")
SUMI = hexc("1e1a1c")
SUMI_MID = hexc("5a5054")
SAKURA = hexc("e87a98")
SAKURA_HI = hexc("ffd6e2")
CRIMSON = hexc("b82d46")
GOLD, GOLD_HI = hexc("c29132"), hexc("e8c468")
JADE = hexc("2d7d62")
INDIGO = hexc("2e5077")

BAR = CRIMSON
FONT = "Noto Serif"
NAME = "Sakura"


# ---------------------------------------------------------------- washi & ink helpers

def _washi_base(w, h, seed=17):
    """Warm cream washi paper with subtle deterministic fibers and gold-leaf flecks."""
    L = Layer(w, h)
    c = L.c
    c.rectangle(0, 0, w, h)
    c.set_source(L.lingrad(0, 0, 0, h, [(0, PAPER0), (1, PAPER1)]))
    c.fill()

    rnd = random.Random(seed)
    # Fine horizontal paper fibers
    for _ in range(38):
        x0 = rnd.uniform(-4, w - 6)
        y0 = rnd.uniform(1, h - 1)
        ln = rnd.uniform(6, 22)
        dy = rnd.uniform(-0.8, 0.8)
        c.move_to(x0, y0)
        c.line_to(x0 + ln, y0 + dy)
        col = WASH if rnd.random() < 0.7 else PAPER0
        L.stroke(col[:3] + (rnd.uniform(0.10, 0.20),), 0.7)

    # Sparse tiny gold-leaf dust near corners
    for _ in range(14):
        gx = rnd.choice((rnd.uniform(3, 28), rnd.uniform(w - 28, w - 3)))
        gy = rnd.choice((rnd.uniform(3, 22), rnd.uniform(h - 22, h - 3)))
        c.new_path()
        c.rectangle(gx, gy, rnd.uniform(0.8, 1.5), rnd.uniform(0.8, 1.5))
        L.fill(GOLD[:3] + (rnd.uniform(0.18, 0.34),))

    return L.img()


def _petal(L, x, y, size, angle, col=SAKURA, alpha=0.92):
    """Single notched cherry blossom petal centred at (x, y)."""
    c = L.c
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    s = size
    c.new_path()
    c.move_to(0, -s)
    c.curve_to(s * 0.78, -s * 0.55, s * 0.72, s * 0.55, s * 0.16, s * 0.92)
    c.line_to(0, s * 0.62)                                  # characteristic sakura notch
    c.line_to(-s * 0.16, s * 0.92)
    c.curve_to(-s * 0.72, s * 0.55, -s * 0.78, -s * 0.55, 0, -s)
    c.close_path()
    L.fill(col[:3] + (alpha,))
    c.restore()


def _blossom(L, cx, cy, r, rot=0.0, col=SAKURA, center_col=CRIMSON, alpha=0.95):
    """Five-petal sakura blossom with crimson/gold stamen heart."""
    for k in range(5):
        a = rot + k * 2 * math.pi / 5
        px = cx + math.cos(a) * (r * 0.54)
        py = cy + math.sin(a) * (r * 0.54)
        _petal(L, px, py, r * 0.54, a - math.pi / 2, col, alpha)
    L.c.new_path()
    L.c.arc(cx, cy, max(0.7, r * 0.24), 0, 2 * math.pi)
    L.fill(center_col)
    L.c.new_path()
    L.c.arc(cx, cy, max(0.45, r * 0.12), 0, 2 * math.pi)
    L.fill(GOLD_HI)


def _hanko_seal(L, x, y, size=8, col=CRIMSON):
    """Tiny traditional red vermilion stamp mark."""
    L.rrect(x + 0.5, y + 0.5, size - 1, size - 1, 1.5)
    L.fill(col, keep=True)
    L.stroke(col, 0.8)
    cx, cy = x + size / 2, y + size / 2
    r = size * 0.24
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        L.c.new_path()
        L.c.arc(cx + math.cos(a) * r, cy + math.sin(a) * r, size * 0.11, 0, 2 * math.pi)
        L.fill(PAPER0)


def _card(L, x, y, w, h, stroke_col=SUMI, fill_col=PAPER0, fill_alpha=0.82,
         inner_gold=True, r=2.0):
    """Crisp sumi-ink bordered cartouche strictly inside [x, x + w) x [y, y + h)."""
    L.rrect(x + 0.5, y + 0.5, w - 1, h - 1, r)
    if fill_alpha > 0:
        L.fill(fill_col[:3] + (fill_alpha,), keep=True)
    L.stroke(stroke_col, 1.0)
    if inner_gold and w >= 18 and h >= 16:
        L.rrect(x + 2.0, y + 2.0, w - 4.0, h - 4.0, max(0.8, r - 0.8))
        L.stroke(GOLD[:3] + (0.48,), 0.6)


def _medallion(L, cx, cy, r, fill_col=PAPER0, ring_col=SUMI):
    """Circular ink-and-gold seal frame."""
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.set_source(L.radgrad(cx - r * 0.25, cy - r * 0.25, 0, r + 1,
                          [(0, PAPER0), (1, mix(fill_col, PAPER1, 0.55))]))
    c.fill_preserve()
    L.stroke(ring_col, 1.0)
    c.new_path()
    c.arc(cx, cy, r - 1.9, 0, 2 * math.pi)
    L.stroke(GOLD[:3] + (0.65,), 0.7)


def _branch(L, pts, widths, col=SUMI):
    """Tapered sumi-e branch drawn as overlapping round-capped segments."""
    c = L.c
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for (p0, p1), w in zip(zip(pts, pts[1:]), widths):
        c.new_path()
        c.move_to(*p0)
        c.line_to(*p1)
        L.stroke(col, w)


# ---------------------------------------------------------------- backgrounds

_MENU_BG = None


def background():
    """Full 160 x 96 cream washi menu background with subtle sumi-and-gold frame."""
    global _MENU_BG
    if _MENU_BG is not None:
        return _MENU_BG.copy()
    img = _washi_base(W, H, seed=17)
    L = Layer(W, H)
    # Outer hairline frame (leaves bars and menu items untouched)
    L.rrect(1.5, 1.5, W - 3, H - 3, 2)
    L.stroke(WASH, 0.8)
    # Delicate corner sumi accents
    c = L.c
    for (x, y, dx, dy) in ((1.5, 1.5, 6, 6), (W - 1.5, 1.5, -6, 6),
                          (1.5, H - 1.5, 6, -6), (W - 1.5, H - 1.5, -6, -6)):
        c.new_path()
        c.move_to(x + dx, y)
        c.line_to(x, y)
        c.line_to(x, y + dy)
        L.stroke(SUMI_MID[:3] + (0.65,), 1.0)
    # Soft corner sakura watermark in upper-right (row 4..18, clear of menus)
    _blossom(L, 148, 10, 5.2, 0.3, SAKURA_HI, GOLD, alpha=0.55)
    _petal(L, 138, 13, 2.2, 0.9, SAKURA, alpha=0.45)
    img.alpha_composite(L.img())
    _MENU_BG = img
    return img.copy()


def home_background():
    """Full 160 x 96 home screen base; lower dock hosts the six status icons cleanly."""
    img = _washi_base(W, H, seed=23)
    L = Layer(W, H)
    c = L.c
    # Lower scroll band tint
    c.rectangle(0, 66, W, H - 66)
    c.set_source(L.lingrad(0, 66, 0, H, [(0, PAPER1), (1, mix(PAPER1, WASH, 0.35))]))
    c.fill()
    # Sumi ink divider and gold leaf thread between home picture and icon dock
    c.move_to(2, 66.5)
    c.line_to(W - 2, 66.5)
    L.stroke(SUMI_MID, 1.0)
    c.move_to(4, 67.8)
    c.line_to(W - 4, 67.8)
    L.stroke(GOLD[:3] + (0.75,), 0.7)
    # Subtle bottom frame line
    c.move_to(2, 94.5)
    c.line_to(W - 2, 94.5)
    L.stroke(WASH, 0.8)
    img.alpha_composite(L.img())
    return img


def home_picture():
    """160 x 65 home picture: ink-wash mountain, pale moon, overhanging sakura branch.
    Top-right (131..156, 10..23) is kept calm cream sky for the battery icon.
    """
    w, h = W, 65
    img = _washi_base(w, h, seed=31)

    # Soft blush-tinted horizon glow on left/center
    Sk = Layer(w, h)
    Sk.c.rectangle(0, 0, w, h)
    Sk.c.set_source(Sk.radgrad(48, 28, 6, 95,
                              [(0, hexc("fff8ef", 0.55)),
                                (0.65, hexc("f5dce0", 0.28)),
                                (1, hexc("f7f0e2", 0.0))]))
    Sk.c.fill()
    img.alpha_composite(Sk.img())

    # Pale moon on upper-left with subtle soft halo
    Mh = Layer(w, h)
    Mh.c.arc(42, 18, 12.5, 0, 2 * math.pi)
    Mh.fill(hexc("fffaf0", 0.55))
    img.alpha_composite(Mh.img().filter(ImageFilter.GaussianBlur(2.4)))
    M = Layer(w, h)
    M.c.arc(42, 18, 9.2, 0, 2 * math.pi)
    M.fill(hexc("fffdf7", 0.96), keep=True)
    M.stroke(GOLD[:3] + (0.45,), 0.6)
    img.alpha_composite(M.img())

    # Far misty mountain wash (right-side stays low, below y=34, clear of battery)
    Far = Layer(w, h)
    far_ridge = [(0, 44), (16, 36), (34, 41), (56, 31), (78, 39),
                (102, 33), (124, 40), (144, 37), (160, 41)]
    Far.poly(far_ridge + [(160, 65), (0, 65)])
    Far.c.set_source(Far.lingrad(0, 31, 0, 58,
                                [(0, hexc("9b9094", 0.52)),
                                 (0.75, hexc("cbbeb6", 0.35)),
                                 (1, PAPER0[:3] + (0.0,))]))
    Far.c.fill()
    img.alpha_composite(Far.img().filter(ImageFilter.GaussianBlur(0.8)))

    # Main sumi-e wash mountain peak (left-of-center)
    Mt = Layer(w, h)
    c = Mt.c
    c.new_path()
    c.move_to(12, 65)
    c.curve_to(40, 56, 56, 40, 68, 25)
    c.line_to(75, 25)
    c.curve_to(88, 40, 108, 54, 146, 65)
    c.close_path()
    c.set_source(Mt.lingrad(0, 24, 0, 63,
                            [(0, hexc("2c2629", 0.88)),
                            (0.42, hexc("5b5055", 0.78)),
                            (0.82, hexc("b3a59d", 0.42)),
                            (1, PAPER0[:3] + (0.0,))]))
    c.fill()
    # Delicate snow-cream crown highlight on the peak
    Mt.poly([(68, 25), (75, 25), (80, 31.5), (75.5, 30), (72, 33), (68, 29.5), (63.5, 31.5)])
    Mt.fill(hexc("faf3e8", 0.90))
    img.alpha_composite(Mt.img())

    # Low river mist and distant ink ridge at base
    Mi = Layer(w, h)
    Mi.c.rectangle(0, 50, w, 15)
    Mi.c.set_source(Mi.lingrad(0, 50, 0, 65, [(0, PAPER0[:3] + (0.0,)), (1, PAPER1[:3] + (0.92,))]))
    Mi.c.fill()
    img.alpha_composite(Mi.img())

    # Subtle sumi ink foothill stroke on bottom-right + tiny vermilion hanko seal
    Fh = Layer(w, h)
    Fh.c.move_to(96, 65)
    Fh.c.curve_to(116, 55, 138, 52, 160, 56)
    Fh.c.line_to(160, 65)
    Fh.c.close_path()
    Fh.fill(hexc("443c40", 0.55))
    # Subtle water reflection line
    Fh.c.move_to(38, 59.5)
    Fh.c.line_to(96, 59.5)
    Fh.stroke(GOLD[:3] + (0.45,), 0.7)
    _hanko_seal(Fh, 148, 53, size=7, col=CRIMSON)
    img.alpha_composite(Fh.img())

    # Overhanging cherry blossom branch from upper-left (stops before x=114, battery zone calm)
    Br = Layer(w, h)
    _branch(Br, [(-2, 10), (18, 12), (42, 11), (66, 16), (88, 23), (105, 22)],
            [3.2, 2.5, 2.0, 1.5, 1.0], SUMI)
    _branch(Br, [(26, 11.5), (36, 4), (48, 3)], [1.6, 1.0], SUMI)
    _branch(Br, [(56, 14), (68, 7), (80, 6)], [1.4, 0.9], SUMI)
    _branch(Br, [(44, 12), (50, 22), (58, 26)], [1.2, 0.8], SUMI)
    _branch(Br, [(76, 19), (82, 29), (90, 32)], [1.0, 0.7], SUMI)
    img.alpha_composite(Br.img())

    # Sakura blossom clusters along the bough + drifting petals in the lower-right air
    Fl = Layer(w, h)
    blossoms = [
        (11, 12, 5.2, 0.2, SAKURA),
        (23, 8, 4.6, 0.8, SAKURA_HI),
        (36, 5, 4.4, 1.4, SAKURA),
        (49, 13, 5.4, 0.4, SAKURA_HI),
        (60, 9, 4.2, 1.1, SAKURA),
        (74, 7, 4.5, 2.0, SAKURA_HI),
        (56, 25, 4.0, 0.6, SAKURA),
        (82, 20, 5.0, 1.7, SAKURA_HI),
        (91, 29, 4.1, 0.9, SAKURA),
        (103, 21, 4.6, 0.3, SAKURA),
    ]
    for bx, by, br, brot, bcol in blossoms:
        _blossom(Fl, bx, by, br, brot, bcol, CRIMSON)

    # Small crimson buds
    for bx, by in ((49, 3), (81, 6), (109, 21), (16, 17)):
        Fl.c.new_path()
        Fl.c.arc(bx, by, 1.4, 0, 2 * math.pi)
        Fl.fill(CRIMSON)

    # Drifting petals below the battery area (y >= 32)
    for px, py, ps, pa, pcol in ((115, 34, 2.3, 0.7, SAKURA),
                                (128, 40, 2.1, 1.4, SAKURA_HI),
                                (108, 46, 2.0, 2.2, SAKURA),
                                (138, 47, 2.2, 0.4, SAKURA),
                                (88, 52, 1.8, 1.1, SAKURA_HI),
                                (121, 55, 2.0, 2.6, SAKURA)):
        _petal(Fl, px, py, ps, pa, pcol, 0.90)
    img.alpha_composite(Fl.img())

    return img


def scene():
    """The home screen without its icons: backdrop behind gauges and volume."""
    return over(home_background(), home_picture(), (0, 0))


# ---------------------------------------------------------------- small icons

def _lock(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2.3, 2.9, math.pi, 2 * math.pi)
    c.line_to(cx + 2.9, cy)
    c.move_to(cx - 2.9, cy)
    c.line_to(cx - 2.9, cy - 2.3)
    L.stroke(col, 1.3)
    L.rrect(cx - 4.4, cy - 0.5, 8.8, 6.8, 1.2)
    L.fill(col)
    c.new_path()
    c.arc(cx, cy + 2.5, 1.1, 0, 2 * math.pi)
    L.fill(PAPER0)


def indicator(kind, on):
    """21 x 20: 'A', '1', 'lock', 'WIN', 'MAC'."""
    accent = {"A": CRIMSON, "1": CRIMSON, "lock": GOLD, "WIN": INDIGO, "MAC": INDIGO}[kind]
    L = Layer(21, 20)
    _card(L, 0, 0, 21, 20,
         stroke_col=SUMI if on else WASH,
         fill_col=SAKURA_HI if on else PAPER0,
         fill_alpha=0.55 if on else 0.70,
         inner_gold=False, r=2.5)
    if on:
        # Small top-center hanko/gold accent dot
        L.c.new_path()
        L.c.rectangle(7, 1.8, 7, 1.3)
        L.fill(accent)
    g = SUMI if on else SUMI_MID[:3] + (0.65,)
    if kind in ("A", "1"):
        L.text_vcenter(kind, 10.5, 10.8, 11.0, accent if on else g, FONT)
    elif kind == "lock":
        _lock(L, 10.5, 10.3, SUMI if on else g)
    else:
        L.text_vcenter(kind, 10.5, 10.8, 6.8, INDIGO if on else g, FONT)
    return L.img()


def battery(level):
    """25 x 13: level 0..5, or 'charge'."""
    L = Layer(25, 13)
    frame = CRIMSON if level == 0 else SUMI
    L.rrect(0.5, 1.5, 21, 10, 2.0)
    L.fill(PAPER0[:3] + (0.94,), keep=True)
    L.stroke(frame, 1.0)
    L.rrect(22, 4.5, 2.5, 4, 0.8)
    L.fill(GOLD if level != 0 else CRIMSON)
    if level == "charge":
        L.poly([(13.4, 2.0), (7.0, 7.2), (10.8, 7.2), (9.2, 11.2), (15.6, 5.8), (11.8, 5.8)])
        L.fill(GOLD, keep=True)
        L.stroke(SUMI, 0.6)
    else:
        for i in range(level):
            if level == 1:
                col = CRIMSON
            elif level == 2:
                col = GOLD
            else:
                col = mix(SAKURA, CRIMSON, i / 4)
            L.rrect(2.4 + i * 3.75, 3.3, 2.9, 6.4, 0.6)
            L.fill(col)
    return L.img()


def connection(active, bt):
    """64 x 20: active in 'usb', '24g', 'bt' or None; bt = 1..3 or None."""
    L = Layer(64, 20)
    specs = [("usb", SUMI), ("24g", JADE), ("bt", INDIGO)]
    for k, (mode, col) in enumerate(specs):
        x = k * 22
        on = active == mode
        _card(L, x, 0, 20, 20,
             stroke_col=SUMI if on else WASH,
             fill_col=SAKURA_HI if on else PAPER0,
             fill_alpha=0.52 if on else 0.72,
             inner_gold=False, r=2.5)
        if on:
            L.c.rectangle(x + 6, 1.8, 8, 1.3)
            L.fill(CRIMSON)
        g = col if on else SUMI_MID[:3] + (0.62,)
        if mode == "usb":
            gl.plug(L, x + 10, 10.5, g, 1.15)
        elif mode == "24g":
            gl.waves(L, x + 10, 10.5, g, 1.15)
        else:
            lab = "BT" + (str(bt) if bt else "")
            L.text_vcenter(lab, x + 10, 10.8, 7.0 if bt else 8.0, g, FONT)
    return L.img()


# ---------------------------------------------------------------- menus

def _title(L, s):
    """Sumi-ink header with miniature sakura blossom and tapering ink-and-gold rule."""
    _blossom(L, 10.5, 11, 3.6, 0.2, SAKURA, CRIMSON)
    L.text(s, 17, 14.5, 10.5, SUMI, FONT, bold=True)
    tw = L.text_box(s, 10.5, FONT, bold=True)[2]
    x1 = min(W - 14, round(20 + tw))
    L.c.move_to(7, 18.2)
    L.c.line_to(x1, 18.2)
    L.c.set_source(L.lingrad(7, 0, x1, 0, [(0, SUMI), (0.75, GOLD), (1, GOLD[:3] + (0.0,))]))
    L.c.set_line_width(1.0)
    L.c.stroke()


def _dots(L, n, cur, y=LY.DOTS_Y):
    x0 = 80 - (n - 1) * 4.5
    for i in range(n):
        cx = x0 + i * 9
        if i == cur:
            r = 2.1
            L.poly([(cx, y - r), (cx + r, y), (cx, y + r), (cx - r, y)])
            L.fill(CRIMSON)
        else:
            L.c.new_path()
            L.c.arc(cx, y, 1.2, 0, 2 * math.pi)
            L.fill(SUMI_MID[:3] + (0.55,))


def _chevrons(L, cx, cy, n, col):
    c = L.c
    c.new_path()
    for i in range(n):
        x = cx - (n - 1) * 2 + i * 4
        c.move_to(x - 1.5, cy - 3)
        c.line_to(x + 1.5, cy)
        c.line_to(x - 1.5, cy + 3)
    L.stroke(col, 1.2)


def _panel_img():
    """Cream washi scroll overlay for gauges and volume."""
    P = Layer(W, H)
    _card(P, 5, 35, 150, 28, stroke_col=SUMI, fill_col=PAPER0, fill_alpha=0.92,
         inner_gold=True, r=3.0)
    # Scroll rod ends on left and right
    for rx in (3.5, 154.5):
        P.rrect(rx, 37.5, 2.0, 23, 0.8)
        P.fill(GOLD, keep=True)
        P.stroke(SUMI, 0.5)
    return P.img()


def gauge(kind, pct, bg=None):
    """Brightness ('light') or speed ('speed') gauge, pct 0..100, over the home scene.
    Rows 0..39 are strictly identical across all 6 levels (firmware redraws rows 40..95 only).
    """
    base = bg or over(scene(), _panel_img())
    # Static track and icons
    S = Layer(W, H)
    c0, c1 = (SAKURA, CRIMSON) if kind == "light" else (GOLD, CRIMSON)
    if kind == "light":
        gl.sun(S, 14, 49, 2.0, GOLD, 1.0)
        gl.sun(S, 146, 49, 3.0, CRIMSON, 1.0)
    else:
        _chevrons(S, 14, 49, 1, SUMI_MID)
        _chevrons(S, 146, 49, 3, CRIMSON)

    # Recessed ink-lined bar track (strictly inside rows 44..54)
    S.rrect(24.5, 44.5, 86, 9, 4.5)
    S.fill(PAPER1, keep=True)
    S.stroke(SUMI_MID, 1.0)
    # Subtle notch ticks for 20/40/60/80%
    for step in range(1, 5):
        tx = 24.5 + step * 86 / 5
        S.c.move_to(tx, 46.5)
        S.c.line_to(tx, 51.5)
        S.stroke(WASH, 0.7)

    # Dynamic fill + percentage readout (strictly inside rows 40..95)
    D = Layer(W, H)
    if pct > 0:
        fw = max(8.0, 84.0 * pct / 100.0)
        D.rrect(25.5, 45.5, fw, 7, 3.5)
        D.c.set_source(D.lingrad(25.5, 0, 109.5, 0, [(0, c0), (1, c1)]))
        D.c.fill()
        # Blossom jewel at tip of bar
        _blossom(D, 25.5 + fw - 2.0, 49.0, 3.2, 0.3, SAKURA_HI, GOLD)

    D.text_vcenter(f"{pct}%", 125, 49.5, 8.0, SUMI, FONT)
    dyn = D.img()
    # Guarantee rows 0..39 have zero dynamic contribution
    a = dyn.getchannel("A")
    a.paste(0, (0, 0, W, 40))
    dyn.putalpha(a)

    return over(over(base, S.img()), dyn)


EFFECT_ACCENTS = [CRIMSON, SAKURA, GOLD, INDIGO, JADE]


def effects(page, titled=True, labels=None, bg=None, lang="fr"):
    """One of the 5 effect pages (4 cards each); labels: 20 texts, the last one is 'off'."""
    base = bg or background()
    labels = labels or effect_labels(lang)
    L = Layer(W, H)
    T = Layer(W, H)
    _title(T, LABELS[lang]["effects"])
    for k, (x, y, w, h) in enumerate(LY.PILLS):
        n = page * 4 + k
        off = (n == 19)
        _card(L, x, y, w, h,
             stroke_col=SUMI_MID if off else SUMI,
             fill_col=PAPER1 if off else PAPER0,
             fill_alpha=0.85,
             inner_gold=(not off), r=2.5)
        cy = y + h / 2
        if off:
            T.text_label(labels[n], x + w / 2, cy, 8.0, CRIMSON, FONT)
        else:
            acc = EFFECT_ACCENTS[n % len(EFFECT_ACCENTS)]
            petal_col = CRIMSON if acc == SAKURA else SAKURA
            center_col = GOLD if petal_col == CRIMSON else acc
            _blossom(L, x + 9.5, cy, 3.4, n * 0.4, petal_col, center_col)
            T.text_label(labels[n], x + 38, cy, 8.0, SUMI, FONT)
    _dots(T, 5, page, LY.DOTS_Y)
    return over(over(base, L.img()), T.img())


def colours(titled=True, bg=None, title=None, lang="fr"):
    title = title or LABELS[lang]["colours"]
    base = bg or background()
    L = Layer(W, H)
    T = Layer(W, H)
    _title(T, title)
    cols = [("RGB", None), ("R", hexc("d6334c")), ("O", hexc("e67e22")), ("Y", hexc("f2c94c")),
            ("G", hexc("3aa86b")), ("C", hexc("2cb5c4")), ("B", hexc("3466c4")),
            ("P", hexc("8c4ec4")), ("W", hexc("fffdf8"))]
    dark_text = {"O", "Y", "G", "C", "W"}
    for (lab, col), (cx, cy) in zip(cols, LY.COLOUR_CENTRES):
        c = L.c
        if col is None:
            rainbow = [hexc(h) for h in ("d6334c", "f2c94c", "3aa86b", "2cb5c4", "3466c4", "9b51e0")]
            for k, rc in enumerate(rainbow):
                c.new_path()
                c.move_to(cx, cy)
                c.arc(cx, cy, 8.6, k * math.pi / 3, (k + 1) * math.pi / 3)
                c.close_path()
                L.fill(rc)
        else:
            c.new_path()
            c.arc(cx, cy, 8.6, 0, 2 * math.pi)
            c.set_source(L.radgrad(cx - 2.2, cy - 2.2, 0, 9.5,
                                  [(0, mix(col, PAPER0, 0.35)), (1, col)]))
            c.fill()
        # Outer sumi ink ring at r=9.0 -> bottom pixel row 47/82 (2 px above bar)
        c.new_path()
        c.arc(cx, cy, 9.0, 0, 2 * math.pi)
        L.stroke(SUMI, 1.0)
        if col is None:
            T.text_outline("RGB", cx, cy, 6.2, PAPER0, SUMI, FONT, bold=True, ew=1.8)
        else:
            tcol = SUMI if lab in dark_text else PAPER0
            T.text_vcenter(lab, cx, cy, 8.2, tcol, FONT)
    return over(over(base, L.img()), T.img())


def _lang_glyph(L, cx, cy, col):
    L.text_vcenter("中", cx - 3.3, cy - 1.5, 7.6, col, "Noto Serif CJK SC")
    L.text_vcenter("En", cx + 3.5, cy + 3.0, 6.4, col, FONT)


GLYPHS = {
    "link": lambda L, x, y, c: gl.link(L, x, y, c, 1.2),
    "cycle": lambda L, x, y, c: gl.cycle(L, x, y, c, 1.2),
    "bulb": lambda L, x, y, c: gl.bulb(L, x, y, c, 1.2),
    "sparkle": lambda L, x, y, c: gl.sparkle(L, x, y, c),
    "sun_ring": lambda L, x, y, c: gl.sun_ring(L, x, y, c, 1.15),
    "dial": lambda L, x, y, c: gl.dial(L, x, y, c, 1.2),
    "speaker": lambda L, x, y, c: gl.speaker(L, x + 1.5, y, c, None, 1.15),
    "lang": _lang_glyph,
}

CONFIG_PAGES = [
    (("link", CRIMSON, "connect"), ("cycle", INDIGO, "layout")),
    (("bulb", GOLD, "effects"), ("sparkle", CRIMSON, "colours")),
    (("sun_ring", GOLD, "brightness"), ("dial", JADE, "speed")),
    (("speaker", SUMI, "volume"), ("lang", CRIMSON, "language")),
]


def config(left, right, page, titled=True, bg=None, title=None, lang="fr"):
    """left / right: (glyph name, colour, label); right may be None (one medallion, centred)."""
    base = bg or background()
    title = title or LABELS[lang]["config"]
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, title)
    cy = LY.CONFIG_ICON_Y
    pairs = ((left, LY.CONFIG_X[0]), (right, LY.CONFIG_X[1])) if right else ((left, LY.CONFIG_ONE_X),)
    for (glyph, col, lab), cx in pairs:
        _medallion(L, cx, cy, 13.0, fill_col=SAKURA_HI, ring_col=SUMI)
        GLYPHS[glyph](G, cx, cy, col)
        # +0.8 places baseline at y=76: gap 3 (no descender) or 1 (descender) above bar at y=79
        T.text_label(lab, cx, LY.CONFIG_LABEL_Y + 0.8, 8.0, SUMI, FONT)
    _dots(T, 4, page, LY.DOTS_Y)
    return over(over(over(base, L.img()), G.img()), T.img())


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
    _title(T, LABELS[lang]["connect"])
    items = [("usb", SUMI), ("24g", JADE), ("bt1", INDIGO),
            ("bt2", INDIGO), ("bt3", INDIGO), ("back", CRIMSON)]
    for k, (what, col) in enumerate(items):
        cx, cy = LY.CONNECT_CENTRES[k]
        x0, y0 = round(cx - 11.5), cy - 10              # 23 x 20 stamp, y1 = 49 / 81 (gap = 2)
        _card(L, x0, y0, 23, 20, stroke_col=SUMI, fill_col=PAPER0, fill_alpha=0.88,
             inner_gold=True, r=2.0)
        if what == "usb":
            gl.plug(G, cx, cy, col, 1.15)
        elif what == "24g":
            gl.dongle(G, cx, cy + 0.5, col, 1.05)
        elif what == "back":
            gl.back(G, cx + 0.5, cy - 0.5, col, 1.15)
        else:
            G.text_vcenter(what.upper(), cx, cy, 7.2, col, FONT)
    return over(over(over(base, L.img()), G.img()), T.img())


def pairing(mode, waves):
    """Bluetooth or 2.4 GHz pairing; wave animation stays strictly within rows 0..58."""
    base = background()
    col = INDIGO if mode == "bt" else JADE
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    cx, cy = 80, 31
    _medallion(L, cx, cy, 14.5, fill_col=SAKURA_HI, ring_col=SUMI)
    for i in range(waves):
        r = 20 + i * 5
        wcol = mix(col, CRIMSON, i / 3)
        for a0, a1 in ((math.pi * 0.80, math.pi * 1.20), (-math.pi * 0.20, math.pi * 0.20)):
            L.c.new_path()
            L.c.arc(cx, cy, r, a0, a1)
            L.stroke(wcol, 1.5)
    if mode == "bt":
        G.text_vcenter("BT", cx, cy, 11.0, col, FONT)
    else:
        G.c.save()
        G.c.translate(cx, cy)
        G.c.scale(1.3, 1.3)
        gl.dongle(G, 0, 0, col, 1.1)
        G.c.restore()

    # Static lower decoration (rows 59..95, sourced from waves=1 full screen)
    T.c.move_to(38, 68.5)
    T.c.line_to(122, 68.5)
    T.stroke(GOLD[:3] + (0.65,), 0.8)
    _blossom(T, 34, 68.5, 3.0, 0.2, SAKURA, CRIMSON)
    _blossom(T, 126, 68.5, 3.0, 1.0, SAKURA, CRIMSON)
    label = "Bluetooth" if mode == "bt" else "2.4 GHz"
    T.text_vcenter(label, 80, 79, 8.2, SUMI, FONT)
    return over(over(over(base, L.img()), G.img()), T.img())


def check(ok):
    base = background()
    col = JADE if ok else CRIMSON
    L = Layer(W, H)
    _medallion(L, 80, 44, 18.0, fill_col=SAKURA_HI if ok else PAPER1, ring_col=SUMI)
    (gl.check if ok else gl.cross)(L, 80, 44, col, 1.3, 2.5)
    if ok:
        _blossom(L, 62, 31, 4.0, 0.4, SAKURA, CRIMSON)
        _blossom(L, 98, 56, 3.8, 1.2, SAKURA_HI, GOLD)
    _hanko_seal(L, 76, 72, size=8, col=col)
    return over(base, L.img())


def system(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["system"])
    for txt, cx in zip(("WIN", "MAC"), LY.SYSTEM_X):
        x0, y0 = round(cx - 16), 43                     # 32 x 25 plaque, y1 = 67 (gap = 2 above bar 70)
        _card(L, x0, y0, 32, 25, stroke_col=SUMI, fill_col=PAPER0, fill_alpha=0.88,
             inner_gold=True, r=2.5)
        _blossom(L, x0 + 6, y0 + 6, 2.4, 0.3, SAKURA, CRIMSON)
        G.text_vcenter(txt, cx, y0 + 14.5, 8.8, SUMI, FONT)
    return over(over(over(base, L.img()), G.img()), T.img())


def language(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    t = LABELS[lang]
    _title(T, t["language"])
    cy = LY.LANGUAGE_Y
    for glyph, cx, lab in (("中", LY.LANGUAGE_X[0], t["chinese"]), ("En", LY.LANGUAGE_X[1], t["english"])):
        x0, y0 = round(cx - 13), cy - 12                # 26 x 24 ink stamp
        _card(L, x0, y0, 26, 24, stroke_col=SUMI, fill_col=PAPER0, fill_alpha=0.88,
             inner_gold=True, r=2.5)
        if glyph == "中":
            G.text_vcenter(glyph, cx, cy, 12.0, CRIMSON, "Noto Serif CJK SC")
        else:
            G.text_vcenter(glyph, cx, cy, 10.5, SUMI, FONT)
        # +1.2 places baseline at y=75: gap 3 (no descender) or 1 (descender) above bar at y=78
        T.text_label(lab, cx, LY.LANGUAGE_LABEL_Y + 1.2, 8.0, SUMI, FONT)
    return over(over(over(base, L.img()), G.img()), T.img())


def volume(titled, lang="fr", minus=True, plus=True):
    """Volume overlay; minus crop is (8, 43, 27x16), plus crop is (113, 40, 39x22)."""
    base = over(scene(), _panel_img())
    L, T = Layer(W, H), Layer(W, H)
    title = LABELS[lang]["volume"]
    tw = T.text_box(title, 10.5, FONT, bold=True)[2]
    R = Layer(W, H)
    _card(R, 3, 2, round(tw + 24), 19, stroke_col=SUMI, fill_col=PAPER0, fill_alpha=0.92,
         inner_gold=False, r=2.5)
    base = over(base, R.img())
    _title(T, title)

    # Central ink-and-sakura volume bar (strictly inside x=40..106, clear of both vol_key crops)
    L.rrect(40.5, 45.5, 65, 10, 5.0)
    L.c.set_source(L.lingrad(40, 0, 106, 0, [(0, SAKURA), (0.65, CRIMSON), (1, GOLD)]))
    L.c.fill_preserve()
    L.stroke(SUMI, 1.0)

    if minus:
        gl.speaker(L, 18, 51, SUMI, "-", 1.2)
    if plus:
        gl.speaker(L, 124, 51, SUMI, "+", 1.2)

    return over(over(base, L.img()), T.img())
