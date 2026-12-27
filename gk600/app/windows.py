# SPDX-License-Identifier: MIT
"""windows.py - what the panel asks of Windows itself. Because the user clicked: a shortcut on his desktop, and the panel's folder
in the Explorer. By itself: which browser he uses, and the black window closed with the panel when the shortcut left it in the
taskbar. Windows' own functions do it (ctypes, COM), nothing else: no PowerShell, no script host, no other program, nothing to
install, and no shortcut in the repository.

    shortcut(target, icon)      the shortcut of the panel, on the desktop, wherever Windows keeps it (OneDrive or not)
    show(folder)                a folder, in the Explorer, over the other windows
    browser()                   the program that opens web pages for this user
    close_console(title)        the black window this runs in, if it has that title and is in the taskbar

On another system HERE is False: the first two raise `windows_only`, the others have nothing to say or to do."""

import contextlib
import ctypes
import os
import threading
import time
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

EXPLORER, CONSOLE = "CabinetWClass", "ConsoleWindowClass"    # the class of their windows. Windows Terminal, which has tabs, has another one
OVER, NOT_FOR_EVER = -1, -2                              # HWND_TOPMOST, HWND_NOTOPMOST
ONLY_ORDER = 0x1 | 0x2 | 0x10                            # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
CLOSE = 0x10                                             # WM_CLOSE
EXECUTABLE = 2                                           # ASSOCSTR_EXECUTABLE
LOOKS, EVERY_S, OPEN_ALREADY = 50, 0.1, 15               # how often the Explorer's window is looked for; after so many, the folder was open already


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
    before = {window for window, _ in _windows(EXPLORER)}
    try:
        with _com():                                     # the shell may need it to open something
            os.startfile(os.path.join(folder, ""))
    except OSError as e:
        raise CoreError("the folder was not opened: %s" % e, "folder")
    threading.Thread(target=_bring, args=(before, os.path.basename(folder)), daemon=True).start()


# ------------------------------------------------------------ windows of other programs
def _user32():
    """The functions about windows, with handles of the right size."""
    u, handle, number = ctypes.WinDLL("user32"), ctypes.c_void_p, ctypes.c_int
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = (handle,)
    u.GetClassNameW.argtypes = u.GetWindowTextW.argtypes = (handle, ctypes.c_wchar_p, number)
    u.SetWindowPos.argtypes = (handle, handle, number, number, number, number, ctypes.c_uint)
    u.PostMessageW.argtypes = (handle, ctypes.c_uint, handle, handle)
    return u


def _named(u, window):
    """(class, title) of a window."""
    kind, title = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(512)
    u.GetClassNameW(window, kind, len(kind))
    u.GetWindowTextW(window, title, len(title))
    return kind.value, title.value


def _windows(kind):
    """The windows of that class that can be seen, the one in front first: [(window, title)]."""
    u, found = _user32(), []

    def one(window, _):
        name, title = _named(u, window)
        if name == kind and u.IsWindowVisible(window):
            found.append((window, title))
        return 1

    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(one), None)
    return found


def _over(window):
    """Puts a window over the others. It does not take the keyboard: the one in use keeps it."""
    u = _user32()
    for place in (OVER, NOT_FOR_EVER):
        u.SetWindowPos(window, place, 0, 0, 0, 0, ONLY_ORDER)


def _bring(before, name):
    """The user clicked in the browser, but it is the panel that opens the folder: Windows leaves that window behind the others, and only
    makes its icon blink. So it is put over them, as soon as it is there: the one that was not there `before`, or the one of that name."""
    for n in range(LOOKS):
        time.sleep(EVERY_S)
        now = _windows(EXPLORER)
        mine = [window for window, _ in now if window not in before] or [window for window, title in now if n >= OPEN_ALREADY and name in title][:1]
        if mine:
            _over(mine[0])
            return


def close_console(title):
    """The black window this program runs in is asked to close, if it has that title and is in the taskbar: nobody reads it there, and the
    launcher would wait in it for a key. True: it was. A window that the user looks at stays as it is."""
    if not HERE:
        return False
    k, u = ctypes.WinDLL("kernel32"), _user32()
    k.GetConsoleWindow.restype = ctypes.c_void_p
    window = k.GetConsoleWindow()
    if not window or not u.IsIconic(window):
        return False
    kind, words = _named(u, window)
    return kind == CONSOLE and words.endswith(title) and bool(u.PostMessageW(window, CLOSE, None, None))


def browser():
    """The program that opens web pages for this user. "" when Windows does not say."""
    if not HERE:
        return ""
    path, size = ctypes.create_unicode_buffer(1024), ctypes.c_uint32(1024)
    failed = ctypes.WinDLL("shlwapi").AssocQueryStringW(0, EXECUTABLE, "http", "open", path, ctypes.byref(size))
    return "" if failed else path.value
