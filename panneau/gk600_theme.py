"""
gk600_theme.py - the screen themes are a feature of their own now: gk600/features/theme (what a theme is, the bytes of
the screen it makes, its shared file, the gallery). The built-in ones stay in themes/ (see themes/README.md).

Their names are repeated here for the scripts that use them, with what these scripts always had: the folder of the
built-in themes, and the standby clock (gk600/features/clock), which another feature reads.
"""
import os

import gk600_clock as gc
from gk600.features.theme import drawing, sharing, themes
from gk600.features.theme.drawing import MENUS_END
from gk600.features.theme.sharing import ID_RE, MAX_ENTRIES, MAX_ENTRY, MAX_GIF_FRAMES, MAX_PACK, MAX_TOTAL, NAME_RE, PACK_EXT  # noqa: F401
from gk600.features.theme.sharing import names_of as _names, pack, remove, sha256  # noqa: F401
from gk600.features.theme.themes import AREA_END, HOME_ADDR, HOME_H, HOME_SIZE, HOME_W, LANGS, ThemeError  # noqa: F401
from gk600.core import picture as screen_picture
from gk600.core.pictures import image as from_rgb565le, rgb565 as rgb565le  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
THEMES_DIR = os.path.join(HERE, "themes")


class Theme(themes.Theme):
    def clock(self, lang, **options):
        """The theme's standby clock with these delays and night hours, checked."""
        try:
            with open(self.file("clock", lang), "rb") as f:
                return gc.with_options(f.read(), **options)
        except (OSError, KeyError, ValueError) as e:
            raise ThemeError("theme %s: clock (%s)" % (self.id, e))


def _check_clock(data):
    gc.with_options(gc.verify(data).b)


def list_themes(folder=THEMES_DIR, user_folder=None):
    return themes.list_themes(folder, user_folder, Theme)


def find(theme_id, folder=THEMES_DIR, user_folder=None):
    return themes.find(theme_id, folder, user_folder, Theme)


def reference_map(folder=THEMES_DIR):
    return sharing.reference_map(folder)


def unpack(data, user_folder, folder=THEMES_DIR, expect=None):
    return sharing.unpack(data, user_folder, folder, {"clock": _check_clock}, expect, kind=Theme)


def compose(reference, theme, lang, picture=None, clock=None):
    """drawing.compose(), and the standby clock over it, if any."""
    image = drawing.compose(reference, theme, lang, picture)
    if not clock:
        return image
    if gc.BASE < AREA_END or len(clock) > gc.ROOM or gc.BASE + gc.ROOM > MENUS_END:
        raise ThemeError("clock outside its area")
    return image[:gc.BASE] + clock + image[gc.BASE + len(clock):]


def home_screen(image):
    """The home screen as the firmware draws it from a [0, 0x1A0000) image."""
    return screen_picture(image, "home")


def save_home_preview(image, path, scale=3):
    scr = home_screen(image)
    scr.resize((scr.width * scale, scr.height * scale), 0).save(path, "PNG")
