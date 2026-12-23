"""Clock screen for the « Terminal » theme: P31 green phosphor CRT console."""
import math

from PIL import ImageFilter

from draw import Layer, mix, over, W, H
from terminal import (
    AMBER,
    FONT,
    PHOS,
    PHOS_DARK,
    PHOS_DIM,
    PHOS_HI,
    _SCAN_FULL,
    _box,
    _crt_base,
)

# Night standby phosphor tones derived directly from the terminal palette (all channels <= 128)
BLACK = (0.0, 0.0, 0.0, 1.0)
NIGHT_FAINT = mix(BLACK, PHOS_DARK, 0.38)   # ~(5, 22, 11)   bezel corners & empty ticks
NIGHT_DIM = mix(BLACK, PHOS, 0.24)          # ~(10, 58, 24)  prompt, dash & off colon
NIGHT_SEC = mix(BLACK, PHOS, 0.36)          # ~(14, 86, 37)  seconds blocks & cursor peak
NIGHT_DATE = mix(BLACK, PHOS, 0.43)         # ~(17, 103, 44) date & unset message
NIGHT_HI = mix(BLACK, PHOS, 0.48)           # ~(19, 115, 49) main digits & active colon

CLOCK = {
    "digit_size": (30, 40),
    "digits": ((11, 20), (42, 20), (88, 20), (119, 20)),
    "colon_size": (12, 40),
    "colon": (74, 20),
    "date": {"cx": 80, "y": 63, "h": 15, "gap": 2},
    "seconds": (21, 82, 118, 5),
    "ornament": {"pos": (16, 7), "size": (6, 9), "frames": 6, "ms": 220},
}


def _chevron(L, col):
    """Draw the crisp command-prompt '>' chevron next to the cursor ornament."""
    c = L.c
    c.new_path()
    c.set_line_cap(1)
    c.set_line_join(1)
    c.move_to(9.5, 8.5)
    c.line_to(13.0, 11.5)
    c.line_to(9.5, 14.5)
    L.stroke(col, 1.3)


def _brackets(L, col):
    """Draw pixel-aligned '[' and ']' brackets framing the seconds bar."""
    c = L.c
    # Left bracket around x=16..18, y=81..87
    c.new_path()
    c.move_to(18.5, 81.5)
    c.line_to(16.5, 81.5)
    c.line_to(16.5, 87.5)
    c.line_to(18.5, 87.5)
    L.stroke(col, 1.0)
    # Right bracket around x=141..143, y=81..87
    c.new_path()
    c.move_to(141.5, 81.5)
    c.line_to(143.5, 81.5)
    c.line_to(143.5, 87.5)
    c.line_to(141.5, 87.5)
    L.stroke(col, 1.0)


def clock_background(mode):
    if mode == "night":
        L = Layer(W, H)
        c = L.c
        c.rectangle(0, 0, W, H)
        L.fill(BLACK)
        # Minimal corner brackets on the visible safe frame (4..156, 4..92)
        d = 5
        for px, py, dx, dy in (
            (4.5, 4.5, d, d),
            (155.5, 4.5, -d, d),
            (4.5, 91.5, d, -d),
            (155.5, 91.5, -d, -d),
        ):
            c.new_path()
            c.move_to(px + dx, py)
            c.line_to(px, py)
            c.line_to(px, py + dy)
            L.stroke(NIGHT_FAINT, 1.0)
        _chevron(L, NIGHT_DIM)
        _brackets(L, NIGHT_FAINT)
        return L.img()

    img = _crt_base(W, H)
    L = Layer(W, H)
    c = L.c
    # Main terminal bezel inside the visible area
    _box(L, 4, 4, 152, 88, PHOS_DARK, corner_col=PHOS_DIM, corner_len=5)
    # Prompt header strip (no digits or colons)
    _chevron(L, AMBER)
    L.text("[TTY]", 151, 14, 7.2, PHOS_DIM, FONT, bold=True, align="right")
    # Header divider with brighter left accent, matching terminal._title
    c.move_to(5, 17.5)
    c.line_to(155, 17.5)
    L.stroke(PHOS_DARK, 1.0)
    c.move_to(5, 17.5)
    c.line_to(26, 17.5)
    L.stroke(PHOS_DIM, 1.0)
    # Subtle side ticks marking the transition from time to date
    for x0, x1 in ((5, 8), (152, 155)):
        c.move_to(x0, 61.5)
        c.line_to(x1, 61.5)
        L.stroke(PHOS_DIM, 1.0)
    _brackets(L, PHOS_DIM)
    img.alpha_composite(L.img())
    img.alpha_composite(_SCAN_FULL)
    return img


def _draw_digit_glyph(L, ch, col):
    """Draw a monospace digit centred horizontally on a shared vertical baseline."""
    w, h = CLOCK["digit_size"]
    size = 42.0
    xb, _, tw, _, _, _ = L.text_box(ch, size, FONT, True)
    _, yb0, _, th0, _, _ = L.text_box("0", size, FONT, True)
    x = round((w / 2 - (xb + tw / 2)) * 2) / 2
    y = round(h / 2 - (yb0 + th0 / 2))
    L.c.move_to(x, y)
    L.c.set_source_rgba(*col)
    L.c.show_text(ch)


def _phosphor_bloom(img, radius=0.95, strength=0.65):
    """Tight phosphor halo built from an already-coloured layer."""
    halo = img.filter(ImageFilter.GaussianBlur(radius))
    a = halo.getchannel("A").point(lambda v: min(255, int(v * strength)))
    halo.putalpha(a)
    return halo


def clock_digit(ch, mode):
    w, h = CLOCK["digit_size"]
    if ch == "-":
        L = Layer(w, h)
        L.c.rectangle(7, h // 2 - 2, w - 14, 4)
        L.fill(PHOS_DIM if mode == "day" else NIGHT_DIM)
        return L.img()

    if mode == "night":
        L = Layer(w, h)
        _draw_digit_glyph(L, ch, NIGHT_HI)
        return L.img()

    G = Layer(w, h)
    _draw_digit_glyph(G, ch, PHOS)
    C = Layer(w, h)
    _draw_digit_glyph(C, ch, PHOS_HI)
    return over(_phosphor_bloom(G.img()), C.img())


def clock_colon(on, mode):
    w, h = CLOCK["colon_size"]
    squares = ((4, 11, 4, 4), (4, 25, 4, 4))

    def _draw_squares(L, col):
        for rect in squares:
            L.c.rectangle(*rect)
            L.fill(col)

    if mode == "night":
        L = Layer(w, h)
        _draw_squares(L, NIGHT_HI if on else NIGHT_DIM)
        return L.img()

    if not on:
        L = Layer(w, h)
        _draw_squares(L, PHOS_DARK)
        return L.img()

    G = Layer(w, h)
    _draw_squares(G, PHOS)
    C = Layer(w, h)
    _draw_squares(C, PHOS_HI)
    return over(_phosphor_bloom(G.img()), C.img())


def _word(text, col):
    """Render a crisp date word or status message on a shared baseline with safe margins."""
    h = CLOCK["date"]["h"]
    size = 9.0
    probe = Layer(4, 4)
    xb, _, tw, _, _, _ = probe.text_box(text, size, FONT, True)
    w = math.ceil(tw) + 6
    L = Layer(w, h)
    L.text(text, 3 - xb, 11, size, col, FONT, bold=True)
    return L.img()


def clock_word(text, mode):
    return _word(text, PHOS if mode == "day" else NIGHT_DATE)


def clock_message(text, mode):
    return _word(text, AMBER if mode == "day" else NIGHT_DATE)


def clock_seconds(full, mode):
    _, _, w, h = CLOCK["seconds"]
    L = Layer(w, h)
    # 20 terminal blocks (4 px wide + 2 px gap = 118 px exact, 3 s per block)
    for i in range(20):
        x = i * 6
        if mode == "night":
            if full:
                L.c.rectangle(x, 1, 4, 3)
                L.fill(NIGHT_SEC)
            else:
                L.c.rectangle(x, 2, 4, 1)
                L.fill(NIGHT_FAINT)
        else:
            if full:
                L.c.rectangle(x, 0, 4, h)
                L.fill(PHOS)
                L.c.rectangle(x, 0, 4, 1)
                L.fill(PHOS_HI)
            else:
                L.c.rectangle(x, 2, 4, 1)
                L.fill(PHOS_DIM[:3] + (0.65,))
    return L.img()


def clock_ornament(i, mode):
    """Gently breathing terminal block cursor (never blinks completely off)."""
    w, h = CLOCK["ornament"]["size"]
    t = (0.28, 0.52, 0.78, 1.0, 0.78, 0.52)[i % 6]
    L = Layer(w, h)
    if mode == "night":
        L.c.rectangle(1, 1, w - 2, h - 2)
        L.fill(mix(NIGHT_FAINT, NIGHT_SEC, t))
        return L.img()

    if t > 0.4:
        L.c.rectangle(0.5, 0.5, w - 1, h - 1)
        L.stroke(PHOS[:3] + (0.35 * t,), 1.0)
    L.c.rectangle(1, 1, w - 2, h - 2)
    L.fill(mix(PHOS_DIM, PHOS_HI, t))
    return L.img()
