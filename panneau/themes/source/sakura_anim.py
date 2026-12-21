"""Sakura animations: petals drifting onto a sumi-e river (seamless loop) and calligraphy brush boot.

    python3 sakura_anim.py   -> out/sakura_screen.gif, out/sakura_boot.gif (+ contact sheets)
"""
import math
import os
import random

import cairocffi as cairo
from PIL import Image, ImageFilter

from draw import Layer, hexc, mix, W, H
from grimoire_anim import save_gif, sheet
from sakura import (
    PAPER0, PAPER1, WASH, SUMI, SUMI_MID, SAKURA, SAKURA_HI, CRIMSON, GOLD, GOLD_HI, INDIGO, FONT,
    _washi_base, _petal, _blossom, _hanko_seal, _branch,
)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


# ---------------------------------------------------------------- screen GIF: petals on a river

class RiverScene:
    """Static ink-wash backdrop and periodic moving elements for seamless looping."""

    def __init__(self, seed=53):
        base = _washi_base(W, H, seed=seed)

        # Pale moon upper-left
        Mh = Layer(W, H)
        Mh.c.arc(28, 17, 12, 0, 2 * math.pi)
        Mh.fill(hexc("fffaf0", 0.55))
        base.alpha_composite(Mh.img().filter(ImageFilter.GaussianBlur(2.2)))
        M = Layer(W, H)
        M.c.arc(28, 17, 8.5, 0, 2 * math.pi)
        M.fill(hexc("fffdf7", 0.96), keep=True)
        M.stroke(GOLD[:3] + (0.45,), 0.6)
        base.alpha_composite(M.img())

        # Distant ink-wash hills
        Mt = Layer(W, H)
        ridge = [(0, 44), (22, 34), (48, 39), (76, 29), (104, 38), (132, 32), (160, 40)]
        Mt.poly(ridge + [(160, 50), (0, 50)])
        Mt.c.set_source(Mt.lingrad(0, 29, 0, 50,
                                  [(0, hexc("6d6368", 0.65)),
                                    (0.75, hexc("b8aca5", 0.35)),
                                    (1, PAPER0[:3] + (0.0,))]))
        Mt.c.fill()
        base.alpha_composite(Mt.img().filter(ImageFilter.GaussianBlur(0.8)))

        # Tranquil indigo-and-washi river (rows 46..96)
        Rv = Layer(W, H)
        Rv.c.rectangle(0, 46, W, H - 46)
        Rv.c.set_source(Rv.lingrad(0, 46, 0, H,
                                  [(0, hexc("e8e3d9")),
                                    (0.18, hexc("cedae2")),
                                    (0.55, hexc("a7bcc9")),
                                    (1, hexc("7894a8"))]))
        Rv.c.fill()
        # Far riverbank silhouette
        Rv.c.move_to(0, 47)
        Rv.c.curve_to(42, 45, 96, 48, 160, 45.5)
        Rv.c.line_to(160, 49)
        Rv.c.line_to(0, 49)
        Rv.c.close_path()
        Rv.fill(hexc("4a4246", 0.50))
        base.alpha_composite(Rv.img())

        # Soft tapered moon reflection on the river (blurred edges, narrower towards bottom)
        Mr = Layer(W, H)
        Mr.poly([(19, 49), (37, 49), (31, 90), (25, 90)])
        Mr.c.set_source(Mr.lingrad(0, 49, 0, 91,
                                   [(0, hexc("fff9ec", 0.48)),
                                    (0.55, hexc("fff8ea", 0.24)),
                                    (1, hexc("fff8ea", 0.0))]))
        Mr.c.fill()
        mr_img = Mr.img().filter(ImageFilter.GaussianBlur(2.6))
        # Keep the blur strictly on the water below the far riverbank
        mr_a = mr_img.getchannel("A")
        mr_a.paste(0, (0, 0, W, 48))
        mr_img.putalpha(mr_a)
        base.alpha_composite(mr_img)

        # Foreground ink riverbank corners (drawn crisp above the reflection)
        Fg = Layer(W, H)
        Fg.c.move_to(0, 82)
        Fg.c.curve_to(14, 84, 24, 90, 32, 96)
        Fg.c.line_to(0, 96)
        Fg.c.close_path()
        Fg.fill(hexc("2c2629", 0.78))
        Fg.c.move_to(160, 78)
        Fg.c.curve_to(144, 82, 134, 89, 126, 96)
        Fg.c.line_to(160, 96)
        Fg.c.close_path()
        Fg.fill(hexc("2c2629", 0.78))
        base.alpha_composite(Fg.img())
        self.backdrop = base

        rnd = random.Random(seed + 1)
        # Water shimmer streaks (horizontal loop with integer wrap count)
        self.shimmers = [
            (rnd.uniform(0, W), rnd.uniform(52, 91), rnd.uniform(10, 26), rnd.choice((1, 2)),
            rnd.uniform(0.18, 0.38))
            for _ in range(14)
        ]

        # Falling petals that land on the river, spawn a ripple, and drift downstream
        self.petals = []
        for _ in range(18):
            self.petals.append({
                "x0": rnd.uniform(0, W),
                "y_land": rnd.uniform(54, 89),
                "phase": rnd.uniform(0.0, 1.0),
                "sway_a": rnd.uniform(4.0, 10.0),
                "sway_f": rnd.choice((1, 2)),
                "size": rnd.uniform(2.0, 3.0),
                "rot0": rnd.uniform(0, 2 * math.pi),
                "col": rnd.choice((SAKURA, SAKURA_HI, mix(SAKURA, CRIMSON, 0.25))),
            })

        # Permanently floating petals drifting smoothly downstream
        self.floaters = [
            (rnd.uniform(0, W), rnd.uniform(56, 90), rnd.uniform(1.8, 2.7),
            rnd.uniform(0, 2 * math.pi), rnd.choice((SAKURA, SAKURA_HI)))
            for _ in range(9)
        ]

    def _draw_branch(self, L, sway):
        """Gently swaying overhanging cherry branch from upper-right & upper-left."""
        s = sway
        pts = [(-2, 8), (22, 11 + s * 0.4), (48, 12 + s * 0.8), (72, 19 + s * 1.2)]
        _branch(L, pts, [3.0, 2.2, 1.4], SUMI)
        _branch(L, [(36, 11.5 + s * 0.6), (48, 4 + s * 0.7)], [1.3], SUMI)
        # Right corner twig
        _branch(L, [(162, 10), (138, 15 - s * 0.5), (120, 22 - s * 0.9)], [2.4, 1.3], SUMI)

        blossoms = [
            (10, 10 + s * 0.2, 4.8, 0.2, SAKURA),
            (28, 9 + s * 0.5, 4.6, 0.9, SAKURA_HI),
            (46, 5 + s * 0.7, 4.2, 1.5, SAKURA),
            (54, 15 + s * 0.9, 5.0, 0.4, SAKURA_HI),
            (70, 18 + s * 1.2, 4.5, 1.1, SAKURA),
            (148, 12 - s * 0.3, 4.8, 0.6, SAKURA_HI),
            (132, 17 - s * 0.6, 4.4, 1.8, SAKURA),
            (121, 21 - s * 0.9, 4.0, 0.2, SAKURA_HI),
        ]
        for bx, by, br, brot, bcol in blossoms:
            _blossom(L, bx, by, br, brot + s * 0.04, bcol, CRIMSON)

    def frame(self, t):
        img = self.backdrop.copy()
        Wtr = Layer(W, H)

        # Sliding water shimmer lines
        for x0, y, ln, cyc, a in self.shimmers:
            x = (x0 + cyc * W * t) % W
            for ox in (0, -W):
                Wtr.c.move_to(x + ox, y)
                Wtr.c.line_to(x + ox + ln, y)
                Wtr.stroke(hexc("fff8ec", a), 0.9)

        # Continuously floating petals on the river
        for x0, y, sz, r0, col in self.floaters:
            x = (x0 + W * t) % W
            yy = y + 0.8 * math.sin(2 * math.pi * (t + x0 / W))
            # Soft reflection below petal
            _petal(Wtr, x, yy + 2.2, sz * 0.78, r0, col, 0.24)
            _petal(Wtr, x, yy, sz * 0.85, r0, col, 0.88)

        # Falling petals + landing ripple rings (strictly periodic in u in [0, 1))
        Air = Layer(W, H)
        for p in self.petals:
            u = (t + p["phase"]) % 1.0
            if u < 0.68:
                # Falling through the air from y=-4 to y_land
                k = u / 0.68
                y = -4.0 + (p["y_land"] + 4.0) * k
                x = (p["x0"] + 32.0 * k + p["sway_a"] * math.sin(2 * math.pi * (k * p["sway_f"]))) % W
                ang = p["rot0"] + 2.5 * math.pi * k
                _petal(Air, x, y, p["size"], ang, p["col"], 0.94)
            else:
                # Landed on river: expanding ink/cream ripple + floating fade-out
                k = (u - 0.68) / 0.32
                lx = (p["x0"] + 32.0) % W
                ly = p["y_land"]
                # Expanding elliptical water ripple
                rx = 2.5 + 11.0 * k
                ry = 1.0 + 3.6 * k
                alpha = (1.0 - k) * 0.65
                c = Wtr.c
                c.save()
                c.translate(lx + 10.0 * k, ly)
                c.scale(1.0, ry / rx)
                c.new_path()
                c.arc(0, 0, rx, 0, 2 * math.pi)
                c.restore()
                Wtr.stroke(hexc("fffaf2", alpha), 0.9)
                # Drifting petal fading softly into downstream current
                _petal(Wtr, (lx + 14.0 * k) % W, ly, p["size"] * 0.85, p["rot0"],
                      p["col"], max(0.0, (1.0 - k) * 0.85))

        img.alpha_composite(Wtr.img())
        self._draw_branch(Air, math.sin(2 * math.pi * t) * 1.3)
        img.alpha_composite(Air.img())
        return img.convert("RGB")


def screen_gif(n=64, ms=75):
    rs = RiverScene(seed=53)
    return [rs.frame(i / n) for i in range(n)], [ms] * n


# ---------------------------------------------------------------- boot animation: brush GK600

def _brush_stroke(L, prog):
    """Expressive sumi-e ink brush sweep across the center, with gold-leaf edge glint."""
    if prog <= 0:
        return
    c = L.c
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    steps = max(2, int(36 * prog))
    pts = []
    for i in range(steps + 1):
        s = (i / 36.0)
        x = 14 + s * 132
        y = 50 - 5.5 * math.sin(s * math.pi) + 1.8 * math.sin(s * 2.4 * math.pi)
        pts.append((x, y, s))

    # Pale pink/gold wash trail behind the ink slash
    for (x0, y0, s0), (x1, y1, _) in zip(pts, pts[1:]):
        w = 18.0 * math.sin(max(0.05, min(0.95, s0)) * math.pi) ** 0.55 + 4.0
        c.new_path()
        c.move_to(x0, y0 + 2.0)
        c.line_to(x1, y1 + 2.0)
        L.stroke(SAKURA_HI[:3] + (0.45,), w)

    # Fine gold-leaf ribbon along lower crest
    for (x0, y0, s0), (x1, y1, _) in zip(pts, pts[1:]):
        c.new_path()
        c.move_to(x0, y0 + 11.5)
        c.line_to(x1, y1 + 11.5)
        L.stroke(GOLD[:3] + (0.72 * math.sin(max(0.02, min(0.98, s0)) * math.pi),), 1.3)

    # Dry-brush ink wisps (top and bottom calligraphic bristles)
    for dy, alpha in ((-10.5, 0.25), (12.5, 0.22)):
        for (x0, y0, s0), (x1, y1, _) in zip(pts, pts[1:]):
            if 0.08 < s0 < 0.94:
                c.new_path()
                c.move_to(x0, y0 + dy)
                c.line_to(x1, y1 + dy)
                L.stroke(SUMI_MID[:3] + (alpha,), 1.0)


def _gk600_masked(prog):
    """Render calligraphic bold 'GK600' revealed smoothly behind the moving brush tip."""
    if prog <= 0:
        return Image.new("RGBA", (W, H), (0, 0, 0, 0))
    T = Layer(W, H)
    c = T.c
    # Clip reveal horizontally along the brush progression
    reveal_x = 16 + prog * 130
    c.save()
    c.rectangle(0, 0, reveal_x, H)
    c.clip()
    # Soft gold drop-edge
    T.text_vcenter("GK600", 80.8, 49.0, 25.0, GOLD[:3] + (0.65,), FONT, bold=True)
    # Main sumi ink characters
    T.text_vcenter("GK600", 80.0, 48.0, 25.0, SUMI, FONT, bold=True)
    c.restore()

    # Brush tip ink flare right at the drawing edge while tracing
    if prog < 0.98:
        tip_y = 50 - 5.5 * math.sin(prog * math.pi)
        c.new_path()
        c.arc(reveal_x, tip_y, 4.2, 0, 2 * math.pi)
        T.fill(SUMI[:3] + (0.80,))
        c.new_path()
        c.arc(reveal_x - 2, tip_y - 1, 2.2, 0, 2 * math.pi)
        T.fill(CRIMSON[:3] + (0.65,))
    return T.img()


def boot_frames(seed=71):
    """Brush paints 'GK600' while sakura petals swirl across cream paper (54 frames, ~4.2 s)."""
    paper = _washi_base(W, H, seed=seed)
    # Decorative ink frame drawn onto base
    Fr = Layer(W, H)
    Fr.rrect(2.5, 2.5, W - 5, H - 5, 2)
    Fr.stroke(WASH, 0.9)
    paper.alpha_composite(Fr.img())

    rnd = random.Random(seed + 2)
    swirl = []
    for _ in range(18):
        swirl.append({
            "t0": rnd.uniform(-0.15, 0.45),
            "y0": rnd.uniform(55, 102),
            "y1": rnd.uniform(-6, 52),
            "amp": rnd.uniform(6, 16),
            "freq": rnd.uniform(1.2, 2.4),
            "sz": rnd.uniform(2.1, 3.2),
            "rot0": rnd.uniform(0, 6.28),
            "col": rnd.choice((SAKURA, SAKURA_HI, mix(SAKURA, CRIMSON, 0.2))),
        })

    def draw_swirl(L, g_t):
        for p in swirl:
            u = (g_t - p["t0"]) / 0.85
            if not (0.0 <= u <= 1.25):
                continue
            x = -8 + u * (W + 22)
            y = p["y0"] + (p["y1"] - p["y0"]) * u + p["amp"] * math.sin(u * math.pi * p["freq"])
            ang = p["rot0"] + u * 5.2
            alpha = min(1.0, u * 5.0) * max(0.0, min(1.0, (1.25 - u) * 4.0))
            _petal(L, x, y, p["sz"], ang, p["col"], alpha * 0.92)

    def draw_corner_twig(L, grow):
        if grow <= 0:
            return
        k = min(1.0, grow)
        pts = [(-2, 10), (-2 + 24 * k, 10 + 3 * k), (-2 + 46 * k, 10 + 1 * k)]
        _branch(L, pts, [2.4, 1.3], SUMI)
        if k > 0.45:
            s = (k - 0.45) / 0.55
            _blossom(L, 14, 12, 4.2 * s, 0.3, SAKURA, CRIMSON)
            _blossom(L, 30, 10, 3.8 * s, 1.1, SAKURA_HI, CRIMSON)
        if k > 0.72:
            s = (k - 0.72) / 0.28
            _blossom(L, 43, 11, 3.4 * s, 0.6, SAKURA, CRIMSON)

    frames, durs = [], []
    total = 54

    def add(im, ms):
        frames.append(im.convert("RGB"))
        durs.append(ms)

    # Phase 1: Washi paper + swirling wind of sakura petals (8 frames, 520 ms)
    for i in range(8):
        g_t = i / total
        im = paper.copy()
        L = Layer(W, H)
        draw_swirl(L, g_t)
        im.alpha_composite(L.img())
        add(im, 65)

    # Phase 2: Sumi-e brush sweeps across and writes 'GK600' (20 frames, 1400 ms)
    for i in range(20):
        g_t = (8 + i) / total
        prog = (i + 1) / 20.0
        im = paper.copy()
        B = Layer(W, H)
        _brush_stroke(B, prog)
        im.alpha_composite(B.img())
        im.alpha_composite(_gk600_masked(prog))
        P = Layer(W, H)
        draw_corner_twig(P, max(0.0, (prog - 0.4) / 0.6))
        draw_swirl(P, g_t)
        im.alpha_composite(P.img())
        add(im, 70)

    # Phase 3: Vermilion hanko seal stamps in bottom-right + flourish settles (10 frames, 750 ms)
    for i in range(10):
        g_t = (28 + i) / total
        k = (i + 1) / 10.0
        im = paper.copy()
        B = Layer(W, H)
        _brush_stroke(B, 1.0)
        draw_corner_twig(B, 1.0)
        im.alpha_composite(B.img())
        im.alpha_composite(_gk600_masked(1.0))

        S = Layer(W, H)
        # Hanko stamp settles cleanly at (130, 62)
        if i >= 2:
            _hanko_seal(S, 130, 62, size=12, col=CRIMSON)
        if 2 <= i <= 5:
            # Brief vermilion impact ring
            rr = 7 + (i - 2) * 2.5
            S.c.new_path()
            S.c.arc(136, 68, rr, 0, 2 * math.pi)
            S.stroke(CRIMSON[:3] + (0.55 - (i - 2) * 0.14,), 1.0)
        # Subtle gold subtitle bar
        sub_a = min(1.0, k * 1.4)
        S.text_vcenter("SAKURA EDITION", 74, 71, 6.8, SUMI_MID[:3] + (sub_a,), FONT, bold=False)
        draw_swirl(S, g_t)
        im.alpha_composite(S.img())
        add(im, 75)

    # Phase 4: Calm final hold with gentle drifting petals (16 frames, 1520 ms)
    for i in range(16):
        g_t = (38 + i) / total
        im = paper.copy()
        B = Layer(W, H)
        _brush_stroke(B, 1.0)
        draw_corner_twig(B, 1.0)
        im.alpha_composite(B.img())
        im.alpha_composite(_gk600_masked(1.0))

        S = Layer(W, H)
        _hanko_seal(S, 130, 62, size=12, col=CRIMSON)
        S.text_vcenter("SAKURA EDITION", 74, 71, 6.8, SUMI_MID, FONT, bold=False)
        draw_swirl(S, g_t)
        # Three gentle lingering petals floating slowly
        for px0, py0, spd in ((22, 68, 12), (96, 16, 14), (116, 78, 10)):
            u = i / 16.0
            _petal(S, px0 + u * spd, py0 + u * 6 + math.sin(u * math.pi) * 2,
                  2.2, 0.5 + u * 1.6, SAKURA, 0.85)
        im.alpha_composite(S.img())
        add(im, 95)

    return frames, durs


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fr, du = screen_gif()
    save_gif(fr, du, os.path.join(OUT, "sakura_screen.gif"))
    sheet(fr[::4], os.path.join(OUT, "sakura_screen_sheet.png"))
    bf, bd = boot_frames()
    save_gif(bf, bd, os.path.join(OUT, "sakura_boot.gif"))
    sheet(bf, os.path.join(OUT, "sakura_boot_sheet.png"), cols=7)
    print(len(fr), "screen frames,", len(bf), "boot frames,", sum(bd), "ms")
