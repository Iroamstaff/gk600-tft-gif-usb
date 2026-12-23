"""Turn a style into a theme folder for the panel: panneau/themes/<id>/

    atlas_fr.png / atlas_en.png   every screen resource, stacked (icons keep their transparency)
    map.json                      where each one goes in the flash, and what it sits on
    home.png                      the home picture, 160 x 65
    screen.gif, boot.gif          the screen GIF and the boot animation
    preview_fr.png / preview_en.png   home screen | a menu | a gauge, as the keyboard draws them
    theme.json                    name, description, files
"""
import importlib
import json
import os
import shutil
import sys

from PIL import Image

from build import render_all, compose
from resources import RES, POSITIONS
from simulate import home as sim_home

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(HERE, "out")

META = {
    "studio": {
        "name": {"fr": "Studio", "en": "Studio"},
        "description": {
            "fr": "Design industriel mat : carbone, blanc pur, orange signal et onde audio.",
            "en": "Matte industrial design: carbon, crisp white, signal orange and sound wave.",
        },
        "gif": os.path.join(OUT, "studio_screen.gif"),
        "boot": os.path.join(OUT, "studio_boot.gif"),
    },
    "atome": {
        "name": {"fr": "Atome", "en": "Atomic"},
        "description": {
            "fr": "Tube cathodique rétro années 50 monochrome vert : atome, cadrans et radar.",
            "en": "1950s monochrome green phosphor CRT: atom orbits, needle dials and radar.",
        },
        "gif": os.path.join(OUT, "atome_screen.gif"),
        "boot": os.path.join(OUT, "atome_boot.gif"),
    },
    "sakura": {
        "name": {"fr": "Sakura", "en": "Sakura"},
        "description": {
            "fr": "Encre sumi sur papier crème, lavis de montagne, cerisier et or fin.",
            "en": "Sumi ink on cream washi paper, ink-wash mountain, cherry blossoms and gold.",
        },
        "gif": os.path.join(OUT, "sakura_screen.gif"),
        "boot": os.path.join(OUT, "sakura_boot.gif"),
    },
    "terminal": {
        "name": {"fr": "Terminal", "en": "Terminal"},
        "description": {
            "fr": "Écran à phosphore vert, cadres ASCII, autotest BIOS et pluie hexadécimale.",
            "en": "Green phosphor CRT, ASCII frames, BIOS self-test and hexadecimal rain.",
        },
        "gif": os.path.join(OUT, "terminal_screen.gif"),
        "boot": os.path.join(OUT, "terminal_boot.gif"),
    },
    "neon": {
        "name": {"fr": "Néon", "en": "Neon"},
        "description": {"fr": "Synthwave : soleil couchant, grille rose et lignes lumineuses cyan.",
                        "en": "Synthwave: a setting sun, a pink grid and glowing cyan lines."},
        "gif": os.path.join(REPO, "exemples", "gk600-demo.gif"),
        "boot": os.path.join(OUT, "neon_boot.gif"),
    },
    "grimoire": {
        "name": {"fr": "Grimoire", "en": "Grimoire"},
        "description": {"fr": "Nuit de conte : lune, aurore, tour de mage et fleurs lumineuses, or fin.",
                        "en": "A fairy-tale night: moon, aurora, a mage's tower and glowing flowers, fine gold."},
        "gif": os.path.join(OUT, "grimoire_screen.gif"),
        "boot": os.path.join(OUT, "grimoire_boot.gif"),
    },
}


def unbaked(st, lang):
    """Every resource as drawn, before it is put on its background."""
    baked = render_all(st, lang)                      # screens, crops, home background
    out = []
    for addr, (w, h), key, p in RES:
        bake_on, pos = None, None
        if key == "battery":
            img, bake_on, pos = st.battery(p["level"]), "scene", POSITIONS["battery"]
        elif key == "connection":
            img, bake_on, pos = st.connection(p["active"], p["bt"]), "home_bg", POSITIONS["connection"]
        elif key == "indicator":
            pos = POSITIONS["os"] if p["kind"] in ("WIN", "MAC") else POSITIONS[p["kind"]]
            img, bake_on = st.indicator(p["kind"], p["on"]), "home_bg"
        elif key == "home_picture":
            continue                                  # home.png, or the user's own picture
        else:
            img = baked[addr].convert("RGBA")
        assert img.size == (w, h), (hex(addr), key)
        out.append((addr, img, bake_on, pos, key))
    return out


def write_clocks(style, dest):
    """<style>_clock.py -> clock_fr.dat / clock_en.dat (gk600_clock.py). A style without one has no clock."""
    if not os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), style + "_clock.py")):
        return {}
    sys.path.insert(0, os.path.join(REPO, "panneau"))
    import clock_check as cc
    import gk600_clock as gc
    k = cc.Clock(style)
    if k.errors:
        raise SystemExit("%s clock: %s" % (style, k.errors))
    for lang in ("fr", "en"):
        art = {}
        for m in cc.MODES:
            w = k.word[m, lang]
            art[m] = {"bg": k.bg[m], "digits": [k.glyph[m][c] for c in "0123456789-"],
                      "colon": [k.colon[m][True], k.colon[m][False]], "bar": [k.sec[m][False], k.sec[m][True]],
                      "words": [w[x] for x in cc.DAYS[lang] + cc.NUMBERS[lang] + cc.MONTHS[lang]] + [k.msg[m, lang]],
                      "orn": k.orn.get(m) or []}
        with open(os.path.join(dest, "clock_%s.dat" % lang), "wb") as f:
            f.write(gc.pack(k.c, art, lang))
    return {"clock": {"fr": "clock_fr.dat", "en": "clock_en.dat"}}


def main(style, root=None):
    st = importlib.import_module(style)
    dest = os.path.join(root or os.path.join(REPO, "panneau", "themes"), style)
    os.makedirs(dest, exist_ok=True)
    entries = None
    for lang in ("fr", "en"):
        items = unbaked(st, lang)
        height = sum(img.height for _, img, _, _, _ in items)
        atlas = Image.new("RGBA", (160, height), (0, 0, 0, 0))
        y, rows = 0, []
        for addr, img, bake_on, pos, key in items:
            atlas.paste(img, (0, y))
            rows.append({"addr": "0x%06X" % addr, "w": img.width, "h": img.height, "y": y,
                         "on": bake_on, "pos": list(pos) if pos else None, "what": key})
            y += img.height
        atlas.save(os.path.join(dest, "atlas_%s.png" % lang), optimize=True)
        if entries is None:
            entries = rows
        assert rows == entries                         # same layout in both languages
    with open(os.path.join(dest, "map.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "home_picture": {"addr": "0x17A1CE", "w": 160, "h": 65},
                   "resources": entries}, f, indent=1)
    st.home_picture().convert("RGB").save(os.path.join(dest, "home.png"))
    meta = META[style]
    shutil.copyfile(meta["gif"], os.path.join(dest, "screen.gif"))
    shutil.copyfile(meta["boot"], os.path.join(dest, "boot.gif"))
    # preview, drawn from the composed flash image the way the firmware blits it
    for lang in ("fr", "en"):
        imgs = render_all(st, lang)
        home = sim_home(compose(imgs))
        eff, gauge = imgs[0x10FBC6].convert("RGB"), imgs[0x0271E6].convert("RGB")
        prev = Image.new("RGB", (160 * 3 + 8, 96), (0, 0, 0))
        for k, im in enumerate((home, eff, gauge)):
            prev.paste(im, (k * 164, 0))
        prev.save(os.path.join(dest, "preview_%s.png" % lang))
    clock = write_clocks(style, dest)
    theme = {"format": 1, "id": style, "name": meta["name"], "description": meta["description"],
             "atlas": {"fr": "atlas_fr.png", "en": "atlas_en.png"}, "map": "map.json",
             "home_picture": "home.png", "gif": "screen.gif", "boot": "boot.gif", **clock,
             "preview": {"fr": "preview_fr.png", "en": "preview_en.png"}}
    for k in ("author", "version"):                    # optional, shown for shared themes
        if k in meta:
            theme[k] = meta[k]
    with open(os.path.join(dest, "theme.json"), "w", encoding="utf-8") as f:
        json.dump(theme, f, indent=1, ensure_ascii=False)
    print(style, "->", dest, sorted(os.listdir(dest)))


if __name__ == "__main__":
    args = sys.argv[1:]
    root = None
    if "--dest" in args:                             # another folder than panneau/themes
        k = args.index("--dest")
        root, args = args[k + 1], args[:k] + args[k + 2:]
    for s in args or ("neon", "grimoire", "terminal", "sakura", "atome", "studio"):
        main(s, root)
