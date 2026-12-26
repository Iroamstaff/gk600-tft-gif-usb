# SPDX-License-Identifier: MIT
"""One effect for the whole keyboard (block 04 13, read with 04 12: its bytes are in hw/lights.py).

"custom" is not one of them: each key then has its own colour, and these are another feature (colours). Only their
brightness can be changed from here. An effect that is off has no other setting."""

from ...core.errors import BadData
from ...core.schema import number, rgb
from ...hw import lights

CUSTOM = "custom"
REST = {"color": "#000000", "brightness": 5, "speed": 3, "direction": 0}


def tidy(s):
    """The settings as they are kept, whoever wrote them: a profile, or an older script. BadData when one of them is missing."""
    try:
        if s["effect"] == CUSTOM:
            return {"effect": CUSTOM, "brightness": number(s.get("brightness", REST["brightness"]), 1, 5, "brightness")}
        effect = number(s["effect"], 0, lights.EFFECTS - 1, "effect")
        s = s if effect else dict(REST, **s)
        return {"effect": effect, "color": "#%02x%02x%02x" % rgb(s["color"]), "multicolour": bool(s.get("multicolour")),
                "brightness": number(s["brightness"], 1, 5, "brightness"), "speed": number(s["speed"], 1, 5, "speed"),
                "direction": number(s["direction"], 0, 3, "direction")}
    except KeyError as e:
        raise BadData("invalid lighting: no %s" % e)


def build(s):
    s = tidy(s)
    if s["effect"] == CUSTOM:
        return lights.pack(lights.PER_KEY, brightness=s["brightness"])
    if not s["effect"]:
        return lights.pack(0)
    return lights.pack(s["effect"], rgb(s["color"]), s["multicolour"], s["brightness"], s["speed"], s["direction"])


def parse(raw):
    """What the last program asked for, or None when no program ever did."""
    b = lights.unpack(raw)
    if b is None or not (b["effect"] < lights.EFFECTS or b["effect"] == lights.PER_KEY):
        return None
    if not b["effect"]:
        return {"effect": 0}
    brightness, speed = (b[k] if 1 <= b[k] <= 5 else REST[k] for k in ("brightness", "speed"))
    if b["effect"] == lights.PER_KEY:
        return {"effect": CUSTOM, "brightness": brightness}
    return {"effect": b["effect"], "color": "#%02x%02x%02x" % b["colour"], "multicolour": b["multicolour"],
            "brightness": brightness, "speed": speed, "direction": b["direction"] & 3}


def count(new, old):
    """How many settings change: only the ones that both of them have."""
    return sum(new[k] != old[k] for k in new if k in old)
