"""Every image the GK600 screen draws from [0x000000, 0x1A0000), as found in a healthy GK600's flash.

Sources: the draw calls of the Frieren V1.17 firmware (same platform, same flash layout; addresses,
sizes and positions of the small icons) and the public dump of a healthy GK600 (Flonfli), where each
of these regions decodes to the expected picture. Regions not listed here (a font at 0x10D466, two
16 x 15 icons at 0x10806 and 0x178BC6, an unused 78 x 67 picture at 0x183FCE) are kept from the dump.

RGB565 little-endian, row by row.
"""

FULL = (160, 96)
HALF = (160, 59)        # pairing frames, drawn at (0, 0) over their full screen

# (address, (w, h), key, params) ; params describe what to draw
RES = []


def _add(addr, size, key, **params):
    RES.append((addr, size, key, params))


# home screen ------------------------------------------------------------------------
_add(0x000000, FULL, "home_bg")
_add(0x007800, (25, 13), "battery", level=0)
for i, a in enumerate((0x007A8A, 0x007D14, 0x007F9E, 0x008228, 0x0084B2), start=1):
    _add(a, (25, 13), "battery", level=i)
_add(0x00F1CC, (25, 13), "battery", level="charge")
for a, active, bt in ((0x00873C, "bt", 1), (0x00913C, "bt", 2), (0x009B3C, "bt", 3), (0x00A53C, None, None),
                      (0x00AF3C, "24g", 1), (0x00B93C, "24g", 2), (0x00C33C, "24g", 3),
                      (0x00CD3C, "usb", 1), (0x00D73C, "usb", 2), (0x00E13C, "usb", 3)):
    _add(a, (64, 20), "connection", active=active, bt=bt)
for a, kind, on in ((0x00EB3C, "A", False), (0x00EE84, "A", True), (0x00F456, "1", False),
                    (0x00F79E, "1", True), (0x00FAE6, "MAC", True), (0x00FE2E, "WIN", True),
                    (0x010176, "lock", False), (0x0104BE, "lock", True)):
    _add(a, (21, 20), "indicator", kind=kind, on=on)

# the selection bars the firmware draws under the chosen menu item (see layout.py): 240 plain
# pixels, read from 0x10806 (49 x 2), 0x1092C (20 x 3, 15 x 2, 20 x 2) and 0x109A4 (11 x 2)
_add(0x010806, (160, 1), "bar")
_add(0x010946, (80, 1), "bar")

# full screens, first set (MSI: Chinese interface, no titles; here the same as the second set) --
_add(0x0109E6, FULL, "gauge", kind="light", pct=0)
for i, a in enumerate((0x0181E6, 0x01F9E6, 0x0271E6, 0x02E9E6, 0x0361E6), start=1):
    _add(a, FULL, "gauge", kind="light", pct=20 * i)
for i, a in enumerate((0x03D9E6, 0x0451E6, 0x04C9E6, 0x0541E6, 0x05B9E6, 0x0631E6)):
    _add(a, FULL, "gauge", kind="speed", pct=20 * i)
for i, a in enumerate((0x06A9E6, 0x0721E6, 0x0799E6, 0x0811E6, 0x0889E6)):
    _add(a, FULL, "effects", page=i, titled=False)
_add(0x0901E6, FULL, "colours", titled=False)
_add(0x0979E6, FULL, "connect", titled=False)
# pairing: Bluetooth then 2.4 GHz; one full screen each, three 160 x 59 wave frames each
_add(0x09F1E6, HALF, "pairing", mode="bt", waves=1)
_add(0x0A3BA6, FULL, "pairing", mode="bt", waves=1)
_add(0x0AB3A6, HALF, "pairing", mode="bt", waves=2)
_add(0x0AFD66, HALF, "pairing", mode="bt", waves=3)
_add(0x0B4726, HALF, "pairing", mode="24g", waves=1)
_add(0x0B90E6, FULL, "pairing", mode="24g", waves=1)
_add(0x0C08E6, HALF, "pairing", mode="24g", waves=2)
_add(0x0C52A6, HALF, "pairing", mode="24g", waves=3)
_add(0x0C9C66, FULL, "check", ok=True)
_add(0x0D1466, FULL, "check", ok=False)
_add(0x0D8C66, FULL, "config", page=0, titled=False)
_add(0x0E0466, FULL, "config", page=1, titled=False)
_add(0x0E7C66, FULL, "config", page=2, titled=False)
_add(0x0EF466, FULL, "config", page=3, titled=False)
_add(0x0F6C66, FULL, "system", titled=False)
_add(0x0FE466, FULL, "volume", titled=False)
_add(0x105C66, FULL, "language", titled=False)

# full screens, second set (titled) -----------------------------------------------
for i, a in enumerate((0x10FBC6, 0x1173C6, 0x11EBC6, 0x1263C6, 0x12DBC6)):
    _add(a, FULL, "effects", page=i, titled=True)
_add(0x1353C6, FULL, "colours", titled=True)
_add(0x13CBC6, FULL, "connect", titled=True)
for i, a in enumerate((0x1443C6, 0x14BBC6, 0x1533C6, 0x15ABC6)):
    _add(a, FULL, "config", page=i, titled=True)
_add(0x1623C6, FULL, "system", titled=True)
_add(0x169BC6, FULL, "volume", titled=True)
_add(0x1713C6, FULL, "language", titled=True)

# volume key flashes, drawn over the volume screens --------------------------------
_add(0x178DA6, (39, 22), "vol_key", which="+", lit=False, x=113, y=40)
_add(0x17945A, (39, 22), "vol_key", which="+", lit=True, x=113, y=40)
_add(0x179B0E, (27, 16), "vol_key", which="-", lit=False, x=8, y=43)
_add(0x179E6E, (27, 16), "vol_key", which="-", lit=True, x=8, y=43)

# the home picture (the dragon) ----------------------------------------------------
_add(0x17A1CE, (160, 65), "home_picture")

POSITIONS = {"battery": (131, 10), "os": (4, 71), "connection": (26, 71), "lock": (92, 71),
             "A": (113, 71), "1": (135, 71)}
END = 0x1A0000


def check_layout():
    """No overlap, everything inside [0, END)."""
    spans = sorted((a, a + w * h * 2, k) for a, (w, h), k, _ in RES)
    for (a0, e0, k0), (a1, e1, k1) in zip(spans, spans[1:]):
        assert e0 <= a1, (hex(a0), k0, hex(a1), k1)
    assert spans[-1][1] <= END
    return spans
