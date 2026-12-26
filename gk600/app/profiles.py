# SPDX-License-Identifier: MIT
"""profiles.py - the setup of a keyboard, kept on this PC: one file for each profile, in state/profiles.

    {"format": "gk600-profile", "version": 1, "name": "Jeu du soir", "saved": "2026-12-24 18:36",
     "macros": [...], "keys": {...}, "fnkeys": {...}, "colours": {...}, "lighting": {...}, "settings": {...}}

Format 1 is the only one there ever was. A profile has at least one block, and says nothing of the others: they stay as they are in the
keyboard. A block is what its feature takes, without the wrapping of the ones that have a single thing in them (WRAPPED). Nothing of the
screen goes in a profile.

The panel also makes some by itself, "backup": true: what a keyboard held before anything was changed. A block goes in the one of this
keyboard the first time it is read since it was plugged in, with its raw bytes: it may never be whole."""

import json
import os
import secrets
import threading
import time

from ..core import BadData, CoreError, keymap
from ..features.colours import feature as colours
from ..features.lighting import feature as lighting
from ..features.macros import feature as macros
from ..features.settings import feature as settings
from ..hw import HwError
from ..hw.blocks import ORDER, trailer_ok

FORMAT, VERSION = "gk600-profile", 1
NAME = 60                                            # letters in a name, at most
WRAPPED = {"keys": "actions", "fnkeys": "actions", "macros": "macros"}


def words(block, raw):
    """What the bytes of a block mean, the way a profile says it."""
    if block in ("keys", "fnkeys"):
        return keymap.parse(raw)["actions"]
    if block == "colours":
        return {str(n): c for n, c in colours.unpack(raw).items()} if trailer_ok(block, raw) else {}
    if block == "lighting":
        held = lighting.parse(raw)
        return lighting.tidy(held) if held else {"effect": None}
    return settings.parse(raw) if block == "settings" else macros.unpack(raw)


def wrapped(part, value):
    """A block of a profile, the way its feature takes it."""
    return {WRAPPED[part]: value} if part in WRAPPED else value


def ours(p):
    """Is it a profile, and one that this panel understands?"""
    return isinstance(p, dict) and p.get("format") == FORMAT and p.get("version", VERSION) == VERSION


def parts(p):
    """The blocks that are in a profile, in the order they are written."""
    return [part for part in ORDER if p.get(part) is not None]


def without_blank(p):
    """A keyboard that never got per-key colours gives an empty table. Sending it would show the per-key colours with every key
    black, lights off: it is left out (the panels up to 0.6.2 saved it)."""
    blank = isinstance(p.get("colours"), dict) and p["colours"].get("colours") == {}
    return {k: v for k, v in p.items() if k != "colours"} if blank else p


def _text(block, raw):
    """The same text for two blocks that mean the same thing: a block of macros is read with what follows it."""
    return json.dumps(words(block, raw), sort_keys=True)


class Profiles:
    def __init__(self, folder, board, log=lambda m: None):
        self.folder, self.board, self.session, self.log = folder, board, board.session, log
        self.backup = None                           # what this keyboard held
        self._file = None                            # ... on disk, once it holds something the panel did not know
        self._known = set()                          # contents already in a backup, or sent by the panel, this session
        self._seen = {}                              # name of a file -> what was read in it: see _look()
        self._lock = threading.Lock()                # one at a time in the files: Windows does not replace one that is being read

    # ------------------------------------------------------------ the files
    def _names(self):
        try:
            return [n for n in os.listdir(self.folder) if n.endswith(".json")]
        except OSError:
            return []

    def _path(self, pid):
        """Of one that is there. An id is the name of a file of this folder, as the folder gives it: it cannot lead anywhere else."""
        if not isinstance(pid, str) or pid + ".json" not in self._names():
            raise CoreError("unknown profile", "bad_request")
        return os.path.join(self.folder, pid + ".json")

    def _write(self, path, p):
        """The whole of it, or the file stays as it was."""
        with self._lock:
            os.makedirs(self.folder, exist_ok=True)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(p, f, indent=1, ensure_ascii=False)
            for patience in (0.05, 0.2, 0):          # Windows: an antivirus may be looking at the one that is replaced
                try:
                    return os.replace(path + ".tmp", path)
                except PermissionError:
                    if not patience:
                        raise
                    time.sleep(patience)

    def _read(self, path):
        with self._lock, open(path, encoding="utf-8") as f:
            p = json.load(f)
        if not ours(p):
            raise ValueError("not a profile")
        return without_blank(p)

    def get(self, pid):
        """The whole of it, as it is in its file."""
        path = self._path(pid)
        try:
            return self._read(path)
        except (OSError, ValueError):
            raise CoreError("unknown profile", "bad_request")

    def save(self, profile):
        """Another file each time. It belongs to the user, wherever it comes from: only the panel makes backups. Returns its id."""
        p = {k: v for k, v in self.check(profile).items() if k != "backup"}
        name = str(p.get("name") or "").encode("utf-8", "ignore").decode("utf-8")             # never half a letter: it would not go in a file
        p.update(version=VERSION, name=name.strip()[:NAME].strip() or "Profil", saved=time.strftime("%Y-%m-%d %H:%M"))
        slug = "".join(c if c.isalnum() else "-" for c in p["name"].lower())[:40].strip("-") or "profil"
        pid = "%s-%s" % (slug, secrets.token_hex(3))
        self._write(os.path.join(self.folder, pid + ".json"), p)
        self.log("profile saved: %s" % p["name"])
        return pid

    def delete(self, pid):
        path = self._path(pid)
        with self._lock:
            os.remove(path)
        self.log("profile deleted: %s" % pid)

    # ------------------------------------------------------------ what is in them
    def check(self, p):
        """BadData unless each of its blocks makes bytes the keyboard can be sent, and there is one: before anything is written."""
        if not ours(p):
            raise BadData("invalid profile")
        p = without_blank(p)
        if not parts(p):
            raise BadData("no block in this profile")
        for part in parts(p):
            self._bytes(part, p[part])
        return p

    def _bytes(self, part, value):
        """{block: its bytes}, once this part of a profile is written. Some are not the panel's to say: the ones it does not know in the
        settings stay the keyboard's own."""
        f = self.board.registry[part]
        try:
            new = f.code.build(wrapped(part, value), *[None] * f.based)
        except (TypeError, AttributeError, KeyError, HwError):
            raise BadData("invalid profile")
        return new if isinstance(new, dict) else {f.blocks[0]: new}

    def _means(self, p):
        """{part: {block: what it means}}, once the whole profile is written: the colours also write the mode of the lights, but an
        effect that comes after them has the last word. None: this part cannot be written."""
        out, last = {}, {}
        for part in parts(p):
            try:
                out[part] = {block: _text(block, raw) for block, raw in self._bytes(part, p[part]).items()}
            except ValueError:
                out[part] = None
                continue
            last.update(dict.fromkeys(out[part], part))
        return {part: means and {b: t for b, t in means.items() if last[b] == part} for part, means in out.items()}

    def _look(self, name):
        """(when its file changed, what the list says of it, what its blocks mean). Read again only once its file has changed: they
        may be many, one more each time the panel is started."""
        path = os.path.join(self.folder, name)
        stat = os.stat(path)
        sign, seen = (stat.st_mtime_ns, stat.st_size), self._seen.get(name)
        if seen is None or seen[0] != sign:
            p = self._read(path)
            seen = self._seen[name] = (sign, {"id": name[:-5], "name": str(p.get("name") or name[:-5]), "saved": str(p.get("saved") or ""),
                                              "backup": bool(p.get("backup")), "parts": parts(p)}, self._means(p))
        return seen

    def list(self):
        """The profiles of this PC, the newest first. holds: {block: is it what the keyboard on the cable holds?}, None as long as it was
        not read. Nothing is said to the keyboard."""
        raw = {block: self.session.copies.get(block) for block in ORDER}
        now = {block: data and _text(block, data) for block, data in raw.items()}

        def holds(means):
            return None if means is None or any(now[b] is None for b in means) else all(now[b] == text for b, text in means.items())
        found = []
        for name in self._names():
            try:
                (when, _), about, means = self._look(name)
            except (OSError, ValueError):            # gone meanwhile, damaged, or something else
                continue
            found.append(((about["saved"], when, name), dict(about, holds={part: holds(m) for part, m in means.items()})))
        return [about for _, about in sorted(found, key=lambda one: one[0], reverse=True)]

    # ------------------------------------------------------------ to the keyboard
    def apply(self, profile, plug=None):
        """Its blocks, one after the other: each one is confirmed by the keyboard before the next. When one of them fails, the ones before
        it are written already. plug: the number of the keyboard the user agreed to write to (hw.Link); another one took its
        place, even an identical one: nothing more is sent. Returns the blocks."""
        p = self.check(profile)
        for part in parts(p):
            if plug is not None and not (self.session.present() and self.session.link.holds(plug)):
                raise CoreError("not the keyboard that was checked any more: check again", "risk_changed")
            self.board.send(part, wrapped(part, p[part]))
        self.log("profile applied: %s (%s)" % (p.get("name"), ", ".join(parts(p))))
        return parts(p)

    # ------------------------------------------------------------ the automatic backup: called by core/copies.py
    def new_keyboard(self):
        self.backup = self._file = None

    def sent(self, block, raw):
        """The panel knows this content: the same keyboard, switched off and on, needs no other backup."""
        self._known.add((block, _text(block, raw)))

    def first_read(self, block, raw):
        """The first time a block is read since the keyboard was plugged in: it goes into its backup. The file is only written once
        there is something new in it."""
        if self.backup is None:
            stamp = time.strftime("%Y-%m-%d %H:%M")
            self.backup = {"format": FORMAT, "version": VERSION, "backup": True, "saved": stamp, "name": "Keyboard backup %s" % stamp, "raw": {}}
        b, means = self.backup, words(block, raw)
        b["raw"][block] = raw.hex()
        if block == "colours" and means:             # empty: never set (see without_blank)
            b[block] = {"colours": means, "brightness": (b.get("lighting") or {}).get("brightness", 5)}
        elif block == "lighting" and means["effect"] is not None:
            b[block] = means
            if b.get("colours") and means["effect"] == "custom":
                b["colours"]["brightness"] = means["brightness"]
        elif block == "settings" and means or block in WRAPPED:
            b[block] = means
        if self._file is None:
            if (block, _text(block, raw)) in self._known:
                return
            self._file = self._new_file()
        try:
            self._write(self._file, b)
            self._known.update((block, _text(block, bytes.fromhex(data))) for block, data in b["raw"].items())
        except OSError as e:
            self.log("could not save the backup: %s" % e)

    def _new_file(self):
        base, n = os.path.join(self.folder, "backup-" + time.strftime("%Y%m%d-%H%M%S")), 1
        path = base + ".json"
        while os.path.exists(path):                  # never over the backup of another keyboard
            n += 1
            path = "%s-%d.json" % (base, n)
        return path
