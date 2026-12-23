"""Clock screen of the « Atome » style for the GK600 screen theme.

1950s retro-futuristic monochrome green phosphor CRT design.
Features curved CRT glass bezel, instrument scanlines, riveted metal plates,
a graduated scale, and a small atom whose electrons turn.
VT323 is drawn at multiples of 16 px, unemboldened: its pixels then fall on the screen grid.
"""
import math

from draw import Layer, glow, W, H
from atome import BG, FONT, G1, G2, G3, G4, _crt_glass

# Palette : niveaux de vert phosphore monochrome strictement respectés
# Mode jour :
DAY_BG = BG
DAY_G1 = G1
DAY_G2 = G2
DAY_G3 = G3
DAY_G4 = G4

# Mode nuit : bridé sous 128 (max canal <= 128), moyenne globale du fond <= 10
NIGHT_BG = (1 / 255, 3 / 255, 1 / 255, 1.0)
NIGHT_G1 = (8 / 255, 24 / 255, 10 / 255, 1.0)
NIGHT_G2 = (18 / 255, 60 / 255, 24 / 255, 1.0)
NIGHT_G3 = (30 / 255, 95 / 255, 38 / 255, 1.0)
NIGHT_G4 = (42 / 255, 126 / 255, 52 / 255, 1.0)

CLOCK = {
    "digit_size": (28, 44),
    "digits": ((13, 17), (42, 17), (90, 17), (119, 17)),
    "colon_size": (12, 44),
    "colon": (74, 17),
    "date": {"cx": 80, "y": 66, "h": 16, "gap": 4},
    "seconds": (24, 85, 112, 4),
    "ornament": {"pos": (131, 4), "size": (19, 13), "frames": 8, "ms": 200},
}


def clock_background(mode):
    if mode == "day":
        # Verre CRT avec bordures arrondies, scanlines et cadre instrument
        img = _crt_glass(W, H, top_round=True, bot_round=True, bezel=True, scan_alpha=0.36)
        L = Layer(W, H)
        c = L.c
        
        # Rivets d'angles de plaque métallique
        for rx, ry in ((7, 7), (153, 7), (7, 89), (153, 89)):
            c.new_path()
            c.arc(rx, ry, 0.8, 0, 2 * math.pi)
            L.fill(DAY_G2)
            
        # Graduated instrument scale between the time and the date (nothing behind the digits)
        c.rectangle(16, 63, 129, 1)
        L.fill(DAY_G1)
        for k in range(17):
            major = k % 4 == 0
            c.rectangle(16 + k * 8, 60 if major else 62, 1, 4 if major else 2)
            L.fill(DAY_G2 if major else DAY_G1)

        img.alpha_composite(L.img())
        return img
    else:
        # Mode nuit : écran sombre pour économiser la lumière, moyenne <= 10
        L = Layer(W, H)
        c = L.c
        c.rectangle(0, 0, W, H)
        L.fill(NIGHT_BG)
        
        # Fine bordure d'ouverture du tube
        c.set_line_width(0.7)
        L.rrect(2.5, 2.5, W - 5, H - 5, 5.0)
        L.stroke(NIGHT_G1[:3] + (0.50,))
        
        # Mini rivets de repère d'angles
        for rx, ry in ((6, 6), (154, 6), (6, 90), (154, 90)):
            c.new_path()
            c.arc(rx, ry, 0.7, 0, 2 * math.pi)
            L.fill(NIGHT_G1[:3] + (0.75,))
            
        return L.img()


def clock_digit(ch, mode):
    w, h = CLOCK["digit_size"]
    L = Layer(w, h)
    col_core = DAY_G4 if mode == "day" else NIGHT_G4
    
    if ch == "-":
        L.rrect(6, h / 2 - 2, w - 12, 4, 1.5)
        L.fill(col_core)
    else:
        # Chiffres style terminal à phosphore vert VT323
        xb, yb, tw, th, _, _ = L.text_box("8", 64, FONT, False)
        L.text(ch, round((w - tw) / 2 - xb), round((h - th) / 2 - yb), 64, col_core, FONT, bold=False)
        
    img = L.img()
    if mode == "day":
        img = glow(img, 1.0, 0.45)
    return img


def clock_colon(on, mode):
    w, h = CLOCK["colon_size"]
    L = Layer(w, h)
    col = (DAY_G4 if on else DAY_G1) if mode == "day" else (NIGHT_G4 if on else NIGHT_G1)
    
    # Points d'oscilloscope
    for y in (h / 2 - 7, h / 2 + 7):
        L.c.new_path()
        L.c.arc(w / 2, y, 2.2, 0, 2 * math.pi)
        L.fill(col)
        
    img = L.img()
    if mode == "day" and on:
        img = glow(img, 0.9, 0.45)
    return img


def _word(text, mode):
    h = CLOCK["date"]["h"]
    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(text, 16, FONT, False)
    w = math.ceil(tw) + 4
    L = Layer(w, h)
    col = DAY_G4 if mode == "day" else NIGHT_G4
    L.text(text, round(2 - xb), 11, 16, col, FONT, bold=False)
    img = L.img()
    if mode == "day":
        img = glow(img, 0.7, 0.4)
    return img


def clock_word(text, mode):
    return _word(text, mode)


def clock_message(text, mode):
    return _word(text, mode)


def clock_seconds(full, mode):
    _, _, w, h = CLOCK["seconds"]
    L = Layer(w, h)
    col_on = DAY_G4 if mode == "day" else NIGHT_G4
    col_off = DAY_G1 if mode == "day" else NIGHT_G1
    
    num_blocks = 14
    block_w = 6
    gap = 2
    
    # Barre de progression segmentée d'impulsion
    for i in range(num_blocks):
        bx = 1 + i * (block_w + gap)
        L.rrect(bx, 0.5, block_w, h - 1, 0.8)
        L.fill(col_on if full else col_off)
        
    img = L.img()
    if mode == "day" and full:
        img = glow(img, 0.8, 0.4)
    return img


def clock_ornament(i, mode):
    """Two crossed orbits, a nucleus and one electron per orbit: all this size can show clearly."""
    w, h = CLOCK["ornament"]["size"]
    L = Layer(w, h)
    c = L.c
    cx, cy, rx, ry = w / 2, h / 2, 8.0, 2.7
    orbit = DAY_G2 if mode == "day" else NIGHT_G2
    core = DAY_G4 if mode == "day" else NIGHT_G4
    for tilt in (0.5, -0.5):
        c.save()
        c.translate(cx, cy)
        c.rotate(tilt)
        c.scale(1.0, ry / rx)
        c.new_path()
        c.arc(0, 0, rx, 0, 2 * math.pi)
        c.restore()
        L.stroke(orbit, 0.9)
    c.rectangle(cx - 1.5, cy - 1.5, 3, 3)
    L.fill(core)
    for tilt, start in ((0.5, 0.0), (-0.5, math.pi / 2)):
        a = start + i * 2 * math.pi / CLOCK["ornament"]["frames"]
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        x = cx + ex * math.cos(tilt) - ey * math.sin(tilt)
        y = cy + ex * math.sin(tilt) + ey * math.cos(tilt)
        c.rectangle(min(w - 2, max(0, round(x - 1))), min(h - 2, max(0, round(y - 1))), 2, 2)
        L.fill(core)
    return L.img()
