#!/usr/bin/env python3
"""
gk600_parts.py - the parts of the panel that are not a folder of gk600/features yet, shown to the board (gk600/core)
like the ones that are: is something waiting to be sent, what does the keyboard hold, did the last write fail?

    Block   keys, Fn layer, macros: a block of the keyboard's own memory

Each one goes away the day it gets its folder. parse() says what any block means in the words of the profiles.
"""

import gk600_config as cfg
from gk600.core import BadData, changes


def parse(part, data):
    """What a block means, in the words of the older page and of the profiles."""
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
    kind, group, region, needs, settings, actions, greets = "block", "keyboard", None, {"blocks"}, {}, (), False

    def __init__(self, name, order):
        self.id, self.order = name, order

    def build(self, data):
        """Page data -> its block."""
        if self.id == "macros":
            if not isinstance(data.get("macros"), list):
                raise BadData("invalid macros")
            return cfg.build_macros(data["macros"])
        if not isinstance(data.get("actions"), dict):
            raise BadData("invalid keys")
        return cfg.build_keys(data["actions"])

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
        return None if v is None else {"macros" if self.id == "macros" else "actions": v}

    def difference(self, data, copies, live):
        new, old = self.build(data), copies.get(self.id)
        return None if old is None else changes(parse(self.id, new), parse(self.id, old))

    def same(self, a, b):
        return True

    def write(self, t, copies, data):
        copies.write(t, self.id, self.build(data))

    def reads(self):
        return (self.id,)


BLOCKS = (Block("keys", 30), Block("fnkeys", 31), Block("macros", 40))
