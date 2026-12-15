"""Style 1, « Néon » : synthwave, lignes lumineuses cyan / magenta sur fond violet nuit."""
import math
import os

from PIL import Image

import glyphs as gl
import layout as LY
from draw import Layer, hexc, mix, glow, over, W, H
from labels import LABELS, effect_labels

CYAN, MAG, VIO = hexc("19e6ff"), hexc("ff2bd6"), hexc("a855ff")
GRN, YEL, RED, ORA = hexc("39ff88"), hexc("ffe14d"), hexc("ff3b5c"), hexc("ff8a1f")
WHITE, DIM, DIMG = hexc("f4f0ff"), hexc("3b2b63"), hexc("5a4790")
BG0, BG1 = hexc("07040f"), hexc("170a30")
FONT = "Poppins"
NAME = "Néon"
HOME_PICTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                            "exemples", "gk600-demo-home.png")


# ---------------------------------------------------------------- backgrounds

def background(grid=True):
    L = Layer(W, H)
    c = L.c
    c.rectangle(0, 0, W, H)
    c.set_source(L.lingrad(0, 0, 0, H, [(0, BG0), (1, BG1)]))
    c.fill()
    if grid:
        hy = 66
        c.set_line_width(1)
        for k in range(-9, 10):                      # lines to the vanishing point
            c.move_to(80 + k * 4, hy)
            c.line_to(80 + k * 26, H + 2)
        for y in (69, 73, 79, 87):
            c.move_to(0, y + 0.5)
            c.line_to(W, y + 0.5)
        c.set_source_rgba(*MAG[:3], 0.10)
        c.stroke()
        c.move_to(0, hy + 0.5)
        c.line_to(W, hy + 0.5)
        c.set_source_rgba(*MAG[:3], 0.22)
        c.stroke()
    return L.img()


def home_background():
    return background()


def home_picture():
    return Image.open(HOME_PICTURE).convert("RGBA")


# ---------------------------------------------------------------- small icons

def _frame(L, x, y, w, h, col, on):
    L.rrect(x + 0.5, y + 0.5, w - 1, h - 1, 4)
    if on:
        L.fill(col[:3] + (0.13,), keep=True)
    L.stroke(col if on else DIM, 1)


def _lock(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2.5, 3, math.pi, 2 * math.pi)
    c.line_to(cx + 3, cy)
    c.move_to(cx - 3, cy)
    c.line_to(cx - 3, cy - 2.5)
    L.stroke(col, 1.3)
    L.rrect(cx - 4.5, cy - 0.5, 9, 7, 1.5)
    L.fill(col)
    c.arc(cx, cy + 2.5, 1.1, 0, 2 * math.pi)
    L.fill(BG0)


def indicator(kind, on):
    """21 x 20: 'A', '1', 'lock', 'WIN', 'MAC'."""
    col = {"A": YEL, "1": YEL, "lock": ORA, "WIN": CYAN, "MAC": CYAN}[kind]
    L = Layer(21, 20)
    _frame(L, 0, 0, 21, 20, col, on)
    G = Layer(21, 20)
    g = col if on else DIMG
    if kind in ("A", "1"):
        G.text_vcenter(kind, 10.5, 10, 12, g, FONT)
    elif kind == "lock":
        _lock(G, 10.5, 9.5, g)
    else:
        G.text_vcenter(kind, 10.5, 10, 7, g, FONT)
    if on:
        return over(glow(L.img(), 1.1, 1.2), glow(G.img(), 0.7, 0.45))
    return over(L.img(), G.img())


def battery(level):
    """25 x 13: level 0..5, or 'charge'."""
    L = Layer(25, 13)
    frame = RED if level == 0 else CYAN
    L.rrect(0.5, 1.5, 21, 10, 2.5)
    L.stroke(frame, 1)
    L.rrect(22, 4.5, 2.5, 4, 1)
    L.fill(frame)
    if level == "charge":
        L.poly([(13.6, 1.6), (6.6, 7.6), (10.6, 7.6), (9.0, 11.6), (16.0, 5.4), (11.8, 5.4)])
        L.fill(YEL)
    else:
        for i in range(level):
            if level == 1:
                col = RED
            elif level == 2:
                col = YEL
            else:
                col = mix(GRN, CYAN, i / 4)
            L.rrect(2.5 + i * 3.75, 3.5, 3, 6, 0.8)
            L.fill(col)
    return glow(L.img(), 0.9, 0.9)


def _plug(L, cx, col):
    c = L.c
    c.new_path()
    c.move_to(cx, 16.5)
    c.line_to(cx, 12.5)
    L.stroke(col, 1.3)
    L.rrect(cx - 3.5, 6.5, 7, 6, 1.5)
    L.stroke(col, 1.2)
    for dx in (-1.5, 1.5):
        c.move_to(cx + dx, 6.5)
        c.line_to(cx + dx, 3.5)
    L.stroke(col, 1.1)


def _waves(L, cx, col):
    c = L.c
    c.new_path()
    c.arc(cx, 14.5, 1.3, 0, 2 * math.pi)
    L.fill(col)
    for r in (4.5, 8):
        c.new_path()
        c.arc(cx, 14.5, r, -math.pi * 0.78, -math.pi * 0.22)
        L.stroke(col, 1.3)


def connection(active, bt):
    """64 x 20: active in 'usb', '24g', 'bt' or None; bt = 1..3 or None."""
    L = Layer(64, 20)
    G = Layer(64, 20)
    specs = [("usb", VIO), ("24g", GRN), ("bt", CYAN)]
    for k, (mode, col) in enumerate(specs):
        x = k * 22
        on = active == mode
        _frame(L, x, 0, 20, 20, col, on)
        g = col if on else DIMG
        if mode == "usb":
            _plug(G, x + 10, g)
        elif mode == "24g":
            _waves(G, x + 10, g)
        else:
            G.text_vcenter("BT" + (str(bt) if bt else ""), x + 10, 10, 7.5 if bt else 8.5, g, FONT)
    return over(glow(L.img(), 1.1, 1.1), glow(G.img(), 0.7, 0.45 if active else 0.0))


# ---------------------------------------------------------------- menus

def _title(L, s):
    L.text(s, 7, 14, 11, CYAN, FONT)
    w = L.text_box(s, 11, FONT)[2]
    L.c.move_to(7, 17.5)
    L.c.line_to(7 + w, 17.5)
    L.c.set_source(L.lingrad(7, 0, 7 + w, 0, [(0, MAG), (1, MAG[:3] + (0,))]))
    L.c.set_line_width(1)
    L.c.stroke()


def _dots(L, n, cur, y=88):
    x0 = 80 - (n - 1) * 3.5
    for i in range(n):
        L.c.new_path()
        L.c.arc(x0 + i * 7, y, 1.6 if i == cur else 1.1, 0, 2 * math.pi)
        L.fill(CYAN if i == cur else DIM)


def _sun(L, cx, cy, r, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(col)
    for k in range(8):
        a = k * math.pi / 4
        c.move_to(cx + math.cos(a) * (r + 1.5), cy + math.sin(a) * (r + 1.5))
        c.line_to(cx + math.cos(a) * (r + 3), cy + math.sin(a) * (r + 3))
    L.stroke(col, 1)


def _chevrons(L, cx, cy, n, col):
    c = L.c
    c.new_path()
    for i in range(n):
        x = cx - (n - 1) * 2 + i * 4
        c.move_to(x - 1.5, cy - 3)
        c.line_to(x + 1.5, cy)
        c.line_to(x - 1.5, cy + 3)
    L.stroke(col, 1.3)


def gauge(kind, pct, bg=None):
    """Brightness ('light') or speed ('speed') gauge, pct 0..100, over the home scene."""
    base = bg or over(scene(), _panel_img())
    L = Layer(W, H)
    c0, c1 = (ORA, YEL) if kind == "light" else (VIO, MAG)
    if kind == "light":
        _sun(L, 13, 48, 2.2, ORA)
        _sun(L, 147, 48, 3.4, YEL)
    else:
        _chevrons(L, 13, 48, 1, VIO)
        _chevrons(L, 147, 48, 3, MAG)
    L.rrect(26, 42, 108, 12, 6)
    L.fill(hexc("1a1033"), keep=True)
    L.stroke(DIM, 1)
    fw = max(12, 108 * pct / 100)
    F = Layer(W, H)
    if pct > 0:
        F.rrect(26, 42, fw, 12, 6)
        F.c.set_source(F.lingrad(26, 0, 134, 0, [(0, c0), (1, c1)]))
        F.c.fill()
    # when the level changes, the firmware redraws rows 40-95 only (element 0x67): what changes
    # with the level, the fill's glow included, must stay below row 40
    fill = glow(F.img(), 1.6, 1.3)
    a = fill.getchannel("A")
    a.paste(0, (0, 0, W, 40))
    fill.putalpha(a)
    lights = over(glow(L.img(), 1.6, 1.3), fill)
    T = Layer(W, H)
    label = f"{pct} %"
    if fw >= 34:
        T.text_vcenter(label, 26 + fw / 2, 48, 8, hexc("1a0b2e"), FONT)
    else:
        T.text_vcenter(label, 26 + fw + 14, 48, 8, WHITE, FONT)
    return over(over(base, lights), T.img())


PILL_COLS = [CYAN, MAG, VIO, GRN, YEL, ORA]
BAR = WHITE                                           # the firmware's selection bar (layout.py)


def effects(page, titled=True, labels=None, bg=None, lang="fr"):
    """One of the 5 effect pages (4 pills each); labels: 20 texts, the last one is 'off'."""
    base = bg or background()
    labels = labels or effect_labels(lang)
    L = Layer(W, H)
    T = Layer(W, H)
    _title(T, LABELS[lang]["effects"])                # both menu sets: same layout, with the title
    for k, (x, y, w, h) in enumerate(LY.PILLS):        # where the firmware draws its selection bar
        n = page * 4 + k
        col = DIMG if n == 19 else PILL_COLS[n % len(PILL_COLS)]
        L.rrect(x + 0.5, y + 0.5, w - 1, h - 1, (h - 1) / 2)
        L.fill(col[:3] + (0.16,), keep=True)
        L.stroke(col, 1)
        T.text_label(labels[n], x + w / 2, y + h / 2, 8, WHITE if n == 19 else col, FONT)
    _dots(T, 5, page, LY.DOTS_Y)
    return over(over(base, glow(L.img(), 1.4, 1.2)), glow(T.img(), 0.8, 0.6))


def colours(titled=True, bg=None, title=None, lang="fr"):
    title = title or LABELS[lang]["colours"]
    base = bg or background()
    L = Layer(W, H)
    T = Layer(W, H)
    _title(T, title)
    cols = [("RGB", None), ("R", hexc("ff2b4a")), ("O", hexc("ff8a1f")), ("Y", hexc("ffe14d")),
            ("G", hexc("39ff6a")), ("C", hexc("19e6ff")), ("B", hexc("2f6bff")),
            ("P", hexc("b44dff")), ("W", hexc("f4f0ff"))]
    for (lab, col), (cx, cy) in zip(cols, LY.COLOUR_CENTRES):
        c = L.c
        if col is None:
            rainbow = [hexc(h) for h in ("ff2b4a", "ffe14d", "39ff6a", "19e6ff", "2f6bff", "ff2bd6")]
            for k, rc in enumerate(rainbow):
                c.new_path()
                c.move_to(cx, cy)
                c.arc(cx, cy, 9, k * math.pi / 3, (k + 1) * math.pi / 3)
                c.close_path()
                L.fill(rc)
            T.text_outline("RGB", cx, cy, 6.5, WHITE, hexc("0b0616"), FONT, 1.8)
        else:
            c.new_path()
            c.arc(cx, cy, 9, 0, 2 * math.pi)
            L.c.set_source(L.radgrad(cx - 2, cy - 2, 0, 10, [(0, mix(col, WHITE, 0.45)), (1, col)]))
            L.c.fill()
            T.text_vcenter(lab, cx, cy, 8.5, hexc("0b0616"), FONT)
    return over(over(base, glow(L.img(), 1.8, 0.9)), T.img())


def _bulb(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2, 5, math.pi * 0.8, math.pi * 2.2)
    c.line_to(cx + 2.2, cy + 4)
    c.line_to(cx - 2.2, cy + 4)
    c.close_path()
    L.stroke(col, 1.3)
    c.move_to(cx - 2, cy + 6)
    c.line_to(cx + 2, cy + 6)
    L.stroke(col, 1.3)
    c.move_to(cx - 1.5, cy - 1)
    c.line_to(cx, cy + 1)
    c.line_to(cx + 1.5, cy - 1)
    L.stroke(col, 1)


def _sparkle(L, cx, cy, col):
    pts = []
    for k in range(8):
        a = -math.pi / 2 + k * math.pi / 4
        r = 7 if k % 2 == 0 else 2.2
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    L.poly(pts)
    L.fill(col)
    for dx, dy in ((6, -5), (-6, 5)):
        L.c.new_path()
        L.c.arc(cx + dx, cy + dy, 1, 0, 2 * math.pi)
        L.fill(col)


GLYPHS = {"bulb": _bulb, "sparkle": _sparkle}


def config(left, right, page, titled=True, bg=None, title=None, lang="fr"):
    """left / right: (glyph name, colour, label); right may be None (one medallion, centred)."""
    base = bg or background()
    title = title or LABELS[lang]["config"]
    L = Layer(W, H)
    G = Layer(W, H)
    T = Layer(W, H)
    _title(T, title)
    cy = LY.CONFIG_ICON_Y
    pairs = ((left, LY.CONFIG_X[0]), (right, LY.CONFIG_X[1])) if right else ((left, LY.CONFIG_ONE_X),)
    for (glyph, col, lab), cx in pairs:
        L.c.new_path()
        L.c.arc(cx, cy, 13, 0, 2 * math.pi)
        L.fill(col[:3] + (0.14,), keep=True)
        L.stroke(col, 1.4)
        GLYPHS[glyph](G, cx, cy, col)
        T.text_label(lab, cx, LY.CONFIG_LABEL_Y, 8, WHITE, FONT)
    _dots(T, 4, page, LY.DOTS_Y)
    return over(over(over(base, glow(L.img(), 1.6, 1.2)), glow(G.img(), 1.0, 0.8)), T.img())


# ---------------------------------------------------------------- the other screens

def scene():
    """The home screen without its icons: the background behind the gauges."""
    return over(home_background(), home_picture(), (0, 0))


def _panel(L):
    L.rrect(5.5, 34.5, 149, 29, 8)
    L.fill(hexc("090414", 0.80), keep=True)
    L.stroke(MAG[:3] + (0.45,), 1)


GLYPHS.update({
    "link": lambda L, x, y, c: gl.link(L, x, y, c, 1.3),
    "cycle": lambda L, x, y, c: gl.cycle(L, x, y, c, 1.3),
    "sun_ring": lambda L, x, y, c: gl.sun_ring(L, x, y, c, 1.2),
    "dial": lambda L, x, y, c: gl.dial(L, x, y, c, 1.3),
    "speaker": lambda L, x, y, c: gl.speaker(L, x + 1.5, y, c, None, 1.2),
    "lang": lambda L, x, y, c: gl.lang(L, x, y, c),
})

CONFIG_PAGES = [
    (("link", RED, "connect"), ("cycle", CYAN, "layout")),
    (("bulb", ORA, "effects"), ("sparkle", MAG, "colours")),
    (("sun_ring", CYAN, "brightness"), ("dial", VIO, "speed")),
    (("speaker", YEL, "volume"), ("lang", VIO, "language")),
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
    _title(T, LABELS[lang]["connect"])
    items = [("usb", VIO), ("24g", GRN), ("bt1", CYAN), ("bt2", CYAN), ("bt3", CYAN), ("back", WHITE)]
    for k, (what, col) in enumerate(items):
        cx, cy = LY.CONNECT_CENTRES[k]
        _frame(L, cx - 11.5, cy - 10, 23, 20, col, True)
        if what == "usb":
            gl.plug(G, cx, cy, col, 1.2)
        elif what == "24g":
            gl.dongle(G, cx, cy + 0.5, col, 1.1)
        elif what == "back":
            gl.back(G, cx + 0.5, cy - 0.5, col, 1.2)
        else:
            G.text_vcenter(what.upper(), cx, cy, 7.5, col, FONT)
    return over(over(over(base, glow(L.img(), 1.2, 1.1)), glow(G.img(), 0.7, 0.45)), glow(T.img(), 0.8, 0.6))


def pairing(mode, waves):
    base = background()
    col = CYAN if mode == "bt" else GRN
    L, G = Layer(W, H), Layer(W, H)
    cx, cy = 80, 33
    L.c.arc(cx, cy, 15, 0, 2 * math.pi)
    L.fill(col[:3] + (0.18,), keep=True)
    L.stroke(col, 1.6)
    for i in range(waves):
        r = 21 + i * 5
        for a0, a1 in ((math.pi * 0.80, math.pi * 1.20), (-math.pi * 0.20, math.pi * 0.20)):
            L.c.new_path()
            L.c.arc(cx, cy, r, a0, a1)
            L.stroke(col, 1.6)
    if mode == "bt":
        G.text_vcenter("BT", cx, cy, 12, WHITE, FONT)
    else:
        G.c.save()
        G.c.translate(cx, cy)
        G.c.scale(1.35, 1.35)
        gl.dongle(G, 0, 0, WHITE, 1.1)
        G.c.restore()
    return over(over(base, glow(L.img(), 1.6, 1.3)), glow(G.img(), 0.7, 0.5))


def check(ok):
    base = background()
    col = CYAN if ok else RED
    L = Layer(W, H)
    L.c.arc(80, 46, 18, 0, 2 * math.pi)
    L.fill(col[:3] + (0.16,), keep=True)
    L.stroke(col, 1.8)
    (gl.check if ok else gl.cross)(L, 80, 46, col if ok else col, 1.35, 2.6)
    return over(base, glow(L.img(), 1.8, 1.4))


def system(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["system"])
    cy = LY.SYSTEM_Y
    for txt, cx in zip(("WIN", "MAC"), LY.SYSTEM_X):
        L.rrect(cx - 15.5, cy - 12, 31, 24, 5)
        L.fill(CYAN[:3] + (0.13,), keep=True)
        L.stroke(CYAN, 1.2)
        G.text_vcenter(txt, cx, cy, 9, CYAN, FONT)
    return over(over(over(base, glow(L.img(), 1.3, 1.2)), glow(G.img(), 0.7, 0.45)), glow(T.img(), 0.8, 0.6))


def language(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    t = LABELS[lang]
    _title(T, t["language"])
    cy = LY.LANGUAGE_Y
    for glyph, cx, lab in (("中", LY.LANGUAGE_X[0], t["chinese"]), ("En", LY.LANGUAGE_X[1], t["english"])):
        L.rrect(cx - 12.5, cy - 11.5, 25, 23, 5)
        L.fill(VIO[:3] + (0.15,), keep=True)
        L.stroke(VIO, 1.2)
        if glyph == "中":
            G.text_vcenter(glyph, cx, cy, 12, VIO, "Noto Sans CJK SC")
        else:
            G.text_vcenter(glyph, cx, cy, 10, VIO, FONT)
        T.text_label(lab, cx, LY.LANGUAGE_LABEL_Y, 8, WHITE, FONT)
    return over(over(over(base, glow(L.img(), 1.2, 1.1)), glow(G.img(), 0.7, 0.4)), T.img())


def volume(titled, lang="fr", minus=True, plus=True):
    base = over(scene(), _panel_img())
    L, T = Layer(W, H), Layer(W, H)
    w = T.text_box(LABELS[lang]["volume"], 11, FONT)[2]
    R = Layer(W, H)
    R.rrect(2.5, 2.5, w + 10, 18, 5)
    R.fill(hexc("090414", 0.80))
    base = over(base, R.img())
    _title(T, LABELS[lang]["volume"])
    L.rrect(40, 45, 66, 11, 5.5)
    L.c.set_source(L.lingrad(40, 0, 106, 0, [(0, CYAN), (1, MAG)]))
    L.c.fill()
    if minus:
        gl.speaker(L, 18, 51, WHITE, "-", 1.2)
    if plus:
        gl.speaker(L, 124, 51, WHITE, "+", 1.2)
    return over(over(base, glow(L.img(), 1.2, 0.9)), glow(T.img(), 0.8, 0.6))


def _panel_img():
    P = Layer(W, H)
    _panel(P)
    return P.img()
