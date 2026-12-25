# SPDX-License-Identifier: MIT
"""The GIF of the screen: any animation or picture the user chooses, in the GIF slot (04 72). The keyboard does not have
to be restarted, and nothing else of its screen changes. stream.py says how the keyboard keeps it."""

from ...core import pictures
from . import stream


def encode(path, fill=False):
    """(the pages of 04 72, what to say about them). The GIF of a theme goes through here too. file_s: how long the file
    lasts, loop_s: how long the screen will take to play it. A loop of more than 130 s is cut."""
    frames = pictures.load_animation(path, fill)
    slots, used = stream.plan(frames)
    data = stream.build_stream(slots)
    return data, {"frames_in": len(frames), "frames": len(used), "slots": len(slots), "max": stream.MAX_FRAMES,
                  "loop_s": round(sum(ms for _, ms in stream.playback(data)) / 1000, 1),
                  "file_s": round(sum(ms for _, ms in frames) / 1000, 1)}


def prepare(path, options, preview):
    """The user's file, ready to be written; in `preview`, the GIF as the screen will play it."""
    data, info = encode(path, options["fill"])
    stream.save_preview(data, preview)
    return {"stream": data, "info": info, "ctype": "image/gif"}
