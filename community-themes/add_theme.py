#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
add_theme.py - adds something to the community gallery, or removes it: a GIF, a boot animation, or a
theme (.gk600theme.zip).

The file goes through exactly the checks the panel makes before installing it. A theme: same map as
the built-in themes, picture sizes, frame counts, file names, sizes. A GIF or a boot animation: a GIF
of 160 x 96, 255 frames and 4 MB at most, then the encoder that makes what the keyboard gets. If it
passes, it is copied unchanged into community-themes/<id>/, with its picture for the list next to it,
and index.json gets its type, name, description, author, version, size and SHA-256: the panel
compares the last two before installing.

An id is used once in the whole gallery, whatever the type: it is the name of a folder.

Usage (from the repository):
  python community-themes/add_theme.py mytheme.gk600theme.zip [--author "Name"] [--version 2]
  python community-themes/add_theme.py rain.gif --type gif --id neon-rain --name "Neon rain"
         [--name-fr "Pluie néon"] [--description "..."] [--description-fr "..."] --author "Name"
  python community-themes/add_theme.py glow.gif --type boot --id glow --name "Glow" --author "Name"
  python community-themes/add_theme.py --remove neon-rain

Look at the pictures, then commit the folder and index.json: the gallery is read from the main branch.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "panneau")))
import gk600_theme as th  # noqa: E402
from gk600.app import clips  # noqa: E402
from gk600.core import CoreError  # noqa: E402
from gk600.features.theme.gallery import clean  # noqa: E402

INDEX = os.path.join(HERE, "index.json")


def load_index():
    with open(INDEX, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != 1 or not isinstance(data.get("items"), list):
        sys.exit("index.json: unknown format")
    return data


def save_index(data):
    data["items"].sort(key=lambda e: str(e.get("id")))
    with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def publish(entry, files):
    """Writes the files of an entry in its folder, then the entry in the list. One that is there already is replaced."""
    index, eid, kind = load_index(), entry["id"], entry["type"]
    old = next((e for e in index["items"] if e.get("id") == eid), None)
    if old and old.get("type") != kind:
        sys.exit("refused: the id %s is already the one of a %s" % (eid, old.get("type")))
    dest = os.path.join(HERE, eid)
    os.makedirs(dest, exist_ok=True)
    for name, data in files.items():
        with open(os.path.join(dest, name), "wb") as f:
            f.write(data)
    index["items"] = [e for e in index["items"] if e is not old] + [entry]
    save_index(index)
    print("%s %s %s: %d bytes, sha256 %s" % ("updated" if old else "added", kind, eid, entry["size"], entry["sha256"]))
    if old and old.get("sha256") != entry["sha256"] and old.get("version") == entry["version"]:
        print("note: still shown as version %s (--version changes it); installed copies will offer the update" % entry["version"])


def add_theme(data, author=None, version=None):
    tmp = tempfile.mkdtemp(prefix="gk600_theme_check_")
    try:
        theme, _ = th.unpack(data, tmp)                 # the panel's own checks
        tid, meta = theme.id, theme.meta
        files, previews = {tid + th.PACK_EXT: data}, {}
        for lang in th.LANGS:
            name = "preview_%s.png" % lang
            files[name], previews[lang] = theme.asset("preview", lang), "%s/%s" % (tid, name)
    except th.ThemeError as e:
        sys.exit("refused: %s" % e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    a = meta.get("author") if isinstance(meta.get("author"), dict) else {}
    publish({"id": tid, "type": "theme", "name": meta["name"], "description": meta["description"],
             "author": author or a.get("name") or "", "version": str(version or meta.get("version") or "1"),
             "file": "%s/%s" % (tid, tid + th.PACK_EXT), "sha256": th.sha256(data), "size": len(data),
             "preview": previews, "license": "CC-BY-4.0"}, files)


def texts(en, fr, limit):
    both = {lang: clean(v or "", limit) for lang, v in (("fr", fr), ("en", en))}
    return {lang: v for lang, v in both.items() if v}


def add_clip(kind, data, cid, name, name_fr, description, description_fr, author, version):
    if not th.ID_RE.fullmatch(cid or ""):
        sys.exit("refused: --id is needed, 2 to 32 lowercase letters, digits or dashes")
    was = next((e for e in load_index()["items"] if e.get("id") == cid and e.get("type") == kind), {})
    names = dict(was.get("name") or {}, **texts(name, name_fr, 80))         # an update: what is not said again stays
    about = dict(was.get("description") or {}, **texts(description, description_fr, 300))
    author = author or was.get("author")
    if "en" not in names or not author:
        sys.exit("refused: --name (in English) and --author are needed")
    try:
        preview, info = clips.check(kind, data)         # the panel's own checks
    except CoreError as e:
        sys.exit("refused: %s" % e)
    publish({"id": cid, "type": kind, "name": names, "description": about,
             "author": author, "version": str(version or was.get("version") or "1"),
             "file": "%s/%s.gif" % (cid, cid), "sha256": th.sha256(data), "size": len(data),
             "preview": {"en": "%s/preview.png" % cid}, "license": "CC-BY-4.0"}, {cid + ".gif": data, "preview.png": preview})
    print("on the keyboard: %(slots)d places of %(max)d, %(seconds)s s" % info)
    if info["frames"] < info["frames_in"]:
        print("note: the keyboard has room for %(frames)d of its %(frames_in)d frames, picked evenly" % info)


def remove(eid):
    index = load_index()
    if not any(e.get("id") == eid for e in index["items"]):
        sys.exit("not in the gallery: %s" % eid)
    index["items"] = [e for e in index["items"] if e.get("id") != eid]
    save_index(index)
    shutil.rmtree(os.path.join(HERE, eid), ignore_errors=True)
    print("removed %s" % eid)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?", help="the .gk600theme.zip or the .gif to add or update")
    p.add_argument("--type", choices=("gif", "boot", "theme"), help="what it is (default: theme, for a .zip)")
    p.add_argument("--id", help="GIF, boot animation: its id in the gallery")
    p.add_argument("--name", help="GIF, boot animation: its name, in English")
    p.add_argument("--name-fr", help="... and in French")
    p.add_argument("--description", help="GIF, boot animation: a sentence about it, in English")
    p.add_argument("--description-fr", help="... and in French")
    p.add_argument("--author", help="name shown in the gallery (a theme: the one in theme.json if not given)")
    p.add_argument("--version", help="version shown in the gallery (default: the one in theme.json, or 1)")
    p.add_argument("--remove", metavar="ID", help="remove something from the gallery")
    a = p.parse_args()
    if a.remove:
        return remove(a.remove)
    if not a.file:
        return p.print_help()
    kind = a.type or ("theme" if a.file.lower().endswith(".zip") else None)
    if not kind:
        sys.exit("say what it is: --type gif, or --type boot")
    with open(a.file, "rb") as f:
        data = f.read()
    if kind == "theme":
        return add_theme(data, a.author, a.version)
    add_clip(kind, data, a.id, a.name, a.name_fr, a.description, a.description_fr, a.author, a.version)


if __name__ == "__main__":
    main()
