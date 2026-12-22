"""Studio animations: minimalist harmonic waveform & spectrum (seamless loop) and motion-design boot.

    python3 studio_anim.py   -> out/studio_screen.gif, out/studio_boot.gif (+ contact sheets)
"""
import math
import os

import cairocffi as cairo
from PIL import Image

from draw import Layer, hexc, mix, glow, W, H
from grimoire_anim import save_gif, sheet
from studio import (
    BG0, DOCK, TILE_ON, LINE, EDGE, ALU, WHITE, ORANGE, BLUE, MINT, FONT, MONO,
    _dot_grid, _tile, _led_pip,
)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


# ---------------------------------------------------------------- screen GIF: harmonic spectrum

class StudioWave:
    """Static carbon chassis + periodically breathing 20-bar spectrum and harmonic curves."""

    def __init__(self):
        L = Layer(W, H)
        c = L.c
        c.rectangle(0, 0, W, H)
        L.fill(BG0)
        _dot_grid(L, W, H, skip_battery=False)

        # Outer precision bezel
        L.rrect(2.5, 2.5, W - 5.0, H - 5.0, 4.0)
        L.stroke(LINE, 1.0)

        # Top telemetry header strip
        c.rectangle(8, 7.5, 3, 6)
        L.fill(ORANGE)
        L.text("STUDIO", 14, 13.0, 7.5, WHITE, MONO, bold=True)
        L.text("// HARMONIC", 45, 12.8, 6.4, ALU, MONO, bold=False)

        # Center zero-crossing axis
        c.move_to(8, 50.5)
        c.line_to(W - 8, 50.5)
        L.stroke(LINE, 1.0)

        # Bottom frequency ruler (rows 82..90)
        for x in range(10, W - 9, 7):
            major = (x - 10) % 28 == 0
            c.rectangle(x, 80 if major else 81, 1, 3 if major else 2)
            L.fill(ALU if major else LINE)
        for x, lab in ((10, "20"), (44, "100"), (80, "1K"), (116, "10K"), (144, "20K")):
            L.text(lab, x, 89.5, 5.8, ALU, MONO, bold=False, align="center")

        self.backdrop = L.img()

    def frame(self, t):
        """Render frame at periodic phase t in [0, 1); loops seamlessly at t=0 and t=1."""
        img = self.backdrop.copy()
        tau = 2.0 * math.pi * t
        axis_y = 50.5

        # 20 symmetric minimalist spectrum bars
        B = Layer(W, H)
        bc = B.c
        n_bars = 20
        for i in range(n_bars):
            bx = 12.0 + i * 7.0
            u = (i - (n_bars - 1) / 2.0) / 6.8
            env = math.exp(-u * u * 0.45)
            mag = (0.52 + 0.34 * math.sin(tau + i * 0.55)
                   + 0.14 * math.cos(2.0 * tau - i * 0.90))
            bh = max(2.0, round(env * mag * 23.0))
            peak = bh >= 16.0
            col = ORANGE[:3] + (0.42,) if peak else hexc("2a3140", 0.92)
            bc.rectangle(bx, axis_y - bh, 3.0, bh * 2.0)
            B.fill(col)
            # Crisp peak cap ticks above & below bar
            bc.rectangle(bx, axis_y - bh - 2.0, 3.0, 1.2)
            bc.rectangle(bx, axis_y + bh + 0.8, 3.0, 1.2)
            B.fill(ORANGE if peak else EDGE)
        img.alpha_composite(B.img())

        # Layered harmonic waveforms (steel-blue secondary + signal-orange primary)
        Wv = Layer(W, H)
        wc = Wv.c
        wc.set_line_cap(cairo.LINE_CAP_ROUND)
        wc.set_line_join(cairo.LINE_JOIN_ROUND)

        # Secondary steel-blue wave (drifts left, integer cycle)
        for x in range(10, W - 9):
            u = (x - 80.0) / 48.0
            env = math.exp(-u * u * 0.85)
            y = axis_y - math.sin((x - 10.0) * 0.095 - tau) * 15.0 * env
            if x == 10:
                wc.move_to(x, y)
            else:
                wc.line_to(x, y)
        Wv.stroke(BLUE[:3] + (0.55,), 1.1)

        # Primary signal-orange wave (drifts right, integer cycle)
        peak_x, peak_y = 80.0, axis_y
        for x in range(10, W - 9):
            u = (x - 80.0) / 44.0
            env = math.exp(-u * u * 0.90)
            y = (axis_y
                 - (math.sin((x - 10.0) * 0.125 + tau) * 18.0
                    + math.sin((x - 10.0) * 0.25 - 2.0 * tau) * 4.0) * env)
            if y < peak_y:
                peak_x, peak_y = float(x), y
            if x == 10:
                wc.move_to(x, y)
            else:
                wc.line_to(x, y)
        Wv.stroke(ORANGE, 1.65)

        # Tracking telemetry node at instantaneous wave crest
        wc.move_to(peak_x, peak_y + 2.0)
        wc.line_to(peak_x, 78.0)
        Wv.stroke(ORANGE[:3] + (0.40,), 0.9)
        wc.new_path()
        wc.arc(peak_x, peak_y, 2.2, 0, 2 * math.pi)
        Wv.fill(WHITE)

        # Gently breathing status LED top-right
        pulse = 0.55 + 0.45 * math.sin(tau)
        _led_pip(Wv, 148, 10.5, mix(DOCK, ORANGE, pulse), 2.1)

        img.alpha_composite(glow(Wv.img(), 1.0, 0.5))
        return img.convert("RGB")


def screen_gif(n=64, ms=65):
    sw = StudioWave()
    return [sw.frame(i / n) for i in range(n)], [ms] * n


# ---------------------------------------------------------------- boot animation: precision motion

def _ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def _boot_backdrop(grid_p=1.0):
    """Matte carbon surface with radial dot-matrix wake-up wave."""
    L = Layer(W, H)
    c = L.c
    c.rectangle(0, 0, W, H)
    L.fill(BG0)
    max_r = math.hypot(W / 2.0, H / 2.0)
    cur_r = max_r * grid_p
    for y in range(7, H - 2, 8):
        for x in range(7, W - 2, 8):
            d = math.hypot(x - W / 2.0, y - H / 2.0)
            if d <= cur_r:
                # Subtle bright flash right on the leading wake-up ring
                ring = max(0.0, 1.0 - abs(cur_r - d) / 14.0) if grid_p < 1.0 else 0.0
                col = mix(hexc("262c37"), ORANGE, ring * 0.75)
                c.rectangle(x, y, 1, 1)
                L.fill(col)
    return L.img()


def _draw_precision_frame(L, p):
    """Symmetrical titanium frame + signal-orange corner accents expanding from center."""
    if p <= 0:
        return
    e = _ease_out(p)
    half_w = 74.0 * e
    half_h = 42.0 * e
    x0, y0 = W / 2.0 - half_w, H / 2.0 - half_h
    w, h = half_w * 2.0, half_h * 2.0
    L.rrect(x0, y0, max(2.0, w), max(2.0, h), 4.0)
    L.stroke(LINE, 1.0)
    if e > 0.35:
        d = 7.0 * min(1.0, (e - 0.35) / 0.65)
        c = L.c
        for (px, py, dx, dy) in ((x0, y0, d, d), (x0 + w, y0, -d, d),
                                 (x0, y0 + h, d, -d), (x0 + w, y0 + h, -d, -d)):
            c.new_path()
            c.move_to(px + dx, py)
            c.line_to(px, py)
            c.line_to(px, py + dy)
            L.stroke(ORANGE, 1.2)


def _draw_mini_wave(L, amp, phase):
    """Compact harmonic wave beneath the GK600 title."""
    if amp <= 0.01:
        return
    c = L.c
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    y0 = 64.0
    for x in range(32, 129):
        u = (x - 80.0) / 30.0
        env = math.exp(-u * u * 1.1)
        y = y0 - math.sin((x - 32.0) * 0.16 + phase) * 5.2 * amp * env
        if x == 32:
            c.move_to(x, y)
        else:
            c.line_to(x, y)
    L.stroke(ORANGE, 1.35)


def boot_frames():
    """Dot-matrix wake-up -> precision frame -> masked GK600 slide-in -> harmonic settle (52 frames)."""
    frames, durs = [], []

    def add(im, ms):
        frames.append(im.convert("RGB"))
        durs.append(ms)

    # Phase 1: Dot-matrix radial wake-up (8 frames, 480 ms)
    for i in range(8):
        p = (i + 1) / 8.0
        add(_boot_backdrop(grid_p=p), 60)

    # Phase 2: Precision bezel expands from center + datum baseline draws (10 frames, 650 ms)
    for i in range(10):
        p = (i + 1) / 10.0
        im = _boot_backdrop(1.0)
        L = Layer(W, H)
        _draw_precision_frame(L, p)
        hw = 48.0 * _ease_out(p)
        L.c.move_to(80.0 - hw, 54.5)
        L.c.line_to(80.0 + hw, 54.5)
        L.stroke(ORANGE, 1.2)
        im.alpha_composite(L.img())
        add(im, 65)

    # Phase 3: Motion-design masked reveal of 'GK600' sliding cleanly up into place (14 frames, 980 ms)
    for i in range(14):
        p = (i + 1) / 14.0
        e = _ease_out(p)
        im = _boot_backdrop(1.0)
        L = Layer(W, H)
        _draw_precision_frame(L, 1.0)
        # Orange baseline rule
        L.c.move_to(32.0, 54.5)
        L.c.line_to(128.0, 54.5)
        L.stroke(ORANGE, 1.2)
        # Clipped typographic reveal above y = 53
        L.c.save()
        L.c.rectangle(16, 18, 128, 35)
        L.c.clip()
        ty = 64.0 - 26.0 * e
        L.text_vcenter("GK600", 80.0, ty, 24.0, WHITE, FONT, bold=True)
        L.c.restore()
        im.alpha_composite(L.img())
        add(im, 70)

    # Phase 4: Harmonic wave stabilizes + 'STUDIO' label & orange LED lock in (8 frames, 600 ms)
    for i in range(8):
        p = (i + 1) / 8.0
        e = _ease_out(p)
        im = _boot_backdrop(1.0)
        L = Layer(W, H)
        _draw_precision_frame(L, 1.0)
        L.c.move_to(32.0, 54.5)
        L.c.line_to(128.0, 54.5)
        L.stroke(LINE, 1.0)
        L.c.move_to(32.0, 54.5)
        L.c.line_to(32.0 + 24.0, 54.5)
        L.stroke(ORANGE, 1.2)
        L.text_vcenter("GK600", 80.0, 38.0, 24.0, WHITE, FONT, bold=True)

        W_lay = Layer(W, H)
        _draw_mini_wave(W_lay, e, i * 0.35)
        im.alpha_composite(L.img())
        im.alpha_composite(glow(W_lay.img(), 0.9, 0.45))

        S = Layer(W, H)
        S.text_vcenter("STUDIO EDITION", 82.0, 77.5, 6.8, ALU[:3] + (e,), MONO, bold=True)
        _led_pip(S, 45.0, 77.5, ORANGE[:3] + (e,), 1.9)
        im.alpha_composite(S.img())
        add(im, 75)

    # Phase 5: Confident final hold with gentle harmonic wave motion (12 frames, 1380 ms)
    for i in range(12):
        im = _boot_backdrop(1.0)
        L = Layer(W, H)
        _draw_precision_frame(L, 1.0)
        L.c.move_to(32.0, 54.5)
        L.c.line_to(128.0, 54.5)
        L.stroke(LINE, 1.0)
        L.c.move_to(32.0, 54.5)
        L.c.line_to(56.0, 54.5)
        L.stroke(ORANGE, 1.2)
        L.text_vcenter("GK600", 80.0, 38.0, 24.0, WHITE, FONT, bold=True)

        W_lay = Layer(W, H)
        _draw_mini_wave(W_lay, 1.0, (8 + i) * 0.35)
        im.alpha_composite(L.img())
        im.alpha_composite(glow(W_lay.img(), 0.9, 0.45))

        S = Layer(W, H)
        S.text_vcenter("STUDIO EDITION", 82.0, 77.5, 6.8, ALU, MONO, bold=True)
        _led_pip(S, 45.0, 77.5, ORANGE, 1.9)
        im.alpha_composite(S.img())
        add(im, 115)

    return frames, durs


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fr, du = screen_gif()
    save_gif(fr, du, os.path.join(OUT, "studio_screen.gif"))
    sheet(fr[::4], os.path.join(OUT, "studio_screen_sheet.png"))
    bf, bd = boot_frames()
    save_gif(bf, bd, os.path.join(OUT, "studio_boot.gif"))
    sheet(bf, os.path.join(OUT, "studio_boot_sheet.png"), cols=7)
    print(len(fr), "screen frames,", len(bf), "boot frames,", sum(bd), "ms")