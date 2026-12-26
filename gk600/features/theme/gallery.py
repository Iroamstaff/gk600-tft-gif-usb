# SPDX-License-Identifier: MIT
"""gallery.py - what the community shares: a list kept in the project's repository, with the files it names. One gallery, and
a type for each entry: a GIF, a boot animation, a theme.

Read only when the user opens the gallery, then kept for ten minutes. Nothing in it is trusted: a bad entry of the list
is skipped, a file that is not the very one the list announced is refused, and then checked like any other.

An entry of a type this panel does not know (a later one may) is left out first, before its fields, its name or the 200 are
looked at: it cannot take the place of one that can be shown. The user is told nothing of it, the log says how many."""

import json
import re
import time

from ...core.errors import CoreError
from .sharing import ID_RE, MAX_ENTRY, MAX_PACK, sha256

TYPES = {"gif": MAX_ENTRY, "boot": MAX_ENTRY, "theme": MAX_PACK}         # and how large its file may be
MOST = 200                                                                # entries shown
PATH = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}/[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
SHOWN = ("type", "id", "name", "description", "author", "version", "size")


def clean(text, limit):
    """One line of plain text: what others wrote goes in the lists, and in the log."""
    return "".join(ch for ch in " ".join(str(text).split()) if ch.isprintable())[:limit]


def entries(raw, log=lambda m: None):
    """The list, checked entry by entry (a bad entry is skipped, not trusted)."""
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict) or data.get("format") != 1 or not isinstance(data.get("items"), list):
        raise ValueError("unexpected gallery list")
    known = [e for e in data["items"] if isinstance(e, dict) and isinstance(e.get("type"), str) and e["type"] in TYPES]
    others = len(data["items"]) - len(known)
    if others:
        log("community gallery: %d %s left out (no type, or one this panel does not know)" % (others, "entry" if others == 1 else "entries"))
    out = []
    for e in known[:MOST]:
        try:
            eid = e["id"]
            if not ID_RE.match(eid) or any(x["id"] == eid for x in out):       # one name, whatever the type: it is a folder
                continue
            paths = [e["file"]] + list(e["preview"].values())
            if not all(isinstance(p, str) and PATH.match(p) and p.startswith(eid + "/") for p in paths):
                continue
            if not re.match(r"^[0-9a-f]{64}$", e["sha256"]) or not 0 < int(e["size"]) <= TYPES[e["type"]]:
                continue

            def text(v, n):
                return {k: clean(v[k], n) for k in ("fr", "en") if isinstance(v, dict) and v.get(k)}
            out.append({"type": e["type"], "id": eid, "name": text(e.get("name"), 80), "description": text(e.get("description"), 300),
                        "author": clean(e.get("author") or "", 60), "version": clean(e.get("version") or "", 20),
                        "file": e["file"], "sha256": e["sha256"], "size": int(e["size"]),
                        "preview": {k: v for k, v in e["preview"].items() if k in ("fr", "en")}})
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            continue
    return out


def sign(sha):
    """Enough of a fingerprint for the page to tell a file from another one."""
    return sha[:12]


class Gallery:
    """base: the address of its folder. fetch(address, limit): the bytes there. themes(), clips(): what this PC has already, the
    themes, and the GIFs and boot animations that came from here (gk600/app/clips.py)."""

    KEPT_S = 10 * 60

    def __init__(self, base, fetch, themes, clips=lambda: (), log=lambda m: None):
        self.base, self.fetch, self.themes, self.clips, self.log = base, fetch, themes, clips, log
        self.list, self.at, self._previews = None, 0.0, {}

    def shown(self, force=False, now=None):
        """What the page shows: each entry, and whether this PC has it already."""
        now = time.time() if now is None else now
        if force or self.list is None or not 0 <= now - self.at < self.KEPT_S:
            try:
                found = entries(self.fetch(self.base + "index.json", 1 << 20), self.log)
            except Exception as e:
                self.log("community gallery: not reachable (%s)" % e)
                raise CoreError("community: gallery not reachable", "community_offline")
            self.list, self.at, self._previews = found, now, {}
            self.log("community gallery: %s" % ", ".join("%d %s" % (sum(e["type"] == k for e in found), k) for k in TYPES))
        themes, clips = self.themes(), self.clips()
        built_in = {("theme", t.id) for t in themes if not t.user}
        here = {("theme", t.id): t.meta.get("pack") for t in themes if t.user}
        here.update({(c["type"], c["id"]): c["sha256"] for c in clips})
        out = []
        for e in self.list:
            key = e["type"], e["id"]
            out.append(dict({k: e[k] for k in SHOWN}, sign=sign(e["sha256"]), installed=key in here,
                            update=key in here and here[key] != e["sha256"], clash=key in built_in))
        return out

    def entry(self, entry_id):
        """What the list says of it, or an error: only what the user could see can be asked for."""
        e = next((x for x in self.list or () if x["id"] == entry_id), None)
        if not e:
            raise CoreError("community: unknown entry", "community_offline")
        return e

    def preview(self, entry_id, lang):
        e = self.entry(entry_id)
        path = e["preview"].get(lang) or e["preview"].get("en") or next(iter(e["preview"].values()), None)
        if not path:
            raise CoreError("community: no preview", "community_offline")
        if path not in self._previews:
            data = self.fetch(self.base + path, 512 << 10)
            if data[:8] != b"\x89PNG\r\n\x1a\n":
                raise CoreError("community: preview is not a PNG", "community_offline")
            self._previews[path] = data
        return self._previews[path]

    def download(self, entry):
        """The file of an entry: the very one the list announced, or an error."""
        try:
            data = self.fetch(self.base + entry["file"], TYPES[entry["type"]])
        except Exception as ex:
            self.log("community: download of %s failed (%s)" % (entry["id"], ex))
            raise CoreError("community: download failed", "community_download")
        if len(data) != entry["size"] or sha256(data) != entry["sha256"]:
            self.log("community: %s does not match the gallery list (size or sha256): refused" % entry["id"])
            raise CoreError("community: file does not match the gallery list", "community_mismatch")
        return data
