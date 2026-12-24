"""
gk600_theme.py - screen themes for the MSI Forge GK600 TKL: home-screen icons, every menu screen,
home picture, boot animation and screen GIF, in matching styles.

A theme is a folder in themes/ (see themes/README.md):
  theme.json      name, description, files
  map.json        where each screen resource goes in the screen's flash, and what it is drawn over
  atlas_fr.png    every resource stacked in one picture, menus written in French
  atlas_en.png    the same, in English
  home.png        home picture, 160 x 65
  screen.gif      screen GIF (sent with 04 72, like the GIF tab)
  clock_fr.dat    standby clock (gk600_clock.py), French; clock_en.dat in English. Only drawn by the
                  clock firmware; optional
  boot.gif        boot animation (written after the menus, like the boot animation tab)
  preview.png     what the gallery shows

Shared themes: pack() makes a .gk600theme.zip of a theme (its pictures, its clock and theme.json, no
code); unpack() checks one strictly and installs it in the user's folder (state/themes). A shared
theme must use exactly the built-in themes' map: it can change how things look, never where the
panel writes in the screen's flash.

compose() lays a theme over the reference dump and returns [0x000000, 0x1A0000): what 04 38 writes.
Only the areas listed in map.json change; everything else (the firmware's font, unused pictures)
stays byte for byte from the reference. The firmware draws every icon opaque, so each icon is put
on what it is drawn over first: the battery on the home picture, the bottom icons on the
background. That is also why the battery is redrawn whenever the home picture changes.
"""
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import zipfile

import gk600_clock as gc
from gk600.core.errors import CoreError
from gk600.hw import memmap

HERE = os.path.dirname(os.path.abspath(__file__))
THEMES_DIR = os.path.join(HERE, "themes")
HOME_ADDR, HOME_W, HOME_H = memmap.HOME.start, 160, 65         # 0x17A1CE
HOME_SIZE = HOME_W * HOME_H * 2
AREA_END = memmap.page_end(memmap.HOME.end)   # 0x180000: every themed resource and the home picture end before this
MENUS_END = memmap.BOOT.start                 # 0x1A0000: boot animation header
LANGS = ("fr", "en")

# where the firmware blits the home screen (draw calls of the platform's firmware)
HOME_ICONS = {
    "battery": [0x007800, 0x007A8A, 0x007D14, 0x007F9E, 0x008228, 0x0084B2], "charge": 0x00F1CC,
    "usb": [0x00CD3C, 0x00D73C, 0x00E13C], "24g": [0x00AF3C, 0x00B93C, 0x00C33C],
    "bt": [0x00873C, 0x00913C, 0x009B3C], "A": (0x00EB3C, 0x00EE84), "1": (0x00F456, 0x00F79E),
    "lock": (0x010176, 0x0104BE), "WIN": 0x00FE2E, "MAC": 0x00FAE6,
}


class ThemeError(CoreError):
    def __init__(self, message="", code="theme_file"):
        super().__init__(message, code)


def _pil():
    try:
        from PIL import Image
    except ImportError as e:
        raise ThemeError("Pillow is needed for themes (pip install pillow)", "bad_file") from e
    return Image


def rgb565le(img):
    """RGB picture -> the screen's format, RGB565 little-endian, row by row."""
    data = img.convert("RGB").tobytes()
    r, g, b = data[0::3], data[1::3], data[2::3]
    out = bytearray(len(r) * 2)
    out[0::2] = bytes(((gg & 0x1C) << 3) | (bb >> 3) for gg, bb in zip(g, b))
    out[1::2] = bytes((rr & 0xF8) | (gg >> 5) for rr, gg in zip(r, g))
    return bytes(out)


def from_rgb565le(data, w, h):
    Image = _pil()
    px = bytearray(w * h * 3)
    for i in range(w * h):
        v = data[2 * i] | data[2 * i + 1] << 8
        px[3 * i] = ((v >> 11) & 31) * 255 // 31
        px[3 * i + 1] = ((v >> 5) & 63) * 255 // 63
        px[3 * i + 2] = (v & 31) * 255 // 31
    return Image.frombytes("RGB", (w, h), bytes(px))


class Theme:
    def __init__(self, folder, user=False):
        self.dir = folder
        self.user = user
        try:
            with open(os.path.join(folder, "theme.json"), encoding="utf-8") as f:
                self.meta = json.load(f)
            with open(os.path.join(folder, self.meta["map"]), encoding="utf-8") as f:
                m = json.load(f)
            self.id = str(self.meta["id"])
            self.resources = [dict(r, addr=int(r["addr"], 16)) for r in m["resources"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise ThemeError("theme %s: unreadable (%s)" % (os.path.basename(folder), e))
        if self.meta.get("format") != 1 or m.get("format") != 1:
            raise ThemeError("theme %s: unknown format" % self.id)
        self._check()

    def _check(self):
        spans = sorted((r["addr"], r["addr"] + r["w"] * r["h"] * 2) for r in self.resources)
        spans.append((HOME_ADDR, HOME_ADDR + HOME_SIZE))
        spans.sort()
        end = 0
        for a, e in spans:
            if a < end or e > AREA_END:
                raise ThemeError("theme %s: areas overlap or leave the menus area" % self.id)
            end = e
        bg = [r for r in self.resources if r["addr"] == 0]
        if not bg or (bg[0]["w"], bg[0]["h"]) != (160, 96):
            raise ThemeError("theme %s: no home-screen background" % self.id)
        for r in self.resources:
            if r.get("on") not in (None, "scene", "home_bg"):
                raise ThemeError("theme %s: unknown background %r" % (self.id, r.get("on")))
            if r.get("on"):
                x, y = r["pos"]
                if not (0 <= x and x + r["w"] <= 160 and 0 <= y and y + r["h"] <= 96):
                    raise ThemeError("theme %s: icon outside the screen" % self.id)

    def file(self, key, lang=None):
        name = self.meta[key]
        if isinstance(name, dict):
            name = name.get(lang) or name.get("en")
        path = os.path.join(self.dir, name)
        if os.path.dirname(os.path.abspath(path)) != os.path.abspath(self.dir):
            raise ThemeError("theme %s: file outside its folder" % self.id)
        return path

    def has(self, key):
        try:
            return os.path.isfile(self.file(key))
        except (KeyError, ThemeError):
            return False

    def text(self, key, lang):
        v = self.meta.get(key) or {}
        return v.get(lang) or v.get("en") or self.id

    def info(self):
        author = self.meta.get("author") if isinstance(self.meta.get("author"), dict) else {}
        return {"id": self.id, "name": self.meta.get("name"), "description": self.meta.get("description"),
                "gif": self.has("gif"), "boot": self.has("boot"), "home": self.has("home_picture"),
                "clock": self.has("clock"),
                "source": "user" if self.user else "builtin", "author": str(author.get("name") or "")[:60],
                "version": str(self.meta.get("version") or "")[:20]}

    def clock(self, lang, **options):
        """The theme's standby clock with these delays and night hours, checked."""
        try:
            with open(self.file("clock", lang), "rb") as f:
                return gc.with_options(f.read(), **options)
        except (OSError, KeyError, ValueError) as e:
            raise ThemeError("theme %s: clock (%s)" % (self.id, e))

    def home_picture(self):
        Image = _pil()
        pic = Image.open(self.file("home_picture")).convert("RGB")
        if pic.size != (HOME_W, HOME_H):
            raise ThemeError("theme %s: home picture must be 160 x 65" % self.id)
        return rgb565le(pic)


def _scan(folder, user):
    themes = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return themes
    for n in names:
        if not n.startswith(".") and os.path.isfile(os.path.join(folder, n, "theme.json")):
            try:
                themes.append(Theme(os.path.join(folder, n), user))
            except ThemeError:
                continue
    return themes


def list_themes(folder=THEMES_DIR, user_folder=None):
    """Built-in themes, then the ones the user installed (a built-in name always wins)."""
    themes = _scan(folder, False)
    ids = {t.id for t in themes}
    if user_folder:
        themes += [t for t in _scan(user_folder, True) if t.id not in ids]
    return themes


def find(theme_id, folder=THEMES_DIR, user_folder=None):
    for t in list_themes(folder, user_folder):
        if t.id == theme_id:
            return t
    raise ThemeError("unknown theme", "bad_request")


# ---------------------------------------------------------------- sharing (.gk600theme.zip)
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
PER_LANG = ("atlas", "clock", "preview")       # one file per language, English at least
OPTIONAL = ("gif", "boot", "clock")
KEEP_KEYS = ("format", "id", "version", "license") + TEXT_KEYS + FILE_KEYS


def reference_map(folder=THEMES_DIR):
    """The resource map every built-in theme uses (they are all the same)."""
    for t in _scan(folder, False):
        with open(t.file("map"), encoding="utf-8") as f:
            return json.load(f)
    raise ThemeError("no built-in theme to compare with")


def _names(meta):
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
    """A theme as a shareable zip: theme.json and the files it names (its clock too), nothing else."""
    meta = {k: v for k, v in theme.meta.items() if (k in KEEP_KEYS or k == "author")
            and not (k in OPTIONAL and not theme.has(k))}
    names = sorted({n for v in _names(meta).values() for n in v})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("theme.json", json.dumps(meta, ensure_ascii=False, indent=1))
        for n in names:
            z.write(os.path.join(theme.dir, n), n)
    return buf.getvalue()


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


def _check_picture(data, key, kind, atlas_h):
    Image = _pil()
    want = {"atlas": ("PNG", (160, atlas_h)), "home_picture": ("PNG", (HOME_W, HOME_H)),
            "preview": ("PNG", (488, 96)), "gif": ("GIF", (160, 96)), "boot": ("GIF", (160, 96))}[kind]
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


def unpack(data, user_folder, folder=THEMES_DIR, expect=None):
    """Checks a shared theme and installs it in user_folder. Returns (Theme, replaced). expect: the id
    it must have (gallery). Nothing is written before every check has passed."""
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
    if tid in {t.id for t in _scan(folder, False)}:
        raise ThemeError("a built-in theme is already called %s" % tid)
    names = _names(meta)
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
            if k == "clock":
                try:
                    gc.verify(files[n])
                except ValueError as e:
                    raise ThemeError("%s: %s" % (n, e))
            elif k != "map":
                _check_picture(files[n], n, k, atlas_h)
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
        for lang in LANGS:                           # every tile fits the atlas, the clock its area
            compose(bytes(MENUS_END), theme, lang, None, theme.clock(lang) if theme.has("clock") else None)
        dest = os.path.join(user_folder, tid)
        replaced = os.path.isdir(dest)
        if replaced:
            shutil.rmtree(dest)
        os.replace(tmp, dest)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return Theme(dest, True), replaced


def remove(theme_id, user_folder):
    if not isinstance(theme_id, str) or not ID_RE.match(theme_id):
        raise ThemeError("unknown theme")
    dest = os.path.join(user_folder, theme_id)
    if not os.path.isfile(os.path.join(dest, "theme.json")):
        raise ThemeError("only themes you installed can be removed")
    shutil.rmtree(dest)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def compose(reference, theme, lang, picture=None, clock=None):
    """[0, 0x1A0000): the reference, the theme's screens and icons, then the home picture
    (raw RGB565 160 x 65; None = the theme's own picture) and the standby clock, if any."""
    Image = _pil()
    if len(reference) < MENUS_END:
        raise ThemeError("reference image too short", "no_reference")
    lang = lang if lang in LANGS else "en"
    atlas = Image.open(theme.file("atlas", lang)).convert("RGBA")
    picture = theme.home_picture() if picture is None else picture
    if len(picture) != HOME_SIZE:
        raise ThemeError("home picture must be %d bytes" % HOME_SIZE)
    tiles = {}
    for r in theme.resources:
        if r["y"] < 0 or r["y"] + r["h"] > atlas.height or r["w"] > atlas.width:
            raise ThemeError("theme %s: atlas too small" % theme.id)
        tiles[r["addr"]] = atlas.crop((0, r["y"], r["w"], r["y"] + r["h"]))
    home_bg = tiles[0]
    scene = home_bg.copy()
    scene.paste(from_rgb565le(picture, HOME_W, HOME_H).convert("RGBA"), (0, 0))
    buf = bytearray(reference[:MENUS_END])
    for r in theme.resources:
        tile = tiles[r["addr"]]
        if r.get("on"):
            x, y = r["pos"]
            under = (scene if r["on"] == "scene" else home_bg).crop((x, y, x + r["w"], y + r["h"]))
            under.alpha_composite(tile)
            tile = under
        raw = rgb565le(tile)
        buf[r["addr"]:r["addr"] + len(raw)] = raw
    buf[HOME_ADDR:HOME_ADDR + HOME_SIZE] = picture
    if clock:
        if gc.BASE < AREA_END or len(clock) > gc.ROOM or gc.BASE + gc.ROOM > MENUS_END:
            raise ThemeError("clock outside its area")
        buf[gc.BASE:gc.BASE + len(clock)] = clock
    return bytes(buf)


def home_screen(image, usb=True, battery="charge"):
    """The home screen as the firmware draws it from a [0, 0x1A0000) image: plain blits."""
    scr = from_rgb565le(image[0:160 * 96 * 2], 160, 96)

    def blit(addr, w, h, x, y):
        scr.paste(from_rgb565le(image[addr:addr + w * h * 2], w, h), (x, y))

    blit(HOME_ADDR, HOME_W, HOME_H, 0, 0)
    blit(HOME_ICONS["charge"] if battery == "charge" else HOME_ICONS["battery"][battery], 25, 13, 131, 10)
    blit((HOME_ICONS["usb"] if usb else HOME_ICONS["bt"])[1], 64, 20, 26, 71)
    blit(HOME_ICONS["WIN"], 21, 20, 4, 71)
    blit(HOME_ICONS["lock"][0], 21, 20, 92, 71)
    blit(HOME_ICONS["A"][0], 21, 20, 113, 71)
    blit(HOME_ICONS["1"][0], 21, 20, 135, 71)
    return scr


def save_home_preview(image, path, scale=3):
    Image = _pil()
    home_screen(image).resize((160 * scale, 96 * scale), Image.NEAREST).save(path)
