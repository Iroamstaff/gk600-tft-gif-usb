"""Style: « Atome » (Atomic) — 1950s retro-futuristic strictly monochrome green phosphor CRT.

Curved glass bezel with rounded corners, pronounced scanlines, riveted metal instrument plates,
stylized atomic orbits, and analog needle-dial gauges in four brightness levels of one green hue.
"""
import math

import cairocffi as cairo
from PIL import Image

import glyphs as gl
import layout as LY
from draw import Layer, hexc, mix, glow, over, W, H
from labels import LABELS, effect_labels

# Strictly monochrome P1 green phosphor palette (single green hue ~132 deg, 4 brightness levels)
BG = hexc("020803")         # near-black CRT glass
G1 = hexc("0f3a18")         # level 1: dark phosphor / recessed shadow
G2 = hexc("228836")         # level 2: medium phosphor / secondary grid & inactive items
G3 = hexc("36d656")         # level 3: bright phosphor / main frames, orbits & active icons
G4 = hexc("8effa4")         # level 4: peak phosphor / text, needles, rivets & selection bar

BAR = G4
FONT = "VT323"
NAME = "Atome"


# ---------------------------------------------------------------- CRT & instrument helpers

def _scanlines_overlay(w, h, alpha=0.40):
    """Pronounced CRT scanlines on odd rows for backgrounds."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    a = int(255 * alpha)
    for y in range(1, h, 2):
        for x in range(w):
            px[x, y] = (0, 0, 0, a)
    return img


def _scan_fg(img, dim=0.72):
    """Apply CRT scanlines to a foreground RGBA layer without touching transparent pixels."""
    out = img.copy()
    px = out.load()
    w, h = out.size
    for y in range(1, h, 2):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (int(r * dim), int(g * dim), int(b * dim), a)
    return out


def _pglow(img, radius=0.75, strength=0.55):
    """Tight monochrome phosphor halo that stays crisp in RGB565 and never bleeds under bars."""
    return glow(img, radius, strength)


def _crt_mask_path(c, x, y, w, h, r, top_round=True, bot_round=True):
    """Rounded-corner CRT tube aperture path."""
    tr = r if top_round else 0.0
    br = r if bot_round else 0.0
    c.new_sub_path()
    c.move_to(x + tr, y)
    c.line_to(x + w - tr, y)
    if tr > 0:
        c.arc(x + w - tr, y + tr, tr, -math.pi / 2, 0)
    c.line_to(x + w, y + h - br)
    if br > 0:
        c.arc(x + w - br, y + h - br, br, 0, math.pi / 2)
    c.line_to(x + br, y + h)
    if br > 0:
        c.arc(x + br, y + h - br, br, math.pi / 2, math.pi)
    c.line_to(x, y + tr)
    if tr > 0:
        c.arc(x + tr, y + tr, tr, math.pi, 3 * math.pi / 2)
    c.close_path()


def _crt_glass(w, h, top_round=True, bot_round=True, bezel=True, scan_alpha=0.40):
    """Curved CRT glass backdrop with edge darkening, scanlines, and rounded tube bezel."""
    L = Layer(w, h)
    c = L.c
    # Subtle domed tube luminescence: faintly warmer green center, near-black edges
    c.rectangle(0, 0, w, h)
    c.set_source(L.radgrad(w * 0.5, h * 0.46, 6, max(w, h) * 0.68,
                           [(0.0, mix(BG, G1, 0.55)),
                            (0.62, mix(BG, G1, 0.22)),
                            (1.0, BG)]))
    c.fill()
    img = L.img()

    # Pronounced scanlines
    img.alpha_composite(_scanlines_overlay(w, h, scan_alpha))

    # Edge vignette + rounded tube corners
    V = Layer(w, h)
    vc = V.c
    vc.rectangle(0, 0, w, h)
    vc.set_source(V.radgrad(w * 0.5, h * 0.5, min(w, h) * 0.36, max(w, h) * 0.64,
                            [(0.0, BG[:3] + (0.0,)),
                             (0.75, BG[:3] + (0.28,)),
                             (1.0, BG[:3] + (0.78,))]))
    vc.fill()

    # Solid dark corner masks outside the curved CRT aperture
    vc.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    vc.new_path()
    vc.rectangle(0, 0, w, h)
    _crt_mask_path(vc, 0.5, 0.5, w - 1.0, h - 1.0, 7.5, top_round, bot_round)
    vc.set_source_rgba(0.0, 0.0, 0.0, 0.96)
    vc.fill()
    vc.set_fill_rule(cairo.FILL_RULE_WINDING)

    if bezel:
        vc.new_path()
        _crt_mask_path(vc, 1.0, 1.0, w - 2.0, h - 2.0, 7.0, top_round, bot_round)
        V.stroke(G1, 1.2)
        vc.new_path()
        _crt_mask_path(vc, 2.0, 2.0, w - 4.0, h - 4.0, 6.2, top_round, bot_round)
        V.stroke(G2[:3] + (0.35,), 0.6)

    img.alpha_composite(V.img())
    return img


def _rivet(L, cx, cy, col=G4, r=0.85):
    """Tiny circular metal rivet stud."""
    L.c.new_path()
    L.c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(col)


def _plate(L, x, y, w, h, stroke_col=G3, fill_col=G1, fill_alpha=0.50,
           rivet_col=G4, inner_line=True, r=2.0):
    """Riveted 1950s metal instrument plaque strictly inside [x, x + w) x [y, y + h)."""
    L.rrect(x + 0.5, y + 0.5, w - 1.0, h - 1.0, r)
    if fill_alpha > 0:
        L.fill(fill_col[:3] + (fill_alpha,), keep=True)
    L.stroke(stroke_col, 1.0)
    if inner_line and w >= 18 and h >= 14:
        L.rrect(x + 2.0, y + 2.0, w - 4.0, h - 4.0, max(0.6, r - 0.8))
        L.stroke(G2[:3] + (0.45,), 0.6)
    if rivet_col and w >= 16 and h >= 12:
        ins = 2.6 if h >= 15 else 2.2
        for rx in (x + ins, x + w - ins):
            for ry in (y + ins, y + h - ins):
                _rivet(L, rx, ry, rivet_col, 0.75)


def _dial_frame(L, cx, cy, r, stroke_col=G3, fill_col=G1, fill_alpha=0.45, rivets=True):
    """Circular riveted oscilloscope/instrument housing."""
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    if fill_alpha > 0:
        L.fill(fill_col[:3] + (fill_alpha,), keep=True)
    L.stroke(stroke_col, 1.0)
    c.new_path()
    c.arc(cx, cy, r - 2.0, 0, 2 * math.pi)
    L.stroke(G2[:3] + (0.48,), 0.6)
    if rivets:
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            _rivet(L, cx + math.cos(a) * (r - 1.8), cy + math.sin(a) * (r - 1.8), G4, 0.7)


def draw_atom(L, cx, cy, rx, ry, orbit_col=G3, core_col=G4, lw=1.05, phase=0.0,
              progress=1.0, electrons=True):
    """Stylized 1950s atomic symbol: 3 tilted elliptical orbits, glowing nucleus and electrons."""
    c = L.c
    angles = (0.0, math.pi / 3.0, 2.0 * math.pi / 3.0)
    for idx, tilt in enumerate(angles):
        p = max(0.0, min(1.0, (progress * 1.45) - idx * 0.22))
        if p <= 0.0:
            continue
        c.save()
        c.translate(cx, cy)
        c.rotate(tilt)
        c.scale(1.0, ry / rx)
        c.new_path()
        c.arc(0, 0, rx, -math.pi / 2.0, -math.pi / 2.0 + 2.0 * math.pi * p)
        c.restore()
        L.stroke(orbit_col, lw)

        if electrons and p >= 0.95:
            ea = phase + idx * (2.0 * math.pi / 3.0) + 0.45
            lx, ly = math.cos(ea) * rx, math.sin(ea) * ry
            ex = cx + lx * math.cos(tilt) - ly * math.sin(tilt)
            ey = cy + lx * math.sin(tilt) + ly * math.cos(tilt)
            c.new_path()
            c.arc(ex, ey, max(1.1, rx * 0.085), 0, 2 * math.pi)
            L.fill(core_col)

    if progress > 0.05:
        nr = max(1.6, rx * 0.14) * min(1.0, progress * 3.0)
        c.new_path()
        c.arc(cx, cy, nr + 1.0, 0, 2 * math.pi)
        L.stroke(orbit_col[:3] + (0.65,), 0.7)
        c.new_path()
        c.arc(cx, cy, nr, 0, 2 * math.pi)
        L.fill(core_col)


def _mini_dial(L, cx, cy, r, frac=0.68):
    """Small circular analog needle meter for the home screen."""
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(BG[:3] + (0.92,), keep=True)
    L.stroke(G3, 1.0)
    c.new_path()
    c.arc(cx, cy, r - 2.0, 0, 2 * math.pi)
    L.stroke(G1, 0.7)
    # Scale ticks along upper 220-degree arc
    a_start = math.pi * 0.85
    a_span = math.pi * 1.30
    for k in range(7):
        a = a_start + a_span * (k / 6.0)
        r0 = r - 4.2 if k % 2 == 0 else r - 3.4
        r1 = r - 1.6
        c.move_to(cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        c.line_to(cx + math.cos(a) * r1, cy + math.sin(a) * r1)
        L.stroke(G4 if k / 6.0 <= frac else G2, 0.85)
    # Needle
    na = a_start + a_span * frac
    c.move_to(cx, cy)
    c.line_to(cx + math.cos(na) * (r - 3.6), cy + math.sin(na) * (r - 3.6))
    L.stroke(G4, 1.15)
    c.new_path()
    c.arc(cx, cy, 1.4, 0, 2 * math.pi)
    L.fill(G4)


# ---------------------------------------------------------------- backgrounds

_MENU_BG = None
_HOME_BG = None


def background():
    """Full 160 x 96 monochrome curved CRT menu background."""
    global _MENU_BG
    if _MENU_BG is not None:
        return _MENU_BG.copy()
    _MENU_BG = _crt_glass(W, H, top_round=True, bot_round=True, bezel=True, scan_alpha=0.40)
    return _MENU_BG.copy()


def home_background():
    """Full 160 x 96 home screen base; lower instrument dock hosts the 6 status icons."""
    global _HOME_BG
    if _HOME_BG is not None:
        return _HOME_BG.copy()
    img = _crt_glass(W, H, top_round=False, bot_round=True, bezel=True, scan_alpha=0.40)
    L = Layer(W, H)
    c = L.c
    # Riveted metal divider bar directly under the 160 x 65 home picture
    c.rectangle(2, 65.5, W - 4, 3.0)
    L.fill(G1[:3] + (0.85,))
    c.move_to(2, 65.5)
    c.line_to(W - 2, 65.5)
    L.stroke(G3, 0.9)
    c.move_to(2, 68.5)
    c.line_to(W - 2, 68.5)
    L.stroke(G2[:3] + (0.65,), 0.7)
    for rx in (8, 32, 80, 128, 152):
        _rivet(L, rx, 67.0, G4, 0.7)
    img.alpha_composite(_scan_fg(L.img()))
    _HOME_BG = img
    return img.copy()


def home_picture():
    """160 x 65 home picture: large atom above a retro horizon line, plus a small needle dial.
    Top-right (131..156, 10..23) is kept calm and dark for the battery icon.
    """
    w, h = W, 65
    img = _crt_glass(w, h, top_round=True, bot_round=False, bezel=True, scan_alpha=0.38)

    # Retro horizon line & oscilloscope perspective grid (rows 48..64)
    Gr = Layer(w, h)
    c = Gr.c
    hy = 49.5
    c.move_to(3, hy)
    c.line_to(w - 3, hy)
    Gr.stroke(G3, 1.0)
    # Perspective rays below horizon
    for k in range(-7, 8):
        c.move_to(64 + k * 7, hy)
        c.line_to(64 + k * 19, h)
    for y in (53.5, 58.5, 63.5):
        c.move_to(3, y)
        c.line_to(w - 3, y)
    Gr.stroke(G2[:3] + (0.48,), 0.7)
    # Horizon scale ticks
    for tx in range(12, 120, 8):
        c.move_to(tx + 0.5, hy - 2.0)
        c.line_to(tx + 0.5, hy)
        Gr.stroke(G2, 0.8)
    # Subtle vertical calibration strip on far left (x=8..14, y=10..42)
    c.move_to(9.5, 11)
    c.line_to(9.5, 44)
    Gr.stroke(G1, 0.9)
    for ty in range(12, 44, 6):
        c.move_to(9.5, ty + 0.5)
        c.line_to(13.5 if ty % 12 == 0 else 12.0, ty + 0.5)
        Gr.stroke(G2, 0.8)
    img.alpha_composite(_scan_fg(Gr.img()))

    # Large stylized atom symbol towering above the horizon (centered at x=64, y=27)
    At = Layer(w, h)
    draw_atom(At, 64, 27, 24.5, 8.6, orbit_col=G3, core_col=G4, lw=1.15, phase=0.35)
    img.alpha_composite(_scan_fg(_pglow(At.img(), 1.0, 0.75)))

    # Small analog dial on the lower-right (y=32..56, strictly below battery at y=10..23)
    Dl = Layer(w, h)
    _mini_dial(Dl, 136, 44, 11.5, frac=0.68)
    img.alpha_composite(_scan_fg(_pglow(Dl.img(), 0.7, 0.5)))

    return img


def scene():
    """The home screen without its icons: backdrop behind gauges and volume."""
    return over(home_background(), home_picture(), (0, 0))


# ---------------------------------------------------------------- small icons

def _lock(L, cx, cy, col):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2.3, 2.8, math.pi, 2 * math.pi)
    c.line_to(cx + 2.8, cy)
    c.move_to(cx - 2.8, cy)
    c.line_to(cx - 2.8, cy - 2.3)
    L.stroke(col, 1.25)
    L.rrect(cx - 4.3, cy - 0.5, 8.6, 6.6, 1.0)
    L.fill(col)
    c.new_path()
    c.arc(cx, cy + 2.5, 1.0, 0, 2 * math.pi)
    L.fill(BG)


def indicator(kind, on):
    """21 x 20: 'A', '1', 'lock', 'WIN', 'MAC'."""
    L = Layer(21, 20)
    _plate(L, 0, 0, 21, 20,
           stroke_col=G3 if on else G1,
           fill_col=G2 if on else BG,
           fill_alpha=0.28 if on else 0.75,
           rivet_col=G4 if on else G1,
           inner_line=False, r=2.0)
    G = Layer(21, 20)
    g = G4 if on else G2[:3] + (0.65,)
    if kind in ("A", "1"):
        G.text_vcenter(kind, 10.5, 10.5, 15.0, g, FONT, bold=False)
    elif kind == "lock":
        _lock(G, 10.5, 9.8, g)
    else:
        G.text_vcenter(kind, 10.5, 10.5, 10.5, g, FONT, bold=False)
    if on:
        return _scan_fg(over(_pglow(L.img(), 0.8, 0.7), _pglow(G.img(), 0.7, 0.5)))
    return _scan_fg(over(L.img(), G.img()))


def battery(level):
    """25 x 13: level 0..5, or 'charge'."""
    L = Layer(25, 13)
    frame = G2 if level == 0 else G3
    L.rrect(0.5, 1.5, 21.0, 10.0, 1.5)
    L.fill(BG[:3] + (0.92,), keep=True)
    L.stroke(frame, 1.0)
    L.rrect(22.0, 4.5, 2.5, 4.0, 0.6)
    L.fill(G4 if level != 0 else G2)
    if level == "charge":
        L.poly([(13.4, 2.2), (7.0, 7.1), (10.8, 7.1), (9.2, 11.0), (15.6, 5.9), (11.8, 5.9)])
        L.fill(G4)
    elif level == 0:
        # Empty warning cross inside cell
        L.c.move_to(8.0, 4.0)
        L.c.line_to(14.0, 9.0)
        L.c.move_to(14.0, 4.0)
        L.c.line_to(8.0, 9.0)
        L.stroke(G4, 1.1)
    else:
        for i in range(level):
            col = G4 if (level == 1 or i == level - 1) else G3
            L.c.rectangle(2.5 + i * 3.75, 3.5, 2.8, 6.0)
            L.fill(col)
    return _scan_fg(_pglow(L.img(), 0.7, 0.6))


def connection(active, bt):
    """64 x 20: active in 'usb', '24g', 'bt' or None; bt = 1..3 or None."""
    L = Layer(64, 20)
    G = Layer(64, 20)
    for k, mode in enumerate(("usb", "24g", "bt")):
        x = k * 22
        on = (active == mode)
        _plate(L, x, 0, 20, 20,
               stroke_col=G3 if on else G1,
               fill_col=G2 if on else BG,
               fill_alpha=0.28 if on else 0.75,
               rivet_col=G4 if on else G1,
               inner_line=False, r=2.0)
        g = G4 if on else G2[:3] + (0.65,)
        if mode == "usb":
            gl.plug(G, x + 10, 10, g, 1.15)
        elif mode == "24g":
            gl.waves(G, x + 10, 10, g, 1.15)
        else:
            lab = "BT" + (str(bt) if bt else "")
            G.text_vcenter(lab, x + 10, 10.5, 10.5 if bt else 11.5, g, FONT, bold=False)
    return _scan_fg(over(_pglow(L.img(), 0.8, 0.65), _pglow(G.img(), 0.7, 0.45 if active else 0.0)))


# ---------------------------------------------------------------- menus

def _title(L, s):
    """1950s laboratory instrument header with miniature atom mark and double rule."""
    draw_atom(L, 12.0, 11.5, 5.2, 2.1, orbit_col=G3, core_col=G4, lw=0.75,
              phase=0.4, electrons=False)
    L.text(s.upper(), 21, 15.0, 13.5, G4, FONT, bold=False)
    L.c.move_to(7, 18.5)
    L.c.line_to(W - 7, 18.5)
    L.stroke(G2, 0.9)
    L.c.move_to(7, 20.0)
    L.c.line_to(W - 7, 20.0)
    L.stroke(G1, 0.6)
    _rivet(L, W - 10, 11.5, G3, 1.0)


def _dots(L, n, cur, y=LY.DOTS_Y):
    x0 = 80 - (n - 1) * 5.0
    for i in range(n):
        cx = x0 + i * 10.0
        L.c.new_path()
        if i == cur:
            L.c.arc(cx, y, 2.1, 0, 2 * math.pi)
            L.fill(G4)
        else:
            L.c.arc(cx, y, 1.5, 0, 2 * math.pi)
            L.stroke(G2, 0.9)


def _chevrons(L, cx, cy, n, col):
    c = L.c
    c.new_path()
    for i in range(n):
        x = cx - (n - 1) * 2.2 + i * 4.4
        c.move_to(x - 1.5, cy - 3.0)
        c.line_to(x + 1.5, cy)
        c.line_to(x - 1.5, cy + 3.0)
    L.stroke(col, 1.2)


def _gauge_panel_img():
    """Riveted analog meter housing sitting in rows 40..93 (leaves rows 0..39 untouched)."""
    P = Layer(W, H)
    _plate(P, 6, 40, 148, 53, stroke_col=G3, fill_col=BG, fill_alpha=0.92,
           rivet_col=G4, inner_line=True, r=3.0)
    return _scan_fg(P.img())


def gauge(kind, pct, bg=None):
    """Analog needle-dial gauge ('light' or 'speed', pct 0..100) over the home scene.
    Rows 0..39 are strictly identical across all 6 levels (firmware redraws rows 40..95 only).
    """
    base = bg or over(scene(), _gauge_panel_img())
    cx, cy = 80.0, 77.0
    r_arc = 26.5

    # Static dial backdrop & side icons (all inside rows 42..90)
    S = Layer(W, H)
    sc = S.c
    if kind == "light":
        gl.sun(S, 23, 66, 2.2, G2, 1.0)
        gl.sun(S, 137, 66, 3.2, G4, 1.0)
    else:
        _chevrons(S, 23, 66, 1, G2)
        _chevrons(S, 137, 66, 3, G4)

    # Semicircular dial scale frame
    sc.new_path()
    sc.arc(cx, cy, r_arc, math.pi, 2.0 * math.pi)
    S.stroke(G2, 1.0)
    sc.new_path()
    sc.arc(cx, cy, r_arc - 5.5, math.pi, 2.0 * math.pi)
    S.stroke(G1, 0.8)
    # Recessed digital-window plaque under pivot
    _plate(S, 62, 80, 36, 10, stroke_col=G2, fill_col=BG, fill_alpha=0.95,
           rivet_col=None, inner_line=False, r=1.5)

    # Dynamic dial elements: lit ticks, active arc, pivoting needle, percentage readout
    D = Layer(W, H)
    dc = D.c
    frac = max(0.0, min(1.0, pct / 100.0))
    if frac > 0.0:
        dc.new_path()
        dc.arc(cx, cy, r_arc, math.pi, math.pi + math.pi * frac)
        D.stroke(G4, 1.8)

    # 11 radial calibration ticks (0%..100%)
    for k in range(11):
        kf = k / 10.0
        a = math.pi + math.pi * kf
        major = (k % 2 == 0)
        r0 = r_arc - (5.2 if major else 3.2)
        r1 = r_arc + (1.4 if major else 0.6)
        dc.move_to(cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        dc.line_to(cx + math.cos(a) * r1, cy + math.sin(a) * r1)
        D.stroke(G4 if kf <= frac + 1e-6 else G2, 1.15 if major else 0.8)

    # Analog indicator needle + hub
    na = math.pi + math.pi * frac
    nx = cx + math.cos(na) * (r_arc - 3.0)
    ny = cy + math.sin(na) * (r_arc - 3.0)
    dc.move_to(cx - math.cos(na) * 3.0, cy - math.sin(na) * 3.0)
    dc.line_to(nx, ny)
    D.stroke(G4, 1.6)
    dc.new_path()
    dc.arc(cx, cy, 3.2, 0, 2 * math.pi)
    D.fill(G1, keep=True)
    D.stroke(G4, 1.0)
    _rivet(D, cx, cy, G4, 1.1)

    # Percentage readout inside lower dial plaque
    D.text_vcenter(f"{pct}%", cx, 85.2, 10.5, G4, FONT, bold=False)

    dyn = _scan_fg(_pglow(D.img(), 0.9, 0.7))
    # Guarantee rows 0..39 are strictly invariant across all 6 gauge levels
    a_ch = dyn.getchannel("A")
    a_ch.paste(0, (0, 0, W, 40))
    dyn.putalpha(a_ch)

    return over(over(base, _scan_fg(S.img())), dyn)


def effects(page, titled=True, labels=None, bg=None, lang="fr"):
    """One of the 5 effect pages (4 riveted plaques each); labels: 20 texts, last is 'off'."""
    base = bg or background()
    labels = labels or effect_labels(lang)
    L, T = Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["effects"])
    for k, (x, y, w, h) in enumerate(LY.PILLS):
        n = page * 4 + k
        off = (n == 19)
        _plate(L, x, y, w, h,
               stroke_col=G3,
               fill_col=BG if off else G1,
               fill_alpha=0.82 if off else 0.52,
               rivet_col=G2 if off else G4,
               inner_line=False, r=2.0)
        cy = y + h / 2.0
        if off:
            T.text_label(labels[n], x + w / 2.0, cy + 0.5, 11.5, G3, FONT, bold=False)
        else:
            # Tiny atomic/reticle marker on left of plate
            L.c.new_path()
            L.c.arc(x + 9.5, cy, 2.4, 0, 2 * math.pi)
            L.stroke(G3, 0.85)
            _rivet(L, x + 9.5, cy, G4, 0.9)
            T.text_label(labels[n], x + 37.5, cy + 0.5, 11.5, G4, FONT, bold=False)
    _dots(T, 5, page, LY.DOTS_Y)
    fg = _scan_fg(over(_pglow(L.img(), 0.75, 0.55), T.img()))
    return over(base, fg)


def colours(titled=True, bg=None, title=None, lang="fr"):
    """Strictly monochrome CRT swatch dials with distinct phosphor levels & crisp labels."""
    title = title or LABELS[lang]["colours"]
    base = bg or background()
    L, T = Layer(W, H), Layer(W, H)
    _title(T, title)
    specs = [
        ("RGB", "rgb"), ("R", "g1"), ("O", "g1"), ("Y", "g2"), ("G", "g3"),
        ("C", "g2"), ("B", "g1"), ("P", "g2"), ("W", "g4"),
    ]
    for (lab, style), (cx, cy) in zip(specs, LY.COLOUR_CENTRES):
        c = L.c
        if style == "rgb":
            c.new_path()
            c.arc(cx, cy, 8.8, 0, 2 * math.pi)
            L.fill(G1[:3] + (0.85,), keep=True)
            L.stroke(G4, 1.0)
            draw_atom(L, cx, cy, 7.2, 2.8, orbit_col=G3, core_col=G4, lw=0.75, electrons=False)
            T.text_outline("RGB", cx, cy + 0.3, 9.2, G4, BG, FONT, bold=False, ew=2.0)
        elif style == "g4":
            c.new_path()
            c.arc(cx, cy, 8.8, 0, 2 * math.pi)
            L.fill(G4, keep=True)
            L.stroke(G4, 1.0)
            T.text_vcenter(lab, cx, cy + 0.5, 12.5, BG, FONT, bold=False)
        elif style == "g3":
            c.new_path()
            c.arc(cx, cy, 8.8, 0, 2 * math.pi)
            L.fill(G3[:3] + (0.82,), keep=True)
            L.stroke(G4, 1.0)
            T.text_vcenter(lab, cx, cy + 0.5, 12.5, BG, FONT, bold=False)
        elif style == "g2":
            c.new_path()
            c.arc(cx, cy, 8.8, 0, 2 * math.pi)
            L.fill(G2[:3] + (0.55,), keep=True)
            L.stroke(G3, 1.0)
            c.new_path()
            c.arc(cx, cy, 6.8, 0, 2 * math.pi)
            L.stroke(G2[:3] + (0.55,), 0.6)
            T.text_vcenter(lab, cx, cy + 0.5, 12.5, G4, FONT, bold=False)
        else:
            c.new_path()
            c.arc(cx, cy, 8.8, 0, 2 * math.pi)
            L.fill(G1[:3] + (0.75,), keep=True)
            L.stroke(G3, 1.0)
            T.text_vcenter(lab, cx, cy + 0.5, 12.5, G4, FONT, bold=False)
    fg = _scan_fg(over(_pglow(L.img(), 0.75, 0.55), T.img()))
    return over(base, fg)


def _lang_glyph(L, cx, cy, col):
    L.text_vcenter("中", cx - 3.3, cy - 1.5, 7.6, col, "Noto Sans CJK SC", bold=False)
    L.text_vcenter("En", cx + 3.6, cy + 3.2, 9.5, col, FONT, bold=False)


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
    (("link", G4, "connect"), ("cycle", G4, "layout")),
    (("bulb", G4, "effects"), ("sparkle", G4, "colours")),
    (("sun_ring", G4, "brightness"), ("dial", G4, "speed")),
    (("speaker", G4, "volume"), ("lang", G4, "language")),
]


def config(left, right, page, titled=True, bg=None, title=None, lang="fr"):
    """left / right: (glyph name, colour, label); right may be None (one dial, centred)."""
    base = bg or background()
    title = title or LABELS[lang]["config"]
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, title)
    cy = LY.CONFIG_ICON_Y - 1.0
    pairs = ((left, LY.CONFIG_X[0]), (right, LY.CONFIG_X[1])) if right else ((left, LY.CONFIG_ONE_X),)
    for (glyph, col, lab), cx in pairs:
        _dial_frame(L, cx, cy, 13.0, stroke_col=G3, fill_col=G1, fill_alpha=0.45, rivets=True)
        GLYPHS[glyph](G, cx, cy, col)
        # Riveted metal nameplate ending cleanly at y=76 (gap=2 above selection bar at y=79)
        pw = 62
        px = round(cx - pw / 2.0)
        _plate(L, px, 64, pw, 13, stroke_col=G3, fill_col=G1, fill_alpha=0.55,
               rivet_col=G4, inner_line=False, r=1.5)
        T.text_label(lab, cx, 70.5, 10.8, G4, FONT, bold=False)
    _dots(T, 4, page, LY.DOTS_Y)
    fg = _scan_fg(over(over(_pglow(L.img(), 0.75, 0.55), _pglow(G.img(), 0.7, 0.5)), T.img()))
    return over(base, fg)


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
    items = ("usb", "24g", "bt1", "bt2", "bt3", "back")
    for k, what in enumerate(items):
        cx, cy = LY.CONNECT_CENTRES[k]
        x0, y0 = round(cx - 11.5), cy - 10          # 23 x 20 plaque, bottom y1 = 49 / 81 (gap = 2)
        _plate(L, x0, y0, 23, 20, stroke_col=G3, fill_col=G1, fill_alpha=0.48,
               rivet_col=G4, inner_line=False, r=2.0)
        if what == "usb":
            gl.plug(G, cx, cy, G4, 1.15)
        elif what == "24g":
            gl.dongle(G, cx, cy + 0.5, G4, 1.05)
        elif what == "back":
            gl.back(G, cx + 0.5, cy - 0.5, G4, 1.15)
        else:
            G.text_vcenter(what.upper(), cx, cy + 0.5, 11.0, G4, FONT, bold=False)
    fg = _scan_fg(over(over(_pglow(L.img(), 0.75, 0.55), _pglow(G.img(), 0.7, 0.45)), T.img()))
    return over(base, fg)


def pairing(mode, waves):
    """Radar-pulse pairing screen; all animated rings stay strictly within rows 0..58."""
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    cx, cy = 80.0, 30.0

    # Faint radar crosshairs inside the upper scope (rows 6..54)
    L.c.move_to(cx - 26, cy)
    L.c.line_to(cx + 26, cy)
    L.c.move_to(cx, cy - 24)
    L.c.line_to(cx, cy + 24)
    L.stroke(G1, 0.7)

    _dial_frame(L, cx, cy, 12.5, stroke_col=G3, fill_col=G1, fill_alpha=0.55, rivets=False)
    for i in range(waves):
        r = 16.5 + i * 3.8
        col = G4 if i == waves - 1 else G3
        for a0, a1 in ((math.pi * 0.78, math.pi * 1.22), (-math.pi * 0.22, math.pi * 0.22)):
            L.c.new_path()
            L.c.arc(cx, cy, r, a0, a1)
            L.stroke(col, 1.45)

    if mode == "bt":
        G.text_vcenter("BT", cx, cy + 0.5, 14.5, G4, FONT, bold=False)
    else:
        G.c.save()
        G.c.translate(cx, cy)
        G.c.scale(1.15, 1.15)
        gl.dongle(G, 0, 0, G4, 1.1)
        G.c.restore()

    # Static bottom nameplate (rows 62..86, always taken from waves=1 full screen)
    _plate(T, 28, 63, 104, 21, stroke_col=G3, fill_col=G1, fill_alpha=0.45,
           rivet_col=G4, inner_line=False, r=2.0)
    status = "SYNC : BT" if mode == "bt" else "SYNC : 2.4G"
    T.text_vcenter(status, 80, 74.0, 12.0, G4, FONT, bold=False)

    fg = _scan_fg(over(over(_pglow(L.img(), 0.9, 0.7), _pglow(G.img(), 0.7, 0.5)), T.img()))
    return over(base, fg)


def check(ok):
    base = background()
    L, T = Layer(W, H), Layer(W, H)
    if ok:
        _dial_frame(L, 80, 41, 18.0, stroke_col=G3, fill_col=G1, fill_alpha=0.55, rivets=True)
        gl.check(L, 80, 41, G4, 1.25, 2.5)
        _plate(T, 50, 67, 60, 16, stroke_col=G3, fill_col=G1, fill_alpha=0.50,
               rivet_col=G4, inner_line=False, r=2.0)
        T.text_vcenter("OK", 80, 75.5, 12.5, G4, FONT, bold=False)
    else:
        _plate(L, 61, 23, 38, 36, stroke_col=G3, fill_col=G1, fill_alpha=0.45,
               rivet_col=G4, inner_line=True, r=2.0)
        gl.cross(L, 80, 41, G4, 1.2, 2.5)
        _plate(T, 44, 67, 72, 16, stroke_col=G2, fill_col=BG, fill_alpha=0.85,
               rivet_col=G3, inner_line=False, r=2.0)
        T.text_vcenter("NO LINK", 80, 75.5, 11.5, G4, FONT, bold=False)
    fg = _scan_fg(over(_pglow(L.img(), 1.0, 0.8), T.img()))
    return over(base, fg)


def system(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    _title(T, LABELS[lang]["system"])
    for txt, cx in zip(("WIN", "MAC"), LY.SYSTEM_X):
        x0, y0 = round(cx - 17), 43                 # 34 x 25 riveted plate, y1 = 67 (gap = 2)
        _plate(L, x0, y0, 34, 25, stroke_col=G3, fill_col=G1, fill_alpha=0.52,
               rivet_col=G4, inner_line=True, r=2.0)
        G.text_vcenter(txt, cx, y0 + 13.0, 13.5, G4, FONT, bold=False)
    fg = _scan_fg(over(over(_pglow(L.img(), 0.75, 0.55), _pglow(G.img(), 0.7, 0.45)), T.img()))
    return over(base, fg)


def language(titled, lang="fr"):
    base = background()
    L, G, T = Layer(W, H), Layer(W, H), Layer(W, H)
    t = LABELS[lang]
    _title(T, t["language"])
    cy = LY.LANGUAGE_Y - 1.5
    for glyph, cx, lab in (("中", LY.LANGUAGE_X[0], t["chinese"]),
                           ("En", LY.LANGUAGE_X[1], t["english"])):
        x0, y0 = round(cx - 13), round(cy - 11.5)   # 26 x 23 riveted plate
        _plate(L, x0, y0, 26, 23, stroke_col=G3, fill_col=G1, fill_alpha=0.52,
               rivet_col=G4, inner_line=False, r=2.0)
        if glyph == "中":
            G.text_vcenter(glyph, cx, cy, 11.5, G4, "Noto Sans CJK SC", bold=False)
        else:
            G.text_vcenter(glyph, cx, cy + 0.5, 14.0, G4, FONT, bold=False)
        # Riveted nameplate ending at y=75 (gap=2 above selection bar at y=78)
        pw = 50
        _plate(L, round(cx - pw / 2.0), 63, pw, 13, stroke_col=G3, fill_col=G1, fill_alpha=0.55,
               rivet_col=G4, inner_line=False, r=1.5)
        T.text_label(lab, cx, 69.5, 11.0, G4, FONT, bold=False)
    fg = _scan_fg(over(over(_pglow(L.img(), 0.75, 0.55), _pglow(G.img(), 0.7, 0.45)), T.img()))
    return over(base, fg)


def _vol_panel_img():
    """Riveted metal plate for volume overlay; interior clear for both vol_key crops."""
    P = Layer(W, H)
    _plate(P, 4, 36, 152, 30, stroke_col=G3, fill_col=BG, fill_alpha=0.92,
           rivet_col=G4, inner_line=False, r=2.5)
    return _scan_fg(P.img())


def volume(titled, lang="fr", minus=True, plus=True):
    """Volume overlay; minus crop is (8, 43, 27x16), plus crop is (113, 40, 39x22)."""
    base = over(scene(), _vol_panel_img())
    L, K, T = Layer(W, H), Layer(W, H), Layer(W, H)

    # Riveted header plaque across the full width, opaque, so the title rule never crosses the atom
    title = LABELS[lang]["volume"]
    R = Layer(W, H)
    _plate(R, 3, 2, W - 6, 21, stroke_col=G3, fill_col=BG, fill_alpha=1.0,
           rivet_col=None, inner_line=False, r=2.0)
    base = over(base, _scan_fg(R.img()))
    _title(T, title)

    # Central oscilloscope VU-style bar (strictly inside x=40..106, clear of both vol_key crops)
    _plate(L, 40, 45, 66, 12, stroke_col=G2, fill_col=BG, fill_alpha=0.95,
           rivet_col=None, inner_line=False, r=1.5)
    for i in range(8):
        col = G4 if i >= 5 else (G3 if i >= 2 else G2)
        L.c.rectangle(43.0 + i * 7.75, 47.5, 5.5, 7.0)
        L.fill(col)

    if minus:
        gl.speaker(K, 18, 51, G4, "-", 1.2)
    if plus:
        gl.speaker(K, 124, 51, G4, "+", 1.2)

    fg = _scan_fg(over(over(_pglow(L.img(), 0.75, 0.55), _pglow(K.img(), 0.75, 0.65)), T.img()))
    return over(base, fg)