"""Atome (Atomic) animations: monochrome CRT radar sweep (seamless loop) and CRT warm-up boot.

    python3 atome_anim.py   -> out/atome_screen.gif, out/atome_boot.gif (+ contact sheets)
"""
import math
import os
import random

import cairocffi as cairo
from PIL import Image

from draw import Layer, mix, glow, W, H
from grimoire_anim import save_gif, sheet
from atome import (
    BG, G1, G2, G3, G4, FONT,
    _crt_glass, _scan_fg, _rivet, _plate, draw_atom,
)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


# ---------------------------------------------------------------- screen GIF: radar sweep

class RadarScope:
    """1950s monochrome CRT radar scope with sweeping phosphor beam and decaying blips."""

    def __init__(self, seed=55):
        self.cx, self.cy = 80.0, 48.0
        self.radius = 40.0

        # Static CRT shell + concentric radar rings + range crosshairs + side instrument ticks
        base = _crt_glass(W, H, top_round=True, bot_round=True, bezel=True, scan_alpha=0.40)
        L = Layer(W, H)
        c = L.c

        # Outer scope housing ring
        c.new_path()
        c.arc(self.cx, self.cy, self.radius, 0, 2 * math.pi)
        L.fill(BG[:3] + (0.45,), keep=True)
        L.stroke(G3, 1.1)

        # Inner range rings
        for rr in (13.5, 27.0):
            c.new_path()
            c.arc(self.cx, self.cy, rr, 0, 2 * math.pi)
            L.stroke(G2[:3] + (0.65,), 0.8)

        # Hairline crosshairs (0, 45, 90, 135 degrees)
        for deg in (0, 45, 90, 135):
            a = math.radians(deg)
            dx, dy = math.cos(a) * self.radius, math.sin(a) * self.radius
            c.move_to(self.cx - dx, self.cy - dy)
            c.line_to(self.cx + dx, self.cy + dy)
            L.stroke(G1 if deg % 90 else G2[:3] + (0.55,), 0.7)

        # Perimeter compass ticks (every 15 degrees)
        for k in range(24):
            a = k * (2.0 * math.pi / 24.0)
            r0 = self.radius - (3.5 if k % 3 == 0 else 2.0)
            c.move_to(self.cx + math.cos(a) * r0, self.cy + math.sin(a) * r0)
            c.line_to(self.cx + math.cos(a) * self.radius, self.cy + math.sin(a) * self.radius)
            L.stroke(G3 if k % 3 == 0 else G2, 0.85)

        # Subtle riveted side calibration rails on left & right margins
        for sx, sign in ((10.5, 1), (W - 10.5, -1)):
            c.move_to(sx, 18)
            c.line_to(sx, 78)
            L.stroke(G1, 0.9)
            for ty in range(20, 79, 8):
                ln = 4.5 if (ty - 20) % 16 == 0 else 2.5
                c.move_to(sx, ty + 0.5)
                c.line_to(sx + sign * ln, ty + 0.5)
                L.stroke(G2, 0.8)
            _rivet(L, sx + sign * 2, 13.0, G3, 0.9)
            _rivet(L, sx + sign * 2, 83.0, G3, 0.9)

        base.alpha_composite(_scan_fg(L.img()))
        self.backdrop = base

        # Deterministic radar blips (polar coordinates inside scope)
        rnd = random.Random(seed)
        self.blips = []
        for idx in range(9):
            ang = (idx * 2.0 * math.pi / 9.0 + rnd.uniform(-0.22, 0.22)) % (2.0 * math.pi)
            dist = rnd.uniform(9.5, self.radius - 5.0)
            size = rnd.uniform(1.4, 2.2)
            self.blips.append((dist, ang, size))

    def frame(self, t):
        """Render frame at periodic phase t in [0, 1); loops seamlessly at t=0 and t=1."""
        img = self.backdrop.copy()
        theta = (2.0 * math.pi * t) % (2.0 * math.pi)

        # Phosphor persistence sweep wedge (~72 degrees trailing behind theta)
        Sw = Layer(W, H)
        sc = Sw.c
        steps = 16
        wedge = math.radians(72.0)
        for i in range(steps):
            u0 = i / steps
            u1 = (i + 1) / steps
            a0 = theta - wedge * u1
            a1 = theta - wedge * u0
            fade = (1.0 - u0) ** 2.2
            col = mix(G1, G3, 1.0 - u0)
            sc.new_path()
            sc.move_to(self.cx, self.cy)
            sc.arc(self.cx, self.cy, self.radius - 0.8, a0, a1)
            sc.close_path()
            Sw.fill(col[:3] + (0.42 * fade,))

        # Leading bright sweep beam
        sc.new_path()
        sc.move_to(self.cx, self.cy)
        sc.line_to(self.cx + math.cos(theta) * (self.radius - 0.6),
                   self.cy + math.sin(theta) * (self.radius - 0.6))
        Sw.stroke(G4, 1.35)
        sc.new_path()
        sc.arc(self.cx, self.cy, 2.0, 0, 2 * math.pi)
        Sw.fill(G4)

        # Blips that flash when swept and decay exponentially to zero before the next pass
        Bl = Layer(W, H)
        bc = Bl.c
        for dist, ang, sz in self.blips:
            lag = (theta - ang) % (2.0 * math.pi)
            intensity = math.exp(-lag * 1.45)
            if intensity < 0.03:
                continue
            bx = self.cx + math.cos(ang) * dist
            by = self.cy + math.sin(ang) * dist
            if intensity > 0.62:
                col = mix(G3, G4, (intensity - 0.62) / 0.38)
            elif intensity > 0.25:
                col = mix(G2, G3, (intensity - 0.25) / 0.37)
            else:
                col = mix(G1, G2, intensity / 0.25)
            bc.new_path()
            bc.arc(bx, by, sz * (0.75 + 0.35 * intensity), 0, 2 * math.pi)
            Bl.fill(col[:3] + (min(1.0, intensity * 1.15),))
            # Crisp expanding ping ring right as the beam strikes the blip
            if lag < 0.45:
                pk = lag / 0.45
                bc.new_path()
                bc.arc(bx, by, sz + 4.5 * pk, 0, 2 * math.pi)
                Bl.stroke(G4[:3] + ((1.0 - pk) * 0.85,), 0.85)

        # Synchronized tiny pulse indicators on side rails
        pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * t)
        for sx in (14.5, W - 14.5):
            bc.new_path()
            bc.arc(sx, 48.0, 1.6, 0, 2 * math.pi)
            Bl.fill(mix(G1, G4, pulse))

        img.alpha_composite(_scan_fg(Sw.img()))
        img.alpha_composite(_scan_fg(glow(Bl.img(), 1.3, 0.95)))
        return img.convert("RGB")


def screen_gif(n=64, ms=65):
    rs = RadarScope(seed=55)
    return [rs.frame(i / n) for i in range(n)], [ms] * n


# ---------------------------------------------------------------- boot animation: CRT & Atom

def _dark_shell():
    """Unlit curved CRT frame before power-on."""
    L = Layer(W, H)
    L.c.rectangle(0, 0, W, H)
    L.fill(BG)
    return L.img()


def boot_frames():
    """CRT power-on point -> horizontal scan line -> atom draws -> GK600 appears (56 frames, ~4.3 s)."""
    shell = _crt_glass(W, H, top_round=True, bot_round=True, bezel=True, scan_alpha=0.40)
    dark = _dark_shell()
    frames, durs = [], []

    def add(im, ms):
        frames.append(im.convert("RGB"))
        durs.append(ms)

    # Phase 1: Power-on bright phosphor dot blooms at center (6 frames, 360 ms)
    for i in range(6):
        k = (i + 1) / 6.0
        im = dark.copy()
        L = Layer(W, H)
        L.c.arc(80.0, 48.0, 1.0 + 2.8 * k, 0, 2 * math.pi)
        L.fill(G4)
        im.alpha_composite(glow(L.img(), 1.6 + 1.8 * k, 1.3))
        add(im, 60)

    # Phase 2: Horizontal scan line stretches across tube, then vertical raster opens (8 frames, 440 ms)
    for i in range(5):
        k = (i + 1) / 5.0
        half_w = 4.0 + 70.0 * k
        im = dark.copy()
        L = Layer(W, H)
        L.c.move_to(80.0 - half_w, 48.0)
        L.c.line_to(80.0 + half_w, 48.0)
        L.stroke(G4, 1.8 - 0.5 * k)
        L.c.new_path()
        L.c.arc(80.0, 48.0, 2.6 * (1.0 - 0.5 * k), 0, 2 * math.pi)
        L.fill(G4)
        im.alpha_composite(glow(L.img(), 1.8, 1.2))
        add(im, 55)

    for i in range(3):
        k = (i + 1) / 3.0
        half_h = 4.0 + 42.0 * k
        im = Image.blend(dark.convert("RGB"), shell.convert("RGB"), k).convert("RGBA")
        L = Layer(W, H)
        L.rrect(5.5, 48.0 - half_h, W - 11.0, half_h * 2.0, 5.0)
        L.stroke(G3[:3] + (0.85 * (1.0 - 0.5 * k),), 1.2)
        im.alpha_composite(_scan_fg(glow(L.img(), 1.3, 0.85)))
        add(im, 55)

    # Phase 3: Horizon line + stylized atom draws itself at center (18 frames, 1170 ms)
    for i in range(18):
        p = (i + 1) / 18.0
        im = shell.copy()
        Hrz = Layer(W, H)
        hw = 74.0 * min(1.0, p * 1.8)
        Hrz.c.move_to(80.0 - hw, 78.5)
        Hrz.c.line_to(80.0 + hw, 78.5)
        Hrz.stroke(G2, 0.9)
        im.alpha_composite(_scan_fg(Hrz.img()))

        At = Layer(W, H)
        draw_atom(At, 80.0, 44.0, 31.0, 11.2, orbit_col=G3, core_col=G4,
                  lw=1.2, phase=p * 1.4, progress=p, electrons=True)
        im.alpha_composite(_scan_fg(glow(At.img(), 1.2, 0.9)))
        add(im, 65)

    # Phase 4: Riveted nameplate opens across atom center and 'GK600' illuminates (12 frames, 900 ms)
    for i in range(12):
        k = (i + 1) / 12.0
        im = shell.copy()
        Hrz = Layer(W, H)
        Hrz.c.move_to(6.0, 78.5)
        Hrz.c.line_to(154.0, 78.5)
        Hrz.stroke(G2, 0.9)
        im.alpha_composite(_scan_fg(Hrz.img()))

        At = Layer(W, H)
        draw_atom(At, 80.0, 44.0, 31.0, 11.2, orbit_col=G2, core_col=G3,
                  lw=1.1, phase=1.4 + k * 1.1, progress=1.0, electrons=True)
        im.alpha_composite(_scan_fg(glow(At.img(), 1.0, 0.7)))

        # Expanding riveted nameplate
        pw = max(14, round(98 * min(1.0, k * 1.6)))
        px = (W - pw) // 2
        Pl = Layer(W, H)
        _plate(Pl, px, 31, pw, 26, stroke_col=G3, fill_col=BG, fill_alpha=0.92,
               rivet_col=G4, inner_line=(pw >= 40), r=2.0)
        im.alpha_composite(_scan_fg(glow(Pl.img(), 0.85, 0.65)))

        # Reveal 'GK600' characters cleanly after plate opens
        if k > 0.30:
            u = (k - 0.30) / 0.70
            n_chars = max(1, min(5, int(math.ceil(u * 5.0))))
            T = Layer(W, H)
            word = "GK600"[:n_chars]
            # Keep fixed horizontal alignment so letters appear in place
            tw_full = T.text_box("GK600", 28.0, FONT, bold=False)[2]
            x0 = 80.0 - tw_full / 2.0
            T.text(word, x0, 52.0, 28.0, G4, FONT, bold=False)
            im.alpha_composite(_scan_fg(glow(T.img(), 1.4, 0.95)))
        add(im, 75)

    # Phase 5: Crisp final hold with gently orbiting electrons (12 frames, 1440 ms)
    for i in range(12):
        k = (i + 1) / 12.0
        im = shell.copy()
        Hrz = Layer(W, H)
        Hrz.c.move_to(6.0, 78.5)
        Hrz.c.line_to(154.0, 78.5)
        Hrz.stroke(G2, 0.9)
        for tx in range(16, 148, 12):
            Hrz.c.move_to(tx + 0.5, 78.5)
            Hrz.c.line_to(tx + 0.5, 81.5)
            Hrz.stroke(G1, 0.8)
        im.alpha_composite(_scan_fg(Hrz.img()))

        At = Layer(W, H)
        draw_atom(At, 80.0, 44.0, 31.0, 11.2, orbit_col=G2, core_col=G4,
                  lw=1.1, phase=2.5 + k * 1.4, progress=1.0, electrons=True)
        im.alpha_composite(_scan_fg(glow(At.img(), 1.0, 0.75)))

        Pl = Layer(W, H)
        _plate(Pl, 31, 31, 98, 26, stroke_col=G3, fill_col=BG, fill_alpha=0.92,
               rivet_col=G4, inner_line=True, r=2.0)
        im.alpha_composite(_scan_fg(glow(Pl.img(), 0.85, 0.65)))

        T = Layer(W, H)
        T.text_vcenter("GK600", 80.0, 44.5, 28.0, G4, FONT, bold=False)
        im.alpha_composite(_scan_fg(glow(T.img(), 1.5, 1.0)))
        add(im, 120)

    return frames, durs


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fr, du = screen_gif()
    save_gif(fr, du, os.path.join(OUT, "atome_screen.gif"))
    sheet(fr[::4], os.path.join(OUT, "atome_screen_sheet.png"))
    bf, bd = boot_frames()
    save_gif(bf, bd, os.path.join(OUT, "atome_boot.gif"))
    sheet(bf, os.path.join(OUT, "atome_boot_sheet.png"), cols=7)
    print(len(fr), "screen frames,", len(bf), "boot frames,", sum(bd), "ms")