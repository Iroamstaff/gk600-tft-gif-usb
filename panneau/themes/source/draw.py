"""Small drawing toolkit for the GK600 screen themes (160 x 96, RGB565 in the end).

Shapes and text are drawn antialiased with cairo at the real size, glows are made by
blurring a copy of the layer with Pillow. Everything works on RGBA Pillow images.
"""
import math
import random

import cairocffi as cairo
from PIL import Image, ImageChops, ImageFilter

W, H = 160, 96


def hexc(s, a=1.0):
    s = s.lstrip("#")
    return (int(s[0:2], 16) / 255, int(s[2:4], 16) / 255, int(s[4:6], 16) / 255, a)


def mix(c1, c2, t):
    return tuple(c1[i] + (c2[i] - c1[i]) * t for i in range(4))


class Layer:
    """A transparent cairo surface of w x h pixels."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        self.c = cairo.Context(self.s)
        fo = cairo.FontOptions()
        fo.set_antialias(cairo.ANTIALIAS_GRAY)
        fo.set_hint_style(cairo.HINT_STYLE_SLIGHT)
        fo.set_hint_metrics(cairo.HINT_METRICS_ON)
        self.c.set_font_options(fo)

    def img(self):
        self.s.flush()
        return Image.frombuffer("RGBa", (self.w, self.h), bytes(self.s.get_data()),
                                "raw", "BGRa", 0, 1).convert("RGBA")

    # --- paths -------------------------------------------------------------------
    def rrect(self, x, y, w, h, r):
        c = self.c
        r = min(r, w / 2, h / 2)
        c.new_sub_path()
        c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        c.close_path()

    def poly(self, pts, close=True):
        c = self.c
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        if close:
            c.close_path()

    # --- paint helpers -------------------------------------------------------------
    def fill(self, col, keep=False):
        self.c.set_source_rgba(*col)
        (self.c.fill_preserve if keep else self.c.fill)()

    def stroke(self, col, width=1.0, keep=False):
        self.c.set_source_rgba(*col)
        self.c.set_line_width(width)
        (self.c.stroke_preserve if keep else self.c.stroke)()

    def lingrad(self, x0, y0, x1, y1, stops):
        g = cairo.LinearGradient(x0, y0, x1, y1)
        for t, col in stops:
            g.add_color_stop_rgba(t, *col)
        return g

    def radgrad(self, cx, cy, r0, r1, stops):
        g = cairo.RadialGradient(cx, cy, r0, cx, cy, r1)
        for t, col in stops:
            g.add_color_stop_rgba(t, *col)
        return g

    def text(self, s, x, y, size, col, family="Poppins", bold=True, align="left", italic=False):
        """Draw text; y is the baseline. align: left, center, right (x is the anchor)."""
        c = self.c
        c.select_font_face(family, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                           cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
        xb, yb, tw, th, xa, ya = c.text_extents(s)
        if align == "center":
            x = x - (xb + tw / 2)
        elif align == "right":
            x = x - (xb + tw)
        c.move_to(round(x), round(y))
        c.set_source_rgba(*col)
        c.show_text(s)
        return tw

    def text_box(self, s, size, family="Poppins", bold=True):
        c = self.c
        c.select_font_face(family, cairo.FONT_SLANT_NORMAL,
                           cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
        return c.text_extents(s)

    def text_outline(self, s, cx, cy, size, col, edge, family="Poppins", bold=True, ew=2.0):
        """Centred text with a dark edge, for labels drawn over busy colours."""
        xb, yb, tw, th, xa, ya = self.text_box(s, size, family, bold)
        self.c.new_path()
        self.c.move_to(round(cx - (xb + tw / 2)), round(cy - (yb + th / 2)))
        self.c.text_path(s)
        self.c.set_source_rgba(*edge)
        self.c.set_line_width(ew)
        self.c.set_line_join(1)
        self.c.stroke_preserve()
        self.c.set_source_rgba(*col)
        self.c.fill()

    def text_label(self, s, cx, cy, size, col, family="Poppins", bold=True):
        """Text centred on cx, on a common baseline: its capitals are centred on cy, whatever
        accents or descenders it has, so labels side by side line up."""
        xb, yb, tw, th, xa, ya = self.text_box(s, size, family, bold)
        hb = self.text_box("H", size, family, bold)
        self.c.move_to(round((cx - (xb + tw / 2)) * 2) / 2, round(cy - (hb[1] + hb[3] / 2)))
        self.c.set_source_rgba(*col)
        self.c.show_text(s)

    def text_vcenter(self, s, cx, cy, size, col, family="Poppins", bold=True):
        """Text centred on (cx, cy) using its ink box."""
        xb, yb, tw, th, xa, ya = self.text_box(s, size, family, bold)
        x = cx - (xb + tw / 2)
        y = cy - (yb + th / 2)
        self.c.move_to(round(x * 2) / 2, round(y))
        self.c.set_source_rgba(*col)
        self.c.show_text(s)


# --- image helpers ------------------------------------------------------------------

def glow(img, radius=1.5, strength=1.0):
    """Return img with a soft halo of its own colours underneath."""
    halo = img.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        a = halo.getchannel("A").point(lambda v: min(255, int(v * strength)))
        halo.putalpha(a)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(halo)
    out.alpha_composite(img)
    return out


def over(base, top, xy=(0, 0)):
    out = base.convert("RGBA").copy()
    out.alpha_composite(top, dest=xy)
    return out


def add_light(base, light):
    """Additive blend of a light layer (RGBA, alpha used as intensity) onto base."""
    b = base.convert("RGB")
    l = Image.new("RGB", light.size, (0, 0, 0))
    l.paste(light.convert("RGB"), mask=light.getchannel("A"))
    return ImageChops.add(b, l).convert("RGBA")


def to565(img):
    """What the screen can show: RGB565."""
    px = img.convert("RGB")
    lut_r = [(v >> 3) * 255 // 31 for v in range(256)]
    lut_g = [(v >> 2) * 255 // 63 for v in range(256)]
    r, g, b = px.split()
    return Image.merge("RGB", (r.point(lut_r), g.point(lut_g), b.point(lut_r)))


def stars(w, h, n, seed, col=(205, 215, 255), big=0.08, area=None):
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    x0, y0, x1, y1 = area or (0, 0, w, h)
    for _ in range(n):
        x, y = rnd.randrange(x0, x1), rnd.randrange(y0, y1)
        a = rnd.randint(70, 230)
        px[x, y] = col + (a,)
        if rnd.random() < big:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if 0 <= x + dx < w and 0 <= y + dy < h:
                    px[x + dx, y + dy] = col + (a // 3,)
    return img


def sheet(items, cols, scale=3, pad=10, label_h=16, bg=(28, 28, 32)):
    """items: list of (PIL image, label). Nearest-neighbour upscale, like the real pixels."""
    from PIL import ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", 13)
    cw = max(i.width for i, _ in items) * scale
    ch = max(i.height for i, _ in items) * scale
    rows = (len(items) + cols - 1) // cols
    out = Image.new("RGB", (pad + cols * (cw + pad), pad + rows * (ch + label_h + pad)), bg)
    d = ImageDraw.Draw(out)
    for k, (im, lab) in enumerate(items):
        r, c = divmod(k, cols)
        x, y = pad + c * (cw + pad), pad + r * (ch + label_h + pad)
        big = to565(im).resize((im.width * scale, im.height * scale), Image.NEAREST)
        out.paste(big, (x, y))
        d.text((x, y + big.height + 2), lab, fill=(220, 220, 225), font=font)
    return out
