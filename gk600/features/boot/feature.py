# SPDX-License-Identifier: MIT
"""The user's own boot animation: what the screen plays when the keyboard is switched on, instead of the one of the theme
(or of MSI's logo). area.py says how the keyboard keeps it: 72 slots, no more.

It goes in the region "boot" of the screen's memory, the last one of a 04 38 write: everything before it is written again
with it, in one go and with one restart. The panel puts them together."""

from . import area


def prepare(path, options, preview):
    """The user's file, ready to be written. Nothing goes in `preview`: picture() shows it once it is with the rest."""
    data, about = area.encode(path, options["fill"])
    return {"layer": data, "info": about}


def picture(blob, name):
    """The animation as the screen will play it, from the very bytes that are ready to be written, whoever made them: the
    file of the user, or the theme."""
    return area.film(blob)
