# SPDX-License-Identifier: MIT
"""What each key does while Fn is held: the Fn layer (block 04 27, read with 04 26). How it is written, and what it has in common with
the main layer, is in core/keymap.py; what a key can do is in hw/actions.py. A key that was given nothing here keeps what the
keyboard itself does with Fn: the media keys, the lighting, the screen."""

from ...core.keymap import build, check, count, parse  # noqa: F401
