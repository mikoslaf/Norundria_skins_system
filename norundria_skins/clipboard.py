"""Co jest w schowku: link, ścieżka pliku, skopiowany plik, obrazek PNG albo fragment strony.

Odczyt działa tylko w Windows (ctypes). Rozpoznawanie zawartości (classify) to czysta funkcja.
"""

import html
import os
import re
import sys
import time
from dataclasses import dataclass

from .naming import is_own_link

_LIMIT = 20 * 1024 * 1024  # większych danych ze schowka nawet nie czytamy
CF_UNICODETEXT, CF_HDROP = 13, 15
BITMAP_FORMATS = (2, 8, 17)  # CF_BITMAP, CF_DIB, CF_DIBV5
_IMG = re.compile(r"""<img\b[^>]*?\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)


@dataclass(frozen=True)
class Clip:
    text: str = ""
    html: str = ""
    files: tuple[str, ...] = ()
    png: bytes = b""
    bitmap: bool = False  # jest zwykła bitmapa (np. zrzut ekranu), czyli bez przezroczystości


@dataclass(frozen=True)
class Source:
    """kind: url, file, png, own (już nasz link), many (kilka plików), bitmap, text, empty."""
    kind: str
    value: str = ""
    png: bytes = b""  # zapasowo: obrazek skopiowany razem z linkiem, gdyby link nie dał się pobrać


def img_src(fragment: str) -> str:
    """Adres pierwszego obrazka z fragmentu strony (tak przeglądarka kopiuje „Kopiuj obraz”)."""
    match = _IMG.search(fragment)
    if not match:
        return ""
    src = html.unescape(next(group for group in match.groups() if group is not None)).strip()
    return src if src.lower().startswith(("http://", "https://")) else ""


def html_fragment(raw: bytes) -> str:
    """Treść formatu „HTML Format”: nagłówek z przesunięciami (w bajtach), potem kod strony."""
    start = re.search(rb"StartFragment:(\d+)", raw[:400])
    end = re.search(rb"EndFragment:(\d+)", raw[:400])
    if start and end and int(start[1]) < int(end[1]) <= len(raw):
        raw = raw[int(start[1]):int(end[1])]
    return raw.decode("utf-8", errors="replace")


def classify(clip: Clip, repo: str) -> Source:
    """Kolejność: link w tekście, ścieżka w tekście, skopiowany plik, a gdy nie ma tekstu: obrazek ze strony."""
    text = clip.text.strip()
    candidate = text.strip("<>")  # Discord lubi otaczać linki
    if candidate.lower().startswith(("http://", "https://")) and not re.search(r"\s", candidate):
        if is_own_link(candidate, repo):
            return Source("own", candidate)
        return Source("url", candidate, clip.png)
    path = text.strip("\"'")
    if path and "\n" not in path and os.path.isfile(path):  # Eksplorator: „Kopiuj jako ścieżkę”
        return Source("file", path)
    if len(clip.files) > 1:
        return Source("many")
    if clip.files:
        return Source("file", clip.files[0])
    if text:  # zwykły tekst: nie zgadujemy, który obrazek ktoś miał na myśli
        return Source("text", text)
    src = img_src(clip.html)
    if src:
        return Source("own", src) if is_own_link(src, repo) else Source("url", src, clip.png)
    if clip.png:
        return Source("png", png=clip.png)
    if clip.bitmap:
        return Source("bitmap")
    return Source("empty")


# ---------------------------------------------------------------- odczyt (Windows)

class _Api:
    def __init__(self):
        import ctypes
        from ctypes import wintypes

        self.ctypes = ctypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.CloseClipboard.argtypes = []
        user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
        user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
        user32.GetClipboardData.argtypes = [wintypes.UINT]
        user32.GetClipboardData.restype = wintypes.HANDLE
        user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
        user32.RegisterClipboardFormatW.restype = wintypes.UINT
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = wintypes.LPVOID
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalSize.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalSize.restype = ctypes.c_size_t
        shell32.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell32.DragQueryFileW.restype = wintypes.UINT
        self.user32, self.kernel32, self.shell32 = user32, kernel32, shell32
        self.html_format = user32.RegisterClipboardFormatW("HTML Format")
        self.png_formats = [user32.RegisterClipboardFormatW(name) for name in ("PNG", "image/png")]

    def has(self, fmt: int) -> bool:
        return bool(fmt) and bool(self.user32.IsClipboardFormatAvailable(fmt))

    def read(self, fmt: int) -> bytes:
        if not self.has(fmt):
            return b""
        handle = self.user32.GetClipboardData(fmt)
        if not handle:
            return b""
        size = self.kernel32.GlobalSize(handle)
        if not size or size > _LIMIT:
            return b""
        pointer = self.kernel32.GlobalLock(handle)
        if not pointer:
            return b""
        try:
            return self.ctypes.string_at(pointer, size)
        finally:
            self.kernel32.GlobalUnlock(handle)

    def files(self) -> tuple[str, ...]:
        if not self.has(CF_HDROP):
            return ()
        handle = self.user32.GetClipboardData(CF_HDROP)
        if not handle:
            return ()
        count = self.shell32.DragQueryFileW(handle, 0xFFFFFFFF, None, 0)
        names = []
        for index in range(min(count, 50)):
            length = self.shell32.DragQueryFileW(handle, index, None, 0)
            buffer = self.ctypes.create_unicode_buffer(length + 1)
            self.shell32.DragQueryFileW(handle, index, buffer, length + 1)
            names.append(buffer.value)
        return tuple(names)


_api: _Api | None = None


def snapshot() -> Clip:
    """Odczytuje schowek. OSError, gdy się nie da (inny system albo schowek zajęty)."""
    global _api
    if sys.platform != "win32":
        raise OSError("Odczyt schowka działa tylko w Windows.")
    _api = _api or _Api()
    for _ in range(20):  # inny program może właśnie trzymać schowek
        if _api.user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        raise OSError("Schowek jest zajęty przez inny program.")
    try:
        text = _api.read(CF_UNICODETEXT).decode("utf-16-le", errors="replace").split("\0", 1)[0]
        png = next((data for data in map(_api.read, _api.png_formats) if data), b"")
        return Clip(text=text, html=html_fragment(_api.read(_api.html_format)), files=_api.files(), png=png,
                    bitmap=any(map(_api.has, BITMAP_FORMATS)))
    finally:
        _api.user32.CloseClipboard()
