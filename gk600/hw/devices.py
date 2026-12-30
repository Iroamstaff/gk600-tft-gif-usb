# SPDX-License-Identifier: MIT
"""devices.py - which keyboards exist, and what may be written to each (devices.json).

A keyboard is described by a dict, as usb.UsbBackend.keyboards() gives it: vid, pid, family, name, product,
version (bcdDevice) and ctrl_path (its HID path, which changes with the USB port)."""

import json
import os

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "devices.json"), encoding="utf-8") as _f:
    DATA = json.load(_f)


def _hex(s):
    return int(s, 16)


USAGE_PAGE_CTRL = _hex(DATA["usage_pages"]["commands"])       # 64-byte feature reports (commands)
USAGE_PAGE_DATA = _hex(DATA["usage_pages"]["pages"])          # 4096-byte output reports + 64-byte input (ACK)
INTERFACES = (DATA["interfaces"]["commands"], DATA["interfaces"]["pages"])
KEYBOARDS = {(_hex(k["vid"]), _hex(k["pid"])): k for k in DATA["keyboards"]}
VENDORS = sorted({vid for vid, _ in KEYBOARDS})
VID = _hex(DATA["keyboards"][0]["vid"])                       # MSI
REFUSED = {(_hex(k["vid"]), _hex(k["pid"])): k["name"] for k in DATA["refused"]}
OWN_ART = {k["family"]: k["own_art"] for k in DATA["keyboards"] + [DATA["unknown"]] if k.get("own_art")}
VALIDATED = {_hex(v): name for k in DATA["keyboards"] for v, name in k.get("validated", {}).items()}
OTHER_PROGRAMS = tuple(DATA["other_programs"])
LIVE = {"fw.audio": "audio"}      # what a live feature may need, and its name in ff13.ABILITIES: bit 5 of 04 CC (0x00000020). The part
#                                   of ff13.Base that speaks for it has the same name


def family(vid, pid):
    """'gk600', 'frieren', 'sk80', or 'unknown' (same commands, never tested)."""
    return KEYBOARDS.get((vid, pid), DATA["unknown"])["family"]


def device_name(vid, pid):
    known = KEYBOARDS.get((vid, pid))
    return known["name"] if known else "UNKNOWN KEYBOARD %04X:%04X (same command set, untested)" % (vid, pid)


def firmware_name(version):
    return "V%X.%02X" % (version >> 8, version & 0xFF)


def kb_family(kb):
    return kb.get("family") or family(kb.get("vid", VID), kb["pid"])


def usb_ids(kb):
    return "%04X:%04X" % (kb.get("vid", VID), kb["pid"])


def device_key(kb):
    """Vendor, product and firmware. Two keyboards of the same model have the same key: see link.py."""
    return "%04X:%04X:%04X" % (kb.get("vid", VID), kb["pid"], kb.get("version") or 0)


def validated(kb):
    """04 38 writes were confirmed on a real keyboard with this firmware."""
    k = KEYBOARDS.get((kb.get("vid", VID), kb["pid"])) or {}
    return kb_family(kb) == k.get("family") and (kb.get("version") or 0) in {_hex(v) for v in k.get("validated", {})}


def may_have_clock(kb):
    """Only then are 04 CB, and 04 CC, 04 CD and 04 CE (ff13.py), sent: these firmwares show the version of the one they were
    made from. Whether it has them, only its answer tells."""
    k = KEYBOARDS.get((kb.get("vid", VID), kb["pid"])) or {}
    return bool(k.get("clock_firmware")) and kb.get("version") == _hex(k["clock_firmware"])


def needs(kb):
    """What the user must accept on this keyboard. 'all': before any command (untested device);
    'screen': before a 04 38 write. None, 'risk' or 'replace' (the write replaces its own artwork)."""
    fam = kb_family(kb)
    return {"all": "risk" if fam == "unknown" else None,
            "screen": "replace" if fam in OWN_ART else None if validated(kb) else "risk"}


def abilities(kb, found=()):
    """What this keyboard can be asked, in the words a feature's "needs" uses. "fw.clock" is a maybe: its version
    says so, and only the answer to 04 CB makes it sure. found: what its firmware said of itself (ff13.Base.abilities). The words
    of LIVE are never a guess: without that answer, this keyboard does not have them."""
    return ({"blocks", "gif.write", "screen.write"} | ({"fw.clock"} if may_have_clock(kb) else set())
            | {word for word, name in LIVE.items() if name in found})
