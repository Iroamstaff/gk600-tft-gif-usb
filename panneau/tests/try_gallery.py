#!/usr/bin/env python3
"""
try_gallery.py - to try the community's gallery by hand, with the real panel and a real keyboard, before anything is published.

The panel reads the gallery on the main branch of the project. Here it reads one on this PC instead, and nothing else changes: the
panel is the real one, its log and its folder of files too. What is installed stays on this PC like anything else that comes from
the gallery, until it is removed from the page.

With --real, it is the gallery of this repository, community-themes/ as it is on this PC: what everybody will see once it is on the
main branch. It is only read.

Without it, a trial one: it is made in a temporary folder by the maintainer's own tool (community-themes/add_theme.py), with
pictures drawn below. In it: two GIFs, two boot animations and a theme that can be installed; two GIFs that must be refused (one is
not the file that was announced, the other one is not 160 x 96); three entries of types to come, that must not show.

Usage:  Essai-galerie.bat [--real] on Windows, once GK600-Panel.bat was started one time; or  python try_gallery.py [--real]
"""

import argparse
import importlib.util
import io
import json
import math
import os
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
SHELF = os.path.normpath(os.path.join(PANEL, "..", "community-themes"))
sys.path.insert(0, PANEL)
import gk600_panel as P  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

PAGE = "#editor/screen/theme/shared"
NIGHT = (9, 11, 26)


# ---------------------------------------------------------------- the pictures, drawn for this trial
def film(path, frames, draw, ms, size=(160, 96)):
    ims = []
    for i in range(frames):
        im = Image.new("RGB", size, NIGHT)
        draw(ImageDraw.Draw(im), i, i / max(1, frames - 1))
        ims.append(im)
    ims[0].save(path, "GIF", save_all=True, append_images=ims[1:], duration=ms, loop=0)
    return path


def rain(d, i, part):
    for x in range(0, 168, 8):
        y = (x * 37 + i * 8) % 120 - 12
        d.line([x, y, x - 3, y + 11], fill=(90, 200, 255) if x % 16 else (255, 90, 200))
    for x, top, width in ((14, 58, 22), (44, 44, 18), (70, 62, 26), (104, 38, 20), (130, 54, 24)):
        d.rectangle([x, top, x + width, 84], fill=(30, 26, 60))
        d.rectangle([x + 5, top + 6, x + 8, top + 9], fill=(255, 210, 120) if (x + i // 6) % 3 else (60, 52, 96))
    d.rectangle([0, 84, 160, 96], fill=(20, 16, 40))


def orbit(d, i, part):
    d.ellipse([68, 36, 92, 60], fill=(255, 150, 60))
    d.ellipse([20, 22, 140, 74], outline=(50, 56, 92))
    for k in range(10):
        a = 2 * math.pi * (i - k) / 36
        x, y, r, glow = 80 + 60 * math.cos(a), 48 + 26 * math.sin(a), 5 - k // 2, 255 - 22 * k
        d.ellipse([x - r, y - r, x + r, y + r], fill=(glow // 3, glow * 3 // 4, glow))


def ready(d, i, part):
    r = min(i, 30)
    d.ellipse([80 - r, 48 - r, 80 + r, 48 + r], outline=(255, min(255, 90 + 4 * i), 60), width=3)
    if i > 28:
        d.line([66, 48, 76, 58, 96, 38], fill=(255, 230, 160), width=4)


def dawn(d, i, part):
    for y in range(0, 72, 4):
        warm = part * y / 72
        d.rectangle([0, y, 160, y + 3], fill=(int(9 + 220 * warm), int(11 + 110 * warm), int(26 + 60 * part)))
    top = 78 - 44 * part
    d.ellipse([62, top, 98, top + 36], fill=(255, int(150 + 80 * part), 90))
    d.rectangle([0, 72, 160, 96], fill=(14, 20, 38))
    for y in range(76, 96, 5):
        half = 2 + 26 * part * (1 - (y - 76) / 40)
        d.line([80 - half, y, 80 + half, y], fill=(200, 130, 90))


# ---------------------------------------------------------------- the gallery
def make(folder):
    """A gallery in this folder, as the maintainer would make it."""
    spec = importlib.util.spec_from_file_location("add_theme", os.path.join(SHELF, "add_theme.py"))
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    tool.HERE, tool.INDEX = folder, os.path.join(folder, "index.json")
    tool.save_index({"format": 1, "items": []})

    def clip(kind, eid, name, fr, about, about_fr, path):
        with open(path, "rb") as f:
            tool.add_clip(kind, f.read(), eid, name, fr, about, about_fr, "Panneau GK600", "1")
        os.remove(path)
    made = os.path.join(folder, "made.gif")
    clip("gif", "essai-pluie", "Neon rain", "Pluie néon", "Rain over a sleeping city.", "La pluie sur une ville endormie.", film(made, 30, rain, 60))
    clip("gif", "essai-orbite", "Orbit", "Orbite", "One lap, again and again.", "Un tour, encore et encore.", film(made, 36, orbit, 50))
    clip("boot", "essai-pret", "Ready", "Prêt", "A ring that lights up, then a tick.", "Un anneau qui s’allume, puis une coche.", film(made, 40, ready, 60))
    clip("boot", "essai-aube", "Dawn", "Aube", "The sun comes up over the sea.", "Le soleil se lève sur la mer.", film(made, 45, dawn, 80))
    z = zipfile.ZipFile(io.BytesIO(P.sharing.pack(P.themes.find("studio", P.THEMES))))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as o:
        for n in z.namelist():
            o.writestr(n, z.read(n) if n != "theme.json" else json.dumps(dict(
                json.loads(z.read(n)), id="essai-studio", name={"fr": "Studio, copie d’essai", "en": "Studio, trial copy"}, author={"name": "Panneau GK600"}, version="1")))
    tool.add_theme(b.getvalue())
    clip("gif", "essai-modifie", "To be refused: altered file", "À refuser : fichier modifié", "It is not the one that was announced.", "Ce n’est pas celui qui a été annoncé.", film(made, 10, orbit, 60))
    with open(os.path.join(folder, "essai-modifie", "essai-modifie.gif"), "ab") as f:
        f.write(b"x")
    clip("gif", "essai-taille", "To be refused: 320 x 96", "À refuser : 320 × 96", "It is not the size of the screen.", "Ce n’est pas la taille de l’écran.", film(made, 10, orbit, 60))
    wide = os.path.join(folder, "essai-taille", "essai-taille.gif")
    film(wide, 4, orbit, 60, (320, 96))
    index = tool.load_index()
    with open(wide, "rb") as f:                            # announced as it is: only the checks can tell
        data = f.read()
    next(e for e in index["items"] if e["id"] == "essai-taille").update(size=len(data), sha256=P.sharing.sha256(data))
    index["items"] += [{"id": "essai-accueil", "type": "home", "name": {"fr": "Ne doit pas s’afficher"}}, {"id": "essai-profil", "type": "profile", "name": {"fr": "Ne doit pas s’afficher"}},
                       {"id": "essai-sans-type", "name": {"fr": "Ne doit pas s’afficher"}}]
    tool.save_index(index)


def reads(folder):
    """What the panel asks GitHub for is read in this folder instead."""
    def fetch(url, limit):
        if not url.startswith(P.COMMUNITY_BASE):
            raise ValueError("refused address")
        with open(os.path.join(folder, *url[len(P.COMMUNITY_BASE):].split("/")), "rb") as f:
            data = f.read(limit + 1)
        if len(data) > limit:
            raise ValueError("file too large")
        return data
    return fetch


def main():
    p = argparse.ArgumentParser(description="The panel, with a gallery that is on this PC instead of the one on GitHub.")
    p.add_argument("--real", action="store_true", help="the gallery of this repository (community-themes/) instead of a trial one")
    real = p.parse_args().real
    if P.already_running(P.PORT):
        print("Le panneau est déjà ouvert : ferme sa fenêtre, puis relance cet essai.\nThe panel is already open: close its window, then start this trial again.")
        return 1
    trial = None if real else tempfile.mkdtemp(prefix="gk600_try_gallery_")
    try:
        if real:
            print("Galerie de ce dépôt (community-themes), lue sur ce PC : rien n'est lu ni publié sur GitHub.\nThe gallery of this repository (community-themes), read on this PC: nothing is read from GitHub, nothing is published.\n", flush=True)
        else:
            print("Galerie d'essai, fabriquée sur ce PC : rien n'est lu ni publié sur GitHub.\nTrial gallery, made on this PC: nothing is read from GitHub, nothing is published.\n", flush=True)
            make(trial)
        open_page, start = P.open_page, P.Panel.start

        def started(panel):
            panel.log("gallery: %s, not the one on GitHub" % ("the one of this repository, read on this PC (try_gallery.py --real)" if real else "a trial one, made on this PC (try_gallery.py)"))
            start(panel)
        P.fetch_url, P.Panel.start, P.open_page = reads(trial or SHELF), started, lambda url: open_page(url + PAGE)
        return P.main()
    finally:
        if trial:                                          # never the repository's own folder
            shutil.rmtree(trial, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
