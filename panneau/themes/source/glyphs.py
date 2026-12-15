"""Line glyphs shared by both styles; each one fits a ~14 px box centred on (cx, cy)."""
import math


def sun(L, cx, cy, r, col, lw=1.0):
    c = L.c
    c.new_path()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    L.fill(col)
    for k in range(8):
        a = k * math.pi / 4
        c.move_to(cx + math.cos(a) * (r + 1.4), cy + math.sin(a) * (r + 1.4))
        c.line_to(cx + math.cos(a) * (r + 3.0), cy + math.sin(a) * (r + 3.0))
    L.stroke(col, lw)


def sun_ring(L, cx, cy, col, lw=1.2):
    """Brightness: hollow sun."""
    c = L.c
    c.new_path()
    c.arc(cx, cy, 3.6, 0, 2 * math.pi)
    L.stroke(col, lw)
    for k in range(8):
        a = k * math.pi / 4
        c.move_to(cx + math.cos(a) * 5.4, cy + math.sin(a) * 5.4)
        c.line_to(cx + math.cos(a) * 7.4, cy + math.sin(a) * 7.4)
    L.stroke(col, lw)


def dial(L, cx, cy, col, lw=1.2):
    """Speed: a gauge with its needle."""
    c = L.c
    c.new_path()
    c.arc(cx, cy + 1, 6.5, math.pi * 0.85, math.pi * 2.15)
    L.stroke(col, lw)
    for k in range(5):
        a = math.pi * (0.95 + k * 0.275)
        c.move_to(cx + math.cos(a) * 4.6, cy + 1 + math.sin(a) * 4.6)
        c.line_to(cx + math.cos(a) * 3.4, cy + 1 + math.sin(a) * 3.4)
    L.stroke(col, lw * 0.8)
    c.move_to(cx, cy + 1)
    c.line_to(cx + 3.8, cy - 2.6)
    L.stroke(col, lw)
    c.new_path()
    c.arc(cx, cy + 1, 1.3, 0, 2 * math.pi)
    L.fill(col)


def speaker(L, cx, cy, col, sign=None, lw=1.2, s=1.0):
    c = L.c
    p = lambda dx, dy: (cx + dx * s, cy + dy * s)
    L.poly([p(-6, -2.2), p(-3.4, -2.2), p(0, -5.6), p(0, 5.6), p(-3.4, 2.2), p(-6, 2.2)])
    L.stroke(col, lw)
    for r in (3.0, 5.6):
        c.new_path()
        c.arc(cx + 0.8 * s, cy, r * s, -0.9, 0.9)
        L.stroke(col, lw)
    if sign:
        x = cx + 11 * s
        c.move_to(x - 3.2 * s, cy)
        c.line_to(x + 3.2 * s, cy)
        if sign == "+":
            c.move_to(x, cy - 3.2 * s)
            c.line_to(x, cy + 3.2 * s)
        L.stroke(col, lw * 1.4)


def link(L, cx, cy, col, lw=1.2):
    """Connect: a screen and a phone."""
    L.rrect(cx - 7, cy - 5, 9, 7, 1.2)
    L.stroke(col, lw)
    c = L.c
    c.move_to(cx - 2.5, cy + 2)
    c.line_to(cx - 2.5, cy + 4.5)
    c.move_to(cx - 5, cy + 4.5)
    c.line_to(cx, cy + 4.5)
    L.stroke(col, lw)
    L.rrect(cx + 3.2, cy - 3.5, 4.2, 8, 1.2)
    L.stroke(col, lw)


def cycle(L, cx, cy, col, lw=1.2):
    """Layout: two arrows turning around."""
    c = L.c
    for a0, a1 in ((math.pi * 1.15, math.pi * 1.85), (math.pi * 0.15, math.pi * 0.85)):
        c.new_path()
        c.arc(cx, cy, 5.5, a0, a1)
        L.stroke(col, lw)
        ex, ey = cx + math.cos(a1) * 5.5, cy + math.sin(a1) * 5.5
        tx, ty = -math.sin(a1), math.cos(a1)
        L.poly([(ex + tx * 2.6, ey + ty * 2.6), (ex - ty * 2.2, ey + tx * 2.2),
                (ex + ty * 2.2, ey - tx * 2.2)])
        L.fill(col)


def bulb(L, cx, cy, col, lw=1.2):
    c = L.c
    c.new_path()
    c.arc(cx, cy - 2, 5, math.pi * 0.8, math.pi * 2.2)
    c.line_to(cx + 2.2, cy + 4)
    c.line_to(cx - 2.2, cy + 4)
    c.close_path()
    L.stroke(col, lw)
    c.move_to(cx - 2, cy + 6)
    c.line_to(cx + 2, cy + 6)
    L.stroke(col, lw)


def sparkle_pts(cx, cy, r1, r2):
    pts = []
    for k in range(8):
        a = -math.pi / 2 + k * math.pi / 4
        r = r1 if k % 2 == 0 else r2
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def sparkle(L, cx, cy, col):
    L.poly(sparkle_pts(cx, cy, 7, 2.0))
    L.fill(col)
    for dx, dy, r in ((6, -5, 1.0), (-6, 5, 0.9)):
        L.c.new_path()
        L.c.arc(cx + dx, cy + dy, r, 0, 2 * math.pi)
        L.fill(col)


def plug(L, cx, cy, col, lw=1.2):
    c = L.c
    c.new_path()
    c.move_to(cx, cy + 6.5)
    c.line_to(cx, cy + 2.5)
    L.stroke(col, lw)
    L.rrect(cx - 3.5, cy - 3.5, 7, 6, 1.5)
    L.stroke(col, lw)
    for dx in (-1.5, 1.5):
        c.move_to(cx + dx, cy - 3.5)
        c.line_to(cx + dx, cy - 6.5)
    L.stroke(col, lw * 0.9)


def dongle(L, cx, cy, col, lw=1.2):
    """2.4 GHz receiver: a small USB stick."""
    L.rrect(cx - 2.6, cy - 7, 5.2, 4, 0.6)
    L.stroke(col, lw * 0.9)
    L.rrect(cx - 4.5, cy - 3, 9, 9.5, 2)
    L.stroke(col, lw)
    for dx in (-1.6, 1.6):
        L.c.new_path()
        L.c.arc(cx + dx, cy + 0.6, 0.8, 0, 2 * math.pi)
        L.fill(col)


def waves(L, cx, cy, col, lw=1.2):
    c = L.c
    c.new_path()
    c.arc(cx, cy + 4.5, 1.3, 0, 2 * math.pi)
    L.fill(col)
    for r in (4.5, 8):
        c.new_path()
        c.arc(cx, cy + 4.5, r, -math.pi * 0.78, -math.pi * 0.22)
        L.stroke(col, lw)


def rune(L, cx, cy, col, s=1.0, lw=1.15):
    p = lambda dx, dy: (cx + dx * s, cy + dy * s)
    L.c.new_path()
    L.poly([p(-2.6, -2.4), p(2.6, 2.4), p(0, 4.8), p(0, -4.8), p(2.6, -2.4), p(-2.6, 2.4)], close=False)
    L.stroke(col, lw)


def back(L, cx, cy, col, lw=1.3):
    c = L.c
    c.new_path()
    c.move_to(cx - 4, cy - 2)
    c.line_to(cx + 2, cy - 2)
    c.arc(cx + 2, cy + 1.5, 3.5, -math.pi / 2, math.pi / 2)
    c.line_to(cx - 3, cy + 5)
    L.stroke(col, lw)
    L.poly([(cx - 6.5, cy - 2), (cx - 3, cy - 5.2), (cx - 3, cy + 1.2)])
    L.fill(col)


def check(L, cx, cy, col, s=1.0, lw=2.4):
    c = L.c
    c.new_path()
    c.move_to(cx - 6 * s, cy + 0.5 * s)
    c.line_to(cx - 1.8 * s, cy + 4.8 * s)
    c.line_to(cx + 6.5 * s, cy - 4.5 * s)
    c.set_line_cap(1)
    c.set_line_join(1)
    L.stroke(col, lw)


def cross(L, cx, cy, col, s=1.0, lw=2.4):
    c = L.c
    c.new_path()
    c.set_line_cap(1)
    for dx in (-1, 1):
        c.move_to(cx - 5 * s * dx, cy - 5 * s)
        c.line_to(cx + 5 * s * dx, cy + 5 * s)
    L.stroke(col, lw)


def lang(L, cx, cy, col):
    """Language: 中 and En side by side."""
    L.text_vcenter("中", cx - 3.2, cy - 1.5, 7.5, col, "Noto Sans CJK SC")
    L.text_vcenter("En", cx + 3.4, cy + 3, 6.5, col, "Poppins")
