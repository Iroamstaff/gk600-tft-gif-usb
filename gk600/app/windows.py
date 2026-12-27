# SPDX-License-Identifier: MIT
"""windows.py - what the panel asks of Windows itself, and only because the user clicked: a shortcut on his desktop, and the
panel's folder in the Explorer. Windows' own functions do it (ctypes, COM), nothing else: no PowerShell, no script host, no other
program, nothing to install, and no shortcut in the repository.

    shortcut(target, icon)      the shortcut of the panel, on the desktop, wherever Windows keeps it (OneDrive or not)
    show(folder)                a folder, in the Explorer

On another system HERE is False, and both raise `windows_only`."""

import contextlib
import ctypes
import os
import uuid

from ..core import CoreError

HERE = os.name == "nt"
NAME = "GK600 Panel"                                     # of the shortcut
CODES = {
    "windows_only": "something that only Windows can do",
    "shortcut": "Windows did not let the shortcut be made",
    "folder": "Windows did not open the folder",
}

DESKTOP = "B4BFCC3A-DB2C-424C-B029-7FE99A87C641"         # FOLDERID_Desktop
SHELL_LINK = "00021401-0000-0000-C000-000000000046"      # CLSID_ShellLink
I_LINK = "000214F9-0000-0000-C000-000000000046"          # IID_IShellLinkW
I_FILE = "0000010B-0000-0000-C000-000000000046"          # IID_IPersistFile
APARTMENT = 0x2 | 0x4                                    # COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE
IN_PROCESS = 1                                           # CLSCTX_INPROC_SERVER
MINIMISED = 7                                            # SW_SHOWMINNOACTIVE: in the taskbar, and what is in front stays in front
# the place of each function in the table of its interface: IUnknown, IShellLinkW (shobjidl_core.h), IPersistFile (objidl.h)
QUERY_INTERFACE, RELEASE = 0, 2
SET_DESCRIPTION, SET_FOLDER, SET_SHOW, SET_ICON, SET_PATH = 7, 9, 15, 17, 20
SAVE = 6


def _guid(text):
    return (ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le)


@contextlib.contextmanager
def _com():
    """COM, as long as it is needed: every request of the page has a thread of its own."""
    ctypes.oledll.ole32.CoInitializeEx(None, APARTMENT)
    try:
        yield
    finally:
        ctypes.windll.ole32.CoUninitialize()


def _call(this, index, *given):
    """Function number `index` of a COM object. given: (type, value) for each argument. What fails is an OSError."""
    kinds, values = [k for k, _ in given], [v for _, v in given]
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, *kinds)(index, "COM")(this, *values)


@contextlib.contextmanager
def _held(this):
    """A COM object, given back afterwards."""
    try:
        yield this
    finally:
        ctypes.WINFUNCTYPE(ctypes.c_ulong)(RELEASE, "Release")(this)


def desktop():
    """The folder of the desktop: the one that OneDrive keeps, when it does."""
    found = ctypes.c_wchar_p()
    try:
        ctypes.oledll.shell32.SHGetKnownFolderPath(ctypes.byref(_guid(DESKTOP)), 0, None, ctypes.byref(found))
        return found.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(found)


def link(path, target, icon):
    """Writes the shortcut `path`. It starts `target` in its own folder, with its window in the taskbar."""
    text, number, pointer = ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p
    with _com():
        found = pointer()
        ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(_guid(SHELL_LINK)), None, IN_PROCESS, ctypes.byref(_guid(I_LINK)), ctypes.byref(found))
        with _held(found) as made:
            _call(made, SET_PATH, (text, target))
            _call(made, SET_FOLDER, (text, os.path.dirname(target)))
            _call(made, SET_ICON, (text, icon), (number, 0))
            _call(made, SET_SHOW, (number, MINIMISED))
            _call(made, SET_DESCRIPTION, (text, NAME))
            found = pointer()
            _call(made, QUERY_INTERFACE, (pointer, ctypes.byref(_guid(I_FILE))), (pointer, ctypes.byref(found)))
            with _held(found) as file:
                _call(file, SAVE, (text, path), (number, 1))


def shortcut(target, icon):
    """The shortcut of the panel, on the desktop. True: there was one of that name already, it was written again."""
    if not HERE:
        raise CoreError("a shortcut: only on Windows", "windows_only")
    try:
        path = os.path.join(desktop(), NAME + ".lnk")
        there = os.path.exists(path)
        link(path, target, icon)
    except OSError as e:
        raise CoreError("the shortcut was not made: %s" % e, "shortcut")
    return there


def show(folder):
    """A folder in the Explorer. The last backslash says that it is one: a program of the same name beside it cannot start instead."""
    if not HERE:
        raise CoreError("the Explorer: only on Windows", "windows_only")
    try:
        with _com():                                     # the shell may need it to open something
            os.startfile(os.path.join(folder, ""))
    except OSError as e:
        raise CoreError("the folder was not opened: %s" % e, "folder")
