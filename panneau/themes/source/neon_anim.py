"""Néon boot animation: the grid draws itself, the sun rises, GK600 lights up like a neon sign.

    python3 neon_anim.py   -> out/neon_boot.gif (+ contact sheet)
"""
import math
import os

from draw import Layer, hexc, glow, stars, W, H
from neon import MAG, YEL, BG0, BG1
from grimoire_anim import save_gif, sheet

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

HY = 60                       # horizon


def backdrop(grid=1.0, sun=1.0, star_a=1.0):
    L = Layer(W, H)
    L.c.rectangle(0, 0, W, H)
    L.c.set_source(L.lingrad(0, 0, 0, H, [(0, BG0), (0.62, hexc("2a0b45")), (1, BG1)]))
    L.c.fill()
    img = L.img()
    if star_a > 0:
        s = stars(W, HY - 4, 45, 4, (230, 220, 255), big=0.06)
        s.putalpha(s.getchannel("A").point(lambda v: int(v * star_a)))
        img.alpha_composite(s)
    if sun > 0:
        S = Layer(W, H)
        r = 22
        cy = HY + r - sun * (r + 4)
        S.c.save()
        S.c.rectangle(0, 0, W, HY)
        S.c.clip()
        S.c.arc(80, cy, r, 0, 2 * math.pi)
        S.c.set_source(S.lingrad(0, cy - r, 0, cy + r, [(0, YEL), (0.55, hexc("ff8a3d")), (1, MAG)]))
        S.c.fill()
        S.c.set_operator(0)
        for k, y in enumerate(range(int(cy) + 2, HY, 4)):
            S.c.rectangle(0, y, W, 1 + k * 0.4)
            S.c.fill()
        S.c.restore()
        img.alpha_composite(glow(S.img(), 2.5, 0.7))
    if grid > 0:
        G = Layer(W, H)
        half = 80 * min(1.0, grid * 1.6)
        G.c.move_to(80 - half, HY + 0.5)
        G.c.line_to(80 + half, HY + 0.5)
        G.stroke(MAG, 1.2)
        g2 = max(0.0, (grid - 0.4) / 0.6)
        if g2 > 0:
            for k in range(-9, 10):
                G.c.move_to(80 + k * 4, HY)
                G.c.line_to(80 + k * 4 + (k * 26 - k * 4) * g2, HY + (H + 2 - HY) * g2)
            for i, y in enumerate((63, 67, 73, 81, 92)):
                if (y - HY) / (H - HY) <= g2:
                    G.c.move_to(0, y + 0.5)
                    G.c.line_to(W, y + 0.5)
            G.stroke(MAG[:3] + (0.55,), 0.8)
        img.alpha_composite(glow(G.img(), 1.2, 1.0))
    return img


def sign(level):
    """GK600 as a neon sign; level 0 (off) .. 1 (fully lit)."""
    T = Layer(W, H)
    T.c.select_font_face("Poppins", 0, 1)
    T.c.set_font_size(24)
    xb, yb, tw, th, xa, ya = T.c.text_extents("GK600")
    T.c.move_to(80 - (xb + tw / 2), 36 - (yb + th / 2))
    T.c.text_path("GK600")
    if level <= 0.05:
        T.c.set_source_rgba(0.35, 0.25, 0.45, 0.8)          # unlit glass tubes
        T.c.set_line_width(1.0)
        T.c.stroke()
        return T.img()
    T.c.set_source_rgba(*MAG[:3], 0.9 * level)
    T.c.set_line_width(2.2)
    T.c.stroke_preserve()
    T.c.set_source_rgba(0.85, 1.0, 1.0, level)
    T.c.fill()
    return glow(T.img(), 2.2, 1.1 + 0.8 * level)


def boot_frames():
    frames, durs = [], []

    def add(img, ms):
        frames.append(img.convert("RGB"))
        durs.append(ms)

    for i in range(8):
        add(backdrop(grid=(i + 1) / 8, sun=0, star_a=(i + 1) / 8), 60)
    for i in range(8):
        img = backdrop(grid=1, sun=(i + 1) / 8)
        img.alpha_composite(sign(0))
        add(img, 60)
    for lvl, ms in ((1, 60), (0, 80), (0.6, 50), (0, 60), (1, 50), (0.3, 40), (1, 60), (0, 40),
                    (1, 80), (0.85, 60), (1, 80)):
        img = backdrop(grid=1, sun=1)
        img.alpha_composite(sign(lvl))
        add(img, ms)
    for i in range(6):
        img = backdrop(grid=1, sun=1)
        img.alpha_composite(sign(0.9 + 0.1 * math.sin(i)))
        add(img, 80)
    return frames, durs


if __name__ == "__main__":
    f, d = boot_frames()
    os.makedirs(OUT, exist_ok=True)
    save_gif(f, d, os.path.join(OUT, "neon_boot.gif"))
    sheet(f, os.path.join(OUT, "neon_boot_sheet.png"), cols=7)
    print(len(f), "frames", sum(d), "ms")
