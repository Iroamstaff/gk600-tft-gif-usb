"""Style: « Terminal » — green phosphor CRT, crisp box-drawing frames, subtle scanlines."""
import math

from PIL import Image

import glyphs as gl
import layout as LY
from draw import Layer, hexc, mix, glow, over, W, H
from labels import LABELS, effect_labels

# Palette: P31 green phosphor CRT with amber/cyan/red telemetry accents
BG0, BG1 = hexc("020804"), hexc("06160b")
PHOS_DARK = hexc("0e3b1c")
PHOS_DIM = hexc("248f48")       # luminance > 95 so selection-bar checks see dimmed edges cleanly
PHOS = hexc("28f066")
PHOS_HI = hexc("b8ffd0")
AMBER = hexc("ffb833")
CYAN = hexc("36f0d8")
ERR = hexc("ff4558")

BAR = PHOS_HI
FONT = "JetBrains Mono"
NAME = "Terminal"


# ---------------------------------------------------------------- CRT helpers

def _scanlines(w, h, alpha=0.22):
    """Deterministic CRT scanlines on odd rows."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    a = int(255 * alpha)
    for y in range(1, h, 2):
        for x in range(w):
            px[x, y] = (0, 0, 0, a)
    return img


_SCAN_FULL = _scanlines(W, H, 0.22)
_SCAN_HOME = _scanlines(W, 65, 0.18)


def _crt_base(w, h):
    """Dark phosphor glass backdrop with subtle central glow."""
    L = Layer(w, h)
    L.c.rectangle(0, 0, w, h)
    L.c.set_source(L.radgrad(w / 2, h / 2, 4, max(w, h) * 0.72, [(0, BG1), (1, BG0)]))
    L.c.fill()
    return L.img()


def _box(L, x, y, w, h, col, fill_alpha=0.0, corner_col=None, corner_len=2):
    """Pixel-aligned terminal box frame inside [x, x + w) x [y, y + h)."""
    c = L.c
    c.new_path()
    c.rectangle(x + 0.5, y + 0.5, w - 1, h - 1)
    if fill_alpha > 0:
        L.fill(col[:3] + (fill_alpha,), keep=True)
    L.stroke(col, 1.0)
    if corner_col and corner_len > 0:
        x0, y0 = x + 0.5, y + 0.5
        x1, y1 = x + w - 0.5, y + h - 0.5
        d = corner_len
        for (px, py, dx, dy) in ((x0, y0, d, d), (x1, y0, -d, d),
                                (x0, y1, d, -d), (x1, y1, -d, -d)):
            c.new_path()
            c.move_to(px + dx, py)
            c.line_to(px, py)
            c.line_to(px, py + dy)
            L.stroke(corner_col, 1.0)


def _sglow(img, radius=0.85, strength=0.65):
    """Tight phosphor halo that stays crisp in RGB565 and never bleeds into bars."""
    return glow(img, radius, strength)


# ---------------------------------------------------------------- backgrounds

def background():
    """Full 160 x 96 menu background with CRT scanlines and subtle terminal bezel."""
    img = _crt_base(W, H)
    F = Layer(W, H)
    _box(F, 1, 1, W - 2, H - 2, PHOS_DARK, corner_col=PHOS_DIM[:3] + (0.65,), corner_len=4)
    img.alpha_composite(F.img())
    img.alpha_composite(_SCAN_FULL)
    return img


def home_background():
    """Full 160 x 96 home screen base; lower dock hosts the six status icons cleanly."""
    img = _crt_base(W, H)
    L = Layer(W, H)
    c = L.c
    # Dock divider below the 160 x 65 home picture
    c.move_to(2, 66.5)
    c.line_to(W - 2, 66.5)
    L.stroke(PHOS_DIM, 1.0)
    # Corner ticks on the dock bar
    for x in (2.5, W - 2.5):
        c.move_to(x, 65)
        c.line_to(x, 69)
        L.stroke(PHOS, 1.0)
    # Subtle column dividers between icon slots (rows 67..69 and 92..94, clear of icons 71..90)
    for x in (25.5, 90.5, 134.5):
        c.move_to(x, 67)
        c.line_to(x, 69)
        c.move_to(x, 92)
        c.line_to(x, 94)
        L.stroke(PHOS_DARK, 1.0)
    # Bottom bezel line
    c.move_to(2, 94.5)
    c.line_to(W - 2, 94.5)
    L.stroke(PHOS_DARK, 1.0)
    img.alpha_composite(L.img())
    img.alpha_composite(_SCAN_FULL)
    return img


def home_picture():
    """160 x 65 home picture: command prompt and ASCII-art landscape.
    Top-right (131..156, 10..23) is kept dark and calm for the battery icon.
    """
    w, h = W, 65
    img = _crt_base(w, h)

    # Outer terminal window frame (open/calm around top-right battery zone)
    F = Layer(w, h)
    c = F.c
    c.move_to(1.5, h - 1.5)
    c.line_to(1.5, 1.5)
    c.line_to(w - 1.5, 1.5)
    c.line_to(w - 1.5, h - 1.5)
    F.stroke(PHOS_DARK, 1.0)
    # Header tag on top-left
    F.c.rectangle(7, 0, 48, 5)
    F.fill(BG0)
    F.text("[TTY0]", 9, 5.5, 6.2, PHOS_DIM, FONT, bold=True)
    img.alpha_composite(F.img())

    # Prompt line (ends around x=92, well clear of battery at x=131..156)
    P = Layer(w, h)
    P.text("$", 6, 16, 7.5, AMBER, FONT, bold=True)
    P.text("./vista.asc", 14, 16, 7.5, PHOS, FONT, bold=True)
    # Glowing block cursor
    P.c.rectangle(68, 10, 4.5, 6.5)
    P.fill(PHOS_HI)
    img.alpha_composite(_sglow(P.img(), 0.9, 0.7))

    # Distant ASCII sky & mountains (right side kept low and quiet below y=26)
    D = Layer(w, h)
    for sx, sy, ch in ((12, 26, "*"), (34, 24, "."), (57, 27, "+"),
                      (84, 25, "."), (108, 28, "*")):
        D.text(ch, sx, sy, 6.5, PHOS_DIM, FONT, bold=False)
    # Crescent moon in ASCII on the left
    D.text("(", 20, 30, 8.5, AMBER, FONT, bold=True)
    # Far peaks
    D.text("    /\\        /\\", 18, 37, 6.8, PHOS_DIM, FONT, bold=False)
    D.text("   /  \\  /\\  /  \\    /\\", 14, 43, 6.8, PHOS_DIM, FONT, bold=False)
    img.alpha_composite(D.img())

    # Foreground ASCII ridge, pines, and water ripples
    A = Layer(w, h)
    A.text(" /\\    /\\  /\\      /\\   /\\", 6, 49, 6.8, PHOS, FONT, bold=True)
    A.text("/  \\__/  \\/  \\____/  \\_/  \\", 6, 54, 6.8, PHOS, FONT, bold=True)
    A.text("==~~====~~~====~~===~~~===", 6, 61, 6.8, PHOS_DIM, FONT, bold=True)
    # Bright highlights on mountain crests
    A.text("^", 45, 36, 6.5, PHOS_HI, FONT, bold=True)
    A.text("^", 98, 41, 6.5, PHOS_HI, FONT, bold=True)
    img.alpha_composite(_sglow(A.img(), 0.9, 0.55))

    img.alpha_composite(_SCAN_HOME)
    return img


def scene():
    """The home screen without its icons: backdrop behind gauges and volume."""
    return over(home_background(), home_picture(), (0, 0))


# ---------------------------------------------------------------- small icons

def _lock(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.move_to(cx - 2.8, cy - 0.5)
    c.line_to(cx - 2.8, cy - 3.5)
    c.line_to(cx + 2.8, cy - 3.5)
    c.line_to(cx + 2.8, cy - 0.5)
    L.stroke(col, 1.3)
    L.c.rectangle(cx - 4.5, cy - 0.5, 9, 6.5)
    L.fill(col)
    L.c.rectangle(cx - 1, cy + 1.5, 2, 2.5)
    L.fill(BG0)


def indicator(kind, on):
    """21 x 20: 'A', '1', 'lock', 'WIN', 'MAC'."""
    col = {"A": PHOS, "1": PHOS, "lock": AMBER, "WIN": CYAN, "MAC": CYAN}[kind]
    L = Layer(21, 20)
    _box(L, 0, 0, 21, 20, col if on else PHOS_DARK,
        fill_alpha=0.16 if on else 0.0,
        corner_col=PHOS_HI if on else None, corner_len=2)
    G = Layer(21, 20)
    g = col if on else PHOS_DIM[:3] + (0.60,)
    if kind in ("A", "1"):
        G.text_vcenter(kind, 10.5, 10, 11, g, FONT)
    elif kind == "lock":
        _lock(G, 10.5, 9.8, g)
    else:
        G.text_vcenter(kind, 10.5, 10, 6.8, g, FONT)
    if on:
        return over(_sglow(L.img(), 0.9, 0.8), _sglow(G.img(), 0.7, 0.5))
    return over(L.img(), G.img())


def battery(level):
    """25 x 13: level 0..5, or 'charge'."""
    L = Layer(25, 13)
    frame = ERR if level == 0 else PHOS
    # Dark backing so the battery reads cleanly over any home picture
    L.c.rectangle(0.5, 1.5, 21, 10)
    L.fill(BG0[:3] + (0.88,), keep=True)
    L.stroke(frame, 1.0)
    L.c.rectangle(22, 4.5, 2.5, 4)
    L.fill(frame)
    if level == "charge":
        L.poly([(13.4, 2.0), (7.0, 7.2), (10.8, 7.2), (9.2, 11.2), (15.6, 5.8), (11.8, 5.8)])
        L.fill(AMBER)
    else:
        for i in range(level):
            if level == 1:
                col = ERR
            elif level == 2:
                col = AMBER
            else:
                col = mix(PHOS, PHOS_HI, i / 4)
            L.c.rectangle(2.5 + i * 3.75, 3.5, 2.8, 6)
            L.fill(col)
    return _sglow(L.img(), 0.8, 0.75)


def connection(active, bt):
    """64 x 20: active in 'usb', '24g', 'bt' or None; bt = 1..3 or None."""
    L = Layer(64, 20)
    G = Layer(64, 20)
    specs = [("usb", PHOS), ("24g", AMBER), ("bt", CYAN)]
    for k, (mode, col) in enumerate(specs):
        x = k * 22
        on = active == mode
        _box(L, x, 0, 20, 20, col if on else PHOS_DARK,
            fill_alpha=0.16 if on else 0.0,
            corner_col=PHOS_HI if on else None, corner_len=2)
        g = col if on else PHOS_DIM[:3] + (0.60,)
        if mode == "usb":
            gl.plug(G, x + 10, 10, g, 1.15)
        elif mode == "24g":
            gl.waves(G, x + 10, 10, g, 1.15)
        else:
            lab = "BT" + (str(bt) if bt else "")
            G.text_vcenter(lab, x + 10, 10, 7.0 if bt else 8.0, g, FONT)
    return over(_sglow(L.img(), 0.9, 0.8), _sglow(G.img(), 0.7, 0.5 if active else 0.0))


# ---------------------------------------------------------------- menus

def _title(L, s):
    """Terminal command-prompt header: '> Title█' with horizontal rule."""
    L.text(">", 6, 14, 9.5, AMBER, FONT, bold=True)
    L.text(s, 14, 14, 9.5, PHOS_HI, FONT, bold=True)
    tw = L.text_box(s, 9.5, FONT, bold=True)[2]
    # Small block cursor right after title
    cx = min(W - 10, round(16 + tw))
    L.c.rectangle(cx, 7.5, 3.5, 6.5)
    L.fill(PHOS)
    # Full-width separator rule
    L.c.move_to(6, 18.5)
    L.c.line_to(W - 6, 18.5)
    L.stroke(PHOS_DARK, 1.0)
    L.c.move_to(6, 18.5)
    L.c.line_to(min(W - 6, cx + 4), 18.5)
    L.stroke(PHOS_DIM, 1.0)


def _dots(L, n, cur, y=LY.DOTS_Y):
    x0 = 80 - (n - 1) * 4.5
    for i in range(n):
        cx = x0 + i * 9
        if i == cur:
            L.c.rectangle(cx - 2, y - 1.5, 4, 3)
            L.fill(PHOS_HI)
        else:
            L.c.rectangle(cx - 1.2, y - 1.0, 2.4, 2)
            L.fill(PHOS_DIM)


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
    P = Layer(W, H)
    _box(P, 5, 34, 150, 30, PHOS_DIM, fill_alpha=0.0, corner_col=PHOS, corner_len=3)
    P.c.rectangle(6, 35, 148, 28)
    P.fill(BG0[:3] + (0.88,))
    _box(P, 5, 34, 150, 30, PHOS_DIM, fill_alpha=0.0, corner_col=PHOS, corner_len=3)
    return P.img()


def gauge(kind, pct, bg=None):
    """Brightness ('light') or speed ('speed') gauge, pct 0..100, over the home scene.
    Rows 0..39 are strictly identical across all 6 levels (firmware redraws rows 40..95 only).
    """
    base = bg or over(scene(), _panel_img())
    # Static part (icons + empty segmented track)
    S = Layer(W, H)
    c0, c1 = (AMBER, PHOS_HI) if kind == "light" else (PHOS, CYAN)
    if kind == "light":
        gl.sun(S, 14, 49, 2.0, AMBER, 1.0)
        gl.sun(S, 146, 49, 3.0, PHOS_HI, 1.0)
    else:
        _chevrons(S, 14, 49, 1, PHOS_DIM)
        _chevrons(S, 146, 49, 3, CYAN)
    _box(S, 23, 43, 84, 12, PHOS_DIM, fill_alpha=0.0)
    S.c.rectangle(24, 44, 82, 10)
    S.fill(BG0)
    # Unlit segment ticks
    for i in range(10):
        S.c.rectangle(26 + i * 8, 48, 5, 2)
        S.fill(PHOS_DARK)

    # Dynamic part (lit segments + percentage readout, strictly inside rows 40..95)
    D = Layer(W, H)
    lit = int(round(pct / 10))
    for i in range(lit):
        col = mix(c0, c1, i / 9) if lit > 1 else c0
        D.c.rectangle(25.5 + i * 8, 45.5, 6, 7)
        D.fill(col)
    dyn_glow = _sglow(D.img(), 1.1, 0.9)
    # Guarantee rows 0..39 have zero dynamic alpha
    a = dyn_glow.getchannel("A")
    a.paste(0, (0, 0, W, 40))
    dyn_glow.putalpha(a)

    T = Layer(W, H)
    T.text_vcenter(f"{pct}%", 123, 49, 7.8, PHOS_HI, FONT)
    ta = T.img()
    a_t = ta.getchannel("A")
    a_t.paste(0, (0, 0, W, 40))
    ta.putalpha(a_t)

    return over(over(over(base, _sglow(S.img(), 0.7, 0.5)), dyn_glow), ta)


def effects(page, titled=True, labels=None, bg=None, lang="fr"):
    """One of the 5 effect pages (4 boxes each); labels: 20 texts, the last one is 'off'."""
    base = bg or background()
    labels = labels or effect_labels(lang)
    L = Layer(W, H)
    T = Layer(W, H)
    _title(T, LABELS[lang]["effects"])
    for k, (x, y, w, h) in enumerate(LY.PILLS):
        n = page * 4 + k
        off = (n == 19)
        bcol = PHOS_DIM if off else PHOS
        _box(L, x, y, w, h, bcol, fill_alpha=0.08 if off else 0.14,
            corner_col=AMBER if off else PHOS_HI, corner_len=2)
        cy = y + h / 2
        if off:
            T.text_label(labels[n], x + w / 2, cy, 7.5, AMBER, FONT)
        else:
            T.text_label(">", x + 6, cy, 7.2, AMBER, FONT)
            T.text_label(labels[n], x + 36, cy, 7.5, PHOS_HI, FONT)
    _dots(T, 5, page, LY.DOTS_Y)
    return over(over(base, _sglow(L.img(), 0.85, 0.65)), T.img())


def colours(titled=True, bg=None, title=None, lang="fr"):
    title = title or LABELS[lang]["colours"]
    base = bg or background()
    L = Layer(W, H)
    T = Layer(W, H)
    _title(T, title)
    cols = [("RGB", None), ("R", hexc("ff3855")), ("O", hexc("ff9426")), ("Y", hexc("ffe04d")),
            ("G", hexc("28f066")), ("C", hexc("2ef0e0")), ("B", hexc("4585ff")),
            ("P", hexc("c066ff")), ("W", hexc("f0fff5"))]
    for (lab, col), (cx, cy) in zip(cols, LY.COLOUR_CENTRES):
        x0, y0 = round(cx - 9.5), round(cy - 9.5)       # 19 x 19 pixel-aligned tile, bottom 2 px above bar
        if col is None:
            stripes = [hexc(h) for h in ("ff3855", "ffe04d", "28f066", "2ef0e0", "4585ff", "c066ff")]
            sw = 15.0 / len(stripes)
            for idx, sc in enumerate(stripes):
                L.c.rectangle(x0 + 2 + idx * sw, y0 + 2, sw + 0.3, 15)
                L.fill(sc)
            _box(L, x0, y0, 19, 19, PHOS_HI, fill_alpha=0.0, corner_col=PHOS_HI, corner_len=2)
            T.text_outline("RGB", cx, cy, 6.0, PHOS_HI, BG0, FONT, bold=True, ew=1.8)
        else:
            L.c.rectangle(x0 + 2, y0 + 2, 15, 15)
            L.fill(col)
            _box(L, x0, y0, 19, 19, mix(col, PHOS_HI, 0.35), fill_alpha=0.0,
                corner_col=PHOS_HI, corner_len=2)
            T.text_vcenter(lab, cx, cy, 8.5, BG0, FONT)
    return over(over(base, _sglow(L.img(), 0.85, 0.6)), T.img())


def _lang_glyph(L, cx, cy, col):
    L.text_vcenter("中", cx - 3.4, cy - 1.5, 7.5, col, "Noto Sans CJK SC")
    L.text_vcenter("En", cx + 3.6, cy + 3.0, 6.2, col, FONT)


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
    (("link", CYAN, "connect"), ("cycle", PHOS, "layout")),
    (("bulb", AMBER, "effects"), ("sparkle", PHOS_HI, "colours")),
    (("sun_ring", AMBER, "brightness"), ("dial", CYAN, "speed")),
    (("speaker", PHOS, "volume"), ("lang", CYAN, "language")),
]


def config(left, right, page, titled=True, bg=None, title=None, lang="fr"):
    """left / right: (glyph name, colour, label); right may be None (one item, centred)."""
    base = bg or background()
    title = title or LABELS[lang]["config"]
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, title)
    cy = LY.CONFIG_ICON_Y
    pairs = ((left, LY.CONFIG_X[0]), (right, LY.CONFIG_X[1])) if right else ((left, LY.CONFIG_ONE_X),)
    for (glyph, col, lab), cx in pairs:
        x0, y0 = round(cx - 13.5), cy - 13
        _box(L, x0, y0, 27, 26, PHOS, fill_alpha=0.11, corner_col=PHOS_HI, corner_len=3)
        GLYPHS[glyph](G, cx, cy, col)
        T.text_label(lab, cx, LY.CONFIG_LABEL_Y, 8.0, PHOS_HI, FONT)
    _dots(T, 4, page, LY.DOTS_Y)
    return over(over(over(base, _sglow(L.img(), 0.9, 0.7)), _sglow(G.img(), 0.8, 0.6)), T.img())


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
    items = [("usb", PHOS), ("24g", AMBER), ("bt1", CYAN),
            ("bt2", CYAN), ("bt3", CYAN), ("back", PHOS_HI)]
    for k, (what, col) in enumerate(items):
        cx, cy = LY.CONNECT_CENTRES[k]
        x0, y0 = round(cx - 11.5), cy - 10              # 23 x 20 pixel-aligned frame, 2 px above bar
        _box(L, x0, y0, 23, 20, col, fill_alpha=0.13, corner_col=PHOS_HI, corner_len=2)
        if what == "usb":
            gl.plug(G, cx, cy, col, 1.15)
        elif what == "24g":
            gl.dongle(G, cx, cy + 0.5, col, 1.05)
        elif what == "back":
            gl.back(G, cx + 0.5, cy - 0.5, col, 1.15)
        else:
            G.text_vcenter(what.upper(), cx, cy, 7.2, col, FONT)
    return over(over(over(base, _sglow(L.img(), 0.85, 0.65)), _sglow(G.img(), 0.7, 0.45)), T.img())


def pairing(mode, waves):
    """Bluetooth or 2.4 GHz pairing; wave animation stays strictly within rows 0..58."""
    base = background()
    col = CYAN if mode == "bt" else AMBER
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    cx, cy = 80, 31
    _box(L, cx - 14, cy - 14, 28, 28, col, fill_alpha=0.14, corner_col=PHOS_HI, corner_len=3)
    for i in range(waves):
        r = 20 + i * 5
        for a0, a1 in ((math.pi * 0.80, math.pi * 1.20), (-math.pi * 0.20, math.pi * 0.20)):
            L.c.new_path()
            L.c.arc(cx, cy, r, a0, a1)
            L.stroke(col, 1.5)
    if mode == "bt":
        G.text_vcenter("BT", cx, cy, 11, PHOS_HI, FONT)
    else:
        G.c.save()
        G.c.translate(cx, cy)
        G.c.scale(1.3, 1.3)
        gl.dongle(G, 0, 0, PHOS_HI, 1.1)
        G.c.restore()
    # Static bottom prompt (rows 59..95, taken from waves=1 full screen)
    status = "> LINK: BT..." if mode == "bt" else "> LINK: 2.4G..."
    T.text_vcenter(status, 80, 74, 7.8, PHOS, FONT)
    return over(over(over(base, _sglow(L.img(), 1.1, 0.85)), _sglow(G.img(), 0.8, 0.6)), T.img())


def check(ok):
    base = background()
    col = PHOS if ok else ERR
    L, T = Layer(W, H), Layer(W, H)
    _box(L, 60, 22, 40, 38, col, fill_alpha=0.15, corner_col=PHOS_HI if ok else ERR, corner_len=4)
    (gl.check if ok else gl.cross)(L, 80, 41, col, 1.25, 2.4)
    T.text_vcenter("[ OK ]" if ok else "[ ERR ]", 80, 74, 8.5, col, FONT)
    return over(over(base, _sglow(L.img(), 1.2, 0.9)), T.img())


def system(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["system"])
    cy = LY.SYSTEM_Y
    for txt, cx in zip(("WIN", "MAC"), LY.SYSTEM_X):
        x0, y0 = round(cx - 16), round(cy - 12.5)       # 32 x 25 mini terminal window, 2 px above bar
        _box(L, x0, y0, 32, 25, CYAN, fill_alpha=0.13, corner_col=PHOS_HI, corner_len=2)
        # Mini window title bar
        L.c.move_to(x0 + 1, y0 + 5.5)
        L.c.line_to(x0 + 31, y0 + 5.5)
        L.stroke(PHOS_DIM, 0.8)
        for dx in (3, 6, 9):
            L.c.rectangle(x0 + dx, y0 + 2.5, 1.5, 1.5)
            L.fill(PHOS_HI if dx == 3 else PHOS_DIM)
        G.text_vcenter(txt, cx, y0 + 15.5, 8.5, PHOS_HI, FONT)
    return over(over(over(base, _sglow(L.img(), 0.85, 0.65)), _sglow(G.img(), 0.7, 0.45)), T.img())


def language(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    t = LABELS[lang]
    _title(T, t["language"])
    cy = LY.LANGUAGE_Y
    for glyph, cx, lab in (("中", LY.LANGUAGE_X[0], t["chinese"]), ("En", LY.LANGUAGE_X[1], t["english"])):
        x0, y0 = round(cx - 13), cy - 12                # 26 x 24 box
        _box(L, x0, y0, 26, 24, PHOS, fill_alpha=0.13, corner_col=PHOS_HI, corner_len=2)
        if glyph == "中":
            G.text_vcenter(glyph, cx, cy, 12, PHOS_HI, "Noto Sans CJK SC")
        else:
            G.text_vcenter(glyph, cx, cy, 10, PHOS_HI, FONT)
        T.text_label(lab, cx, LY.LANGUAGE_LABEL_Y, 8.0, PHOS_HI, FONT)
    return over(over(over(base, _sglow(L.img(), 0.85, 0.65)), _sglow(G.img(), 0.7, 0.45)), T.img())


def volume(titled, lang="fr", minus=True, plus=True):
    """Volume overlay; minus crop is (8, 43, 27x16), plus crop is (113, 40, 39x22)."""
    base = over(scene(), _panel_img())
    L, T = Layer(W, H), Layer(W, H)
    title = LABELS[lang]["volume"]
    tw = T.text_box(title, 9.5, FONT, bold=True)[2]
    R = Layer(W, H)
    bw = round(tw + 26)
    R.c.rectangle(2, 0, W - 4, 21)                    # opaque: hides the home prompt line under the title
    R.fill(BG0)
    _box(R, 2, 2, bw, 19, PHOS_DIM, fill_alpha=0.0, corner_col=PHOS, corner_len=2)
    base = over(base, R.img())
    _title(T, title)

    # Central segmented audio bar (strictly inside x=40..106, clear of both vol_key crops)
    _box(L, 40, 45, 66, 12, PHOS_DIM, fill_alpha=0.0)
    L.c.rectangle(41, 46, 64, 10)
    L.fill(BG0)
    for i in range(8):
        col = mix(PHOS, CYAN, i / 7)
        L.c.rectangle(43 + i * 7.75, 47.5, 5.5, 7)
        L.fill(col)

    K = Layer(W, H)
    if minus:
        gl.speaker(K, 18, 51, PHOS_HI, "-", 1.2)
    if plus:
        gl.speaker(K, 124, 51, PHOS_HI, "+", 1.2)

    return over(over(over(base, _sglow(L.img(), 0.8, 0.6)), _sglow(K.img(), 0.8, 0.75)), T.img())
