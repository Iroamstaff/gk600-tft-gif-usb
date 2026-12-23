#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
add_theme.py - adds a shared theme (.gk600theme.zip) to the community gallery, or removes one.

The file goes through exactly the checks the panel makes on import (same map as the built-in
themes, picture sizes, frame counts, file names, sizes). If it passes, it is copied unchanged into
community-themes/<id>/, its two previews are extracted next to it, and index.json gets the name,
description, author, version, size and SHA-256 the panel compares before installing.

Usage (from the repository):
  python community-themes/add_theme.py path/to/mytheme.gk600theme.zip [--author "Name"] [--version 2]
  python community-themes/add_theme.py --remove mytheme

Then commit the folder and index.json: the gallery is read from the main branch.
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

INDEX = os.path.join(HERE, "index.json")


def load_index():
    with open(INDEX, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != 1:
        sys.exit("index.json: unknown format")
    return data


def save_index(data):
    data["themes"].sort(key=lambda e: e["id"])
    with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def add(path, author=None, version=None):
    data = open(path, "rb").read()
    tmp = tempfile.mkdtemp(prefix="gk600_theme_check_")
    try:
        theme, _ = th.unpack(data, tmp)                 # the panel's own checks
        tid, meta = theme.id, theme.meta
        dest = os.path.join(HERE, tid)
        os.makedirs(dest, exist_ok=True)
        fname = tid + th.PACK_EXT
        with open(os.path.join(dest, fname), "wb") as f:
            f.write(data)
        previews = {}
        for lang in th.LANGS:
            src = theme.file("preview", lang)
            name = "preview_%s.png" % lang
            shutil.copyfile(src, os.path.join(dest, name))
            previews[lang] = "%s/%s" % (tid, name)
    except th.ThemeError as e:
        sys.exit("refused: %s" % e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    a = meta.get("author") if isinstance(meta.get("author"), dict) else {}
    entry = {"id": tid, "name": meta["name"], "description": meta["description"],
             "author": author or a.get("name") or "", "version": str(version or meta.get("version") or "1"),
             "file": "%s/%s" % (tid, fname), "sha256": th.sha256(data), "size": len(data),
             "preview": previews, "license": "CC-BY-4.0"}
    index = load_index()
    old = next((e for e in index["themes"] if e["id"] == tid), None)
    index["themes"] = [e for e in index["themes"] if e["id"] != tid] + [entry]
    save_index(index)
    print("%s %s: %d bytes, sha256 %s" % ("updated" if old else "added", tid, len(data), entry["sha256"]))
    if old and old["sha256"] != entry["sha256"] and old.get("version") == entry["version"]:
        print("note: still shown as version %s (--version changes it); installed copies will offer the update" % entry["version"])


def remove(tid):
    index = load_index()
    if not any(e["id"] == tid for e in index["themes"]):
        sys.exit("not in the gallery: %s" % tid)
    index["themes"] = [e for e in index["themes"] if e["id"] != tid]
    save_index(index)
    shutil.rmtree(os.path.join(HERE, tid), ignore_errors=True)
    print("removed %s" % tid)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?", help="the .gk600theme.zip to add or update")
    p.add_argument("--author", help="name shown in the gallery (default: the one in theme.json)")
    p.add_argument("--version", help="version shown in the gallery (default: the one in theme.json, or 1)")
    p.add_argument("--remove", metavar="ID", help="remove a theme from the gallery")
    a = p.parse_args()
    if a.remove:
        remove(a.remove)
    elif a.file:
        add(a.file, a.author, a.version)
    else:
        p.print_help()


if __name__ == "__main__":
    main()
