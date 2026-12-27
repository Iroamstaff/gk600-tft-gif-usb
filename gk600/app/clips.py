# SPDX-License-Identifier: MIT
"""clips.py - the GIFs and the boot animations of the community's gallery that the user installed, on this PC. The themes have
a folder of their own (gk600/features/theme).

    panneau/state/clips/<gif or boot>/<id>/
        clip.json      what the gallery said of it, its size, its SHA-256, and what the keyboard will make of it
        <id>.gif       the file, as it was announced
        preview.png    three moments of it, side by side, for the lists

check() is what a file goes through before it is kept here, and before the maintainer publishes it
(community-themes/add_theme.py): first what format 1 asks of the animations of a theme (a GIF of 160 x 96, 255 frames at most,
4 MB at most), then how many places of the keyboard it takes: 255 at most for a GIF, 72 for a boot animation. One that needs more is
refused: what is shared plays as its author made it. (A file of the user himself is made lighter instead: nobody else gets it.) Last,
the encoder of the feature it is for, whose output is read back the way the firmware does.

Nothing here is sent to the keyboard, and nothing goes in the draft: Panel.load_clip() does that."""

import io
import json
import os
import shutil
import tempfile

from ..core import CoreError, pictures
from ..features.boot import area as boots
from ..features.gif import feature as gifs, stream
from ..features.theme.sharing import ID_RE, MAX_ENTRY, ThemeError, check_picture, sha256

KINDS = ("gif", "boot")
MOST = {"gif": stream.MAX_FRAMES, "boot": boots.MAX_SLOTS}      # places on the keyboard: 255, 72
MOMENTS, GAP = 3, 4                                  # like the picture of a theme: three views of the screen, 4 dots apart
TOLD = ("type", "id", "name", "description", "author", "version")


def _places(kind, data):
    """How many places of the keyboard the file takes, every frame for its own time: before any encoder makes it lighter."""
    frames = pictures.load_animation(io.BytesIO(data))
    return len(stream.split(frames) if kind == "gif" else boots.slots_for(frames, boots.LEAD_IN_MS))


def _played(kind, data):
    """[(frame, ms)] as the keyboard will play it, and what the encoder says of it."""
    if kind == "gif":
        made, info = gifs.encode(io.BytesIO(data))
        stream.check_stream(made)
        return stream.playback(made), info
    made, info = boots.encode(io.BytesIO(data))
    return boots.playback(made), info


def _moments(played):
    """Three moments of it in one picture, as PNG: at one sixth, at the half and at five sixths of its time."""
    total, out = sum(ms for _, ms in played), io.BytesIO()
    strip = pictures.pil().new("RGB", (MOMENTS * pictures.W + (MOMENTS - 1) * GAP, pictures.H))
    for i in range(MOMENTS):
        left = total * (2 * i + 1) / (2 * MOMENTS)
        for frame, ms in played:
            left -= ms
            if left < 0:
                break
        strip.paste(pictures.image(frame), (i * (pictures.W + GAP), 0))
    strip.save(out, "PNG")
    return out.getvalue()


def check(kind, data):
    """(its picture for the lists, {frames, frames_in, slots, max, seconds}) of a file that can be installed, or an error."""
    if kind not in KINDS:
        raise CoreError("gif or boot, not %s" % str(kind)[:20], "bad_request")
    if len(data) > MAX_ENTRY:
        raise CoreError("shared %s: larger than %d MB" % (kind, MAX_ENTRY >> 20), "shared_file")
    try:
        check_picture(data, "shared %s" % kind, kind)
    except ThemeError as e:
        raise CoreError(str(e), "shared_file")
    places, most = _places(kind, data), MOST[kind]
    if places > most:
        raise CoreError("shared %s: takes %d places on the keyboard, %d at most" % (kind, places, most), "shared_file")
    played, info = _played(kind, data)
    about = {k: info[k] for k in ("frames", "frames_in", "slots", "max")}
    return _moments(played), dict(about, seconds=info["loop_s" if kind == "gif" else "seconds"])


class Clips:
    def __init__(self, folder):
        self.folder = folder

    def _place(self, kind, clip_id):
        """Its folder. Nothing else can be named that way."""
        if kind not in KINDS or not isinstance(clip_id, str) or not ID_RE.fullmatch(clip_id):
            raise CoreError("no such file of the gallery on this PC", "clip_gone")
        return os.path.join(self.folder, kind, clip_id)

    def _about(self, kind, clip_id):
        with open(os.path.join(self._place(kind, clip_id), "clip.json"), encoding="utf-8") as f:
            about = json.load(f)
        if about["format"] != 1 or (about["type"], about["id"]) != (kind, clip_id) or not all(isinstance(about[k], dict) for k in ("name", "description", "info")):
            raise ValueError("clip.json: not the one of %s %s" % (kind, clip_id))
        return dict({k: about[k] for k in TOLD}, size=int(about["size"]), sha256=str(about["sha256"]), info=about["info"])

    def all(self):
        """What there is to say of each one. One that cannot be read is left out."""
        out = []
        for kind in KINDS:
            try:
                names = sorted(n for n in os.listdir(os.path.join(self.folder, kind)) if ID_RE.fullmatch(n))
            except OSError:                          # none was ever installed
                continue
            for n in names:
                try:
                    out.append(self._about(kind, n))
                except (OSError, ValueError, LookupError, TypeError):
                    continue
        return out

    def install(self, entry, data):
        """A file of the gallery (`entry`: what the list says of it), kept once every check has passed. True: it took the place of
        another one. Nothing stays of a file that is refused, and the one that was there does."""
        dest = self._place(entry["type"], entry["id"])
        preview, info = check(entry["type"], data)
        about = dict({k: entry[k] for k in TOLD}, format=1, size=len(data), sha256=sha256(data), info=info)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = tempfile.mkdtemp(prefix=".new-", dir=os.path.dirname(dest))
        old = tmp + ".old"
        try:
            for name, content in ((entry["id"] + ".gif", data), ("preview.png", preview), ("clip.json", json.dumps(about, ensure_ascii=False, indent=1).encode("utf-8"))):
                with open(os.path.join(tmp, name), "wb") as f:
                    f.write(content)
            replaced = os.path.isdir(dest)
            if replaced:
                os.replace(dest, old)
            try:
                os.replace(tmp, dest)
            except OSError:
                if replaced:
                    os.replace(old, dest)
                raise
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        shutil.rmtree(old, ignore_errors=True)
        return replaced

    def read(self, kind, clip_id):
        """(what there is to say of it, its bytes): the very file that was installed, or an error."""
        try:
            about = self._about(kind, clip_id)
            with open(os.path.join(self._place(kind, clip_id), clip_id + ".gif"), "rb") as f:
                data = f.read(MAX_ENTRY + 1)
        except (OSError, ValueError, LookupError, TypeError):
            raise CoreError("no such file of the gallery on this PC", "clip_gone")
        if len(data) != about["size"] or sha256(data) != about["sha256"]:
            raise CoreError("%s %s: not the file that was installed" % (kind, clip_id), "clip_gone")
        return about, data

    def preview(self, kind, clip_id):
        """Its picture for the lists, or None."""
        try:
            with open(os.path.join(self._place(kind, clip_id), "preview.png"), "rb") as f:
                return f.read()
        except (OSError, CoreError):
            return None

    def remove(self, kind, clip_id):
        folder = self._place(kind, clip_id)
        if not os.path.isdir(folder):
            raise CoreError("no such file of the gallery on this PC", "clip_gone")
        shutil.rmtree(folder)
