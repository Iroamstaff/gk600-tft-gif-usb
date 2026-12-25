# SPDX-License-Identifier: MIT
"""gallery.py - the shared themes of the community: a list kept in the project's repository, with the files it names.

Read only when the user opens the gallery, then kept for ten minutes. Nothing in it is trusted: a bad entry of the list
is skipped, a theme that is not the very file the list announced is refused, and then checked like any other."""

import json
import re
import time

from ...core.errors import CoreError
from .sharing import ID_RE, MAX_PACK, sha256

PATH = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}/[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
SHOWN = ("id", "name", "description", "author", "version", "size")


def entries(raw):
    """The list, checked entry by entry (a bad entry is skipped, not trusted)."""
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict) or data.get("format") != 1 or not isinstance(data.get("themes"), list):
        raise ValueError("unexpected gallery list")
    out = []
    for e in data["themes"][:200]:
        try:
            tid = e["id"]
            if not ID_RE.match(tid) or any(x["id"] == tid for x in out):
                continue
            paths = [e["file"]] + list(e["preview"].values())
            if not all(isinstance(p, str) and PATH.match(p) and p.startswith(tid + "/") for p in paths):
                continue
            if not re.match(r"^[0-9a-f]{64}$", e["sha256"]) or not 0 < int(e["size"]) <= MAX_PACK:
                continue

            def text(v, n):
                return {k: str(v[k])[:n] for k in ("fr", "en") if isinstance(v, dict) and v.get(k)}
            out.append({"id": tid, "name": text(e.get("name"), 80), "description": text(e.get("description"), 300),
                        "author": str(e.get("author") or "")[:60], "version": str(e.get("version") or "")[:20],
                        "file": e["file"], "sha256": e["sha256"], "size": int(e["size"]),
                        "preview": {k: v for k, v in e["preview"].items() if k in ("fr", "en")}})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out


class Gallery:
    """base: the address of its folder. fetch(address, limit): the bytes there. themes(): the ones of this PC."""

    KEPT_S = 10 * 60

    def __init__(self, base, fetch, themes, log=lambda m: None):
        self.base, self.fetch, self.themes, self.log = base, fetch, themes, log
        self.list, self.at, self._previews = None, 0.0, {}

    def shown(self, force=False, now=None):
        """What the page shows: each theme, and whether this PC has it already."""
        now = time.time() if now is None else now
        if force or self.list is None or not 0 <= now - self.at < self.KEPT_S:
            try:
                found = entries(self.fetch(self.base + "index.json", 1 << 20))
            except Exception as e:
                self.log("community gallery: not reachable (%s)" % e)
                raise CoreError("community: gallery not reachable", "community_offline")
            self.list, self.at = found, now
            self.log("community gallery: %d theme(s)" % len(found))
        here = {t.id: t for t in self.themes()}
        out = []
        for e in self.list:
            t = here.get(e["id"])
            mine = t if t and t.user else None
            out.append(dict({k: e[k] for k in SHOWN}, installed=bool(mine), update=bool(mine) and mine.meta.get("pack") != e["sha256"],
                            clash=bool(t) and not t.user))
        return out

    def _entry(self, theme_id):
        e = next((x for x in self.list or () if x["id"] == theme_id), None)
        if not e:
            raise CoreError("community: unknown theme", "community_offline")
        return e

    def preview(self, theme_id, lang):
        e = self._entry(theme_id)
        path = e["preview"].get(lang) or e["preview"].get("en") or next(iter(e["preview"].values()), None)
        if not path:
            raise CoreError("community: no preview", "community_offline")
        if path not in self._previews:
            data = self.fetch(self.base + path, 512 << 10)
            if data[:8] != b"\x89PNG\r\n\x1a\n":
                raise CoreError("community: preview is not a PNG", "community_offline")
            self._previews[path] = data
        return self._previews[path]

    def download(self, theme_id):
        """(file name, bytes) of a theme: the very file the list announced, or an error."""
        e = self._entry(theme_id)
        try:
            data = self.fetch(self.base + e["file"], MAX_PACK)
        except Exception as ex:
            self.log("community: download of %s failed (%s)" % (theme_id, ex))
            raise CoreError("community: download failed", "community_download")
        if len(data) != e["size"] or sha256(data) != e["sha256"]:
            self.log("community: %s does not match the gallery list (size or sha256): refused" % theme_id)
            raise CoreError("community: file does not match the gallery list", "community_mismatch")
        return e["file"], data
