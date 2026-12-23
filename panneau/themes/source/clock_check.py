"""Checks a style's clock and draws its previews, the way the keyboard will show it.

    python clock_check.py atome        # reads atome_clock.py, writes out/atome_clock_preview.png
"""
import importlib
import os
import sys

import numpy as np
from PIL import Image

from draw import to565, W, H

MODES = ("day", "night")
DAYS = {"fr": ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."),
        "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")}
MONTHS = {"fr": ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."),
          "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")}
NUMBERS = {"fr": ("1er",) + tuple(str(n) for n in range(2, 32)), "en": tuple(str(n) for n in range(1, 32))}
UNSET = {"fr": "Heure non réglée", "en": "Time not set"}
SAFE = (4, 4, 156, 92)                       # x0, y0, x1, y1: the frame hides what is outside
BUDGET = 96 * 1024
NIGHT_BG_COLOURS, SPRITE_COLOURS = 16, 15    # sprites: 15 colours + transparent, 16 alpha levels
NIGHT_MAX, NIGHT_BG_MEAN = 128, 10


def lum(rgb):
    f = [(v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in rgb[:3]]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def contrast(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def mean(px):
    px = list(px)
    return tuple(sum(p[i] for p in px) / max(1, len(px)) for i in range(3))


def pixels(img):
    raw = img.tobytes()
    n = len(img.getbands())
    return [tuple(raw[i:i + n]) for i in range(0, len(raw), n)]


def quantise(images):
    """One 16-entry palette (transparent + 15) for a set of sprites, like the firmware will use.
    K-means on colours weighted by alpha, always from the same start: same input, same output."""
    data = [np.asarray(i, dtype=np.float64).reshape(-1, 4) for i in images]
    full = np.concatenate(data)
    keep = full[:, 3] >= 9
    prem = np.concatenate([full[:, :3] * full[:, 3:] / 255, full[:, 3:]], axis=1)
    uniq, count = np.unique(np.round(prem[keep]), axis=0, return_counts=True)
    weight = np.sqrt(count)                                   # a small part still gets its own colours
    centres = [uniq[np.argmax(weight)]]
    while len(centres) < min(SPRITE_COLOURS, len(uniq)):
        d = np.min([((uniq - c) ** 2).sum(1) for c in centres], axis=0)
        centres.append(uniq[np.argmax(d * weight)])
    centres = np.array(centres)
    for _ in range(25):
        near = ((uniq[:, None] - centres[None]) ** 2).sum(2).argmin(1)
        for k in range(len(centres)):
            if (near == k).any():
                centres[k] = np.average(uniq[near == k], axis=0, weights=count[near == k])
    table = np.zeros((len(centres) + 1, 4), dtype=np.uint8)
    alpha = np.maximum(centres[:, 3:], 1)
    table[1:, :3] = np.clip(np.round(centres[:, :3] * 255 / alpha), 0, 255)
    table[1:, 3] = np.clip(np.round(centres[:, 3] / 17) * 17, 0, 255)
    index = np.zeros(len(full), dtype=np.intp)
    index[keep] = ((prem[keep][:, None] - centres[None]) ** 2).sum(2).argmin(1) + 1
    out, y = [], 0
    for i in images:
        n = i.width * i.height
        out.append(Image.fromarray(table[index[y:y + n]].reshape(i.height, i.width, 4), "RGBA"))
        y += n
    return out


class Clock:
    def __init__(self, style):
        self.m = importlib.import_module(style + "_clock")
        self.c, self.errors, self.size = self.m.CLOCK, [], 0
        self.day_words = {}
        self.build()

    def err(self, msg):
        if msg not in self.errors:
            self.errors.append(msg)

    def take(self, img, size, what):
        if not isinstance(img, Image.Image) or img.mode != "RGBA":
            raise SystemExit("%s: must be an RGBA Pillow image" % what)
        if size and img.size != tuple(size):
            raise SystemExit("%s: %dx%d instead of %dx%d" % ((what,) + img.size + tuple(size)))
        return img

    def edge(self, img, what):
        a = img.getchannel("A")
        w, h = img.size
        for name, box in (("left", (0, 0, 1, h)), ("right", (w - 1, 0, w, h)),
                          ("top", (0, 0, w, 1)), ("bottom", (0, h - 1, w, h))):
            if a.crop(box).getextrema()[1] > 90:
                self.err("%s: cut at its %s edge" % (what, name))

    def build(self):
        m, c, dt = self.m, self.c, self.c["date"]
        self.bg, self.glyph, self.colon, self.word, self.msg, self.sec, self.orn = ({} for _ in range(7))
        for mode in MODES:
            bg = self.take(m.clock_background(mode), (W, H), "background " + mode)
            if bg.getchannel("A").getextrema()[0] < 255:
                self.err("background %s: has transparent pixels" % mode)
            if mode == "night":
                bg = bg.convert("RGB").quantize(NIGHT_BG_COLOURS, dither=Image.Dither.NONE).convert("RGBA")
            self.bg[mode] = bg
            self.size += W * H * 2 if mode == "day" else W * H // 2 + 32
            g = {ch: self.take(m.clock_digit(ch, mode), c["digit_size"], "digit %r %s" % (ch, mode))
                 for ch in "0123456789-"}
            for ch, img in g.items():
                self.edge(img, "digit %r %s" % (ch, mode))
            col = {on: self.take(m.clock_colon(on, mode), c["colon_size"], "colon " + mode) for on in (True, False)}
            q = quantise(list(g.values())) + quantise(list(col.values()))      # two palettes
            self.glyph[mode] = dict(zip(g, q))
            self.colon[mode] = {True: q[-2], False: q[-1]}
            worst = 0
            for lang in ("fr", "en"):
                words = [t for t in DAYS[lang] + NUMBERS[lang] + MONTHS[lang]]
                imgs = [self.take(m.clock_word(t, mode), None, "word %r" % t) for t in words]
                imgs.append(self.take(m.clock_message(UNSET[lang], mode), None, "message %r" % UNSET[lang]))
                for t, i in zip(words + [UNSET[lang]], imgs):
                    if i.height != dt["h"]:
                        self.err("word %r: %d px high instead of %d" % (t, i.height, dt["h"]))
                    self.edge(i, "word %r" % t)
                qw = quantise(imgs)
                self.word[mode, lang] = dict(zip(words, qw))
                self.msg[mode, lang] = qw[-1]
                worst = max(worst, sum((i.width + 1) // 2 * i.height + 4 for i in qw) + 64)
                widest = [max(self.word[mode, lang][t].width for t in grp[lang]) for grp in (DAYS, NUMBERS, MONTHS)]
                for width in (sum(widest) + 2 * dt["gap"], qw[-1].width):
                    x0 = dt["cx"] - width / 2
                    if x0 < SAFE[0] or x0 + width > SAFE[2]:
                        self.err("date line %s: %d px wide, leaves the visible area" % (lang, width))
            x, y, w, h = c["seconds"]
            s = quantise([self.take(m.clock_seconds(f, mode), (w, h), "seconds " + mode) for f in (False, True)])
            self.sec[mode] = {False: s[0], True: s[1]}
            for im in q + s:
                self.size += (im.width + 1) // 2 * im.height
            self.size += worst + 128
            o = c.get("ornament")
            if o:
                fr = [self.take(m.clock_ornament(i, mode), o["size"], "ornament %d" % i) for i in range(o["frames"])]
                self.orn[mode] = quantise(fr)
                self.size += sum((i.width + 1) // 2 * i.height for i in fr) + 64
        self.geometry()
        self.colours()
        if self.size > BUDGET:
            self.err("%d bytes, more than %d" % (self.size, BUDGET))

    def boxes(self):
        c = self.c
        b = [("digit %d" % i, p + tuple(c["digit_size"])) for i, p in enumerate(map(tuple, c["digits"]))]
        b.append(("colon", tuple(c["colon"]) + tuple(c["colon_size"])))
        b.append(("date", (SAFE[0], c["date"]["y"], SAFE[2] - SAFE[0], c["date"]["h"])))
        b.append(("seconds", tuple(c["seconds"])))
        if c.get("ornament"):
            b.append(("ornament", tuple(c["ornament"]["pos"]) + tuple(c["ornament"]["size"])))
        return b

    def geometry(self):
        c, b = self.c, self.boxes()
        if len(c["digits"]) != 4 or len({p[1] for p in c["digits"]}) != 1:
            self.err("digits: 4 places on the same line are needed")
        for n, (x, y, w, h) in b:
            if any(int(v) != v for v in (x, y, w, h)):
                self.err("%s: whole numbers only" % n)
            if x < SAFE[0] or y < SAFE[1] or x + w > SAFE[2] or y + h > SAFE[3]:
                self.err("%s: %s leaves the visible area %s" % (n, (x, y, w, h), SAFE))
        for i, (n, (x, y, w, h)) in enumerate(b):
            for n2, (x2, y2, w2, h2) in b[i + 1:]:
                if x < x2 + w2 and x2 < x + w and y < y2 + h2 and y2 < y + h:
                    self.err("%s and %s overlap" % (n, n2))
        if not (20 <= c["digit_size"][0] <= 32 and 34 <= c["digit_size"][1] <= 54):
            self.err("digit_size: 20-32 wide, 34-54 high")
        if not 10 <= c["date"]["h"] <= 16:
            self.err("date h: 10-16")
        if not (60 <= c["seconds"][2] <= 150 and 2 <= c["seconds"][3] <= 6):
            self.err("seconds: 60-150 wide, 2-6 high")
        o = c.get("ornament")
        if o and not (max(o["size"]) <= 24 and 2 <= o["frames"] <= 8 and o["ms"] >= 120):
            self.err("ornament: 24x24 at most, 2-8 frames, 120 ms or more")

    def colours(self):
        c = self.c
        for mode in MODES:
            small = 4.5 if mode == "day" else 2.0
            for ch in "0123456789":
                core = [p for p in pixels(self.glyph[mode][ch]) if p[3] > 200]
                if len(core) < 60:
                    self.err("digit %s %s: hardly any solid pixel" % (ch, mode))
                    continue
                for x, y in c["digits"]:
                    w, h = c["digit_size"]
                    r = contrast(mean(core), mean(pixels(self.bg[mode].crop((x, y, x + w, y + h)))))
                    if r < small:
                        self.err("digits %s: contrast %.1f, %.1f needed" % (mode, r, small))
            x, y = c["colon"]
            w, h = c["colon_size"]
            ink = [p for p in pixels(self.colon[mode][True]) if p[3] > 170]
            r = contrast(mean(ink), mean(pixels(self.bg[mode].crop((x, y, x + w, y + h))))) if len(ink) > 7 else 0
            if r < (3.0 if mode == "day" else small):
                self.err("colon %s: hardly visible once lit (contrast %.1f)" % (mode, r))
            dt = c["date"]
            under = mean(pixels(self.bg[mode].crop((30, dt["y"], 130, dt["y"] + dt["h"]))))
            for lang in ("fr", "en"):
                ink = [p for im in self.word[mode, lang].values() for p in pixels(im) if p[3] > 170]
                r = contrast(mean(ink), under) if ink else 0
                if r < small:
                    self.err("date %s: contrast %.1f, %.1f needed" % (mode, r, small))
            s = self.sec[mode]
            if s[False].tobytes() == s[True].tobytes():
                self.err("seconds %s: empty and full look the same" % mode)
        bg = pixels(self.bg["night"])
        if sum(mean(bg)) / 3 > NIGHT_BG_MEAN:
            self.err("background night: mean %.1f, %d at most" % (sum(mean(bg)) / 3, NIGHT_BG_MEAN))
        for frame in (self.draw("night", "fr", "08:08", 2, 28, 9, 59), self.draw("night", "en", "--:--", 0, 1, 0, 30)):
            top = max(max(p[:3]) for p in pixels(frame))
            if top > NIGHT_MAX + 7:                              # 7: rounding of the 565 screen
                self.err("night: a colour channel reaches %d, %d at most" % (top, NIGHT_MAX))

    def draw(self, mode, lang, hhmm, weekday, day, month, sec, orn=0):
        """weekday 0 = Monday, day 1..31, month 1..12; hhmm '--:--' = the time is not set."""
        c, img = self.c, self.bg[mode].convert("RGBA")
        for ch, pos in zip(hhmm.replace(":", ""), c["digits"]):
            img.alpha_composite(self.glyph[mode][ch], tuple(pos))
        img.alpha_composite(self.colon[mode][sec % 2 == 0], tuple(c["colon"]))
        dt = c["date"]
        if "-" in hhmm:
            parts = [self.msg[mode, lang]]
        else:
            w = self.word[mode, lang]
            parts = [w[DAYS[lang][weekday]], w[NUMBERS[lang][day - 1]], w[MONTHS[lang][month - 1]]]
        x = (2 * dt["cx"] - sum(p.width for p in parts) - dt["gap"] * (len(parts) - 1)) // 2      # like the firmware
        for p in parts:
            img.alpha_composite(p, (x, dt["y"]))
            x += p.width + dt["gap"]
        sx, sy, sw, sh = c["seconds"]
        img.alpha_composite(self.sec[mode][False], (sx, sy))
        done = round(sw * sec / 59)
        if done:
            img.paste(self.bg[mode].crop((sx, sy, sx + done, sy + sh)), (sx, sy))
            img.alpha_composite(self.sec[mode][True].crop((0, 0, done, sh)), (sx, sy))
        if c.get("ornament"):
            img.alpha_composite(self.orn[mode][orn % len(self.orn[mode])], tuple(c["ornament"]["pos"]))
        return to565(img)

    def preview(self, scale=4):
        shots = [("fr", "10:08", 1, 22, 12, 20), ("en", "23:59", 2, 30, 9, 59),
                 ("fr", "14:26", 0, 1, 2, 41), ("fr", "--:--", 0, 1, 1, 0)]
        pad = 12
        out = Image.new("RGB", (pad + len(shots) * (W * scale + pad), pad + 2 * (H * scale + pad)), (70, 70, 74))
        for r, mode in enumerate(MODES):
            for k, s in enumerate(shots):
                im = self.draw(mode, *s, orn=k).resize((W * scale, H * scale), Image.Resampling.NEAREST)
                out.paste(im, (pad + k * (W * scale + pad), pad + r * (H * scale + pad)))
        return out


def main(style):
    k = Clock(style)
    os.makedirs("out", exist_ok=True)
    path = os.path.join("out", style + "_clock_preview.png")
    k.preview().save(path)
    for e in k.errors:
        print("ERROR ", e)
    print("%s: %s, %d bytes of %d, %s" % (style, "OK" if not k.errors else "%d error(s)" % len(k.errors),
                                          k.size, BUDGET, path))
    return 1 if k.errors else 0


if __name__ == "__main__":
    sys.exit(max(main(s) for s in sys.argv[1:]))
