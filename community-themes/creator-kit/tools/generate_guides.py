#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Recreate the transparent 1:1 guides. Python 3.10+ and Pillow, no external fonts."""
from pathlib import Path
import argparse
import hashlib
import json
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
MAP = (ROOT / "starter/map.json").read_bytes().replace(b"\r\n", b"\n")      # git may give it the ends of line of Windows
EXPECTED = "4bd66e42836b96812845e760588d20e79258730f82cbb833a46ae7e34109669e"
if hashlib.sha256(MAP).hexdigest() != EXPECTED:
    raise ValueError("Restore the original map.json / Rétablissez le fichier map.json d’origine")
ROWS = json.loads(MAP)["resources"]
ZONES = json.loads((ROOT / "reference/zones.json").read_text(encoding="utf-8"))
CLEAR = (0, 0, 0, 0)
SAFE, MASK = (48, 233, 191, 224), (116, 135, 165, 109)
LOW, SYSTEM = (178, 113, 255, 216), (67, 144, 255, 142)
PAD, MARK = (255, 176, 54, 152), (255, 67, 96, 238)
BATTERY, BUTTON = (255, 67, 96, 255), (31, 202, 249, 175)
EDGE, WASTE = (240, 246, 254, 211), (45, 54, 73, 203)
DIGITS = ["75557","26227","71747","71717","55711","74717","74757","71111","75757","75717"]


def blank(w=160, h=96):
    return Image.new("RGBA", (w, h), CLEAR)


def rect(x, y, w, h):
    return x, y, x + w - 1, y + h - 1


def number(d, x, y, n):
    for j, char in enumerate(f"{n:02d}"):
        for v, bits in enumerate(DIGITS[int(char)]):
            for u in range(3):
                if int(bits) & (4 >> u):
                    d.point((x + j * 4 + u, y + v), fill=EDGE)


def frame(home=False):
    a = blank(160, 65 if home else 96)
    d = ImageDraw.Draw(a)
    d.rectangle(rect(0, 0, *a.size), fill=MASK)
    d.rectangle((4, 4, 155, 64 if home else 91), fill=CLEAR)
    d.line([(3, 64 if home else 92), (3, 3), (156, 3), (156, 64 if home else 92)], fill=SAFE)
    if not home:
        d.line((3, 92, 156, 92), fill=SAFE)
        d.rectangle(rect(0, 94, 160, 2), fill=LOW)
    return a


def home_guide(composite=False):
    a = frame(not composite)
    d = ImageDraw.Draw(a)
    d.rectangle(rect(128, 7, 31, 19), fill=PAD)
    d.rectangle(rect(131, 10, 25, 13), fill=BATTERY)
    if composite:
        d.rectangle(rect(0, 65, 160, 29), fill=SYSTEM)
        positions = {tuple(r["pos"] + [r["w"], r["h"]]) for r in ROWS if r["on"] == "home_bg"}
        for xywh in sorted(positions):
            d.rectangle(rect(*xywh), outline=EDGE)
    else:
        # Row 64 belongs to the home image. This arrow only points to the strip below.
        d.line((0, 64, 159, 64), fill=SYSTEM)
        d.rectangle((68, 56, 91, 63), fill=(31, 96, 193, 205))
        d.line((72, 57, 72, 61), fill=EDGE)
        d.line([(70, 60), (72, 62), (74, 60)], fill=EDGE)
        number(d, 78, 57, 31)
    return a


def marked(kind):
    a = frame()
    d = ImageDraw.Draw(a)
    for x, y, w, h in ZONES["bars"].get(kind, []):
        d.rectangle(rect(x, y - 2, w, 2), fill=PAD)
        d.rectangle(rect(x, y, w, h), fill=MARK)
    if kind == "volume":
        for box in ZONES["volume"].values():
            d.rectangle(rect(*box), fill=BUTTON)
    if kind == "clock":
        for box in ZONES["clock"]:
            d.rectangle(rect(*box), fill=BUTTON)
    return a


def gauges():
    layer = blank()
    d = ImageDraw.Draw(layer)
    d.rectangle((0,0,159,39),fill=(255,133,70,53))
    d.line((0,39,159,39),fill=(255,133,70,224))
    d.rectangle((4,42,155,91),outline=(89,255,190,183))
    d.rectangle((0,94,159,95),fill=(255,55,80,156))
    return layer


def atlas():
    a = blank(160, max(r["y"] + r["h"] for r in ROWS))
    d = ImageDraw.Draw(a)
    for i, row in enumerate(ROWS):
        y, w, h = row["y"], row["w"], row["h"]
        if w < 160:
            d.rectangle(rect(w, y, 160 - w, h), fill=WASTE)
        if h == 1:
            d.line((0, y, w - 1, y), fill=PAD if i == 26 else SAFE)
            continue
        if h == 96:
            key = "config_one" if i == 60 else row["what"]
            a.paste(home_guide(True) if i == 0 else gauges() if key == "gauge" else marked(key), (0, y))
        d.line((0, y, w - 1, y), fill=SAFE if i % 2 == 0 else EDGE)
        x = w + 4 if w < 140 else 5
        d.rectangle(rect(x - 1, y + 1, 9, 7), fill=(23, 31, 44, 196))
        number(d, x, y + 2, i)
        if i == 25:
            number(d, 132, y + 12, 26)
            number(d, 146, y + 12, 27)
    return a


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "menus").mkdir()
    frame().save(folder / "guide_full_160x96.png")
    home_guide().save(folder / "guide_home_160x65.png")
    home_guide(True).save(folder / "guide_composition_160x96.png")
    gauges().save(folder / "guide_jauges_160x96.png")
    atlas().save(folder / "guide_atlas_zones.png")
    marked("clock").save(folder / "guide_clock_160x96.png")
    preview = blank(488, 96)
    for x in (0, 164, 328):
        preview.paste(frame() if x else home_guide(True), (x, 0))
    for x in (160, 324):
        preview.paste(WASTE, (x, 0, x + 4, 96))
    preview.save(folder / "guide_preview_488x96.png")
    for kind in [*ZONES["bars"], "volume"]:
        marked(kind).save(folder / "menus" / (kind + ".png"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path, help="New folder / Nouveau dossier")
    generate(cli.parse_args().out)
