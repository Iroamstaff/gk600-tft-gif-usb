#!/usr/bin/env python3
"""
gk600_config.py - EXPERIMENTAL - keys, macros, per-key colours, keyboard settings and clock of the
MSI Forge GK600 TKL Wireless, over USB, without MSI's software.

What the bytes of each block mean. Sending and reading the blocks, the way MSI's own software does
(DeviceDriver.exe of the "MSI FORGE GK600 Driver 1.0.0.8") and with a check of every write, is in
gk600/hw/blocks.py. The keys and the Fn layer, the macros, the settings, the per-key colours and the lighting
are features of their own, in gk600/features. Their names are repeated here for the scripts that used them.

    block               write  read  packets  MCU flash (Frieren V1.17)
    keys, main layer     11     10     9      0x9400   4 bytes per key at key number x 4
    keys, Fn layer       27     26     9      0xAC00
    lighting effect      13     12     1      0x9800   effect 0x80 = per-key colours
    per-key colours      23     22     9      0x9C00   [key number, R, G, B] at key number x 4
    settings             17     16     1      0x9000
    macros               15     14    <=48    0xA000   opened with 04 19
    clock                28      -     1      (RAM and clock chip; the TKL firmware never draws it)

Limits the panel enforces (checked on the Frieren V1.17 firmware in an emulator):
  - macros: 48 packets at most. The firmware accepts 49, but the 49th packet erases the first
    page of the Fn layer (0xAC00), so MSI's own limit (about 3100 bytes) can damage it.
  - a block is refused before anything is sent when its size or its AA 55 end mark is wrong.

Usage (gk600_restore.py in ../restauration):
  python gk600_config.py read keys            show the main layer
  python gk600_config.py read colours         show the per-key colours
  python gk600_config.py backup FILE.json     save keys, colours, macros, lighting and settings
  python gk600_config.py clock                set the keyboard clock to this PC's time (MSI's "Time
                                              Syns"; the TKL screen does not show it, test use only)
"""

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "restauration"))
sys.path.insert(0, HERE)
import gk600_restore as g  # noqa: E402
import gk600_layout as lay  # noqa: E402
from gk600.hw.blocks import BLOCKS, MACRO_PACKETS, ORDER, READ_DELAY, TABLE, Block  # noqa: E402,F401
from gk600.hw.blocks import read_block, write_block  # noqa: E402,F401
from gk600.hw.actions import MACRO_SLOTS, pack as encode_action, unpack as decode_entry  # noqa: E402,F401
from gk600.hw.errors import NotSupported  # noqa: E402
from gk600.hw.keys import LAST as MAX_INDEX  # noqa: E402,F401
from gk600.core import keymap as _keymap  # noqa: E402
from gk600.core.keymap import pack as build_keys  # noqa: E402,F401
from gk600.core.schema import rgb as parse_colour  # noqa: E402,F401
from gk600.features.colours import feature as _colours  # noqa: E402
from gk600.features.colours.feature import pack as build_colours  # noqa: E402,F401
from gk600.features.lighting import feature as _lighting  # noqa: E402
from gk600.features.macros.feature import CAPACITY as _CAPACITY, DIRECTORY as MACRO_DIR  # noqa: E402,F401
from gk600.features.macros.feature import pack as build_macros, size as macro_bytes, unpack as parse_macros  # noqa: E402,F401
from gk600.features.macros.steps import BUTTONS as MACRO_BUTTONS, LONGEST as MAX_DELAY, SHORTEST as MIN_DELAY  # noqa: E402,F401
from gk600.features.settings.feature import SLEEP, build as build_settings, parse as parse_settings  # noqa: E402,F401
from gk600.hw.protocol import CLOSE, DATA_DELAY, OPEN, OPEN_MACROS, PACKET, REFRESH  # noqa: E402,F401
from gk600.hw.protocol import SET_TIME as CLOCK, set_time as set_clock  # noqa: E402,F401

__version__ = "0.2-experimental"


# ---------------------------------------------------------------- keys
def parse_keys(data):
    """576-byte layer -> {key number: setting} for every key that is not default."""
    if len(data) < TABLE:
        raise g.RestoreError("short key table", "internal")
    return _keymap.unpack(data)


def keys_valid(data):
    return len(data) >= TABLE and data[574:576] == b"\xAA\x55"


# ---------------------------------------------------------------- per-key colours
def parse_colours(data):
    """576-byte table -> {key number: "#rrggbb"} for the entries the keyboard holds."""
    if len(data) < TABLE:
        raise g.RestoreError("short colour table", "internal")
    return _colours.unpack(data)


def custom_mode(brightness):
    """Lighting block that switches the keyboard to its per-key colours (effect 0x80)."""
    return _lighting.build({"effect": "custom", "brightness": brightness})


def parse_lighting(data):
    """Lighting block -> {"effect": n | "custom", ...}. effect None: nothing valid stored."""
    held = _lighting.parse(data)
    return _lighting.tidy(held) if held else {"effect": None}


# ---------------------------------------------------------------- macros
def macro_capacity():
    """Largest macro data (directory included) that still fits in 48 packets with MSI's count."""
    return _CAPACITY


# ---------------------------------------------------------------- whole configuration
def parse(part, data):
    """What a block means, in the words of the older page and of the profiles. None: the keyboard cannot give it."""
    if data is None:
        return None
    if part in ("keys", "fnkeys"):
        return {str(k): v for k, v in parse_keys(data).items()} if keys_valid(data) else {}
    if part == "colours":
        return {str(k): v for k, v in parse_colours(data).items()} if keys_valid(data) else {}
    if part == "lighting":
        return parse_lighting(data)
    if part == "settings":
        return parse_settings(data)
    return parse_macros(data)


def read_all(t, parts=ORDER, log=print):
    """Reads what the keyboard holds. Returns ({part: parsed}, {part: raw bytes}, {part: error})."""
    parsed, raw, errors = {}, {}, {}
    for p in parts:
        try:
            data = read_block(t, p, log=log)
        except NotSupported as e:
            errors[p] = "not_supported"
            log(str(e))
            continue
        raw[p] = data
        if p in ("keys", "fnkeys"):
            parsed[p] = parse_keys(data) if keys_valid(data) else {}
        elif p == "colours":
            parsed[p] = parse_colours(data) if keys_valid(data) else {}
        elif p == "lighting":
            parsed[p] = parse_lighting(data)
        elif p == "settings":
            parsed[p] = parse_settings(data)
        elif p == "macros":
            parsed[p] = parse_macros(data)
    return parsed, raw, errors


def _print_keys(actions):
    names = {k["idx"]: k["us"] for k in lay.keys("iso") + lay.keys("ansi")}
    if not actions:
        print("  every key does its normal job")
    for idx, a in sorted(actions.items()):
        print("  %-10s %s" % (names.get(idx, "#%d" % idx), json.dumps(a)))


def main(argv=None):
    ap = argparse.ArgumentParser(description="GK600 TKL keys, colours, macros, settings (experimental)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="show a block the keyboard holds")
    r.add_argument("part", choices=ORDER)
    b = sub.add_parser("backup", help="save everything the keyboard holds to a JSON file")
    b.add_argument("file")
    sub.add_parser("clock", help="set the keyboard clock to this PC's time")
    args = ap.parse_args(argv)
    info = g.select_keyboard(log=print)
    t = g.HidTransport(info)
    try:
        if args.cmd == "clock":
            set_clock(t)
            return 0
        parts = ORDER if args.cmd == "backup" else (args.part,)
        parsed, raw, errors = read_all(t, parts, log=lambda m: None)
    finally:
        t.close()
    if args.cmd == "read":
        p = args.part
        if p in errors:
            print("reading %s is not supported by this firmware" % p)
            return 1
        if p in ("keys", "fnkeys"):
            _print_keys(parsed[p])
        else:
            print(json.dumps(parsed[p], indent=1, ensure_ascii=False))
        return 0
    out = {"format": "gk600-backup", "version": 1, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
           "parsed": {k: v for k, v in parsed.items()}, "raw": {k: v.hex() for k, v in raw.items()},
           "unsupported": sorted(errors)}
    with open(args.file, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print("saved %s (%s)" % (args.file, ", ".join(sorted(raw)) or "nothing could be read"))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except g.RestoreError as e:
        print("ERROR:", e)
        sys.exit(2)
