#!/usr/bin/env python3
"""
gk600_clock.py - the standby clock is a feature of its own now: gk600/features/clock (its format, its pictures, its
settings), and its commands are in gk600/hw/protocol.py. Their names are repeated here for the scripts that use them.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gk600.features.clock.resource import BASE, DEFAULTS, GROUPS, H, HEAD, MAGIC, ROOM, TRAILER, VERSION, W, WORDS  # noqa: E402,F401
from gk600.features.clock.resource import Clock, blend, check_options, pack, rgb565, verify, with_options  # noqa: E402,F401
from gk600.hw.protocol import CLOCK as OP, CLOCK_MODES as MODES, HIDE, SHOW, STATE, ask_clock as ask  # noqa: E402,F401
