# SPDX-License-Identifier: MIT
"""usb.py - the keyboard on its USB cable, through hidapi. No other file of the project imports `hid`.

Two HID collections matter: FF13 (interface 3, 64-byte feature reports: the commands) and FF68 (interface 2,
4096-byte output reports: the pages, and 64-byte input reports: their ACK). hidapi wants report ID 0 in front
of what is sent, and gives it back in front of feature reports."""

import os
import subprocess
import threading
import time

from . import devices, memmap
from .devices import USAGE_PAGE_CTRL, USAGE_PAGE_DATA
from .errors import HwError

PACKET = 64
_library = threading.Lock()      # hidapi keeps its last global error in one place for all threads: one call at a time


def _hid():
    try:
        import hid  # pip install hidapi
    except ImportError:
        raise HwError("Python module 'hid' missing: run  pip install hidapi", "failed")
    return hid


def _entries(vid=0):
    """Every HID collection on the PC, or only one maker's."""
    hid = _hid()
    with _library:
        return hid.enumerate(vid, 0)


def _opened(path):
    dev = _hid().device()
    with _library:
        dev.open_path(path)
    return dev


# ---------------------------------------------------------------- what is plugged in
def enumerate_keyboards(include_unknown=False):
    """{(pid, serial): [hid entries]} for the known keyboards; with include_unknown, also any other
    device that exposes this platform's two collections (FF13 commands + FF68 pages), keyed
    (vid, pid, serial). Known keyboards keep their (pid, serial) key."""
    groups = {}
    for d in (_entries() if include_unknown else [e for v in devices.VENDORS for e in _entries(v)]):
        vid, pid = d.get("vendor_id", devices.VID), d["product_id"]
        if (vid, pid) in devices.REFUSED:
            continue
        groups.setdefault((vid, pid, d.get("serial_number") or ""), []).append(d)
    found = {}
    for (vid, pid, serial), entries in groups.items():
        pages = [e.get("usage_page") for e in entries]
        signature = pages.count(USAGE_PAGE_CTRL) == 1 and pages.count(USAGE_PAGE_DATA) == 1
        known = devices.KEYBOARDS.get((vid, pid))
        if known and (signature or not known.get("check_collections")):   # 05AC:024F is also an Apple PID
            found[(pid, serial)] = entries
        elif include_unknown and signature:
            found[(vid, pid, serial)] = entries
    return found


def key_ids(key, entries):
    """(vid, pid) of an enumerate_keyboards() entry."""
    if len(key) == 3:
        return key[0], key[1]
    return entries[0].get("vendor_id", devices.VID), key[0]


def incompatible_present():
    """Names of plugged keyboards of the same family that this tool must not drive."""
    names = []
    for vid in sorted({v for v, _ in devices.REFUSED}):
        for d in _entries(vid):
            n = devices.REFUSED.get((vid, d["product_id"]))
            if n and n not in names:
                names.append(n)
    return names


def other_programs_running():
    """Windows: programs that also talk to the keyboard and could interleave commands. Reads tasklist as
    bytes, so its code page (accents, separators) can never break the check."""
    if os.name != "nt":
        return []
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:
        return []
    text = out.decode("latin-1").lower()
    return [p for p in devices.OTHER_PROGRAMS if '"%s"' % p.lower() in text]


def win_caps(path):
    """Windows only: HIDP_CAPS report lengths of one collection.
    Returns None when not on Windows or when the query fails (advisory check)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class HIDP_CAPS(ctypes.Structure):
            _fields_ = [("Usage", wintypes.USHORT), ("UsagePage", wintypes.USHORT),
                        ("InputReportByteLength", wintypes.USHORT),
                        ("OutputReportByteLength", wintypes.USHORT),
                        ("FeatureReportByteLength", wintypes.USHORT),
                        ("Reserved", wintypes.USHORT * 17),
                        ("Fields", wintypes.USHORT * 10)]
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        hidd = ctypes.WinDLL("hid")
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        hidd.HidD_GetPreparsedData.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
        hidd.HidD_GetPreparsedData.restype = wintypes.BOOLEAN
        hidd.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
        hidd.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
        p = path.decode() if isinstance(path, bytes) else path
        h = k32.CreateFileW(p, 0, 3, None, 3, 0, None)
        if h is None or h == ctypes.c_void_p(-1).value:
            return None
        try:
            pp = ctypes.c_void_p()
            if not hidd.HidD_GetPreparsedData(h, ctypes.byref(pp)):
                return None
            caps = HIDP_CAPS()
            hidd.HidP_GetCaps(pp, ctypes.byref(caps))
            hidd.HidD_FreePreparsedData(pp)
            return (caps.UsagePage, caps.InputReportByteLength,
                    caps.OutputReportByteLength, caps.FeatureReportByteLength)
        finally:
            k32.CloseHandle(h)
    except Exception:
        return None


def select_keyboard(log=print, include_unknown=False):
    """The one keyboard to talk to, described. Raises HwError when there is none, several, or when another
    program would mix its commands with ours."""
    busy = other_programs_running()
    if busy:
        raise HwError("close %s first (also from the system tray): it talks to the keyboard "
                      "and would mix its commands with ours" % ", ".join(busy), "conflict")
    found = enumerate_keyboards(include_unknown)
    known = {k: v for k, v in found.items() if len(k) == 2}
    if known:                     # a known keyboard always wins over an untested device
        found = known
    if not found:
        other = incompatible_present()
        if other:
            raise HwError("%s found: its screen is 128 x 128 and its firmware uses other commands, "
                          "this tool cannot drive it (look for a tool made for it)" % ", ".join(other), "incompatible")
        raise HwError("no GK600 / Frieren / Womier SK80 keyboard found in wired USB mode "
                      "(0DB0:EA47, 0DB0:54EB or 05AC:024F). Plug the cable, wired mode.", "no_keyboard")
    if len(found) > 1:
        raise HwError("more than one matching keyboard: keep only one plugged in", "several")
    key, entries = next(iter(found.items()))
    vid, pid = key_ids(key, entries)
    ctrl = [e for e in entries if e["usage_page"] == USAGE_PAGE_CTRL]
    data = [e for e in entries if e["usage_page"] == USAGE_PAGE_DATA]
    if len(ctrl) != 1 or len(data) != 1:             # no serial number: two GK600s come as one entry
        raise HwError("expected one FF13 and one FF68 collection, found %d / %d" % (len(ctrl), len(data)),
                      "several" if len(ctrl) > 1 or len(data) > 1 else "failed")
    ctrl, data = ctrl[0], data[0]
    info = {
        "vid": vid,
        "pid": pid,
        "family": devices.family(vid, pid),
        "name": devices.device_name(vid, pid),
        "product": ctrl.get("product_string"),
        "version": ctrl.get("release_number") or 0,
        "ctrl_if": ctrl.get("interface_number"),
        "data_if": data.get("interface_number"),
        "ctrl_path": ctrl["path"],
        "data_path": data["path"],
    }
    log("Keyboard : %s" % info["name"])
    log("Product  : %s" % info["product"])
    log("Firmware : %s (bcdDevice 0x%04X)" % (devices.firmware_name(info["version"]), info["version"]))
    log("Command  : interface %s, usage page FF13" % info["ctrl_if"])
    log("Data     : interface %s, usage page FF68" % info["data_if"])
    if (info["ctrl_if"], info["data_if"]) != devices.INTERFACES:
        log("WARNING  : interface numbers differ from the measured GK600 layout (3 / 2)")
    cc, dc = win_caps(ctrl["path"]), win_caps(data["path"])
    if cc and dc:
        want = devices.DATA["report_lengths"]
        log("HIDP_CAPS: FF13 feature=%d  FF68 in=%d out=%d" % (cc[3], dc[1], dc[2]))
        if (cc[3], dc[2], dc[1]) != (want["commands_feature"], want["pages_out"], want["pages_in"]):
            raise HwError("report lengths differ from the known layout "
                          "(expected feature 65, out 4097, in 65)", "failed")
    elif os.name == "nt":
        log("HIDP_CAPS: could not be read (advisory check skipped)")
    return info


# ---------------------------------------------------------------- talking to it
class HidTransport:
    """The two collections, open. Report ID 0 is put in front of writes and feature reports."""

    def __init__(self, info):
        self.ctrl = self.data = None
        try:
            self.ctrl = _opened(info["ctrl_path"])
            self.data = _opened(info["data_path"])
            self.data.set_nonblocking(0)
            for _ in range(64):                # drain stale input reports
                if not self.data.read(65, 20):
                    break
        except (OSError, ValueError) as e:
            self.close()
            raise HwError("cannot open the keyboard's HID collections (%s). Is another program "
                          "using it?" % e, "in_use")

    def close(self):
        for d in (self.ctrl, self.data):
            try:
                d.close()
            except Exception:
                pass

    @staticmethod
    def _io(what, fn, *args):
        try:
            return fn(*args)
        except (OSError, ValueError) as e:
            raise HwError("%s failed (%s). If pages were being sent: unplug the cable, switch the "
                          "keyboard OFF and ON, then run the same command again." % (what, e), "lost")

    def set_feature(self, payload64):
        n = self._io("SET_FEATURE", self.ctrl.send_feature_report, b"\x00" + bytes(payload64))
        if n is None or n < 0:
            raise HwError("SET_FEATURE failed", "lost")

    def get_feature(self):
        r = bytes(self._io("GET_FEATURE", self.ctrl.get_feature_report, 0, PACKET + 1))
        if len(r) == PACKET + 1:
            r = r[1:]
        if len(r) < PACKET:
            raise HwError("short GET_FEATURE reply (%d bytes)" % len(r), "lost")
        return r[:PACKET]

    def write_page(self, page4096):
        n = self._io("page write", self.data.write, b"\x00" + bytes(page4096))
        if n is None or n < memmap.PAGE:
            raise HwError("page write failed (%s)" % n, "lost")

    def read_ack(self, timeout_s):
        r = self._io("ACK read", self.data.read, PACKET + 1, int(timeout_s * 1000))
        if not r:
            return None
        r = bytes(r)
        if len(r) == PACKET + 1:
            r = r[1:]
        return r

    def sleep(self, seconds):
        time.sleep(seconds)


# ---------------------------------------------------------------- knowing that it left
class Watch(threading.Thread):
    """A handle kept open on the keyboard, only to learn that it left. The system ends the handle for good when
    the keyboard is unplugged, switched off or put in wireless mode. An identical keyboard plugged in the same
    port a moment later has the same HID path, but it never brings that handle back to life.

    Nothing is sent to the keyboard: the handle waits for reports that nobody sends between two operations. It
    is read and closed by this thread alone, because Windows ties a read to the thread that asked for it.

    on_end(watch) is called from this thread as soon as the handle ended by itself, and not after close()."""

    WAIT_MS = 500
    DOUBT_S, DOUBT_EVERY_S = 1.5, 0.05

    def __init__(self, info, on_end=None):
        super().__init__(name="gk600-watch", daemon=True)
        self.gone = False                                 # the handle ended: the keyboard left
        self.false_alarm = False                          # it ended, yet the keyboard never stopped being there: this
        #                                                   is only known DOUBT_S later
        self._closing, self._on_end = threading.Event(), on_end
        self._path = info["data_path"]
        try:
            self._dev = _opened(self._path)
        except (OSError, ValueError) as e:
            raise HwError("cannot watch the keyboard (%s)" % e, "in_use")
        self.start()

    def run(self):
        try:
            while not self._closing.is_set():
                self._dev.read(PACKET + 1, self.WAIT_MS)
        except Exception:                                 # whatever it is, nobody is watching any more
            self.gone = not self._closing.is_set()
        try:
            self._dev.close()
        except Exception:
            pass
        if self.gone:
            if self._on_end:
                self._on_end(self)
            self.false_alarm = self._still_there()

    def _still_there(self):
        """True when the keyboard could be opened all the time after its handle ended. One look is not enough: Windows
        may still show for a moment a keyboard that has just left (seen on a real GK600). One that comes back, or takes
        its place, was away for a tenth of a second at least."""
        end = time.monotonic() + self.DOUBT_S
        while time.monotonic() < end:
            try:
                _opened(self._path).close()
            except (OSError, ValueError):
                return False
            if self._closing.wait(self.DOUBT_EVERY_S):
                return False
        return True

    def close(self, wait=0.0):
        """Ends the watch, half a second later at most. wait: seconds to wait for that."""
        self._closing.set()
        if wait and self is not threading.current_thread():
            self.join(wait)


# ---------------------------------------------------------------- all of it, for the layers above
class UsbBackend:
    """The real keyboard. The tests put another object with the same methods in its place (`watch` is optional)."""

    PROGRAMS_EVERY_S = 5.0

    def __init__(self):
        self._programs = (None, [])

    def keyboards(self):
        """The keyboards on the cable, without opening them. Two identical ones have no serial number and come
        as one entry with two FF13 collections: they are told apart here by their HID path."""
        found = enumerate_keyboards(include_unknown=True)
        known = {k: v for k, v in found.items() if len(k) == 2}
        out = []
        for key, entries in (known or found).items():     # a known keyboard always wins
            vid, pid = key_ids(key, entries)
            for c in [e for e in entries if e["usage_page"] == USAGE_PAGE_CTRL] or entries[:1]:
                out.append({"vid": vid, "pid": pid, "family": devices.family(vid, pid),
                            "name": devices.device_name(vid, pid), "product": c.get("product_string"),
                            "version": c.get("release_number") or 0, "ctrl_path": c.get("path")})
        return out

    def conflicts(self):
        """Other programs that drive the keyboard (asked to Windows every 5 seconds at most)."""
        at, now = self._programs[0], time.monotonic()
        if at is None or now - at > self.PROGRAMS_EVERY_S:
            self._programs = (now, other_programs_running())
        return self._programs[1]

    def select(self, log):
        return select_keyboard(log, include_unknown=True)

    def open(self, info):
        return HidTransport(info)

    def watch(self, info, on_end):
        """None on Linux and macOS: there, hidapi keeps a second handle out, and that one would be the panel's."""
        return Watch(info, on_end) if os.name == "nt" else None
