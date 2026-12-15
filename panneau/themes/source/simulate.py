"""Draw the home screen the way the firmware does: blits from the flash image, nothing else."""
import os
import sys
import numpy as np
from PIL import Image
from draw import sheet

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

ICON = {"bat": [0x7800, 0x7A8A, 0x7D14, 0x7F9E, 0x8228, 0x84B2], "charge": 0xF1CC,
        "conn": {("bt", 1): 0x873C, ("bt", 2): 0x913C, ("bt", 3): 0x9B3C, (None, None): 0xA53C,
                 ("24g", 1): 0xAF3C, ("24g", 2): 0xB93C, ("24g", 3): 0xC33C,
                 ("usb", 1): 0xCD3C, ("usb", 2): 0xD73C, ("usb", 3): 0xE13C},
        "A": (0xEB3C, 0xEE84), "1": (0xF456, 0xF79E), "lock": (0x10176, 0x104BE), "MAC": 0xFAE6, "WIN": 0xFE2E}


def blit(scr, data, addr, w, h, x, y):
    a = np.frombuffer(data[addr:addr + w * h * 2], dtype="<u2").reshape(h, w)
    rgb = np.stack([((a >> 11) & 31) * 255 // 31, ((a >> 5) & 63) * 255 // 63, (a & 31) * 255 // 31], -1)
    scr.paste(Image.fromarray(rgb.astype(np.uint8)), (x, y))


def home(data, conn=("usb", 2), bat="charge", caps=True, num=False, lock=False, os_="WIN"):
    scr = Image.new("RGB", (160, 96))
    blit(scr, data, 0, 160, 96, 0, 0)
    blit(scr, data, 0x17A1CE, 160, 65, 0, 0)
    blit(scr, data, ICON["charge"] if bat == "charge" else ICON["bat"][bat], 25, 13, 131, 10)
    blit(scr, data, ICON["conn"][conn], 64, 20, 26, 71)
    blit(scr, data, ICON[os_], 21, 20, 4, 71)
    blit(scr, data, ICON["lock"][lock], 21, 20, 92, 71)
    blit(scr, data, ICON["A"][caps], 21, 20, 113, 71)
    blit(scr, data, ICON["1"][num], 21, 20, 135, 71)
    return scr


if __name__ == "__main__":
    items = []
    for f in sys.argv[1:]:
        d = open(f, "rb").read()
        items.append((home(d).convert("RGBA"), f.split("/")[-1] + " usb/charge"))
        items.append((home(d, ("24g", 1), 3, False, True, True, "MAC").convert("RGBA"), "2.4G, 3/5"))
        items.append((home(d, ("bt", 3), 1, False, False, False).convert("RGBA"), "BT3, 1/5"))
    sheet(items, 3, scale=3).save(os.path.join(OUT, "simulated_home.png"))
