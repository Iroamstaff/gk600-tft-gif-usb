"""Where the menus' items must sit: the firmware draws its selection bar at fixed places.

The bars below were traced from the real firmware code (Frieren V1.17, display elements 0x1D-0x20,
0x22-0x2A, 0x37-0x3F, 0x57, 0x5B, 0x5C, 0x68), the same for both menu sets (Chinese and English
interface). The bar is a plain picture from the screen's flash, drawn opaque under the selected
item, so each item must end just above its bar, centred on it, as in MSI's own pictures.
Positions in pixels; a bar covers [x, x + w) x [y, y + h).
"""

BARS = {
    "effects": [(36, 46, 20, 3), (108, 46, 20, 3), (36, 80, 20, 3), (108, 80, 20, 3)],
    "colours": [(15, 50, 11, 2), (45, 50, 11, 2), (75, 50, 11, 2), (105, 50, 11, 2), (135, 50, 11, 2),
                (15, 85, 11, 2), (45, 85, 11, 2), (75, 85, 11, 2), (105, 85, 11, 2)],
    "connect": [(30, 52, 15, 2), (72, 52, 15, 2), (114, 52, 15, 2), (30, 84, 15, 2), (72, 84, 15, 2), (114, 84, 15, 2)],
    "config": [(23, 79, 49, 2), (90, 79, 49, 2)],
    "config_one": [(55, 79, 49, 2)],          # page 4 of the Chinese-interface set: one item
    "system": [(38, 70, 20, 2), (100, 70, 20, 2)],
    "language": [(42, 78, 20, 2), (100, 78, 20, 2)],
}
BAR_PIXELS = (0x010806, 0x0109E6)            # the bars' pictures: 240 plain pixels, white in MSI's dump


def centre(bar):
    x, y, w, h = bar
    return x + w / 2


# item places that go with the bars (x, y, w, h): each ends 2 or 3 pixels above its bar
PILLS = [(14, 26, 64, 18), (86, 26, 64, 18), (14, 59, 64, 18), (86, 59, 64, 18)]       # effects
COLOUR_CENTRES = [(centre(b), 38.5 if b[1] == 50 else 73.5) for b in BARS["colours"]]   # radius up to 10
CONNECT_CENTRES = [(centre(b), 40 if b[1] == 52 else 72) for b in BARS["connect"]]      # 22 x 20 frames
CONFIG_X = [centre(b) for b in BARS["config"]]                                           # 47.5, 114.5
CONFIG_ONE_X = centre(BARS["config_one"][0])                                             # 79.5
CONFIG_ICON_Y, CONFIG_LABEL_Y = 45, 72                # medallion centre, label centre (bar at 79)
SYSTEM_X, SYSTEM_Y = [centre(b) for b in BARS["system"]], 55.5     # 31 x 25 boxes, bar at 70
LANGUAGE_X, LANGUAGE_Y, LANGUAGE_LABEL_Y = [centre(b) for b in BARS["language"]], 45, 70.5   # bar at 78
DOTS_Y = 90


def check(boxes, bars, gap=(1, 4)):
    """Each item box (x0, y0, x1, y1), drawn pixels inclusive, ends `gap` pixels above its bar,
    centred on it within a pixel."""
    for (x0, y0, x1, y1), (bx, by, bw, bh) in zip(boxes, bars):
        assert gap[0] <= by - 1 - y1 <= gap[1], ((x0, y0, x1, y1), (bx, by))
        assert abs((x0 + x1 + 1) / 2 - (bx + bw / 2)) <= 1.0, ((x0, y0, x1, y1), (bx, by))
