# SPDX-License-Identifier: MIT
"""The user's own picture on the home screen, instead of the one of the theme (or of MSI's dragon). picture.py says what
becomes of the file.

It goes in the region "home" of the screen's memory, so in the same write as the menus, the theme and everything else that
changes there: one 04 38, one restart. The panel puts them together, and shows the picture with the icons over it."""

from .picture import load


def prepare(path, options, preview):
    """The user's file, ready to be written. Nothing goes in `preview`: what the screen will show also depends on the icons
    that are written with it."""
    data, about = load(path, options["fill"])
    return {"layer": data, "info": about}
