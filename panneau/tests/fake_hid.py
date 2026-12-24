"""fake_hid.py - hidapi over fake keyboards: the real gk600/hw code runs, without hardware.

It copies what the panel relies on, as read in the sources of hidapi 0.15 for Windows:
  - the HID path tells the model and the port, not the keyboard: an identical one in the same port has the same path;
  - a handle belongs to the keyboard it was opened on. Once that one left, every exchange fails, for good, whatever
    is plugged in afterwards;
  - every handle gets its own copy of the reports the keyboard sends (the ACKs of the pages);
  - read and get_feature_report raise OSError when they fail, write and send_feature_report return -1;
  - a keyboard that has just left may still be listed, and opened, for a moment (seen on a real one).

Usage:  usb = FakeHid(); usb.plug(keyboard); sys.modules["hid"] = usb"""

import collections
import threading
import time
import types

COLLECTIONS = ((0x0001, 0), (0xFF68, 2), (0xFF13, 3))          # usage page, interface


class Stay:
    """One keyboard, from the moment it is plugged in until it leaves."""

    def __init__(self, keyboard, port):
        self.keyboard, self.port, self.there = keyboard, port, True

    def path(self, interface):
        i = self.keyboard.info
        return b"\\\\?\\hid#vid_%04x&pid_%04x&mi_%02d#port%d" % (i["vid"], i["pid"], interface, self.port)


class FakeHid(types.ModuleType):
    def __init__(self):
        super().__init__("hid")
        self.stays, self.handles, self.refuse, self.opened = {}, [], False, 0
        self.next = None                                        # plugged in after a restart instead of the same one
        self.panel, self.bus = None, threading.Condition()

    # ------------------------------------------------------------ what the user does
    def plug(self, keyboard, port=1):
        with self.bus:
            self.stays[port] = Stay(keyboard, port)

    def unplug(self, port=1, ghost=0.0):
        """ghost: for how many seconds Windows still shows it, although nothing answers any more."""
        with self.bus:
            stay = self.stays.get(port)
            if stay:
                stay.there = False
            self.bus.notify_all()                               # whoever is reading learns it now
        if stay and ghost:
            threading.Timer(ghost, self._vanish, (port, stay)).start()
        elif stay:
            self._vanish(port, stay)

    def _vanish(self, port, stay):
        with self.bus:
            if self.stays.get(port) is stay:
                del self.stays[port]

    def fail(self):
        """Every open handle dies, although the keyboard has not moved."""
        with self.bus:
            for h in self.handles:
                h.dead = True
            self.bus.notify_all()

    def swap(self, keyboard, port=1):
        """Out, and another one in the same port, before anybody looks at the bus. USB itself waits a tenth of a
        second at least before it talks to a keyboard just plugged in: no hand can be faster than this."""
        self.unplug(port)
        time.sleep(0.1)
        self.plug(keyboard, port)

    # ------------------------------------------------------------ hidapi
    def enumerate(self, vendor_id=0, product_id=0):
        job = self.panel.job if self.panel else None
        if job and job.phase == "cycle_off":                    # the job asks for it: off, then on again
            for port, stay in list(self.stays.items()):
                self.unplug(port)
                stay.keyboard.restart()
                self.later = (port, self.next or stay.keyboard)
            return []
        if job and job.phase == "cycle_on" and not self.stays:
            self.plug(self.later[1], self.later[0])
        with self.bus:
            return [{"vendor_id": s.keyboard.info["vid"], "product_id": s.keyboard.info["pid"], "serial_number": "",
                     "release_number": s.keyboard.info["version"], "product_string": s.keyboard.info["product"],
                     "usage_page": page, "usage": 1, "interface_number": interface, "path": s.path(interface)}
                    for s in self.stays.values() for page, interface in COLLECTIONS
                    if vendor_id in (0, s.keyboard.info["vid"])]

    def device(self):
        return Handle(self)


class Handle:
    def __init__(self, usb):
        self.usb, self.stay, self.interface, self.dead = usb, None, None, False
        self.reports = collections.deque(maxlen=64)

    def open_path(self, path):
        with self.usb.bus:
            for s in self.usb.stays.values():
                for _, interface in COLLECTIONS:
                    if s.path(interface) == path and not self.usb.refuse:
                        self.stay, self.interface = s, interface
                        self.usb.handles.append(self)
                        self.usb.opened += 1
                        return
        raise OSError("open failed")

    def close(self):
        with self.usb.bus:
            self.stay = None
            if self in self.usb.handles:
                self.usb.handles.remove(self)

    def set_nonblocking(self, on):
        pass

    def _there(self):
        if self.stay is None:
            raise ValueError("not open")
        return self.stay.there and not self.dead

    def send_feature_report(self, data):
        if not self._there():
            return -1
        self.stay.keyboard.set_feature(data[1:])
        return len(data)

    def get_feature_report(self, report_id, size):
        if not self._there():
            raise OSError("read error")
        return [report_id] + list(self.stay.keyboard.get_feature())[:size - 1]

    def write(self, data):
        if not self._there():
            return -1
        kb = self.stay.keyboard
        with self.usb.bus:
            same = [h for h in self.usb.handles if h.stay is self.stay and h.interface == self.interface]
            if len(same) != 1:
                kb.faults.append("page written with %d handles open" % len(same))
            kb.write_page(data[1:])
            ack = kb.read_ack(0)
            if ack:
                for h in same:
                    h.reports.append(ack)
            self.usb.bus.notify_all()
        return len(data)

    def read(self, size, timeout_ms=0):
        end = time.monotonic() + timeout_ms / 1000.0
        with self.usb.bus:
            while True:
                if not self._there():
                    raise OSError("read error")
                if self.reports:
                    return list(self.reports.popleft())[:size]
                left = end - time.monotonic()
                if left <= 0:
                    return []
                self.usb.bus.wait(left)
