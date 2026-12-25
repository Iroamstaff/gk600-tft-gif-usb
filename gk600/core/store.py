# SPDX-License-Identifier: MIT
"""store.py - what the panel keeps on the disk between two sessions: state/state.json and the last home picture.

Most of it is what the panel wrote last to a keyboard and that the keyboard cannot tell by itself: its theme, its home
picture, its boot animation, its GIF. That belongs to one keyboard. At the top level of the file: the one used last,
where every version of the panel has always read it. The others are under "keyboards", by model and firmware
(hw.devices.device_key). A GK600 has no serial number: two of them with the same firmware share the same place."""

import json
import os
import shutil
import threading

OWN = ("home", "theme", "original", "boot", "gif", "lighting", "config", "layers")      # what belongs to one keyboard
PICTURE = "home_picture.rgb565"


class Store:
    def __init__(self, folder, log=lambda m: None):
        self.folder, self.log = folder, log
        self.path = os.path.join(folder, "state.json")
        self._lock = threading.RLock()
        try:
            with open(self.path, encoding="utf-8") as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        if not isinstance(self.data, dict):
            self.data = {}

    def save(self):
        with self._lock:
            os.makedirs(self.folder, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)

    def try_to_save(self):
        """After something the keyboard already has: a full disk must not make it look like a failure."""
        try:
            self.save()
        except OSError as e:
            self.log("could not save the panel state: %s" % e)

    def file(self, name):
        return os.path.join(self.folder, name)

    # ------------------------------------------------------------ one keyboard, then another
    def use(self, key):
        """`key` (vendor:product:firmware) is on the cable: its own part comes to the top level. A firmware never
        seen on a known model starts from the last state of that model: most of the time it was just updated."""
        with self._lock:
            last = self.data.get("keyboard")
            if last == key:
                return
            if last is None:                         # a file of an older version, or none: it was for this keyboard
                self.data["keyboard"] = key
                return
            others = self.data.setdefault("keyboards", {})
            others.pop(last, None)
            others[last] = {k: self.data[k] for k in OWN if k in self.data}      # the last one is the newest
            self._move_picture(PICTURE, self._picture_of(last))
            model = key.rsplit(":", 1)[0] + ":"
            source = key if key in others else next((k for k in reversed(list(others)) if k.startswith(model)), None)
            for k in OWN:
                self.data.pop(k, None)
            self.data.update(json.loads(json.dumps(others.get(source, {}))))
            others.pop(key, None)                    # it is at the top level now, and only there
            self._move_picture(self._picture_of(source) if source else None, PICTURE)
            self.data["keyboard"] = key
            self.try_to_save()

    @staticmethod
    def _picture_of(key):
        return "home_picture-%s.rgb565" % key.replace(":", "-")

    def _move_picture(self, source, dest):
        """A copy; when there is none to copy, what is at `dest` goes away: it was another keyboard's."""
        try:
            if source and os.path.isfile(self.file(source)):
                shutil.copyfile(self.file(source), self.file(dest))
            elif os.path.isfile(self.file(dest)):
                os.remove(self.file(dest))
        except OSError as e:
            self.log("home picture not kept: %s" % e)

    # ------------------------------------------------------------ what is still on the keyboard
    def home_picture(self, size):
        """The home picture last written by the panel, if it is still there."""
        h = self.data.get("home")
        if not h or not h.get("active"):
            return None
        try:
            with open(self.file(PICTURE), "rb") as f:
                data = f.read()
        except OSError:
            return None
        return data if len(data) == size else None

    def theme(self):
        """The theme last written by the panel, if it is still there."""
        t = self.data.get("theme")
        return t if t and t.get("active") else None

    def original(self):
        """Are its menus the ones of the backup? Only said once the panel wrote them itself: after a repair, for instance."""
        return bool(self.data.get("original")) and not self.theme()
