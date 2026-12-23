#!/usr/bin/env python3
"""
gk600_clock.py - EXPERIMENTAL - the standby clock of a screen theme: format, builder, reference renderer,
and the 04 CB command of the clock firmware (a modified V1.17: no official firmware draws a clock).

The resource sits in the keyboard's screen flash at 0x187000, between the home picture and the
start-up animation, and is written with the rest of a theme. The clock firmware reads it; the
renderer below does the same integer arithmetic, so its pictures are what the screen shows.

Layout (little endian):
  header, 96 bytes
     0 "GK6C"    4 u16 version    6 u16 header size    8 u32 total size (trailer included)
    12 u32 sum of the bytes from 96 to the trailer (checked by the PC tools, not by the keyboard)
    16 u16 seconds without a key before the clock     18 u16 seconds before the USB screen turns off (0 = never)
    20 u8 night starts (hour)  21 u8 night ends (24 / 24 = never)  22 u8 wireless: seconds before the
       keyboard sleeps when the clock comes up        23 u8 language (0 fr, 1 en)
    24 u8 x4 digit x    28 digit y, w, h    31 colon x, y, w, h    35 date cx, y, h, gap
    39 seconds bar x, y, w, h    43 ornament x, y, w, h, frames (0 = none), step (x10 ms)    49 u8 0
    50 u16 0
    52 u32 x7 day:   background, palettes, digits, colon, words, bar, ornament (offsets)
    80 u16 word count (51)       82 u8 x12 0           94 u16 sum of the bytes 0..93
  "night" table: 28 bytes right after the header, same 7 offsets
  day background: 160 x 96 RGB565      night background: 16 x RGB565, then 4 bits per pixel
  palettes: 5 groups (digits, colon, words, bar, ornament) x 16 entries (u16 RGB565, u8 alpha 0..15, 0)
  sprites: 4 bits per pixel, first pixel in the high half, rows padded to a byte
  words: 51 widths, 1 byte of padding, then the sprites (7 days, 31 numbers, 12 months, "not set")
  trailer: "C6KG"
"""
import datetime
import struct

BASE, ROOM = 0x187000, 0x19000
MAGIC, TRAILER, VERSION, HEAD = b"GK6C", b"C6KG", 1, 96
W, H = 160, 96
WORDS = 51
GROUPS = ("digits", "colon", "words", "bar", "orn")
DEFAULTS = {"idle_s": 60, "off_s": 1800, "night_on": 22, "night_off": 7, "lead_s": 15}


def rgb565(p):
    return ((p[0] >> 3) << 11) | ((p[1] >> 2) << 5) | (p[2] >> 3)


def blend(fg, bg, a):
    """RGB565 over RGB565, alpha 0..15: the firmware's packed arithmetic."""
    k = (a + (1 if a > 7 else 0)) * 2                      # 0..32
    m = 0x07E0F81F
    f, b = (fg | fg << 16) & m, (bg | bg << 16) & m
    r = ((((f - b) * k) & 0xFFFFFFFF) >> 5) + b & m
    return (r | r >> 16) & 0xFFFF


def _nibbles(rows):
    out = bytearray()
    for row in rows:
        row = list(row) + [0] * (len(row) & 1)
        out += bytes(row[i] << 4 | row[i + 1] for i in range(0, len(row), 2))
    return bytes(out)


def _group(images):
    """RGBA images sharing at most 16 colours -> (palette bytes, [sprite bytes])."""
    table, sprites = {(0, 0, 0, 0): 0}, []
    for im in images:
        raw, w = im.tobytes(), im.width
        px = []
        for i in range(0, len(raw), 4):
            p = tuple(raw[i:i + 4])
            if p[3] == 0:
                p = (0, 0, 0, 0)
            px.append(table.setdefault(p, len(table)))
        sprites.append(_nibbles(px[i:i + w] for i in range(0, len(px), w)))
    if len(table) > 16:
        raise ValueError("%d colours in one group, 16 at most" % len(table))
    pal = b"".join(struct.pack("<HBB", rgb565(p), round(p[3] / 17), 0) for p in table)
    return pal.ljust(64, b"\0"), sprites


def check_options(o):
    if not (5 <= o["idle_s"] <= 3600 and (o["off_s"] == 0 or o["idle_s"] < o["off_s"] <= 0xFFFF)
            and 0 <= o["night_on"] <= 24 and 0 <= o["night_off"] <= 24 and 5 <= o["lead_s"] <= 60):
        raise ValueError("invalid clock settings: %r" % (o,))
    return o


def with_options(blob, **options):
    """The same clock with other delays and night hours (night_on == night_off: never dark)."""
    c = Clock(blob)
    o = check_options(dict({k: getattr(c, k) for k in DEFAULTS}, **options))
    b = bytearray(c.b)
    struct.pack_into("<HH3B", b, 16, o["idle_s"], o["off_s"], o["night_on"], o["night_off"], o["lead_s"])
    struct.pack_into("<H", b, 94, sum(b[:94]) & 0xFFFF)
    return bytes(b)


# ---------------------------------------------------------------- the keyboard (04 CB, clock firmware only)
OP = 0xCB
STATE, SHOW, HIDE = 0, 1, 2
MODES = {"auto": 0, "day": 1, "night": 2}


def ask(t, action=STATE, mode="auto"):
    """One 04 CB exchange. None when the firmware has no clock, or refuses."""
    p = bytearray(64)
    p[0], p[1], p[4], p[5] = 0x04, OP, action, MODES[mode]
    t.set_feature(bytes(p))
    t.sleep(0.05)
    r = bytes(t.get_feature())
    if len(r) < 27 or r[0] != 0x04 or r[1] != OP or r[3] != 0x01 or r[4] != VERSION:
        return None
    s = {"resource": bool(r[5] & 1), "shown": bool(r[5] & 2), "screen_off": bool(r[5] & 4), "usb": bool(r[5] & 8),
         "chip": bool(r[5] & 16), "time": None}
    if r[6]:
        try:
            s["time"] = datetime.datetime(2000 + r[8], r[9], r[10], r[11], r[12], r[13])
        except ValueError:
            pass
    if s["resource"]:
        s.update(zip(("idle_s", "off_s", "night_on", "night_off", "lead_s"), struct.unpack_from("<HH3B", r, 20)))
    return s


def pack(layout, art, lang="fr", **options):
    """layout: the theme's CLOCK dict. art[mode]: bg (RGB), digits (11), colon (lit, dark), words (51),
    bar (empty, full), orn (frames), every sprite RGBA and already reduced to 15 colours + clear."""
    o = check_options(dict(DEFAULTS, **options))
    d, orn = layout["date"], layout.get("ornament")
    ox = tuple(orn["pos"]) + tuple(orn["size"]) + (orn["frames"], orn["ms"] // 10) if orn else (0,) * 6
    body, tables = bytearray(28), {}

    def add(b):
        at = HEAD + len(body)
        body.extend(b)
        body.extend(b"\0" * (-len(body) % 4))
        return at
    for mode in ("day", "night"):
        a = art[mode]
        raw = a["bg"].convert("RGB").tobytes()
        px = [rgb565(raw[i:i + 3]) for i in range(0, len(raw), 3)]
        if mode == "day":
            t = [add(struct.pack("<%dH" % len(px), *px))]
        else:
            cols = sorted(set(px))
            if len(cols) > 16:
                raise ValueError("night background: %d colours" % len(cols))
            t = [add(struct.pack("<16H", *(cols + [0] * (16 - len(cols))))
                     + _nibbles([cols.index(v) for v in px[i:i + W]] for i in range(0, len(px), W)))]
        packed = {g: _group(a[g]) for g in GROUPS if a[g]}
        t.append(add(b"".join(packed[g][0] if g in packed else bytes(64) for g in GROUPS)))
        for g in GROUPS:
            if g not in packed:
                t.append(0)
            elif g == "words":
                if len(a[g]) != WORDS:
                    raise ValueError("%d words" % len(a[g]))
                t.append(add(bytes(im.width for im in a[g]) + b"\0" + b"".join(packed[g][1])))
            else:
                t.append(add(b"".join(packed[g][1])))
        tables[mode] = t
    body[0:28] = struct.pack("<7I", *tables["night"])
    xs = [p[0] for p in layout["digits"]]
    head = MAGIC + struct.pack("<HHII", VERSION, HEAD, HEAD + len(body) + 4, sum(body) & 0xFFFFFFFF)
    head += struct.pack("<HH4B", o["idle_s"], o["off_s"], o["night_on"], o["night_off"], o["lead_s"], lang == "en")
    head += bytes(xs) + bytes((layout["digits"][0][1],) + tuple(layout["digit_size"]))
    head += bytes(tuple(layout["colon"]) + tuple(layout["colon_size"]))
    head += bytes((d["cx"], d["y"], d["h"], d["gap"])) + bytes(layout["seconds"]) + bytes(ox) + b"\0\0\0"
    head += struct.pack("<7IH", *tables["day"], WORDS) + bytes(12)
    assert len(head) == 94, len(head)
    blob = head + struct.pack("<H", sum(head) & 0xFFFF) + bytes(body) + TRAILER
    if len(blob) > ROOM:
        raise ValueError("clock: %d bytes, %d at most" % (len(blob), ROOM))
    return blob


def verify(blob):
    """A clock made by someone else (a shared theme): every picture must lie inside the file and on the
    screen, whatever the time and the date. Raises ValueError. The clock firmware makes its own checks."""
    c = Clock(blob)                                        # header, sizes, sums
    limit = len(c.b) - len(TRAILER)

    def on_screen(what, x, y, w, h):
        if not w or not h or x + w > W or y + h > H:
            raise ValueError("clock: %s outside the screen" % what)

    def area(w, h, n=1):
        return n * ((w + 1) // 2) * h
    for x in c.dx:
        on_screen("digits", x, c.dy, c.dw, c.dh)
    on_screen("colon", *c.colon)
    on_screen("seconds bar", *c.bar)
    cx, dy, dh, gap = c.date
    on_screen("date", 0, dy, 1, dh)
    ox, oy, ow, oh, frames, _ = c.orn
    if frames:
        on_screen("ornament", ox, oy, ow, oh)
    for night in (False, True):
        bg, pal, digits, colon, words, bar, orn = c.t[night]
        if words + WORDS + 1 > limit:
            raise ValueError("clock: a picture lies outside the file")
        ww = c.b[words:words + WORDS]
        spans = [(bg, 32 + W * H // 2 if night else 2 * W * H), (pal, 64 * len(GROUPS)), (digits, area(c.dw, c.dh, 11)),
                 (colon, area(c.colon[2], c.colon[3], 2)), (words, WORDS + 1 + sum(area(w, dh) for w in ww)),
                 (bar, area(c.bar[2], c.bar[3], 2))] + ([(orn, area(ow, oh, frames))] if frames else [])
        if any(at < HEAD or at + size > limit for at, size in spans):
            raise ValueError("clock: a picture lies outside the file")
        if any(a > 15 for a in c.b[pal + 2:pal + 64 * len(GROUPS):4]):
            raise ValueError("clock: bad palette")
        for total in (max(ww[:7]) + max(ww[7:38]) + max(ww[38:50]) + 2 * gap, ww[50]):
            left = (2 * cx - total) // 2
            if left < 0 or left + total > W:
                raise ValueError("clock: date outside the screen")
    return c


class Clock:
    """Reads a resource and draws it like the keyboard does."""

    def __init__(self, blob):
        if len(blob) < HEAD + 32 or blob[:4] != MAGIC:
            raise ValueError("not a clock resource")
        ver, size, total, crc = struct.unpack_from("<HHII", blob, 4)
        if (ver, size) != (VERSION, HEAD) or not HEAD + 32 <= total <= min(len(blob), ROOM):
            raise ValueError("clock resource: unknown version or size")
        if struct.unpack_from("<H", blob, 94)[0] != sum(blob[:94]) & 0xFFFF or blob[total - 4:total] != TRAILER \
                or sum(blob[HEAD:total - 4]) & 0xFFFFFFFF != crc:
            raise ValueError("clock resource: damaged")
        self.b = blob[:total]
        self.idle_s, self.off_s, self.night_on, self.night_off, self.lead_s, self.lang = struct.unpack_from("<HH4B", blob, 16)
        self.dx, (self.dy, self.dw, self.dh) = blob[24:28], blob[28:31]
        self.colon, self.date, self.bar, self.orn = blob[31:35], blob[35:39], blob[39:43], blob[43:49]
        self.t = {False: struct.unpack_from("<7I", blob, 52), True: struct.unpack_from("<7I", blob, HEAD)}

    def is_night(self, hour):
        a, b = self.night_on, self.night_off
        return (a <= hour or hour < b) if a > b else a <= hour < b

    def background(self, night):
        at = self.t[night][0]
        if not night:
            return list(struct.unpack_from("<%dH" % (W * H), self.b, at))
        pal = struct.unpack_from("<16H", self.b, at)
        return [pal[v] for c in self.b[at + 32:at + 32 + W * H // 2] for v in (c >> 4, c & 15)]

    def _sprite(self, fb, night, group, at, x, y, w, h, x0=0, x1=None):
        pal = self.t[night][1] + 64 * group
        bg, stride = self._bg, (w + 1) // 2
        for r in range(h):
            for c in range(x0, w if x1 is None else x1):
                v = self.b[at + r * stride + c // 2]
                fg, a, _ = struct.unpack_from("<HBB", self.b, pal + 4 * (v & 15 if c & 1 else v >> 4))
                i = (y + r) * W + x + c
                fb[i] = blend(fg, bg[i], a)

    def draw(self, when=None, frame=0, night=None, colon=None):
        """160 x 96 RGB565 values. when: a datetime, or None = the time is not set."""
        night = self.is_night(when.hour) if night is None and when else bool(night)
        t = self.t[night]
        fb = self.background(night)
        self._bg = list(fb)
        st = (self.dw + 1) // 2 * self.dh
        dg = [when.hour // 10, when.hour % 10, when.minute // 10, when.minute % 10] if when else [10] * 4
        for x, v in zip(self.dx, dg):
            self._sprite(fb, night, 0, t[2] + v * st, x, self.dy, self.dw, self.dh)
        sec = when.second if when else 0
        x, y, w, h = self.colon
        lit = sec % 2 == 0 if colon is None else colon
        self._sprite(fb, night, 1, t[3] + (0 if lit else (w + 1) // 2 * h), x, y, w, h)
        cx, y, h, gap = self.date
        ww = self.b[t[4]:t[4] + WORDS]
        words = [when.weekday(), 6 + when.day, 37 + when.month] if when else [50]
        x = (2 * cx - sum(ww[i] for i in words) - gap * (len(words) - 1)) // 2
        for i in words:
            at = t[4] + WORDS + 1 + sum((v + 1) // 2 * h for v in ww[:i])
            self._sprite(fb, night, 2, at, x, y, ww[i], h)
            x += ww[i] + gap
        x, y, w, h = self.bar
        st, done = (w + 1) // 2 * h, (2 * w * sec + 59) // 118
        self._sprite(fb, night, 3, t[5], x, y, w, h, done, w)
        self._sprite(fb, night, 3, t[5] + st, x, y, w, h, 0, done)
        x, y, w, h, n, _ = self.orn
        if n:
            self._sprite(fb, night, 4, t[6] + frame % n * ((w + 1) // 2 * h), x, y, w, h)
        return fb

    def image(self, *a, **k):
        from PIL import Image
        out = bytearray()
        for v in self.draw(*a, **k):
            r, g, b = v >> 11, v >> 5 & 63, v & 31
            out += bytes((r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2))
        return Image.frombytes("RGB", (W, H), bytes(out))
