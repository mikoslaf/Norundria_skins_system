"""Ikonka przy zegarze, jej menu, powiadomienia i globalny skrót klawiszowy. Tylko Windows (ctypes).

Wszystko, co dotyczy okna, dzieje się w osobnym wątku z pętlą komunikatów. Akcje z menu i skrótu
uruchamiamy w kolejnych wątkach, żeby wysyłanie skina nie blokowało ikonki.
"""

import ctypes
import queue
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from .hotkey import Hotkey

WINDOW_CLASS = "NorundriaSkinsTray"
ICON = Path(__file__).parent / "web" / "static" / "ikona.ico"

WM_NULL, WM_DESTROY, WM_CLOSE, WM_HOTKEY = 0x0000, 0x0002, 0x0010, 0x0312
WM_LBUTTONUP, WM_RBUTTONUP, WM_USER, WM_APP = 0x0202, 0x0205, 0x0400, 0x8000
WM_TRAY, WM_NOTIFY_REQUEST = WM_APP + 1, WM_APP + 2
NIN_BALLOONUSERCLICK = WM_USER + 5
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x01, 0x02, 0x04, 0x10
NIIF_INFO, NIIF_ERROR, NIIF_NOSOUND = 0x01, 0x03, 0x10
MF_STRING, MF_GRAYED, MF_CHECKED, MF_SEPARATOR = 0x0000, 0x0001, 0x0008, 0x0800
TPM_RIGHTBUTTON, TPM_NONOTIFY, TPM_RETURNCMD = 0x0002, 0x0080, 0x0100
MOD_NOREPEAT = 0x4000
HOTKEY_ID = 1
CSIDL_STARTUP, CSIDL_DESKTOPDIRECTORY = 0x0007, 0x0010
CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT = 2, 5, 6
MB_ICONERROR, MB_ICONINFORMATION, MB_SETFOREGROUND, MB_TOPMOST = 0x10, 0x40, 0x10000, 0x40000

LRESULT = ctypes.c_ssize_t
_FUNCTYPE = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)  # poza Windows moduł tylko się importuje
WNDPROC = _FUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
HANDLER_ROUTINE = _FUNCTYPE(wintypes.BOOL, wintypes.DWORD)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD), ("guidItem", GUID),
                ("hBalloonIcon", wintypes.HICON)]


class _Win32:
    """Funkcje Windows z dokładnie opisanymi typami (ważne w 64-bitowym Pythonie)."""

    def __init__(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        signatures = {
            (user32, "RegisterClassW"): ([ctypes.POINTER(WNDCLASSW)], wintypes.ATOM),
            (user32, "CreateWindowExW"): ([wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                           ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                           wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID], wintypes.HWND),
            (user32, "DestroyWindow"): ([wintypes.HWND], wintypes.BOOL),
            (user32, "DefWindowProcW"): ([wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], LRESULT),
            (user32, "GetMessageW"): ([ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT],
                                      wintypes.BOOL),
            (user32, "TranslateMessage"): ([ctypes.POINTER(wintypes.MSG)], wintypes.BOOL),
            (user32, "DispatchMessageW"): ([ctypes.POINTER(wintypes.MSG)], LRESULT),
            (user32, "PostMessageW"): ([wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM],
                                       wintypes.BOOL),
            (user32, "PostQuitMessage"): ([ctypes.c_int], None),
            (user32, "RegisterWindowMessageW"): ([wintypes.LPCWSTR], wintypes.UINT),
            (user32, "RegisterHotKey"): ([wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT], wintypes.BOOL),
            (user32, "UnregisterHotKey"): ([wintypes.HWND, ctypes.c_int], wintypes.BOOL),
            (user32, "CreatePopupMenu"): ([], wintypes.HMENU),
            (user32, "AppendMenuW"): ([wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR],
                                      wintypes.BOOL),
            (user32, "SetMenuDefaultItem"): ([wintypes.HMENU, wintypes.UINT, wintypes.UINT], wintypes.BOOL),
            (user32, "TrackPopupMenu"): ([wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                          wintypes.HWND, wintypes.LPVOID], wintypes.BOOL),
            (user32, "DestroyMenu"): ([wintypes.HMENU], wintypes.BOOL),
            (user32, "GetCursorPos"): ([ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
            (user32, "SetForegroundWindow"): ([wintypes.HWND], wintypes.BOOL),
            (user32, "GetSystemMetrics"): ([ctypes.c_int], ctypes.c_int),
            (user32, "LoadImageW"): ([wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int,
                                      ctypes.c_int, wintypes.UINT], wintypes.HANDLE),
            (user32, "LoadIconW"): ([wintypes.HINSTANCE, wintypes.LPVOID], wintypes.HICON),
            (user32, "DestroyIcon"): ([wintypes.HICON], wintypes.BOOL),
            (user32, "FindWindowW"): ([wintypes.LPCWSTR, wintypes.LPCWSTR], wintypes.HWND),
            (user32, "MessageBoxW"): ([wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT],
                                      ctypes.c_int),
            (user32, "MessageBeep"): ([wintypes.UINT], wintypes.BOOL),
            (user32, "ShowWindow"): ([wintypes.HWND, ctypes.c_int], wintypes.BOOL),
            (shell32, "Shell_NotifyIconW"): ([wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)], wintypes.BOOL),
            (shell32, "SHGetFolderPathW"): ([wintypes.HWND, ctypes.c_int, wintypes.HANDLE, wintypes.DWORD,
                                             wintypes.LPWSTR], ctypes.c_long),
            (kernel32, "GetModuleHandleW"): ([wintypes.LPCWSTR], wintypes.HMODULE),
            (kernel32, "SetConsoleCtrlHandler"): ([HANDLER_ROUTINE, wintypes.BOOL], wintypes.BOOL),
            (kernel32, "GetConsoleWindow"): ([], wintypes.HWND),
            (kernel32, "CreateMutexW"): ([wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
        }
        for (library, name), (arguments, result) in signatures.items():
            function = getattr(library, name)
            function.argtypes = arguments
            function.restype = result
            setattr(self, name, function)


_api: _Win32 | None = None
_trays: dict[int, "Tray"] = {}  # uchwyt okna -> ikonka; jedna procedura okna dla całej klasy


def _dispatch(hwnd, message, wparam, lparam):
    tray = _trays.get(hwnd)
    if tray is not None:
        try:
            handled = tray._handle(hwnd, message, wparam, lparam)
        except Exception:  # noqa: BLE001 - wyjątek nie może wyjść poza procedurę okna
            handled = None
        if handled is not None:
            return handled
    return _api.DefWindowProcW(hwnd, message, wparam, lparam)


_PROC = WNDPROC(_dispatch)


def api() -> _Win32:
    global _api
    if sys.platform != "win32":
        raise OSError("Ikonka przy zegarze działa tylko w Windows.")
    _api = _api or _Win32()
    return _api


# ---------------------------------------------------------------- drobne pomoce

def special_folder(csidl: int) -> Path:
    buffer = ctypes.create_unicode_buffer(260)
    if api().SHGetFolderPathW(None, csidl, None, 0, buffer) != 0:
        raise OSError("Nie znaleziono folderu systemowego.")
    return Path(buffer.value)


def message_box(text: str, title: str = "Norundria Skins", error: bool = False) -> None:
    flags = (MB_ICONERROR if error else MB_ICONINFORMATION) | MB_SETFOREGROUND | MB_TOPMOST
    api().MessageBoxW(None, text, title, flags)


def is_running() -> bool:
    """Czy ikonka tego programu już jest (w tym albo innym oknie)."""
    return sys.platform == "win32" and bool(api().FindWindowW(WINDOW_CLASS, None))


_instance = None


def claim_instance() -> bool:
    """Ikonkę i skrót trzyma tylko jeden proces naraz. False, gdy ma je już inny (okno albo tryb w tle)."""
    global _instance
    if _instance:
        return True
    ctypes.set_last_error(0)
    handle = api().CreateMutexW(None, False, "Local\\NorundriaSkins.Tray")
    if handle and ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        ctypes.WinDLL("kernel32").CloseHandle(wintypes.HANDLE(handle))
        return False
    _instance = handle
    return bool(handle)


def show_console() -> None:
    """Przywraca zminimalizowane czarne okno (np. gdy trzeba o coś zapytać)."""
    if sys.platform == "win32" and (window := api().GetConsoleWindow()):
        api().ShowWindow(window, 9)  # SW_RESTORE


# ---------------------------------------------------------------- ikonka

@dataclass
class Item:
    """Pozycja menu. Pusta etykieta to kreska oddzielająca."""
    label: str = ""
    action: Callable[[], None] | None = None
    enabled: bool = True
    checked: bool = False
    default: bool = False


def _clip(text: str, size: int) -> str:
    return text if len(text) < size else text[:size - 2] + "…"


class Tray:
    def __init__(self, *, tooltip: str, menu: Callable[[], list[Item]], hotkey: Hotkey | None = None,
                 on_hotkey: Callable[[], None] | None = None,
                 on_notification_click: Callable[[], None] | None = None, icon: Path = ICON):
        self.tooltip = tooltip
        self.menu = menu
        self.hotkey = hotkey
        self.on_hotkey = on_hotkey
        self.on_notification_click = on_notification_click
        self.icon_path = icon
        self.hwnd = None
        self.hotkey_problem = ""
        self._requests: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._done = threading.Event()
        self._error: BaseException | None = None
        self._thread: threading.Thread | None = None
        self._icon = None
        self._own_icon = False
        self._taskbar_created = 0
        self._ctrl_handler = HANDLER_ROUTINE(self._console_closing)

    # ------------------------------------------------ sterowanie z innych wątków

    def start(self) -> str:
        """Pokazuje ikonkę i rejestruje skrót. Zwraca opis problemu ze skrótem (albo pusty napis).

        OSError, gdy nie da się w ogóle pokazać ikonki.
        """
        self._thread = threading.Thread(target=self._run, name="ikonka", daemon=True)
        self._thread.start()
        self._ready.wait(10)
        if self._error:
            raise OSError(f"Nie udało się pokazać ikonki przy zegarze: {self._error}")
        if not self._ready.is_set():
            raise OSError("Ikonka przy zegarze nie odpowiada.")
        api().SetConsoleCtrlHandler(self._ctrl_handler, True)
        return self.hotkey_problem

    def notify(self, title: str, text: str, error: bool = False) -> None:
        if self.hwnd:
            self._requests.put((title, text, error))
            api().PostMessageW(self.hwnd, WM_NOTIFY_REQUEST, 0, 0)

    def stop(self) -> None:
        if self.hwnd and not self._done.is_set():
            api().PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
            self._done.wait(5)

    def wait(self) -> None:
        """Czeka, aż ikonka zniknie (np. po „Zakończ”)."""
        while not self._done.wait(0.5):
            pass

    # ------------------------------------------------ wątek okna

    def _run(self) -> None:
        win = api()
        try:
            instance = win.GetModuleHandleW(None)
            window_class = WNDCLASSW(lpfnWndProc=_PROC, hInstance=instance, lpszClassName=WINDOW_CLASS)
            if not win.RegisterClassW(ctypes.byref(window_class)) and ctypes.get_last_error() != 1410:
                raise ctypes.WinError(ctypes.get_last_error())  # 1410: klasa już jest (drugi start w procesie)
            self._taskbar_created = win.RegisterWindowMessageW("TaskbarCreated")
            # Zwykłe, niewidoczne okno (nie „message-only”), bo tylko takie dostaje „TaskbarCreated”.
            self.hwnd = win.CreateWindowExW(0, WINDOW_CLASS, "Norundria Skins", 0, 0, 0, 0, 0,
                                            None, None, instance, None)
            if not self.hwnd:
                raise ctypes.WinError(ctypes.get_last_error())
            _trays[self.hwnd] = self
            self._icon = self._load_icon()
            if not self._shell(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP):
                raise OSError("Windows nie przyjął ikonki.")
            if self.hotkey:
                if not win.RegisterHotKey(self.hwnd, HOTKEY_ID, self.hotkey.modifiers | MOD_NOREPEAT,
                                          self.hotkey.key):
                    self.hotkey_problem = (f"Skrót {self.hotkey.label} jest już zajęty przez inny program. "
                                           "Wpisz inny w pliku .env (HOTKEY) i uruchom program ponownie.")
        except BaseException as error:  # noqa: BLE001 - przekazujemy do start()
            self._error = error
            if self.hwnd:
                _trays.pop(self.hwnd, None)
                win.DestroyWindow(self.hwnd)
            self.hwnd = None
            self._ready.set()
            self._done.set()
            return
        self._ready.set()
        message = wintypes.MSG()
        while win.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            win.TranslateMessage(ctypes.byref(message))
            win.DispatchMessageW(ctypes.byref(message))
        self._done.set()

    def _load_icon(self):
        win = api()
        size = win.GetSystemMetrics(49)  # SM_CXSMICON
        icon = win.LoadImageW(None, str(self.icon_path), 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
        self._own_icon = bool(icon)
        return icon or win.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION

    def _data(self, flags: int) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW(cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=self.hwnd, uID=1, uFlags=flags,
                               uCallbackMessage=WM_TRAY, hIcon=self._icon)
        data.szTip = _clip(self.tooltip, 128)
        return data

    def _shell(self, action: int, flags: int = 0, data: NOTIFYICONDATAW | None = None) -> bool:
        return bool(api().Shell_NotifyIconW(action, ctypes.byref(data or self._data(flags))))

    def _show_notification(self, title: str, text: str, error: bool) -> None:
        data = self._data(NIF_INFO)
        data.szInfoTitle = _clip(title, 64)
        data.szInfo = _clip(text, 256)
        data.dwInfoFlags = (NIIF_ERROR if error else NIIF_INFO) | NIIF_NOSOUND
        self._shell(NIM_MODIFY, data=data)
        api().MessageBeep(MB_ICONERROR if error else 0)

    def _in_background(self, action: Callable[[], None] | None) -> None:
        if action:
            threading.Thread(target=action, name="akcja", daemon=True).start()

    def _show_menu(self) -> None:
        win = api()
        items = self.menu()
        menu = win.CreatePopupMenu()
        try:
            for number, item in enumerate(items, start=1):
                if not item.label:
                    win.AppendMenuW(menu, MF_SEPARATOR, 0, None)
                    continue
                flags = MF_STRING | (0 if item.enabled else MF_GRAYED) | (MF_CHECKED if item.checked else 0)
                win.AppendMenuW(menu, flags, number, item.label)
                if item.default:
                    win.SetMenuDefaultItem(menu, number, 0)
            point = wintypes.POINT()
            win.GetCursorPos(ctypes.byref(point))
            win.SetForegroundWindow(self.hwnd)  # bez tego menu nie znika po kliknięciu obok
            chosen = win.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_NONOTIFY | TPM_RETURNCMD, point.x, point.y,
                                        0, self.hwnd, None)
            win.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        finally:
            win.DestroyMenu(menu)
        if 1 <= chosen <= len(items):
            self._in_background(items[chosen - 1].action)

    def _handle(self, hwnd, message, wparam, lparam) -> int | None:
        """Obsługa komunikatu okna; None oddaje go Windows."""
        win = api()
        if message == WM_TRAY:
            event = lparam & 0xFFFF
            if event in (WM_LBUTTONUP, WM_RBUTTONUP):
                self._show_menu()
            elif event == NIN_BALLOONUSERCLICK:
                self._in_background(self.on_notification_click)
            return 0
        if message == WM_HOTKEY and wparam == HOTKEY_ID:
            self._in_background(self.on_hotkey)
            return 0
        if message == WM_NOTIFY_REQUEST:
            while not self._requests.empty():
                self._show_notification(*self._requests.get_nowait())
            return 0
        if message and message == self._taskbar_created:  # Eksplorator uruchomiony ponownie
            self._shell(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP)
            return 0
        if message == WM_CLOSE:
            win.DestroyWindow(hwnd)
            return 0
        if message == WM_DESTROY:
            self._remove()
            _trays.pop(hwnd, None)
            win.PostQuitMessage(0)
            return 0
        return None

    def _remove(self) -> None:
        if self.hwnd:
            if self.hotkey:
                api().UnregisterHotKey(self.hwnd, HOTKEY_ID)
            self._shell(NIM_DELETE)
            if self._icon and self._own_icon:
                api().DestroyIcon(self._icon)
            self._icon = None
            self.hwnd = None

    def _console_closing(self, event: int) -> bool:
        """Zamknięcie czarnego okna krzyżykiem: zdejmujemy ikonkę, żeby nie została „duchem”."""
        if event in (CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT) and self.hwnd:
            self._shell(NIM_DELETE)
        return False
