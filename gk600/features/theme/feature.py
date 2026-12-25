# SPDX-License-Identifier: MIT
"""A theme of the screen: home-screen icons, every menu, home picture, boot animation and GIF, in one style.

themes.py says what a theme is and finds the ones of this PC, drawing.py makes the bytes of the screen out of one,
sharing.py imports and exports them, gallery.py reads the ones the community shares.

What a write of the screen is made of (the theme, the layers of the other features, the user's own pictures) is put
together by the panel: one 04 38, one restart. Here: what that very write will show."""

from ...core import screen


def picture(image, name):
    """image: the bytes of the 04 38 write that is ready. None: this write does not hold that one."""
    return screen.picture(image, name)
