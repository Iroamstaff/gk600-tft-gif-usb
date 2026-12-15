"""Grimoire animations: the screen GIF (the meadow at night, looping) and the boot animation
(a magic circle that draws itself, then GK600 in gold).

    python3 grimoire_anim.py      -> out/grimoire_screen.gif, out/grimoire_boot.gif (+ contact sheets)
"""
import math
import os
import random

from PIL import Image, ImageFilter

from draw import Layer, hexc, glow, stars, W, H
from grimoire import GOLD, GOLD_L, MANA, INK, _flower, cairo_clear

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def save_gif(frames, durations, path):
    pal = [f.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT,
                                      dither=Image.Dither.NONE) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=list(durations), loop=0,
                disposal=1, optimize=False)


def sheet(frames, path, cols=8, scale=2):
    rows = (len(frames) + cols - 1) // cols
    out = Image.new("RGB", (cols * (W * scale + 4), rows * (H * scale + 4)), (40, 40, 40))
    for i, f in enumerate(frames):
        out.paste(f.convert("RGB").resize((W * scale, H * scale), Image.NEAREST),
                  ((i % cols) * (W * scale + 4) + 2, (i // cols) * (H * scale + 4) + 2))
    out.save(path)


# ---------------------------------------------------------------- the meadow, full screen

class Meadow:
    """Static layers drawn once; the moving parts are drawn per frame."""

    def __init__(self, seed=21):
        self.seed = seed
        L = Layer(W, H)
        L.c.rectangle(0, 0, W, H)
        L.c.set_source(L.lingrad(0, 0, 0, 70, [(0, hexc("050a20")), (0.45, hexc("141d4a")),
                                              (0.8, hexc("2f2866")), (1, hexc("46377a"))]))
        L.c.fill()
        self.sky = L.img()
        # moon
        M = Layer(W, H)
        M.c.arc(24, 17, 8, 0, 2 * math.pi)
        M.fill(hexc("f7f0d6"))
        M.c.set_operator(cairo_clear())
        M.c.arc(28.0, 14.2, 7.3, 0, 2 * math.pi)
        M.c.fill()
        self.moon = glow(M.img(), 3.4, 0.9)
        # far mountains, mist, tower hill, near meadow
        D = Layer(W, H)
        ridge = [(0, 55), (12, 49), (24, 53), (40, 44), (56, 52), (74, 47), (92, 53), (108, 46),
                 (126, 52), (142, 47), (160, 51)]
        D.poly(ridge + [(160, 96), (0, 96)])
        D.c.set_source(D.lingrad(0, 44, 0, 66, [(0, hexc("2a2f66")), (1, hexc("161a44"))]))
        D.c.fill()
        D.c.new_path()
        D.poly(ridge, close=False)
        D.stroke(hexc("8c96d8", 0.35), 0.7)
        self.mountains = D.img()
        Mi = Layer(W, H)
        Mi.c.rectangle(0, 56, W, 7)
        Mi.fill(hexc("a9a0ff", 0.16))
        self.mist = Mi.img().filter(ImageFilter.GaussianBlur(2.5))
        T = Layer(W, H)
        T.c.move_to(90, 64)
        T.c.curve_to(102, 52, 128, 50, 144, 62)
        T.c.line_to(144, 96)
        T.c.line_to(90, 96)
        T.c.close_path()
        T.fill(hexc("10143a"))
        tower = hexc("0b0f2e")
        T.c.rectangle(113, 32, 7, 22)
        T.fill(tower)
        T.poly([(110.8, 32.5), (122.2, 32.5), (116.5, 19.5)])
        T.fill(tower)
        T.c.rectangle(121.5, 40, 4.5, 13)
        T.fill(tower)
        T.poly([(120.5, 40.5), (127, 40.5), (123.7, 32.5)])
        T.fill(tower)
        T.c.move_to(116.5, 19.5)
        T.c.line_to(116.5, 16)
        T.stroke(tower, 0.8)
        self.tower = T.img()
        N = Layer(W, H)
        N.c.move_to(0, 66)
        N.c.curve_to(30, 59, 62, 69, 92, 64)
        N.c.curve_to(118, 60, 140, 67, 160, 62)
        N.c.line_to(160, 96)
        N.c.line_to(0, 96)
        N.c.close_path()
        N.c.set_source(N.lingrad(0, 60, 0, 96, [(0, hexc("141a46")), (1, hexc("090d26"))]))
        N.c.fill()
        N.c.move_to(46, 96)
        N.c.curve_to(66, 84, 92, 74, 114, 60)
        N.c.set_source_rgba(0.55, 0.6, 0.95, 0.18)
        N.c.set_line_width(2.6)
        N.c.stroke()
        self.near = N.img()
        # flowers: fixed positions, each with its own pulse phase
        rnd = random.Random(seed)
        cols = [hexc("6fd0ff"), hexc("cfe9ff"), hexc("b8a2ff"), hexc("8fe8ff"), hexc("ffb7d5")]
        self.flowers = []
        for _ in range(120):
            x = rnd.uniform(1, W - 1)
            top = 65 + 3 * math.sin(x / 24)
            y = rnd.uniform(top + 1, H - 1)
            depth = (y - 62) / 34
            self.flowers.append((x, y, depth, rnd.choice(cols), rnd.uniform(0, 6.28), rnd.random()))
        self.stars = [(rnd.uniform(0, W), rnd.uniform(0, 50), rnd.uniform(0.35, 1.0), rnd.uniform(0, 1),
                       rnd.random() < 0.1) for _ in range(95)]
        self.flies = [(rnd.uniform(10, 150), rnd.uniform(44, 80), rnd.uniform(0, 1), rnd.uniform(4, 9))
                      for _ in range(11)]

    def frame(self, t, aurora=True, shooting=None, flower_glow=1.0):
        img = self.sky.copy()
        if aurora:
            A = Layer(W, H)
            for (y0, amp, wid, a, ph) in ((21, 5, 8, 0.42, 0.0), (29, 4, 4, 0.30, 0.35)):
                s = math.sin(2 * math.pi * (t + ph))
                A.c.new_path()
                A.c.move_to(-5, y0 + s)
                A.c.curve_to(45, y0 - amp * 2 + 2 * s, 85, y0 + amp * 2 - 2 * s, 165, y0 - amp + s)
                A.c.set_source(A.lingrad(0, 0, W, 0, [(0, hexc("4fe0c0", a)), (0.5, hexc("78b6ff", a)),
                                                       (1, hexc("b69cff", a))]))
                A.c.set_line_width(wid)
                A.c.stroke()
            rnd = random.Random(self.seed + 3)
            for x in range(0, W, 3):
                y0 = 21 + 5 * math.sin(x / W * 5.2 + 0.6 + 2 * math.pi * t)
                ln = rnd.uniform(5, 12)
                A.c.move_to(x + 0.5, y0 - 2)
                A.c.line_to(x + 0.5, y0 + ln)
                a = rnd.uniform(0.04, 0.12) * (0.7 + 0.3 * math.sin(2 * math.pi * (t + x / 40)))
                A.c.set_source_rgba(0.55, 0.85, 0.95, a)
                A.c.set_line_width(1)
                A.c.stroke()
            img.alpha_composite(A.img().filter(ImageFilter.GaussianBlur(2.4)))
        S = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        px = S.load()
        for (x, y, b, ph, big) in self.stars:
            a = int(255 * b * (0.55 + 0.45 * math.sin(2 * math.pi * (t * 2 + ph))))
            xi, yi = int(x), int(y)
            px[xi, yi] = (215, 225, 255, max(0, a))
            if big:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if 0 <= xi + dx < W and 0 <= yi + dy < H:
                        px[xi + dx, yi + dy] = (215, 225, 255, max(0, a // 3))
        img.alpha_composite(S)
        if shooting is not None:
            Sh = Layer(W, H)
            x0, y0 = 40 + 70 * shooting, 6 + 14 * shooting
            Sh.c.move_to(x0 - 16, y0 - 5)
            Sh.c.line_to(x0, y0)
            Sh.c.set_source(Sh.lingrad(x0 - 16, y0 - 5, x0, y0, [(0, hexc("ffffff", 0.0)),
                                                                  (1, hexc("ffffff", 0.9))]))
            Sh.c.set_line_width(1)
            Sh.c.stroke()
            img.alpha_composite(glow(Sh.img(), 0.8, 0.8))
        img.alpha_composite(self.moon)
        img.alpha_composite(self.mountains)
        img.alpha_composite(self.mist)
        img.alpha_composite(self.tower)
        Wn = Layer(W, H)
        fl = 0.85 + 0.15 * math.sin(2 * math.pi * t * 3)
        for (x, y, ww, hh) in ((115.5, 37, 1.8, 2.4), (115.5, 44, 1.6, 2.0), (123, 44, 1.3, 1.7)):
            Wn.c.rectangle(x, y, ww, hh)
            Wn.fill(hexc("ffd27a", fl))
        img.alpha_composite(glow(Wn.img(), 1.8, 1.6))
        Pn = Layer(W, H)
        Pn.poly([(116.5, 16), (120.2 + 0.6 * math.sin(2 * math.pi * t * 2), 17.2), (116.5, 18.4)])
        Pn.fill(hexc("e9c46a", 0.9))
        img.alpha_composite(Pn.img())
        img.alpha_composite(self.near)
        F = Layer(W, H)
        for (x, y, depth, col, rot, ph) in self.flowers:
            k = 0.75 + 0.25 * math.sin(2 * math.pi * (t + ph))
            if depth > 0.35 and ph < 0.7:
                _flower(F, x, y, 0.8 + depth * 1.0, col[:3] + (k,), 5, rot + 0.3 * math.sin(2 * math.pi * t))
            else:
                F.c.new_path()
                F.c.arc(x, y, 0.45 + depth * 0.6, 0, 2 * math.pi)
                F.fill(col[:3] + (0.8 * k,))
        img.alpha_composite(glow(F.img(), 1.3, 1.25 * flower_glow))
        Fl = Layer(W, H)
        for (x0, y0, ph, r) in self.flies:
            a = 2 * math.pi * (t + ph)
            x, y = x0 + r * math.sin(a), y0 + 0.5 * r * math.sin(2 * a)
            Fl.c.new_path()
            Fl.c.arc(x, y, 0.8, 0, 2 * math.pi)
            Fl.fill(hexc("ffeaa0", 0.6 + 0.4 * math.sin(a * 3)))
        img.alpha_composite(glow(Fl.img(), 1.8, 1.7))
        return img


def screen_gif(n=64, ms=80):
    m = Meadow()
    frames = []
    for i in range(n):
        t = i / n
        shoot = (t - 0.30) / 0.12 if 0.30 <= t < 0.42 else None
        frames.append(m.frame(t, shooting=shoot))
    return frames, [ms] * n


# ---------------------------------------------------------------- boot animation

def _circle(L, cx, cy, r, prog, col, lw=1.0):
    if prog <= 0:
        return
    L.c.new_path()
    L.c.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(1, prog))
    L.stroke(col, lw)


def magic_circle(p, spin=0.0):
    """p: 0..1, how far the circle has drawn itself."""
    cx, cy = 80, 48
    L = Layer(W, H)
    _circle(L, cx, cy, 30, p * 1.6, GOLD, 1.1)
    _circle(L, cx, cy, 26.5, p * 1.6 - 0.25, GOLD[:3] + (0.7,), 0.7)
    _circle(L, cx, cy, 15, p * 1.6 - 0.45, GOLD_L[:3] + (0.8,), 0.8)
    # runes between the two outer rings
    n = 16
    shown = int(max(0, (p - 0.35) / 0.4) * n)
    for k in range(min(n, shown)):
        a = spin + k * 2 * math.pi / n
        x, y = cx + math.cos(a) * 28.3, cy + math.sin(a) * 28.3
        L.c.save()
        L.c.translate(x, y)
        L.c.rotate(a + math.pi / 2)
        L.c.new_path()
        if k % 3 == 0:
            L.poly([(0, -1.3), (1.1, 0), (0, 1.3), (-1.1, 0)])
            L.fill(GOLD_L)
        elif k % 3 == 1:
            L.c.move_to(-1.2, 1)
            L.c.line_to(0, -1.2)
            L.c.line_to(1.2, 1)
            L.stroke(GOLD_L, 0.7)
        else:
            L.c.arc(0, 0, 0.9, 0, 2 * math.pi)
            L.stroke(GOLD_L, 0.7)
        L.c.restore()
    # six-pointed star drawn last
    q = max(0.0, min(1.0, (p - 0.6) / 0.4))
    if q > 0:
        for tri in (0, 1):
            pts = [(cx + math.cos(spin + tri * math.pi / 3 - math.pi / 2 + k * 2 * math.pi / 3) * 26.5,
                    cy + math.sin(spin + tri * math.pi / 3 - math.pi / 2 + k * 2 * math.pi / 3) * 26.5)
                   for k in range(3)]
            L.c.new_path()
            segs = 3 * q
            L.c.move_to(*pts[0])
            for k in range(3):
                f = max(0.0, min(1.0, segs - k))
                if f <= 0:
                    break
                a, b = pts[k], pts[(k + 1) % 3]
                L.c.line_to(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            L.stroke(MANA[:3] + (0.85,), 0.8)
    return L.img()


def boot_frames():
    m = Meadow(seed=33)
    night = Image.new("RGBA", (W, H), INK[:3] and (7, 11, 32, 255))
    sky = night.copy()
    sky.alpha_composite(stars(W, H, 60, 9, (205, 215, 255), big=0.08))
    frames, durs = [], []

    def add(img, ms):
        frames.append(img.convert("RGB"))
        durs.append(ms)

    for i in range(6):                                    # stars appear
        f = Image.blend(night.convert("RGB"), sky.convert("RGB"), (i + 1) / 6)
        add(f, 80)
    for i in range(16):                                   # the circle draws itself
        p = (i + 1) / 16
        f = sky.copy()
        f.alpha_composite(glow(magic_circle(p, spin=i * 0.02), 1.3, 1.0 + 0.4 * p))
        add(f, 60)
    for i in range(10):                                   # flash, then GK600 in gold
        k = (i + 1) / 10
        f = sky.copy()
        f.alpha_composite(glow(magic_circle(1.0, spin=0.32 + i * 0.02), 1.6 + k, 1.4 + 0.6 * (1 - k)))
        T = Layer(W, H)
        T.text_vcenter("GK600", 80, 48, 19, GOLD_L[:3] + (k,), "Lora")
        f.alpha_composite(glow(T.img(), 1.5, 1.2 * k))
        if i < 4:
            Fl = Layer(W, H)
            Fl.c.arc(80, 48, 30 + i * 6, 0, 2 * math.pi)
            Fl.stroke(hexc("fff3c4", 0.5 - i * 0.12), 2)
            f.alpha_composite(glow(Fl.img(), 2.0, 1.0))
        add(f, 60)
    for i in range(10):                                   # the meadow appears behind
        k = (i + 1) / 10
        bg = Image.blend(sky.convert("RGB"), m.frame(i / 10, aurora=True).convert("RGB"), k).convert("RGBA")
        bg.alpha_composite(glow(magic_circle(1.0, spin=0.52 + i * 0.02), 1.6, 1.0 * (1 - k) + 0.2))
        P = Layer(W, H)
        P.rrect(37, 37, 86, 22, 4)
        P.fill(INK[:3] + (0.55 * k,))
        bg.alpha_composite(P.img())
        T = Layer(W, H)
        T.text_vcenter("GK600", 80, 48, 19, GOLD_L, "Lora")
        bg.alpha_composite(glow(T.img(), 1.5, 1.0))
        add(bg, 80)
    return frames, durs


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    fr, du = screen_gif()
    save_gif(fr, du, os.path.join(OUT, "grimoire_screen.gif"))
    sheet(fr[::4], os.path.join(OUT, "grimoire_screen_sheet.png"))
    bf, bd = boot_frames()
    save_gif(bf, bd, os.path.join(OUT, "grimoire_boot.gif"))
    sheet(bf, os.path.join(OUT, "grimoire_boot_sheet.png"), cols=7)
    print(len(fr), "screen frames,", len(bf), "boot frames,", sum(bd), "ms")
