#!/usr/bin/env python3
"""
gk600_parts.py - the parts of the panel that are not a folder of gk600/features yet, shown to the board (gk600/core)
like the ones that are: is something waiting to be sent, what does the keyboard hold, did the last write fail?

    Block   keys, Fn layer, per-key colours, lighting, macros: a block of the keyboard's own memory
    File    GIF, theme, home picture, boot animation: a file the user chose, which waits until it is written

Each one goes away the day it gets its folder.
"""

import gk600_config as cfg
import gk600_lighting as light
from gk600.core import BadData, changes


def lighting_block(s):
    """Lighting settings from the page -> (block, settings as stored)."""
    try:
        if s.get("effect") == "custom":
            brightness = int(s.get("brightness", 5))
            return cfg.custom_mode(brightness), {"effect": "custom", "brightness": brightness}
        effect = int(s["effect"])
        color = s["color"].lstrip("#")
        rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
        brightness, speed, direction = int(s["brightness"]), int(s["speed"]), int(s["direction"])
        multicolour = bool(s.get("multicolour"))
        data = light.payload(effect, rgb, brightness, speed, direction, multicolour)
    except (KeyError, ValueError, TypeError, AttributeError, light.g.RestoreError):
        raise BadData("invalid lighting settings")
    return data, {"effect": effect, "color": "#%02x%02x%02x" % rgb, "multicolour": multicolour,
                  "brightness": brightness, "speed": speed, "direction": direction}


def parse(part, data):
    """What a block means, in the words of the page and of the profiles."""
    if data is None:
        return None
    if part in ("keys", "fnkeys"):
        return {str(k): v for k, v in cfg.parse_keys(data).items()} if cfg.keys_valid(data) else {}
    if part == "colours":
        return {str(k): v for k, v in cfg.parse_colours(data).items()} if cfg.keys_valid(data) else {}
    if part == "lighting":
        return cfg.parse_lighting(data)
    if part == "settings":
        return cfg.parse_settings(data)
    return cfg.parse_macros(data)


class Block:
    kind, group, needs, settings, actions, greets = "block", "keyboard", {"blocks"}, {}, (), False

    def __init__(self, name, order):
        self.id, self.order = name, order

    def build(self, data):
        """Page data -> [(block, bytes)], in the order they are written."""
        if self.id in ("keys", "fnkeys"):
            if not isinstance(data.get("actions"), dict):
                raise BadData("invalid keys")
            return [(self.id, cfg.build_keys(data["actions"]))]
        if self.id == "colours":
            if not isinstance(data.get("colours"), dict):
                raise BadData("invalid colours")
            return [("colours", cfg.build_colours(data["colours"])),            # MSI's order: colours, then
                    ("lighting", cfg.custom_mode(int(data.get("brightness", 5))))]       # the per-key mode
        if self.id == "macros":
            if not isinstance(data.get("macros"), list):
                raise BadData("invalid macros")
            return [("macros", cfg.build_macros(data["macros"]))]
        return [("lighting", lighting_block(data)[0])]

    def _means(self, block, data):
        """What counts when two of them are compared: a key without a colour is as dark as a black one."""
        m = parse(block, data)
        return {k: c for k, c in m.items() if c != "#000000"} if block == "colours" else m

    # ------------------------------------------------------------ what the board asks
    def check(self, data):
        if not isinstance(data, dict):
            raise BadData("invalid data")
        return data

    def verify(self, data):
        self.build(data)

    def known(self, copies, live):
        return copies.get(self.id) is not None

    def held(self, copies, live):
        v = parse(self.id, copies.get(self.id))
        if v is None or self.id == "lighting":
            return v
        if self.id == "colours":
            mode = parse("lighting", copies.get("lighting")) or {}
            return {"colours": v, "brightness": mode.get("brightness", 5)}
        return {"macros" if self.id == "macros" else "actions": v}

    def difference(self, data, copies, live):
        block, new = self.build(data)[0]
        if copies.get(block) is None:
            return None
        n = changes(self._means(block, new), self._means(block, copies.get(block)))
        for block, new in self.build(data)[1:]:      # the colours only show in their own mode, with their brightness
            old = copies.get(block)
            n += old is not None and parse(block, new) != parse(block, old)
        return n

    def same(self, a, b):
        return True

    def write(self, t, copies, data):
        for block, new in self.build(data):
            copies.write(t, block, new)

    def reads(self):
        return (self.id,)


class File:
    kind, group, settings, actions, greets = "file", "screen", {}, (), False

    def __init__(self, name, order, needs):
        self.id, self.order, self.needs = name, order, {needs}

    def check(self, data):
        return data

    def known(self, copies, last):
        return last is not None

    def held(self, copies, last):
        return last

    def difference(self, data, copies, last):
        return 1                                     # a file is chosen, and it was not written since

    def reads(self):
        return ()


BLOCKS = (Block("lighting", 10), Block("colours", 20), Block("keys", 30), Block("fnkeys", 31), Block("macros", 40))
FILES = (File("gif", 10, "gif.write"), File("theme", 20, "screen.write"), File("home", 30, "screen.write"),
         File("boot", 40, "screen.write"))
