# SPDX-License-Identifier: MIT
"""windows.py - what the panel asks of Windows itself. Because the user clicked: a shortcut on his desktop, and the panel's folder
in the Explorer. By itself: which browser he uses, and the black window closed with the panel when the shortcut left it in the
taskbar. As long as a live feature is turned on, and only then: an icon beside the clock (background.py). Windows' own functions do
it (ctypes, COM), nothing else: no PowerShell, no script host, no other program, nothing to install, and no shortcut in the
repository.

    shortcut(target, icon)      the shortcut of the panel, on the desktop, wherever Windows keeps it (OneDrive or not)
    show(folder)                a folder, in the Explorer, over the other windows
    browser()                   the program that opens web pages for this user
    close_console(title)        the black window this runs in, if it has that title and is in the taskbar
    Tray(...)                   the icon beside the clock, and its menu
    front(titles)               the panel's own window, over the others, if it is open
    when_closed(fn)             fn() if that black window is closed by hand: what is on the keyboard's screen has to go
    language()                  "fr" or "en": what Windows speaks to this user

On another system HERE is False: the first two raise `windows_only`, there is no icon, the others have nothing to say or to do."""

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
RESTORE = 9                                              # SW_RESTORE
FRENCH = 0x0C                                            # LANG_FRENCH, whatever the country
ENDINGS = (2, 5, 6)                                      # CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT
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
    u.ShowWindow.argtypes, u.SetForegroundWindow.argtypes = (handle, number), (handle,)
    return u


def _named(u, window):
    """(class, title) of a window."""
    kind, title = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(512)
    u.GetClassNameW(window, kind, len(kind))
    u.GetWindowTextW(window, title, len(title))
    return kind.value, title.value


def _windows(kind=None):
    """The windows of that class, or all of them, that can be seen, the one in front first: [(window, title)]."""
    u, found = _user32(), []

    def one(window, _):
        name, title = _named(u, window)
        if kind in (None, name) and u.IsWindowVisible(window):
            found.append((window, title))
        return 1

    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(one), None)
    return found


def front(titles):
    """The panel's own window, if it is open: over the others, and ready to be typed in. titles: how its title may begin. True: it was
    there. Windows lets a program do that when the user has just clicked on it, on its icon for instance."""
    if not HERE:
        return False
    u, found = _user32(), [window for window, title in _windows() if title.startswith(titles)][:1]
    for window in found:
        if u.IsIconic(window):
            u.ShowWindow(window, RESTORE)
        u.SetForegroundWindow(window)
    return bool(found)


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


def language():
    """"fr" when Windows speaks French to this user, "en" otherwise. Never an error: every answer to the page has it."""
    try:
        return "fr" if ctypes.WinDLL("kernel32").GetUserDefaultUILanguage() & 0x3FF == FRENCH else "en"
    except (AttributeError, OSError):                    # this is not Windows
        return "en"


_heard = []                                              # what Windows was given to call: it has to stay as long as the program does


def when_closed(fn):
    """fn() when the black window is closed by hand: Windows then leaves a few seconds, and ends the program. None: as if nobody had
    asked. Ctrl + C stays what it was."""
    if not HERE:
        return
    k = ctypes.WinDLL("kernel32")
    for known in _heard:
        k.SetConsoleCtrlHandler(known, 0)

    def hears(event):
        if event not in ENDINGS:
            return 0
        fn()
        return 1

    if fn:
        _heard.append(ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)(hears))
        k.SetConsoleCtrlHandler(_heard[-1], 1)


# ------------------------------------------------------------ the icon beside the clock
ADD, CHANGE, REMOVE, SPEAK = 0, 1, 2, 4                  # NIM_ADD, NIM_MODIFY, NIM_DELETE, NIM_SETVERSION
HAS = 0x1 | 0x2 | 0x4 | 0x80                             # NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP
FOURTH = 4                                               # NOTIFYICON_VERSION_4: how it tells what the user does
TOUCHED, LOOK_AGAIN = 0x8000, 0x8001                     # WM_APP and the next one: from the icon, from tell()
CHOSEN, BY_KEY, TWICE, ASKED = 0x400, 0x401, 0x203, 0x7B # NIN_SELECT, NIN_KEYSELECT, WM_LBUTTONDBLCLK, WM_CONTEXTMENU
DESTROYED, SESSION_ENDS, LATER = 0x2, 0x16, 0x113        # WM_DESTROY, WM_ENDSESSION, WM_TIMER
FROM_FILE, PICTURE, SMALL = 0x10, 1, (49, 50)            # LR_LOADFROMFILE, IMAGE_ICON, SM_CXSMICON and SM_CYSMICON
LINE, GREY, ANSWER = 0x800, 0x1, 0x2 | 0x80 | 0x100      # MF_SEPARATOR, MF_GRAYED, TPM_RIGHTBUTTON | TPM_NONOTIFY | TPM_RETURNCMD
SHARP = -4                                               # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
AGAIN_MS, ONE_CLICK_S = 2000, 1.0


class Tray:
    """An icon beside the clock of Windows, with a menu. A thread of its own is behind it, with a window that nobody sees.

    icon          the file of its picture
    title()       the words that show over it
    menu()        what its menu offers, asked each time it opens: [(name, words, can it be chosen?)], None for a line. The first one is
                  in bold, and a click on the icon chooses it
    choose(name)  the user chose that one. In the icon's own thread
    ending()      the user closes his session: Windows does not wait for long

    shown         it is really there. The taskbar may not be ready, or start again: it is then put back."""

    _count = 0

    def __init__(self, icon, title, menu, choose, ending):
        self.icon, self.title, self.menu, self.choose, self.ending = icon, title, menu, choose, ending
        self.shown = False
        self._window, self._over, self._clicked = None, False, -ONE_CLICK_S
        Tray._count += 1
        self._name = "GK600Panel%d" % Tray._count         # of the class of its window
        self._thread = threading.Thread(target=self._work, name="tray", daemon=True)
        self._thread.start()

    def tell(self):
        """What it says is not the same any more. From any thread, and without waiting."""
        self._post(LOOK_AGAIN)

    def close(self, wait=0.0):
        """Takes it away. wait: for how many seconds at most, until it is gone."""
        self._over = True                                # it may not even be there yet
        self._post(CLOSE)
        if wait and threading.current_thread() is not self._thread:
            self._thread.join(wait)

    def _post(self, message):
        if self._window:
            _user32().PostMessageW(self._window, message, None, None)

    # -------------------------------------------------------- in its own thread
    def _work(self):
        text, handle, number, natural = ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        word, answer = ctypes.c_size_t, ctypes.c_ssize_t

        class Kind(ctypes.Structure):                    # WNDCLASSEXW
            _fields_ = [("size", natural), ("style", natural), ("hears", handle), ("more", number), ("extra", number), ("program", handle),
                        ("icon", handle), ("cursor", handle), ("brush", handle), ("menu", text), ("name", text), ("small", handle)]

        class Icon(ctypes.Structure):                    # NOTIFYICONDATAW
            _fields_ = [("size", ctypes.c_uint32), ("window", handle), ("id", natural), ("has", natural), ("message", natural), ("icon", handle),
                        ("title", ctypes.c_wchar * 128), ("state", ctypes.c_uint32), ("which", ctypes.c_uint32), ("info", ctypes.c_wchar * 256),
                        ("version", natural), ("head", ctypes.c_wchar * 64), ("look", ctypes.c_uint32), ("guid", ctypes.c_ubyte * 16), ("large", handle)]

        class Message(ctypes.Structure):                 # MSG
            _fields_ = [("window", handle), ("message", natural), ("first", word), ("second", answer), ("time", ctypes.c_uint32),
                        ("x", ctypes.c_long), ("y", ctypes.c_long), ("private", ctypes.c_uint32)]

        u, k, s = self._u, self._k, self._s = _user32(), ctypes.WinDLL("kernel32"), ctypes.WinDLL("shell32")
        k.GetModuleHandleW.argtypes, k.GetModuleHandleW.restype = (text,), handle
        u.CreateWindowExW.argtypes, u.CreateWindowExW.restype = (natural, text, text, natural) + (number,) * 4 + (handle,) * 4, handle
        u.DefWindowProcW.argtypes, u.DefWindowProcW.restype = (handle, natural, word, answer), answer
        u.LoadImageW.argtypes, u.LoadImageW.restype = (handle, text, natural, number, number, natural), handle
        u.CreatePopupMenu.restype = handle
        u.AppendMenuW.argtypes = (handle, natural, word, text)
        u.SetMenuDefaultItem.argtypes = (handle, natural, natural)
        u.TrackPopupMenuEx.argtypes = (handle, natural, number, number, handle, handle)
        u.SetTimer.argtypes, u.KillTimer.argtypes = (handle, word, natural, handle), (handle, word)
        u.UnregisterClassW.argtypes = (text, handle)
        for one in (u.DestroyWindow, u.DestroyIcon, u.DestroyMenu):
            one.argtypes = (handle,)
        s.Shell_NotifyIconW.argtypes = (ctypes.c_uint32, handle)
        self._kind, message = Icon, Message()
        hears = ctypes.WINFUNCTYPE(answer, handle, natural, word, answer)(self._hears)
        program = k.GetModuleHandleW(None)
        with contextlib.suppress(AttributeError):        # its menu and its picture as sharp as the ones of the others
            u.SetThreadDpiAwarenessContext(handle(SHARP))
        self._picture = u.LoadImageW(None, self.icon, PICTURE, *[u.GetSystemMetrics(n) for n in SMALL], FROM_FILE)
        self._taskbar = u.RegisterWindowMessageW("TaskbarCreated")           # said to every window when the taskbar starts
        u.RegisterClassExW(ctypes.byref(Kind(size=ctypes.sizeof(Kind), hears=ctypes.cast(hears, handle), program=program, name=self._name)))
        window = self._window = u.CreateWindowExW(0, self._name, NAME, 0, 0, 0, 0, 0, None, None, program, None)
        if self._over:
            self._post(CLOSE)
        if window:
            self._put(window)
            while u.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                u.DispatchMessageW(ctypes.byref(message))
        u.UnregisterClassW(self._name, program)
        u.DestroyIcon(self._picture)

    def _hears(self, window, message, first, second):
        """What Windows says to its window."""
        u = self._u
        if message == TOUCHED:
            what = second & 0xFFFF
            if what in (CHOSEN, BY_KEY, TWICE):
                self._click()
            elif what == ASKED:
                self._ask(window, *[ctypes.c_short(first >> bits & 0xFFFF).value for bits in (0, 16)])
        elif message == LOOK_AGAIN:
            self._say(CHANGE, window)
        elif message in (LATER, self._taskbar):
            self._put(window)
        elif message == SESSION_ENDS and first:
            self.ending()
        elif message == CLOSE:
            u.DestroyWindow(window)
        elif message == DESTROYED:
            self._window, self.shown = None, False
            self._say(REMOVE, window)
            u.PostQuitMessage(0)
        else:
            return u.DefWindowProcW(window, message, first, second)
        return 0

    def _put(self, window):
        self.shown = bool(self._say(ADD, window) or self._say(CHANGE, window))
        if self.shown:
            self._say(SPEAK, window)
            self._u.KillTimer(window, 1)
        else:
            self._u.SetTimer(window, 1, AGAIN_MS, None)

    def _say(self, what, window):
        """To the taskbar. False: there is none, or the icon is not in it."""
        about = self._kind(size=ctypes.sizeof(self._kind), window=window, id=1, has=HAS, message=TOUCHED, icon=self._picture, title=self.title()[:127], version=FOURTH)
        return self._s.Shell_NotifyIconW(what, ctypes.byref(about))

    def _click(self):
        """A double click is two clicks, then a double one: once is enough."""
        now, before = time.monotonic(), self._clicked
        self._clicked = now
        if now - before > ONE_CLICK_S:
            self.choose(self.menu()[0][0])

    def _ask(self, window, x, y):
        u, items = self._u, self.menu()
        menu = u.CreatePopupMenu()
        for n, item in enumerate(items, 1):
            name, words, free = item or (None, None, True)
            u.AppendMenuW(menu, 0 if item and free else GREY if item else LINE, n, words)
        u.SetMenuDefaultItem(menu, 0, 1)
        u.SetForegroundWindow(window)                    # or the menu would stay when the user clicks elsewhere
        n = u.TrackPopupMenuEx(menu, ANSWER, x, y, window, None)
        u.PostMessageW(window, 0, None, None)
        u.DestroyMenu(menu)
        if n:
            self.choose(items[n - 1][0])
