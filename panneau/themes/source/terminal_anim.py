"""Terminal animations: hexadecimal digital rain (seamless loop) and BIOS-style boot sequence.

    python3 terminal_anim.py   -> out/terminal_screen.gif, out/terminal_boot.gif (+ contact sheets)
"""
import os
import random

from draw import Layer, hexc, mix, glow, W, H
from grimoire_anim import save_gif, sheet
from terminal import (
    BG0, BG1, PHOS_DARK, PHOS_DIM, PHOS, PHOS_HI, AMBER, CYAN, FONT,
    _crt_base, _box, _scanlines,
)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
HEX_CHARS = "0123456789ABCDEF"

_SCAN_LIGHT = _scanlines(W, H, 0.24)
_BACKDROP = _crt_base(W, H)


# ---------------------------------------------------------------- screen GIF: hex rain

def screen_gif(n=64, ms=70, seed=42):
    """160 x 96 seamless looping hexadecimal rain (64 frames, 70 ms/frame, no katakana)."""
    rnd = random.Random(seed)
    cols, rows = 20, 12
    cw, ch = W / cols, H / rows

    # Each column loops an integer number of screen heights (1 or 2) over n frames
    col_spec = []
    for _ in range(cols):
        cycles = rnd.choice((1, 1, 2))
        phase = rnd.uniform(0.0, rows)
        trail = rnd.uniform(4.5, 8.5)
        col_spec.append((cycles, phase, trail))

    # Fixed character grid + periodic mutation frequency (integer -> exact loop)
    grid = [
        [(rnd.randrange(16), rnd.choice((1, 2, 3)), rnd.random()) for _ in range(rows)]
        for _ in range(cols)
    ]

    # Precompute subtle bezel once
    frame_base = _BACKDROP.copy()
    B = Layer(W, H)
    _box(B, 0, 0, W, H, PHOS_DARK, corner_col=PHOS_DIM[:3] + (0.6,), corner_len=4)
    frame_base.alpha_composite(B.img())

    frames = []
    for f in range(n):
        t = f / n
        img = frame_base.copy()
        Trail = Layer(W, H)
        Head = Layer(W, H)

        for cx_i, (cycles, phase, trail) in enumerate(col_spec):
            head = (phase + cycles * rows * t) % rows
            x = cx_i * cw + cw / 2
            for ry_i in range(rows):
                dist = (head - ry_i) % rows
                if dist >= trail:
                    continue
                base_idx, freq, m_ph = grid[cx_i][ry_i]
                # Deterministic periodic glyph flip that lands back on base_idx at t=1
                step = int(((t * freq + m_ph) % 1.0) * 4)
                ch_txt = HEX_CHARS[(base_idx + step) % 16]
                y = ry_i * ch + ch / 2
                if dist < 1.0:
                    Head.text_vcenter(ch_txt, x, y, 7.6, PHOS_HI, FONT, bold=True)
                else:
                    k = 1.0 - (dist - 1.0) / max(0.5, trail - 1.0)
                    if k > 0.55:
                        col = mix(PHOS_DIM, PHOS, (k - 0.55) / 0.45)
                    else:
                        col = mix(PHOS_DARK, PHOS_DIM, k / 0.55)
                    col = col[:3] + (max(0.18, k),)
                    Trail.text_vcenter(ch_txt, x, y, 7.4, col, FONT, bold=(k > 0.5))

        img.alpha_composite(glow(Trail.img(), 0.85, 0.55))
        img.alpha_composite(glow(Head.img(), 1.35, 0.95))
        img.alpha_composite(_SCAN_LIGHT)
        frames.append(img.convert("RGB"))

    return frames, [ms] * n


# ---------------------------------------------------------------- boot animation: BIOS POST

POST_LINES = [
    ("GK-BIOS v2.6  640K", "OK"),
    ("TFT  : 160x96 565 ", "OK"),
    ("MEM  : FLASH 16MB ", "OK"),
    ("BUS  : USB/2.4G/BT", "OK"),
    ("KEYS : TKL MATRIX ", "OK"),
    ("LED  : RGB ENGINE ", "OK"),
    ("TTY0 : MOUNTED    ", "OK"),
    ("BOOT : GK600      ", "OK"),
]


def _terminal_shell():
    img = _BACKDROP.copy()
    L = Layer(W, H)
    _box(L, 1, 1, W - 2, H - 2, PHOS_DIM, corner_col=PHOS, corner_len=4)
    img.alpha_composite(L.img())
    return img


def _render_post(lines_state, cursor_on=True):
    """lines_state: list of (text, status) where status is None, '..', or 'OK'."""
    img = _terminal_shell()
    L = Layer(W, H)
    visible = lines_state[-8:]
    y0 = 13
    dy = 10.2
    for idx, (txt, status) in enumerate(visible):
        y = y0 + idx * dy
        L.text(txt, 6, y, 7.0, PHOS, FONT, bold=False)
        if status == "..":
            L.text("[..]", 126, y, 7.0, AMBER, FONT, bold=True)
        elif status == "OK":
            L.text("[OK]", 126, y, 7.0, PHOS_HI, FONT, bold=True)
    if cursor_on and visible:
        cy = y0 + (len(visible) - 1) * dy - 5.5
        L.c.rectangle(148, cy, 4, 6.2)
        L.fill(PHOS_HI)
    img.alpha_composite(glow(L.img(), 0.85, 0.65))
    img.alpha_composite(_SCAN_LIGHT)
    return img


def _render_ready(box_p=1.0, title_chars=5, sub_p=1.0, cursor_on=True):
    """Final 'GK600 READY' banner frame."""
    img = _terminal_shell()
    B = Layer(W, H)
    # Expanding central banner frame
    bw = max(12, round(122 * box_p))
    bh = max(10, round(38 * box_p))
    bx = (W - bw) // 2
    by = 34 - bh // 2
    _box(B, bx, by, bw, bh, PHOS, fill_alpha=0.14, corner_col=PHOS_HI, corner_len=4)
    if box_p >= 0.99:
        _box(B, bx + 3, by + 3, bw - 6, bh - 6, PHOS_DARK, fill_alpha=0.0)
    img.alpha_composite(glow(B.img(), 1.2, 0.85))

    if title_chars > 0:
        T = Layer(W, H)
        word = "GK600"[:title_chars]
        T.text_vcenter(word, 80, 34, 21, PHOS_HI, FONT, bold=True)
        img.alpha_composite(glow(T.img(), 1.6, 1.0))

    if sub_p > 0:
        S = Layer(W, H)
        msg = "> GK600 READY"
        shown = msg[:max(1, int(round(len(msg) * sub_p)))]
        S.text(shown, 24, 71, 8.2, PHOS, FONT, bold=True)
        tw = S.text_box(shown, 8.2, FONT, bold=True)[2]
        if cursor_on:
            S.c.rectangle(round(26 + tw), 64.5, 4.5, 7.0)
            S.fill(PHOS_HI)
        if sub_p >= 1.0:
            S.text("[TTY0] ONLINE", 80, 86, 6.5, CYAN[:3] + (0.85,), FONT, bold=False, align="center")
        img.alpha_composite(glow(S.img(), 0.9, 0.7))

    img.alpha_composite(_SCAN_LIGHT)
    return img


def boot_frames():
    """BIOS POST self-test followed by GK600 READY (54 frames, ~4.5 s)."""
    frames, durs = [], []

    def add(im, ms):
        frames.append(im.convert("RGB"))
        durs.append(ms)

    # Phase 1: CRT warm-up flash (6 frames, 300 ms)
    for i in range(6):
        im = _crt_base(W, H)
        L = Layer(W, H)
        if i < 3:
            w = int(W * (i + 1) / 3)
            L.c.rectangle((W - w) / 2, H / 2 - 1, w, 2)
            L.fill(PHOS_HI)
        else:
            h = int((H - 2) * (i - 2) / 3)
            y = (H - h) // 2
            _box(L, 1, y, W - 2, max(4, h), PHOS, fill_alpha=0.06, corner_col=PHOS_HI, corner_len=3)
        im.alpha_composite(glow(L.img(), 1.8, 1.1))
        im.alpha_composite(_SCAN_LIGHT)
        add(im, 50)

    # Phase 2: BIOS POST scrolling lines (26 frames, 2340 ms)
    log = []
    for idx, (txt, status) in enumerate(POST_LINES):
        # Line enters with [..]
        log.append((txt, ".."))
        add(_render_post(log, cursor_on=(idx % 2 == 0)), 80)
        # Status resolves to [OK]
        log[-1] = (txt, status)
        add(_render_post(log, cursor_on=True), 100)
        # Brief pause on key milestones
        if idx in (0, 3, 7):
            add(_render_post(log, cursor_on=(idx % 2 == 1)), 90)
    # Extra scrolling blank command transition (7 frames total extra -> keep exact count clean)
    for k in range(7):
        im = _render_post(log, cursor_on=(k % 2 == 0))
        if k >= 4:
            # Horizontal CRT clear sweep top-to-bottom
            sweep_y = int((k - 3) / 4 * H)
            S = Layer(W, H)
            S.c.rectangle(2, 2, W - 4, sweep_y)
            S.fill(BG0)
            S.c.rectangle(2, sweep_y, W - 4, 2)
            S.fill(PHOS_HI)
            im.alpha_composite(S.img())
        add(im, 80)

    # Phase 3: GK600 box expands and types out (10 frames, 700 ms)
    for i in range(4):
        add(_render_ready(box_p=(i + 1) / 4, title_chars=0, sub_p=0.0, cursor_on=False), 60)
    for ch in range(1, 6):
        add(_render_ready(box_p=1.0, title_chars=ch, sub_p=0.0, cursor_on=False), 70)
    add(_render_ready(box_p=1.0, title_chars=5, sub_p=0.45, cursor_on=True), 110)

    # Phase 4: Hold 'GK600 READY' with blinking cursor (12 frames, 1200 ms)
    for i in range(12):
        sub = 0.75 if i == 0 else 1.0
        add(_render_ready(box_p=1.0, title_chars=5, sub_p=sub, cursor_on=(i // 3) % 2 == 0), 100)

    return frames, durs


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fr, du = screen_gif()
    save_gif(fr, du, os.path.join(OUT, "terminal_screen.gif"))
    sheet(fr[::4], os.path.join(OUT, "terminal_screen_sheet.png"))
    bf, bd = boot_frames()
    save_gif(bf, bd, os.path.join(OUT, "terminal_boot.gif"))
    sheet(bf, os.path.join(OUT, "terminal_boot_sheet.png"), cols=7)
    print(len(fr), "screen frames,", len(bf), "boot frames,", sum(bd), "ms")
