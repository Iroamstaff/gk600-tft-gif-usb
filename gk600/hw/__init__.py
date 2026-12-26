# SPDX-License-Identifier: MIT
"""gk600.hw - the keyboard, and nothing else: USB, commands, memory map, models. See README.md.

Rules (checked by panneau/tests/test_hw.py): this package imports the standard library, hidapi and itself; it is
the only one that imports hidapi, builds 04 xx frames or knows a screen address; every error has a code."""

from . import actions, blocks, devices, keys, lights, memmap, protocol, usb
from .errors import CODES, HwError, NotSupported
from .link import Event, Link
from .usb import HidTransport, UsbBackend

__all__ = ["CODES", "Event", "HidTransport", "HwError", "Link", "NotSupported", "UsbBackend",
           "actions", "blocks", "devices", "keys", "lights", "memmap", "protocol", "usb"]
