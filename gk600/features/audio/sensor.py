# SPDX-License-Identifier: MIT
"""sensor.py - what Windows says of the microphone and of the sound of this PC: the devices it uses by default.

    Sensor().read()     Reading(mic, output, level, muted)

    mic         MIC_OFF there is none, MIC_ON it is open, MIC_MUTED it is muted in Windows. A microphone that Discord or Teams mutes
                by itself is still open for Windows
    output      which output, as Windows names it: only to tell one from another. None: there is none
    level       its volume, 0 to 100, the number that Windows shows. None without an output
    muted       is it muted?

It only reads: nothing is recorded, no volume is changed. Windows Core Audio does it (mmdeviceapi.h, endpointvolume.h), called
through ctypes: nothing to install. The default devices are looked for again every second. One that goes away is no error: there
is another one, or none.

A Sensor is opened, read and closed by one and the same thread."""

import collections
import ctypes
import os
import time

from ...core.errors import CoreError
from ...hw.ff13 import MIC_MUTED, MIC_OFF, MIC_ON

HERE = os.name == "nt"
LOOK_S = 1.0                                             # between two looks at which devices are the default ones

ENUMERATOR = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"    # CLSID_MMDeviceEnumerator
I_ENUMERATOR = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"  # IID_IMMDeviceEnumerator
I_VOLUME = "{5CDF2C82-841E-4546-9722-0CF74078229A}"      # IID_IAudioEndpointVolume
ANY_THREAD, IN_PROCESS = 0x0, 1                          # COINIT_MULTITHREADED, CLSCTX_INPROC_SERVER
OUTPUT, MICROPHONE = 0, 1                                # eRender, eCapture
USUAL = 0                                                # eConsole: the default device, not the one kept for calls
# the place of each function in the table of its interface: IUnknown, IMMDeviceEnumerator, IMMDevice, IAudioEndpointVolume
RELEASE = 2
DEFAULT_DEVICE = 4
ACTIVATE, NAME = 3, 5
LEVEL, MUTED = (9, ctypes.c_float), (15, ctypes.c_int)   # and what they give: 0.0 to 1.0, 0 or 1

Reading = collections.namedtuple("Reading", "mic output level muted")


def _guid(text):
    made = (ctypes.c_ubyte * 16)()
    ctypes.oledll.ole32.CLSIDFromString(text, made)
    return made


class Object:
    """A COM object. What Windows refuses is an OSError."""

    def __init__(self):
        self.at = ctypes.c_void_p()

    def call(self, place, *given):
        """The function at that place. given: (type, value) for each argument."""
        ctypes.WINFUNCTYPE(ctypes.HRESULT, *[kind for kind, _ in given])(place, "COM")(self.at, *[value for _, value in given])

    def made(self, place, *given):
        """The same, for a function that ends by giving another object."""
        other = Object()
        self.call(place, *given, (ctypes.c_void_p, ctypes.byref(other.at)))
        return other

    def ask(self, place, kind):
        """The same, for a function that only gives a number."""
        value = kind()
        self.call(place, (ctypes.c_void_p, ctypes.byref(value)))
        return value.value

    def release(self):
        ctypes.WINFUNCTYPE(ctypes.c_ulong)(RELEASE, "Release")(self.at)


class Windows:
    """Core Audio, for one thread."""

    def __init__(self):
        ctypes.oledll.ole32.CoInitializeEx(None, ANY_THREAD)
        self.devices = Object()
        try:
            ctypes.oledll.ole32.CoCreateInstance(_guid(ENUMERATOR), None, IN_PROCESS, _guid(I_ENUMERATOR), ctypes.byref(self.devices.at))
        except OSError:
            ctypes.windll.ole32.CoUninitialize()
            raise

    def default(self, which):
        """(the name of the default device, the device). OSError: there is none."""
        device, name = self.devices.made(DEFAULT_DEVICE, (ctypes.c_int, which), (ctypes.c_int, USUAL)), ctypes.c_wchar_p()
        try:
            device.call(NAME, (ctypes.c_void_p, ctypes.byref(name)))
            return name.value, device
        except OSError:
            device.release()
            raise
        finally:
            ctypes.windll.ole32.CoTaskMemFree(name)

    def volume(self, device):
        """Its IAudioEndpointVolume."""
        return device.made(ACTIVATE, (ctypes.c_void_p, _guid(I_VOLUME)), (ctypes.c_ulong, IN_PROCESS), (ctypes.c_void_p, None))

    def close(self):
        self.devices.release()
        ctypes.windll.ole32.CoUninitialize()


class Sensor:
    def __init__(self, system=None):
        """system: what stands for Windows in a test."""
        if system is None and not HERE:
            raise CoreError("the sound of the PC: only on Windows", "windows_only")
        try:
            self.system = system or Windows()
        except OSError as e:
            raise CoreError("Windows does not give access to its sound: %s" % e, "sound")
        self.clock = time.monotonic
        self.held = {}                                   # MICROPHONE, OUTPUT -> (name, its volume), when there is one
        self.look_at = float("-inf")                     # when to look for the default devices again

    def read(self):
        now = self.clock()
        if now >= self.look_at:
            self.look_at = now + LOOK_S
            for which in (MICROPHONE, OUTPUT):
                self._look(which)
        mic, sound = self._ask(MICROPHONE, MUTED), self._ask(OUTPUT, MUTED, LEVEL)
        state = MIC_OFF if mic is None else MIC_MUTED if mic[1] else MIC_ON
        return Reading(state, sound[0], min(100, max(0, round(100 * sound[2]))), bool(sound[1])) if sound else Reading(state, None, None, False)

    def _look(self, which):
        """Is the default device still the same one?"""
        try:
            name, device = self.system.default(which)
        except OSError:                                  # there is none any more
            return self._drop(which)
        try:
            if self.held.get(which, (None,))[0] != name:
                self._drop(which)
                self.held[which] = name, self.system.volume(device)
        except OSError:                                  # it has just gone
            pass
        finally:
            device.release()

    def _ask(self, which, *what):
        """[the name of the device, what it answers...], or None without a device. One that does not answer any more was unplugged:
        another one may have taken its place already."""
        for again in (True, False):
            if which not in self.held:
                break
            name, volume = self.held[which]
            try:
                return [name] + [volume.ask(*one) for one in what]
            except OSError:
                self._drop(which)
                if again:
                    self._look(which)
        return None

    def _drop(self, which):
        if which in self.held:
            self.held.pop(which)[1].release()

    def close(self):
        for which in list(self.held):
            self._drop(which)
        self.system.close()
