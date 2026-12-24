"""emu_backend.py - an emulated GK600 (real Frieren V1.17 firmware code) behind the panel, for tests."""

import tempfile
import threading

import gk600_restore as g
import gk600_fw_emu as E
import gk600_panel as P

fw = ref = None          # set by the test scripts


class EmuTransport(E.EmulatedTransport):
    def close(self):
        pass


class EmuBackend:
    PRODUCTS = {0xEA47: "MSI FORGE GK600 TKL WIRELESS Keyboard", 0x54EB: "MSI FORGE TKL FRIEREN EDITION Keyboard",
                0x024F: "SK80 PRO"}

    def __init__(self, emu, version=0x0120, pid=0xEA47, vid=None):
        self.emu, self.version, self.pid, self.present, self.conf = emu, version, pid, True, []
        self.vid = vid                  # None: the known vendor of pid (0DB0 for the MSI keyboards)

    def _ids(self):
        vid = self.vid if self.vid is not None else next(
            (v for (v, p) in g.KNOWN_DEVICES if p == self.pid), g.VID)
        return vid, self.pid

    def _info(self):
        vid, pid = self._ids()
        return {"vid": vid, "pid": pid, "family": g.family(vid, pid), "name": g.device_name(vid, pid),
                "product": self.PRODUCTS.get(pid, "Keyboard"), "version": self.version}

    def keyboards(self):
        return [self._info()] if self.present else []

    def conflicts(self):
        return self.conf

    def select(self, log):
        if self.conf:
            raise g.RestoreError("close %s first (also from the system tray)" % ", ".join(self.conf), "conflict")
        if not self.present:
            raise g.RestoreError("no GK600 / Frieren / Womier SK80 keyboard found in wired USB mode", "no_keyboard")
        return self._info()

    def open(self, info):
        return EmuTransport(self.emu)


def new_panel(version=0x0120, flash_model=False, thread=False):
    """thread: the session's own thread runs, as in the real panel (what a page needs)."""
    if flash_model:                     # the MCU flash modelled too (keys, colours, macros...)
        import emu_flash
        emu = emu_flash.FlashEmu(fw, E.SpiFlash(16 << 20, init=ref))
    else:
        emu = E.FirmwareEmu(fw, E.SpiFlash(16 << 20, init=ref))
    backend = EmuBackend(emu, version)
    state = tempfile.mkdtemp(prefix="gk600_state_")
    panel = P.Panel(backend, state_dir=state, reference=ref)
    if thread:
        panel.start()
    server = P.Server(panel, 0)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    return emu, backend, panel, server


