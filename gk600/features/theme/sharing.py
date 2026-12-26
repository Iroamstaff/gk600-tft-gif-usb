# SPDX-License-Identifier: MIT
"""sharing.py - themes shared as files (.gk600theme.zip).

pack() makes one of a theme: its pictures, the files of the other features (the standby clock's) and theme.json, no
code. unpack() checks one strictly and installs it in the user's folder. A shared theme must use exactly the built-in
themes' map: it can change how things look, never where the panel writes in the screen's flash.

verify: {key of theme.json: function}, for the files that are not pictures: the feature they belong to checks them, and
raises ValueError."""

import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import zipfile

from ...core import pictures
from .drawing import MENUS_END, compose
from .themes import HOME_H, HOME_W, LANGS, Theme, ThemeError, scan

PACK_EXT = ".gk600theme.zip"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
MAX_PACK = 8 << 20            # the shared file
MAX_ENTRY = 4 << 20           # one picture, unpacked
MAX_TOTAL = 16 << 20          # everything, unpacked
MAX_ENTRIES = 24
MAX_GIF_FRAMES = 255
TEXT_KEYS = ("name", "description")
FILE_KEYS = ("atlas", "map", "home_picture", "gif", "boot", "clock", "preview")
PICTURES = ("atlas", "home_picture", "gif", "boot", "preview")
PER_LANG = ("atlas", "clock", "preview")       # one file per language, English at least
OPTIONAL = ("gif", "boot", "clock")
KEEP_KEYS = ("format", "id", "version", "license") + TEXT_KEYS + FILE_KEYS


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def reference_map(folder):
    """The resource map every built-in theme uses (they are all the same)."""
    for t in scan(folder):
        with open(t.file("map"), encoding="utf-8") as f:
            return json.load(f)
    raise ThemeError("no built-in theme to compare with")


def names_of(meta):
    """Every file a theme.json points to: {key: [names]}."""
    out = {}
    for k in FILE_KEYS:
        v = meta.get(k)
        if v is None:
            if k not in OPTIONAL:
                raise ThemeError("theme.json: %s missing" % k)
            continue
        if k in PER_LANG and (not isinstance(v, dict) or set(v) - set(LANGS) or "en" not in v):
            raise ThemeError("theme.json: %s needs an en file (and fr if any)" % k)
        vals = list(v.values()) if k in PER_LANG else [v]
        if not all(isinstance(x, str) and NAME_RE.match(x) for x in vals):
            raise ThemeError("bad file name for %s" % k)
        out[k] = vals
    return out


def pack(theme):
    """A theme as a shareable zip: theme.json and the files it names, nothing else."""
    meta = {k: v for k, v in theme.meta.items() if (k in KEEP_KEYS or k == "author")
            and not (k in OPTIONAL and not theme.has(k))}
    names = sorted({n for v in names_of(meta).values() for n in v})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("theme.json", json.dumps(meta, ensure_ascii=False, indent=1))
        for n in names:
            z.write(os.path.join(theme.dir, n), n)
    return buf.getvalue()


# ---------------------------------------------------------------- the checks
def _clean_text(v, limit):
    if not isinstance(v, dict) or not v:
        raise ThemeError("name and description need a text per language")
    out = {}
    for lang, txt in v.items():
        if lang not in LANGS or not isinstance(txt, str):
            raise ThemeError("name and description: fr and en only")
        txt = "".join(ch for ch in txt if ch.isprintable()).strip()
        if not txt:
            raise ThemeError("empty name or description")
        out[lang] = txt[:limit]
    return out


def check_picture(data, key, kind, atlas_h=0):
    """One picture of format 1, or ThemeError. key: how it is called in what is said. The gallery's GIFs and boot animations
    go through here too: they are the ones a theme could hold."""
    want = {"atlas": ("PNG", (160, atlas_h)), "home_picture": ("PNG", (HOME_W, HOME_H)),
            "preview": ("PNG", (488, 96)), "gif": ("GIF", (160, 96)), "boot": ("GIF", (160, 96))}[kind]
    Image = pictures.pil()
    try:
        im = Image.open(io.BytesIO(data), formats=[want[0]])        # reads the header only
        fmt, size = im.format, im.size
    except Exception as e:
        raise ThemeError("%s: not a readable picture (%s)" % (key, type(e).__name__))
    if fmt != want[0] or size != want[1]:           # checked before anything is decoded
        raise ThemeError("%s: must be a %s of %d x %d" % (key, want[0], want[1][0], want[1][1]))
    try:
        frames = getattr(im, "n_frames", 1)
        if kind in ("gif", "boot") and frames > MAX_GIF_FRAMES:
            raise ThemeError("%s: more than %d frames" % (key, MAX_GIF_FRAMES))
        for i in range(frames):
            im.seek(i)
            im.load()
    except ThemeError:
        raise
    except Exception as e:
        raise ThemeError("%s: damaged picture (%s)" % (key, type(e).__name__))


def _entries(data):
    """{name: bytes} of a zip that keeps to the limits."""
    if len(data) > MAX_PACK:
        raise ThemeError("file too large (8 MB at most)")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        entries = z.infolist()
    except (zipfile.BadZipFile, OSError, ValueError):
        raise ThemeError("not a theme file (.gk600theme.zip)")
    if len(entries) > MAX_ENTRIES:
        raise ThemeError("too many files in the theme")
    files, total = {}, 0
    for e in entries:
        n = e.filename
        if e.is_dir() or not NAME_RE.match(n) or n in files:
            raise ThemeError("unexpected entry in the theme: %r" % n[:80])
        if e.file_size > MAX_ENTRY:
            raise ThemeError("%s: too large" % n)
        total += e.file_size
        if total > MAX_TOTAL:
            raise ThemeError("theme too large once unpacked")
        try:
            with z.open(e) as f:
                b = f.read(MAX_ENTRY + 1)
        except Exception as ex:                      # damaged, encrypted, unknown compression
            raise ThemeError("%s: cannot be read (%s)" % (n, type(ex).__name__))
        if len(b) > MAX_ENTRY:
            raise ThemeError("%s: too large" % n)
        files[n] = b
    return files


def unpack(data, user_folder, folder, verify=None, expect=None, keep=True, kind=Theme):
    """Checks a shared theme and installs it in user_folder. Returns (Theme, replaced). expect: the id it must have
    (gallery). keep=False: the checks only, then (what Theme.info() would say, would it replace one). Nothing is
    installed before every check has passed."""
    files = _entries(data)
    try:
        meta = json.loads(files["theme.json"].decode("utf-8-sig"))      # some editors add a mark first
        if not isinstance(meta, dict):
            raise ValueError
    except (KeyError, ValueError, UnicodeDecodeError):
        raise ThemeError("theme.json missing or unreadable")
    if meta.get("format") != 1:
        raise ThemeError("unknown theme format")
    tid = meta.get("id")
    if not isinstance(tid, str) or not ID_RE.match(tid):
        raise ThemeError("theme id: 2 to 32 lowercase letters, digits or dashes")
    if expect is not None and tid != expect:
        raise ThemeError("holds the theme %s, not %s" % (tid, expect))
    if tid in {t.id for t in scan(folder)}:
        raise ThemeError("a built-in theme is already called %s" % tid)
    names = names_of(meta)
    for vals in names.values():
        for n in vals:
            if n not in files or n == "theme.json":
                raise ThemeError("%s is named in theme.json but missing" % n)
    try:
        m = json.loads(files[meta["map"]].decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        raise ThemeError("map.json unreadable")
    ref = reference_map(folder)
    if m != ref:
        raise ThemeError("map.json differs from the built-in themes' map: a shared theme may only "
                         "change pictures, not where they are written")
    atlas_h = max(int(r["y"]) + int(r["h"]) for r in ref["resources"])
    for k, vals in names.items():
        for n in vals:
            if k in (verify or {}):
                try:
                    verify[k](files[n])
                except ValueError as e:
                    raise ThemeError("%s: %s" % (n, e))
            elif k in PICTURES:
                check_picture(files[n], n, k, atlas_h)
            elif k != "map":                         # nobody here can tell what is in it
                raise ThemeError("%s: cannot be checked" % n)
    clean = {"format": 1, "id": tid}
    for k in TEXT_KEYS:
        clean[k] = _clean_text(meta.get(k), 80 if k == "name" else 300)
    for k in FILE_KEYS:
        if k in meta:
            clean[k] = meta[k]
    a = meta.get("author")
    a = {"name": a} if isinstance(a, str) else a
    if isinstance(a, dict):
        clean["author"] = {k: "".join(ch for ch in str(a[k]) if ch.isprintable())[:120]
                           for k in ("name", "url") if a.get(k)}
    for k in ("version", "license"):
        if isinstance(meta.get(k), str):
            clean[k] = meta[k][:20]
    clean["pack"] = sha256(data)                     # tells the gallery whether this very file is installed
    os.makedirs(user_folder, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".import-", dir=user_folder)
    try:
        with open(os.path.join(tmp, "theme.json"), "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=1)
        for vals in names.values():
            for n in vals:
                with open(os.path.join(tmp, n), "wb") as f:
                    f.write(files[n])
        theme = Theme(tmp, True)                     # the loader's own checks, too
        for lang in LANGS:                           # every tile fits the atlas
            compose(bytes(MENUS_END), theme, lang)
        dest = os.path.join(user_folder, tid)
        replaced = os.path.isdir(dest)
        if not keep:
            info = theme.info()
            shutil.rmtree(tmp, ignore_errors=True)
            return info, replaced
        if replaced:
            shutil.rmtree(dest)
        os.replace(tmp, dest)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return kind(dest, True), replaced


def remove(theme_id, user_folder):
    if not isinstance(theme_id, str) or not ID_RE.match(theme_id):
        raise ThemeError("unknown theme")
    dest = os.path.join(user_folder, theme_id)
    if not os.path.isfile(os.path.join(dest, "theme.json")):
        raise ThemeError("only themes you installed can be removed")
    shutil.rmtree(dest)
