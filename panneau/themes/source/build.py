"""Render every screen resource of a style and compose the [0, 0x1A0000) flash image.

    python3 build.py neon fr        -> out/neon_fr.bin, out/neon_fr_sheet.png, out/neon_fr/*.png

The reference dump: GK600_DUMP, or restauration/Forge gk600 tkl wireless.bin (GK600-Panel.bat downloads it).
"""
import importlib
import os
import sys

import numpy as np
from PIL import Image

from draw import sheet
from labels import effect_labels
from resources import RES, POSITIONS, FULL, END, check_layout

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DUMP = os.environ.get("GK600_DUMP") or os.path.join(REPO, "restauration", "Forge gk600 tkl wireless.bin")
OUT = os.path.join(HERE, "out")


def bake(icon, bg, pos):
    """The firmware blits icons opaque: put the background they sit on inside them."""
    x, y = pos
    tile = bg.crop((x, y, x + icon.width, y + icon.height)).convert("RGBA")
    tile.alpha_composite(icon)
    return tile


def render_all(st, lang):
    scene = st.scene()
    home_bg = st.home_background()
    vol_lit = st.volume(True, lang)
    vol_bare = st.volume(True, lang, minus=False, plus=False)
    pairing = {}
    out = {}
    for addr, (w, h), key, p in RES:
        if key == "home_bg":
            img = home_bg
        elif key == "home_picture":
            img = st.home_picture()
        elif key == "battery":
            img = bake(st.battery(p["level"]), scene, POSITIONS["battery"])
        elif key == "connection":
            img = bake(st.connection(p["active"], p["bt"]), home_bg, POSITIONS["connection"])
        elif key == "indicator":
            pos = POSITIONS["os"] if p["kind"] in ("WIN", "MAC") else POSITIONS[p["kind"]]
            img = bake(st.indicator(p["kind"], p["on"]), home_bg, pos)
        elif key == "gauge":
            img = st.gauge(p["kind"], p["pct"])
        elif key == "effects":
            img = st.effects(p["page"], p["titled"], effect_labels(lang), lang=lang)
        elif key == "colours":
            img = st.colours(p["titled"], lang=lang)
        elif key == "connect":
            img = st.connect(p["titled"], lang)
        elif key == "pairing":
            k = (p["mode"], p["waves"])
            if k not in pairing:
                pairing[k] = st.pairing(*k)
            img = pairing[k] if (w, h) == FULL else pairing[k].crop((0, 0, w, h))
        elif key == "check":
            img = st.check(p["ok"])
        elif key == "config":
            img = st.config_page(p["page"], p["titled"], lang)
        elif key == "system":
            img = st.system(p["titled"], lang)
        elif key == "volume":
            img = st.volume(p["titled"], lang)
        elif key == "language":
            img = st.language(p["titled"], lang)
        elif key == "bar":
            img = Image.new("RGB", (w, h), tuple(round(v * 255) for v in st.BAR[:3]))
        elif key == "vol_key":
            src = vol_lit if p["lit"] else vol_bare
            img = src.crop((p["x"], p["y"], p["x"] + w, p["y"] + h))
        else:
            raise KeyError(key)
        assert img.size == (w, h), (hex(addr), key, img.size, (w, h))
        out[addr] = img.convert("RGB")
    return out


def rgb565le(img):
    a = np.asarray(img.convert("RGB"), dtype=np.uint16)
    v = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
    return v.astype("<u2").tobytes()


def compose(images, dump=DUMP):
    buf = bytearray(open(dump, "rb").read()[:END])
    for addr, img in images.items():
        raw = rgb565le(img)
        buf[addr:addr + len(raw)] = raw
    return bytes(buf)


def main(style, lang):
    check_layout()
    st = importlib.import_module(style)
    imgs = render_all(st, lang)
    os.makedirs(os.path.join(OUT, f"{style}_{lang}"), exist_ok=True)
    for addr, img in imgs.items():
        img.save(os.path.join(OUT, f"{style}_{lang}", f"{addr:06X}.png"))
    data = compose(imgs)
    open(os.path.join(OUT, f"{style}_{lang}.bin"), "wb").write(data)
    items = [(imgs[a].convert("RGBA"), f"{a:06X} {k}") for a, (w, h), k, p in RES if w >= 160]
    sheet(items, 6, scale=1, label_h=14).save(os.path.join(OUT, f"{style}_{lang}_sheet.png"))
    print(style, lang, len(imgs), "images,", len(data), "bytes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "fr")
