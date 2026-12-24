# SPDX-License-Identifier: MIT
"""locks.py - what may be written to which keyboard, and what the user accepted.

gk600/hw/devices.py says what each keyboard needs before a write: nothing, "risk" (never confirmed on a real one)
or "replace" (its screen holds artwork that no public backup can bring back). The user lifts a lock by typing a
word in the warning. It holds for the keyboard on the cable, until another one comes or the panel stops: nothing
about it is written on the disk."""

from ..hw import devices
from .errors import CoreError

WORDS = {"risk": ("RISQUE", "RISK"), "replace": ("REMPLACER", "REPLACE")}
RANK = {None: 0, "risk": 1, "replace": 2}


class Locks:
    def __init__(self, log=lambda m: None):
        self.log = log
        self.accepted = None                    # {"key", "level"}, in memory only

    # ------------------------------------------------------------ what the user does
    def accept(self, found, word, key):
        """`found`: the keyboards on the cable; `key`: the one the warning was about. Returns the level."""
        if len(found) != 1:
            raise CoreError("plug in exactly one keyboard", "risk_word")
        kb = found[0]
        if key != devices.device_key(kb):
            raise CoreError("keyboard changed: read the warning again", "risk_changed")
        needed = [level for level in devices.needs(kb).values() if level]
        if not needed:
            raise CoreError("nothing is locked on this keyboard", "risk_word")
        said = str(word or "").strip().upper()
        level = next((lvl for lvl, words in WORDS.items() if said in words), None)
        if RANK[level] < min(RANK[lvl] for lvl in needed):
            raise CoreError("type the word shown in the warning", "risk_word")
        self.accepted = {"key": devices.device_key(kb), "level": level}
        self.log("RISK MODE: accepted by the user (%s) for %s %s, firmware %s, family %s" % (
            level, kb.get("name"), devices.usb_ids(kb), devices.firmware_name(kb.get("version") or 0), devices.kb_family(kb)))
        return level

    def clear(self):
        if self.accepted:
            self.log("RISK MODE: ended by the user, locks back")
        self.accepted = None

    def arrived(self, kb):
        """A keyboard came: what was accepted for another model or firmware does not hold for this one."""
        if self.accepted and self.accepted["key"] != devices.device_key(kb):
            self.accepted = None
            self.log("risk mode ended: the keyboard changed")

    # ------------------------------------------------------------ what the session asks
    def level(self, kb):
        a = self.accepted
        return a["level"] if a and a["key"] == devices.device_key(kb) else None

    def missing(self, kb, screen=False):
        """What the user still has to accept: None, "risk" or "replace". screen: for a 04 38 write."""
        need = devices.needs(kb)
        need = max(need["all"], need["screen"] if screen else None, key=RANK.get)
        return need if RANK[self.level(kb)] < RANK[need] else None

    def open_to(self, kb):
        """True when this keyboard may be talked to at all."""
        return bool(kb) and not self.missing(kb)

    def check(self, kb, task=None):
        """Before anything is sent. `task`: a long write, which notes the keyboard and the lock lifted for it."""
        need, have = devices.needs(kb)["all"], self.level(kb)
        if not self.open_to(kb):
            raise CoreError("untested keyboard %s: accept the risk first" % devices.usb_ids(kb), "risk_needed")
        if task:
            task.keyboard, task.risk = dict(kb), task.risk or (have if need else None)

    def check_screen(self, kb, task):
        """Before a 04 38 write, which also puts a standard GK600's menus and icons back."""
        self.check(kb, task)
        need, have, family = devices.needs(kb)["screen"], self.level(kb), devices.kb_family(kb)
        firmware = devices.firmware_name(kb.get("version") or 0)
        if RANK[have] < RANK[need]:
            if need == "replace":
                raise CoreError("%s: this write would replace the artwork of its screen with a standard GK600's, for good"
                                % devices.OWN_ART.get(family, family), "frieren" if family == "frieren" else "foreign_art")
            raise CoreError("firmware %s has not been validated for this write" % firmware, "not_validated")
        if need and not task.told:                   # asked before the restart, then again after it: said once
            self.log("RISK MODE: %s on %s, firmware %s, accepted by the user (%s)" % (task.kind, kb.get("name"), firmware, have))
        if need:
            task.risk, task.told = have, True
