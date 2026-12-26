#!/usr/bin/env python3
"""
gk600_lighting.py - EXPERIMENTAL - keyboard lighting (one effect for the whole keyboard) of the
MSI Forge GK600 TKL Wireless, over USB, without MSI's software.

The lighting is a feature of its own now: gk600/features/lighting (its settings, the names of the effects), on the 64
bytes described in gk600/hw/lights.py. The names it had here are repeated for the scripts that use them; this file is
the command line.

Protocol (64-byte feature reports on the command interface, usage page FF13), the way MSI's
software (DeviceDriver.exe 1.0.0.8) sends it, through gk600/hw/blocks.py:
    04 18                -> open                     (acknowledged: byte 3 = 01)
    04 13 .. byte 8 = 01 -> select the lighting block (acknowledged)
    64-byte settings     -> stored by the keyboard
    04 02                -> apply and close          (acknowledged; bytes 4-7 = sum read back,
                                                      checked against what was sent)
    04 F0                -> refresh, as MSI's software does

Source: the open-source GK600 panel "MSI-Forge-GK600-Software" (ahmettahaklc, MIT licence, see
THIRD_PARTY_NOTICES.md), which checked it on a GK600 and took it from the AULA F75 Max, a keyboard
of the same platform. The effect numbers follow the order of MSI's own software (strings 521 to
539 of its language files). On the Frieren V1.17 firmware run in an emulator, every step is
acknowledged and the keyboard stores the settings in its own memory (MCU flash): send them when
the user asks, not on every slider move.

Usage (gk600_restore.py in ../restauration):
  python gk600_lighting.py list
  python gk600_lighting.py static --color ff0000 --brightness 5
  python gk600_lighting.py rolling --speed 3 --multicolour
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "restauration"))
import gk600_restore as g  # noqa: E402
from gk600.core import BadData  # noqa: E402
from gk600.features.lighting import feature  # noqa: E402
from gk600.hw import blocks  # noqa: E402

__version__ = "0.1-experimental"


def _words(lang):
    with open(os.path.join(os.path.dirname(feature.__file__), lang + ".json"), encoding="utf-8") as f:
        return json.load(f)


def _effects(keys, en, fr):
    return [(k, en["effect.%d" % i], fr["effect.%d" % i].replace("\u2019", "'")) for i, k in enumerate(keys)]


# (id used here, English name in MSI's software, French name in traduction-fr)
EFFECTS = _effects(("off", "static", "singleon", "singleoff", "glittering", "falling", "colourful", "breath", "spectrum", "outward",
                    "scrolling", "rolling", "rotating", "explode", "launch", "ripples", "flowing", "pulsating", "tilt", "shuttle"),
                   _words("en"), _words("fr"))
DEFAULT = {"effect": 11, "color": (255, 0, 0), "multicolour": False, "brightness": 5, "speed": 3,
           "direction": 0}                      # rgb-keyboard.xml: default_mode 11, brightness 5, speed 3
DEFAULT_JSON = dict(DEFAULT, color="#ff0000")
LIGHT_BLOCK = blocks.BLOCKS["lighting"].write


def effect_index(name):
    for i, (key, en, fr) in enumerate(EFFECTS):
        if name.lower() in (key, en.lower(), fr.lower()):
            return i
    raise g.RestoreError("unknown effect %r (see: python gk600_lighting.py list)" % name, "bad_request")


def payload(effect, color, brightness, speed, direction, multicolour):
    try:
        return feature.build({"effect": effect, "color": color, "brightness": brightness, "speed": speed, "direction": direction,
                              "multicolour": multicolour})
    except BadData as e:
        raise g.RestoreError("%s (effect 0 to %d, brightness and speed 1 to 5, direction 0 to 3)" % (e, len(EFFECTS) - 1), "bad_request")


def set_lighting(t, effect, color, brightness, speed, direction, multicolour, log=print):
    """Sends one lighting setting. Raises RestoreError when the keyboard does not store it."""
    data = payload(effect, color, brightness, speed, direction, multicolour)
    blocks.write_block(t, "lighting", data, log=log)
    return data


def _color(text):
    s = text.strip().lstrip("#")
    if len(s) != 6:
        raise argparse.ArgumentTypeError("colour as RRGGBB, e.g. ff0000")
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        raise argparse.ArgumentTypeError("colour as RRGGBB, e.g. ff0000")


def main(argv=None):
    ap = argparse.ArgumentParser(description="GK600 TKL lighting (experimental)")
    ap.add_argument("effect", help="effect name or number, or 'list'")
    ap.add_argument("--color", type=_color, default="ff0000", help="RRGGBB (default ff0000)")
    ap.add_argument("--multicolour", action="store_true", help="all colours instead of one")
    ap.add_argument("--brightness", type=int, default=DEFAULT["brightness"], help="1 to 5")
    ap.add_argument("--speed", type=int, default=DEFAULT["speed"], help="1 to 5")
    ap.add_argument("--direction", type=int, default=DEFAULT["direction"], help="0 to 3")
    args = ap.parse_args(argv)
    if args.effect == "list":
        for i, (key, en, fr) in enumerate(EFFECTS):
            print("%2d  %-11s %-11s %s" % (i, key, en, fr))
        return 0
    try:
        effect = int(args.effect) if args.effect.isdigit() else effect_index(args.effect)
        info = g.select_keyboard(print)
        t = g.HidTransport(info)
        try:
            set_lighting(t, effect, args.color, args.brightness, args.speed, args.direction,
                         args.multicolour)
        finally:
            t.close()
        print("Done: %s" % EFFECTS[effect][1])
        return 0
    except g.RestoreError as e:
        print("ERROR: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
