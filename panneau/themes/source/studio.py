"""Style: « Studio » — matte industrial design, carbon surfaces, crisp white and signal orange.

Inspired by modern precision audio hardware: dot-matrix calibration grid, harmonic waveform,
tactile LED keycap indicators, horizontal precision faders and razor-sharp RGB565-friendly edges.
"""
import math

import cairocffi as cairo
from PIL import Image

import glyphs as gl
import layout as LY
from draw import Layer, hexc, mix, glow, over, W, H
from labels import LABELS, effect_labels

# Matte industrial palette (high contrast, zero banding in RGB565)
BG0 = hexc("0f1115")        # matte carbon backdrop
DOCK = hexc("181c23")       # lower instrument dock surface
TILE_ON = hexc("222732")    # active hardware keycap / panel surface
TILE_OFF = hexc("13161c")   # inactive keycap recess
LINE = hexc("2e3542")       # structural divider / dot grid
EDGE = hexc("636e82")       # crisp metallic frame edge (luma diff > 90 vs BG0 for check_bars)
ALU = hexc("8f99a8")        # brushed aluminium secondary text & ticks
ALU_DIM = hexc("525b6b")    # dimmed inactive glyph
WHITE = hexc("f4f6f9")      # crisp pure white text & active glyphs
ORANGE = hexc("ff5a1f")     # signal orange signature accent & selection bar
MINT = hexc("2ee59d")       # telemetry mint (2.4 GHz, healthy battery, OK)
BLUE = hexc("4da6ff")       # steel blue (Bluetooth, OS, speed)
ERR = hexc("ff4252")        # critical alert / empty battery / error

BAR = ORANGE
FONT = "Space Grotesk"
MONO = "IBM Plex Mono"
NAME = "Studio"


# ---------------------------------------------------------------- geometry & hardware helpers

def _dot_grid(L, w, h, skip_battery=False):
    """Subtle deterministic calibration dot matrix on an 8 px pitch."""
    c = L.c
    c.set_source_rgba(*hexc("262c37"))
    for y in range(7, h - 2, 8):
        for x in range(7, w - 2, 8):
            if skip_battery and x >= 126 and y <= 26:
                continue
            c.rectangle(x, y, 1, 1)
    c.fill()


def _keycap(L, x, y, w, h, on, led_col=ORANGE, r=3.0, stroke_on=EDGE):
    """Tactile matte hardware button strictly inside [x, x + w) x [y, y + h)."""
    L.rrect(x + 0.5, y + 0.5, w - 1.0, h - 1.0, r)
    L.fill(TILE_ON if on else TILE_OFF, keep=True)
    L.stroke(stroke_on if on else LINE, 1.0)
    if on and led_col is not None and w >= 16:
        slit_w = min(w - 10.0, max(6.0, w * 0.42))
        L.rrect(x + (w - slit_w) / 2.0, y + 2.2, slit_w, 1.8, 0.9)
        L.fill(led_col)


def _tile(L, x, y, w, h, stroke_col=EDGE, fill_col=TILE_ON, fill_alpha=0.92, r=3.0):
    """Crisp pixel-aligned menu card strictly inside [x, x + w) x [y, y + h)."""
    L.rrect(x + 0.5, y + 0.5, w - 1.0, h - 1.0, r)
    if fill_alpha > 0:
        L.fill(fill_col[:3] + (fill_alpha,), keep=True)
    L.stroke(stroke_col, 1.0)


def _led_pip(L, cx, cy, col, r=1.5):
    L.c.new_path()
    L.c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(col)


# ---------------------------------------------------------------- backgrounds

_MENU_BG = None
_HOME_BG = None


def background():
    """Full 160 x 96 matte carbon menu background with precision dot matrix."""
    global _MENU_BG
    if _MENU_BG is not None:
        return _MENU_BG.copy()
    L = Layer(W, H)
    L.c.rectangle(0, 0, W, H)
    L.fill(BG0)
    _dot_grid(L, W, H, skip_battery=False)
    # Subtle outer structural hairline (stays clear of all menu bars)
    L.rrect(1.5, 1.5, W - 3.0, H - 3.0, 3.0)
    L.stroke(LINE[:3] + (0.65,), 0.8)
    _MENU_BG = L.img()
    return _MENU_BG.copy()


def home_background():
    """Full 160 x 96 home base; lower graphite dock hosts the 6 status icons cleanly."""
    global _HOME_BG
    if _HOME_BG is not None:
        return _HOME_BG.copy()
    L = Layer(W, H)
    c = L.c
    c.rectangle(0, 0, W, H)
    L.fill(BG0)
    # Lower instrument dock (rows 65..95)
    c.rectangle(0, 65, W, H - 65)
    L.fill(DOCK)
    # Crisp titanium divider + signal-orange accent dash
    c.move_to(0, 65.5)
    c.line_to(W, 65.5)
    L.stroke(LINE, 1.0)
    c.rectangle(4, 65, 18, 1.5)
    L.fill(ORANGE)
    _HOME_BG = L.img()
    return _HOME_BG.copy()


def home_picture():
    """160 x 65 home picture: harmonic waveform, spectrum micro-bars and compact level meter.
    Top-right (131..156, 10..23) is kept uniform matte carbon for the battery icon.
    """
    w, h = W, 65
    L = Layer(w, h)
    c = L.c
    c.rectangle(0, 0, w, h)
    L.fill(BG0)
    _dot_grid(L, w, h, skip_battery=True)

    # Top-left industrial header badge
    c.rectangle(6, 7, 3, 5)
    L.fill(ORANGE)
    L.text("STUDIO", 12, 12.2, 7.2, WHITE, MONO, bold=True)
    L.text("CH.01", 43, 12.0, 6.2, ALU, MONO, bold=False)

    # Calibration axis & vertical spectrum micro-bars (x = 8..122, y = 20..57)
    axis_y = 39.5
    c.move_to(7, axis_y)
    c.line_to(123, axis_y)
    L.stroke(LINE, 1.0)

    for i in range(23):
        bx = 9 + i * 5
        u = (i - 11.0) / 6.2
        env = math.exp(-u * u * 0.55)
        hbar = max(2, int(round(env * (12.0 + 5.0 * math.sin(i * 0.9)))))
        c.rectangle(bx, axis_y - hbar, 2, hbar * 2)
        L.fill(ORANGE[:3] + (0.34,) if i == 11 else hexc("232934"))

    # Bottom graduated ruler ticks
    for x in range(8, 123, 6):
        major = (x - 8) % 24 == 0
        c.rectangle(x, 56 if major else 57, 1, 3 if major else 2)
        L.fill(ALU if major else LINE)

    # Lower-right compact level meter (y = 32..58, strictly below battery at y = 10..23)
    L.rrect(130.5, 32.5, 25, 26, 3.0)
    L.fill(hexc("161a21"), keep=True)
    L.stroke(LINE, 1.0)
    for idx, bh in enumerate((10, 15, 12, 7)):
        bx = 135 + idx * 4.5
        c.rectangle(bx, 54 - bh, 2.5, bh)
        L.fill(ORANGE if idx == 1 else ALU)

    img = L.img()

    # Crisp waveforms rendered on a separate layer with subtle signal-orange bloom
    Wv = Layer(w, h)
    wc = Wv.c
    wc.set_line_cap(cairo.LINE_CAP_ROUND)
    wc.set_line_join(cairo.LINE_JOIN_ROUND)

    # Secondary steel-blue harmonic wave
    for x in range(8, 123):
        t = (x - 65.0) / 34.0
        env = math.exp(-t * t * 0.85)
        y = axis_y - math.sin((x - 16.0) * 0.115) * 11.0 * env
        if x == 8:
            wc.move_to(x, y)
        else:
            wc.line_to(x, y)
    Wv.stroke(BLUE[:3] + (0.50,), 1.0)

    # Primary signal-orange harmonic wave + peak tracking node
    peak_x, peak_y = 65.0, axis_y
    for x in range(8, 123):
        t = (x - 64.0) / 32.0
        env = math.exp(-t * t * 0.95)
        y = axis_y - math.sin((x - 42.0) * 0.145) * 17.5 * env
        if y < peak_y:
            peak_x, peak_y = float(x), y
        if x == 8:
            wc.move_to(x, y)
        else:
            wc.line_to(x, y)
    Wv.stroke(ORANGE, 1.55)

    # Vertical telemetry drop hairline & crisp white peak marker
    wc.move_to(peak_x, peak_y + 2.0)
    wc.line_to(peak_x, 57.0)
    Wv.stroke(ORANGE[:3] + (0.45,), 1.0)
    wc.new_path()
    wc.arc(peak_x, peak_y, 2.0, 0, 2 * math.pi)
    Wv.fill(WHITE)

    img.alpha_composite(glow(Wv.img(), 0.9, 0.45))
    return img


def scene():
    """The home screen without its icons: backdrop behind gauges and volume."""
    return over(home_background(), home_picture(), (0, 0))


# ---------------------------------------------------------------- small icons

def _lock(L, cx, cy, col, hole_col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2.4, 2.8, math.pi, 2 * math.pi)
    c.line_to(cx + 2.8, cy)
    c.move_to(cx - 2.8, cy)
    c.line_to(cx - 2.8, cy - 2.4)
    L.stroke(col, 1.3)
    L.rrect(cx - 4.3, cy - 0.5, 8.6, 6.6, 1.2)
    L.fill(col)
    c.new_path()
    c.arc(cx, cy + 2.6, 1.05, 0, 2 * math.pi)
    L.fill(hole_col)


def indicator(kind, on):
    """21 x 20: 'A', '1', 'lock', 'WIN', 'MAC'."""
    led = {"A": ORANGE, "1": ORANGE, "lock": ORANGE, "WIN": BLUE, "MAC": BLUE}[kind]
    L = Layer(21, 20)
    _keycap(L, 0, 0, 21, 20, on, led_col=led, r=3.0, stroke_on=hexc("434c5e"))
    g = WHITE if on else ALU_DIM
    if kind in ("A", "1"):
        L.text_vcenter(kind, 10.5, 11.4, 10.5, g, FONT, bold=True)
    elif kind == "lock":
        _lock(L, 10.5, 10.8, g, TILE_ON if on else TILE_OFF)
    else:
        L.text_vcenter(kind, 10.5, 11.4, 6.8, g, MONO, bold=True)
    return L.img()


def battery(level):
    """25 x 13: level 0..5, or 'charge'."""
    L = Layer(25, 13)
    frame = ERR if level == 0 else ALU
    L.rrect(0.5, 1.5, 21.0, 10.0, 2.0)
    L.fill(BG0[:3] + (0.94,), keep=True)
    L.stroke(frame, 1.0)
    L.rrect(22.0, 4.5, 2.5, 4.0, 0.8)
    L.fill(frame)
    if level == "charge":
        L.poly([(13.2, 2.2), (7.2, 7.0), (10.6, 7.0), (9.2, 10.8), (15.2, 5.8), (11.8, 5.8)])
        L.fill(ORANGE)
    else:
        for i in range(level):
            if level == 1:
                col = ERR
            elif level == 2:
                col = ORANGE
            else:
                col = MINT
            L.c.rectangle(2.5 + i * 3.7, 3.5, 2.8, 6.0)
            L.fill(col)
    return L.img()


def connection(active, bt):
    """64 x 20: active in 'usb', '24g', 'bt' or None; bt = 1..3 or None."""
    L = Layer(64, 20)
    specs = [("usb", ORANGE), ("24g", MINT), ("bt", BLUE)]
    for k, (mode, led) in enumerate(specs):
        x = k * 22
        on = (active == mode)
        _keycap(L, x, 0, 20, 20, on, led_col=led, r=3.0, stroke_on=hexc("434c5e"))
        g = WHITE if on else ALU_DIM
        if mode == "usb":
            gl.plug(L, x + 10, 11.0, g, 1.15)
        elif mode == "24g":
            gl.waves(L, x + 10, 11.0, g, 1.15)
        else:
            lab = "BT" + (str(bt) if bt else "")
            L.text_vcenter(lab, x + 10, 11.4, 6.8 if bt else 7.6, g, MONO, bold=True)
    return L.img()


# ---------------------------------------------------------------- menus

def _title(L, s):
    """Minimalist industrial header: orange index bar, crisp title, titanium divider."""
    L.c.rectangle(6, 7, 3, 8)
    L.fill(ORANGE)
    L.text(s, 13, 14.5, 10.5, WHITE, FONT, bold=True)
    L.c.move_to(6, 18.5)
    L.c.line_to(W - 6, 18.5)
    L.stroke(LINE, 1.0)
    L.c.move_to(6, 18.5)
    L.c.line_to(26, 18.5)
    L.stroke(ORANGE, 1.0)


def _dots(L, n, cur, y=LY.DOTS_Y):
    x0 = 80 - (n - 1) * 5.0
    for i in range(n):
        cx = x0 + i * 10.0
        if i == cur:
            L.rrect(cx - 3.0, y - 1.2, 6.0, 2.4, 1.2)
            L.fill(ORANGE)
        else:
            L.c.new_path()
            L.c.arc(cx, y, 1.3, 0, 2 * math.pi)
            L.fill(EDGE)


def _chevrons(L, cx, cy, n, col):
    c = L.c
    c.new_path()
    for i in range(n):
        x = cx - (n - 1) * 2.1 + i * 4.2
        c.move_to(x - 1.5, cy - 3.0)
        c.line_to(x + 1.5, cy)
        c.line_to(x - 1.5, cy + 3.0)
    L.stroke(col, 1.2)


def _panel_img():
    """Floating industrial console housing for gauges and volume (y = 35..65)."""
    P = Layer(W, H)
    _tile(P, 5, 35, 150, 30, stroke_col=EDGE, fill_col=BG0, fill_alpha=0.94, r=4.0)
    # Subtle top-left orange index dash (strictly static across all gauge levels)
    P.c.rectangle(10, 35, 14, 1.5)
    P.fill(ORANGE)
    return P.img()


def gauge(kind, pct, bg=None):
    """Precision horizontal hardware fader ('light' or 'speed', pct 0..100).
    Rows 0..39 are strictly identical across all 6 levels (firmware redraws rows 40..95 only).
    """
    base = bg or over(scene(), _panel_img())
    accent = ORANGE if kind == "light" else BLUE

    # Static fader channel & scale ticks (all inside rows 42..58)
    S = Layer(W, H)
    if kind == "light":
        gl.sun(S, 15, 50, 2.2, ORANGE, 1.0)
    else:
        _chevrons(S, 15, 50, 2, BLUE)

    # Graduated fader scale ticks along x = 27..111
    tx0, tw = 27.0, 84.0
    for step in range(6):
        tx = tx0 + tw * (step / 5.0)
        S.c.move_to(tx, 43.0)
        S.c.line_to(tx, 45.5)
        S.c.move_to(tx, 54.5)
        S.c.line_to(tx, 57.0)
        S.stroke(LINE, 0.9)

    # Recessed fader track groove
    S.rrect(tx0, 48.0, tw, 4.0, 2.0)
    S.fill(TILE_OFF, keep=True)
    S.stroke(LINE, 0.8)

    # Readout box on the right (x = 119..150, y = 43..57)
    _tile(S, 119, 43, 31, 14, stroke_col=LINE, fill_col=DOCK, fill_alpha=1.0, r=2.0)

    # Dynamic fader fill, tactile fader cap, and percentage readout (strictly rows 41..59)
    D = Layer(W, H)
    frac = max(0.0, min(1.0, pct / 100.0))
    fx = tx0 + tw * frac

    if frac > 0.0:
        D.rrect(tx0, 48.0, max(3.0, tw * frac), 4.0, 2.0)
        D.fill(accent)
        # Highlight ticks reached by the fader
        for step in range(6):
            if step / 5.0 <= frac + 1e-6:
                tx = tx0 + tw * (step / 5.0)
                D.c.move_to(tx, 43.0)
                D.c.line_to(tx, 45.5)
                D.c.move_to(tx, 54.5)
                D.c.line_to(tx, 57.0)
                D.stroke(ALU, 0.9)

    # Tactile hardware fader thumb centered at fx
    D.rrect(fx - 3.5, 44.0, 7.0, 12.0, 1.5)
    D.fill(TILE_ON, keep=True)
    D.stroke(WHITE, 1.0)
    D.c.move_to(fx, 45.8)
    D.c.line_to(fx, 54.2)
    D.stroke(accent, 1.4)

    # Crisp monospace percentage readout
    D.text_vcenter(f"{pct}%", 134.5, 50.2, 7.6, WHITE, MONO, bold=True)

    dyn = D.img()
    # Strictly guarantee rows 0..39 have zero dynamic contribution
    a_ch = dyn.getchannel("A")
    a_ch.paste(0, (0, 0, W, 40))
    dyn.putalpha(a_ch)

    return over(over(base, S.img()), dyn)


EFFECT_ACCENTS = [ORANGE, BLUE, MINT, WHITE, ORANGE, BLUE]


def effects(page, titled=True, labels=None, bg=None, lang="fr"):
    """One of the 5 effect pages (4 matte tiles each); labels: 20 texts, last is 'off'."""
    base = bg or background()
    labels = labels or effect_labels(lang)
    L, T = Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["effects"])
    for k, (x, y, w, h) in enumerate(LY.PILLS):
        n = page * 4 + k
        off = (n == 19)
        _tile(L, x, y, w, h,
              stroke_col=EDGE,
              fill_col=TILE_OFF if off else TILE_ON,
              fill_alpha=0.95, r=3.0)
        cy = y + h / 2.0
        if off:
            L.c.rectangle(x + 4.5, y + 4.5, 2.0, h - 9.0)
            L.fill(ERR)
            T.text_label(labels[n], x + w / 2.0 + 1.5, cy, 7.8, ALU, FONT, bold=True)
        else:
            acc = EFFECT_ACCENTS[n % len(EFFECT_ACCENTS)]
            L.c.rectangle(x + 4.5, y + 4.5, 2.0, h - 9.0)
            L.fill(acc)
            T.text_label(labels[n], x + 36.0, cy, 7.8, WHITE, FONT, bold=True)
    _dots(T, 5, page, LY.DOTS_Y)
    return over(over(base, L.img()), T.img())


def colours(titled=True, bg=None, title=None, lang="fr"):
    """Matte industrial rounded square colour swatches aligned 2 px above every bar."""
    title = title or LABELS[lang]["colours"]
    base = bg or background()
    L, T = Layer(W, H), Layer(W, H)
    _title(T, title)
    cols = [
        ("RGB", None), ("R", hexc("ff3b4e")), ("O", hexc("ff7a1f")), ("Y", hexc("ffd43b")),
        ("G", hexc("2ee58a")), ("C", hexc("26d9e6")), ("B", hexc("3b82ff")),
        ("P", hexc("a855ff")), ("W", hexc("f4f6f9")),
    ]
    light_swatches = {"O", "Y", "G", "C", "W"}
    for (lab, col), (cx, cy) in zip(cols, LY.COLOUR_CENTRES):
        # 19 x 19 pixel-aligned rounded tile -> bottom row 47 / 82 (gap = 2 above bars 50 / 85)
        x0, y0 = round(cx - 9.5), round(cy - 9.5)
        if col is None:
            stripes = [hexc(h) for h in ("ff3b4e", "ffd43b", "2ee58a", "26d9e6", "3b82ff", "a855ff")]
            L.c.save()
            L.rrect(x0 + 1.5, y0 + 1.5, 16.0, 16.0, 2.5)
            L.c.clip()
            sw = 16.0 / len(stripes)
            for idx, sc in enumerate(stripes):
                L.c.rectangle(x0 + 1.5 + idx * sw, y0 + 1.5, sw + 0.4, 16.0)
                L.fill(sc)
            L.c.restore()
            L.rrect(x0 + 0.5, y0 + 0.5, 18.0, 18.0, 3.0)
            L.stroke(WHITE, 1.0)
            T.text_outline("RGB", cx, cy, 6.2, WHITE, BG0, MONO, bold=True, ew=1.8)
        else:
            L.rrect(x0 + 1.5, y0 + 1.5, 16.0, 16.0, 2.5)
            L.fill(col)
            L.rrect(x0 + 0.5, y0 + 0.5, 18.0, 18.0, 3.0)
            L.stroke(EDGE, 1.0)
            tcol = BG0 if lab in light_swatches else WHITE
            T.text_vcenter(lab, cx, cy, 8.2, tcol, FONT, bold=True)
    return over(over(base, L.img()), T.img())


def _lang_glyph(L, cx, cy, col):
    L.text_vcenter("中", cx - 3.3, cy - 1.5, 7.6, col, "Noto Sans CJK SC", bold=True)
    L.text_vcenter("En", cx + 3.6, cy + 3.0, 6.4, col, FONT, bold=True)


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
    (("link", ORANGE, "connect"), ("cycle", BLUE, "layout")),
    (("bulb", ORANGE, "effects"), ("sparkle", MINT, "colours")),
    (("sun_ring", ORANGE, "brightness"), ("dial", BLUE, "speed")),
    (("speaker", MINT, "volume"), ("lang", BLUE, "language")),
]


def config(left, right, page, titled=True, bg=None, title=None, lang="fr"):
    """left / right: (glyph name, colour, label); right may be None (one module, centred)."""
    base = bg or background()
    title = title or LABELS[lang]["config"]
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, title)
    cy = 44.0
    pairs = ((left, LY.CONFIG_X[0]), (right, LY.CONFIG_X[1])) if right else ((left, LY.CONFIG_ONE_X),)
    for (glyph, col, lab), cx in pairs:
        # Tactile square hardware icon module (30 x 30, y = 29..59)
        _keycap(L, round(cx - 15.0), 29, 30, 30, True, led_col=col, r=4.0, stroke_on=EDGE)
        GLYPHS[glyph](G, cx, cy + 1.0, WHITE)
        # Crisp label plate ending at row 76 (gap = 2 above selection bar at y = 79)
        pw = 61
        px = round(cx - pw / 2.0)
        _tile(L, px, 64, pw, 13, stroke_col=EDGE, fill_col=DOCK, fill_alpha=0.95, r=2.0)
        T.text_label(lab, cx, 70.5, 7.6, WHITE, FONT, bold=True)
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
    items = [
        ("usb", ORANGE), ("24g", MINT), ("bt1", BLUE),
        ("bt2", BLUE), ("bt3", BLUE), ("back", ALU),
    ]
    for k, (what, col) in enumerate(items):
        cx, cy = LY.CONNECT_CENTRES[k]
        # 23 x 20 pixel-aligned hardware keycap -> bottom row 49 / 81 (gap = 2 above bar 52 / 84)
        x0, y0 = round(cx - 11.5), cy - 10
        _keycap(L, x0, y0, 23, 20, True, led_col=col, r=3.0, stroke_on=EDGE)
        if what == "usb":
            gl.plug(G, cx, cy + 1.0, WHITE, 1.15)
        elif what == "24g":
            gl.dongle(G, cx, cy + 1.5, WHITE, 1.05)
        elif what == "back":
            gl.back(G, cx + 0.5, cy + 0.5, WHITE, 1.15)
        else:
            G.text_vcenter(what.upper(), cx, cy + 1.4, 7.0, WHITE, MONO, bold=True)
    return over(over(over(base, L.img()), G.img()), T.img())


def pairing(mode, waves):
    """Bluetooth or 2.4 GHz pairing; all animated arcs stay strictly within rows 0..58."""
    base = background()
    col = BLUE if mode == "bt" else MINT
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    cx, cy = 80.0, 31.0

    # Central circular hardware emitter (rows 18..44)
    L.c.new_path()
    L.c.arc(cx, cy, 13.0, 0, 2 * math.pi)
    L.fill(TILE_ON, keep=True)
    L.stroke(EDGE, 1.1)

    for i in range(waves):
        r = 17.5 + i * 4.5
        wcol = col if i == waves - 1 else col[:3] + (0.65,)
        for a0, a1 in ((math.pi * 0.80, math.pi * 1.20), (-math.pi * 0.20, math.pi * 0.20)):
            L.c.new_path()
            L.c.arc(cx, cy, r, a0, a1)
            L.stroke(wcol, 1.6)

    if mode == "bt":
        G.text_vcenter("BT", cx, cy, 10.5, WHITE, MONO, bold=True)
    else:
        G.c.save()
        G.c.translate(cx, cy)
        G.c.scale(1.2, 1.2)
        gl.dongle(G, 0, 0, WHITE, 1.1)
        G.c.restore()

    # Static bottom status pill (rows 64..84, always taken from waves=1 full screen)
    _tile(T, 24, 65, 112, 19, stroke_col=EDGE, fill_col=DOCK, fill_alpha=0.95, r=3.0)
    _led_pip(T, 34, 74.5, col, 2.0)
    status = "PAIRING // BT" if mode == "bt" else "PAIRING // 2.4G"
    T.text_vcenter(status, 84, 74.8, 7.4, WHITE, MONO, bold=True)

    return over(over(over(base, L.img()), G.img()), T.img())


def check(ok):
    base = background()
    col = MINT if ok else ERR
    L, T = Layer(W, H), Layer(W, H)
    _keycap(L, 60, 22, 40, 38, True, led_col=col, r=5.0, stroke_on=EDGE)
    (gl.check if ok else gl.cross)(L, 80, 42.5, col, 1.25, 2.5)
    _tile(T, 44, 68, 72, 16, stroke_col=LINE, fill_col=DOCK, fill_alpha=0.95, r=2.5)
    _led_pip(T, 54, 76.0, col, 1.8)
    T.text_vcenter("READY" if ok else "ERROR", 83, 76.2, 7.6, WHITE, MONO, bold=True)
    return over(over(base, L.img()), T.img())


def system(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["system"])
    for txt, cx in zip(("WIN", "MAC"), LY.SYSTEM_X):
        # 34 x 25 hardware keycap -> bottom row 67 (gap = 2 above selection bar at y = 70)
        x0, y0 = round(cx - 17.0), 43
        _keycap(L, x0, y0, 34, 25, True, led_col=BLUE, r=4.0, stroke_on=EDGE)
        G.text_vcenter(txt, cx, y0 + 14.0, 9.2, WHITE, MONO, bold=True)
    return over(over(over(base, L.img()), G.img()), T.img())


def language(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    t = LABELS[lang]
    _title(T, t["language"])
    cy = 44.0
    specs = (("中", LY.LANGUAGE_X[0], t["chinese"], ORANGE),
             ("En", LY.LANGUAGE_X[1], t["english"], BLUE))
    for glyph, cx, lab, led in specs:
        x0, y0 = round(cx - 14.0), 32               # 28 x 24 hardware keycap
        _keycap(L, x0, y0, 28, 24, True, led_col=led, r=4.0, stroke_on=EDGE)
        if glyph == "中":
            G.text_vcenter(glyph, cx, cy + 1.0, 11.5, WHITE, "Noto Sans CJK SC", bold=True)
        else:
            G.text_vcenter(glyph, cx, cy + 1.2, 10.5, WHITE, FONT, bold=True)
        # Nameplate ending cleanly at row 75 (gap = 2 above selection bar at y = 78)
        pw = 50
        _tile(L, round(cx - pw / 2.0), 63, pw, 13, stroke_col=EDGE, fill_col=DOCK,
              fill_alpha=0.95, r=2.0)
        T.text_label(lab, cx, 69.5, 7.6, WHITE, FONT, bold=True)
    return over(over(over(base, L.img()), G.img()), T.img())


def volume(titled, lang="fr", minus=True, plus=True):
    """Volume overlay; minus crop is (8, 43, 27x16), plus crop is (113, 40, 39x22)."""
    base = over(scene(), _panel_img())
    L, K, T = Layer(W, H), Layer(W, H), Layer(W, H)

    # Title band across the full width, opaque, so the title rule never crosses the waveform
    title = LABELS[lang]["volume"]
    R = Layer(W, H)
    _tile(R, 2, 2, W - 4, 21, stroke_col=EDGE, fill_col=BG0, fill_alpha=1.0, r=3.0)
    base = over(base, R.img())
    _title(T, title)

    # Central audio peak-meter bargraph (strictly inside x = 40..106, clear of both vol_key crops)
    _tile(L, 40, 44, 66, 13, stroke_col=LINE, fill_col=TILE_OFF, fill_alpha=1.0, r=2.0)
    for i in range(10):
        bx = 42.5 + i * 6.2
        col = ORANGE if i >= 7 else (MINT if i >= 4 else ALU)
        L.c.rectangle(bx, 46.5, 4.0, 8.0)
        L.fill(col)

    if minus:
        gl.speaker(K, 18, 51, WHITE, "-", 1.2)
    if plus:
        gl.speaker(K, 124, 51, WHITE, "+", 1.2)

    return over(over(over(base, L.img()), K.img()), T.img())