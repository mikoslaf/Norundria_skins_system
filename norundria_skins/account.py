"""Konto na tym komputerze: klucz dostępu i nick.

Po pierwszym wpisaniu (na stronie galerii albo w konsoli) leżą w pliku data/konto.bin, zaszyfrowanym
kontem Windows (DPAPI). Odczyta go tylko ta sama osoba na tym samym komputerze. Folder programu
wysłany komuś innemu niesie plik, którego tam nie da się odczytać: program sam go wtedy usuwa
i prosi o własny klucz i nick. Poza Windows nie ma DPAPI, więc plik leży poza folderem programu
(~/.config/norundria-skins), a wysłany folder go nie zawiera.

Zmienne środowiskowe NORUNDRIA_GITHUB_TOKEN i NORUNDRIA_UPLOADER_NAME (np. testy) mają pierwszeństwo
przed plikiem i nigdy do niego nie trafiają.
"""

import json
import os
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

FILE_NAME = "konto.bin"
_ENTROPY = b"norundria-skins/konto/1"  # plik odczyta tylko ten program, nie inne programy tego konta
_RETRIES = 20  # Windows nie podmieni pliku, który ktoś właśnie czyta: chwilę czekamy


class SealError(Exception):
    """Pliku nie da się tu odszyfrować: inny komputer, inne konto Windows albo uszkodzenie."""


@dataclass(frozen=True)
class Account:
    token: str = ""
    nick: str = ""
    renamed: bool = False


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.LocalFree.restype = ctypes.c_void_p
    _UI_FORBIDDEN = 0x1  # bez okienek systemu

    def _dpapi(function, data: bytes) -> bytes:
        source = ctypes.create_string_buffer(data, len(data))
        entropy = ctypes.create_string_buffer(_ENTROPY, len(_ENTROPY))
        pointer = ctypes.POINTER(ctypes.c_char)
        blob_in = _Blob(len(data), ctypes.cast(source, pointer))
        blob_entropy = _Blob(len(_ENTROPY), ctypes.cast(entropy, pointer))
        result = _Blob()
        if not function(ctypes.byref(blob_in), None, ctypes.byref(blob_entropy), None, None, _UI_FORBIDDEN,
                        ctypes.byref(result)):
            raise SealError(ctypes.FormatError(ctypes.get_last_error()).strip())
        try:
            return ctypes.string_at(result.data, result.size)
        finally:
            _kernel32.LocalFree(ctypes.cast(result.data, ctypes.c_void_p))

    def seal(data: bytes) -> bytes:
        return _dpapi(_crypt32.CryptProtectData, data)

    def unseal(data: bytes) -> bytes:
        return _dpapi(_crypt32.CryptUnprotectData, data)

else:
    def seal(data: bytes) -> bytes:
        return data

    def unseal(data: bytes) -> bytes:
        return data


def default_path(data_dir: Path) -> Path:
    if sys.platform == "win32":
        return data_dir / FILE_NAME
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "norundria-skins" / "konto.json"


def storage_note() -> str:
    """Gdzie i jak leżą klucz i nick: dla ekranu powitalnego i panelu konta."""
    if sys.platform == "win32":
        return ("Klucz i nick zapisują się zaszyfrowane, tylko na tym komputerze i tylko dla Twojego konta Windows. "
                "Jeśli wyślesz komuś folder programu, klucz u tej osoby się nie odczyta: program sam go usunie "
                "i poprosi o jej własny.")
    return ("Klucz i nick zapisują się w Twoim folderze domowym (~/.config/norundria-skins), poza folderem "
            "programu, więc wysłany komuś folder ich nie zawiera.")


def saved_note() -> str:
    """Krótko dla konsoli, po zapisaniu klucza."""
    return "zaszyfrowany: na innym komputerze nie zadziała" if sys.platform == "win32" else "poza folderem programu"


def from_environment(environ: Mapping[str, str] | None = None) -> Account:
    """Klucz i nick ze zmiennych środowiskowych: wygrywają z plikiem i nigdy do niego nie trafiają."""
    environ = os.environ if environ is None else environ
    return Account(environ.get("NORUNDRIA_GITHUB_TOKEN", "").strip(),
                   " ".join(environ.get("NORUNDRIA_UPLOADER_NAME", "").split())[:40])


def retry(action: Callable[[], None]) -> None:
    """Zapis albo usunięcie pliku, który ktoś właśnie czyta, w Windows udaje się dopiero po chwili."""
    for attempt in range(_RETRIES):
        try:
            action()
            return
        except PermissionError:
            if attempt == _RETRIES - 1:
                raise
            time.sleep(0.05)


class SealedFile:
    """Zaszyfrowany plik z danymi JSON. Kolejne odczyty są tanie: odszyfrowujemy go tylko wtedy, gdy się zmienił."""

    def __init__(self, path: Path, seal: Callable[[bytes], bytes] = seal,
                 unseal: Callable[[bytes], bytes] = unseal):
        self.path = path
        self._seal = seal
        self._unseal = unseal
        self._seen: tuple[int, int] | None = None
        self._data: dict = {}
        self.removed = False  # był tu plik z innego komputera (albo uszkodzony), więc go usunęliśmy

    @property
    def stamp(self) -> tuple[int, int] | None:
        """Znak ostatnio odczytanej (albo zapisanej) wersji pliku; None, gdy pliku nie ma."""
        return self._seen

    def load(self) -> dict:
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            self._seen, self._data = None, {}
            return self._data
        except OSError:
            return self._data  # chwilowo niedostępny: zostaje to, co znamy
        mark = (stat.st_mtime_ns, stat.st_size)
        if mark == self._seen:
            return self._data
        try:
            raw = self.path.read_bytes()
        except OSError:
            return self._data  # np. właśnie podmieniany przez inne okno programu
        try:
            data = json.loads(self._unseal(raw).decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("to nie są dane programu")
        except (SealError, ValueError):
            self._remove_foreign()
            return self._data
        self._seen, self._data = mark, data
        return data

    def _remove_foreign(self) -> None:
        try:
            retry(lambda: self.path.unlink(missing_ok=True))
        except OSError:
            pass
        self._seen, self._data = None, {}
        self.removed = True

    def save(self, data: dict) -> None:
        sealed = self._seal(json.dumps(data).encode("utf-8"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        with open(temporary, "wb") as handle:
            handle.write(sealed)
            handle.flush()
            os.fsync(handle.fileno())
        if sys.platform != "win32":
            os.chmod(temporary, 0o600)
        try:
            retry(lambda: os.replace(temporary, self.path))
        except OSError:
            temporary.unlink(missing_ok=True)
            raise
        stat = self.path.stat()
        self._seen, self._data = (stat.st_mtime_ns, stat.st_size), data
        self.removed = False

    def clear(self) -> None:
        retry(lambda: self.path.unlink(missing_ok=True))
        self._seen, self._data = None, {}
        self.removed = False


class Vault:
    """Plik konta: klucz dostępu i nick."""

    def __init__(self, path: Path, seal: Callable[[bytes], bytes] = seal,
                 unseal: Callable[[bytes], bytes] = unseal):
        self._file = SealedFile(path, seal, unseal)

    @property
    def path(self) -> Path:
        return self._file.path

    @property
    def stamp(self) -> tuple[int, int] | None:
        return self._file.stamp

    @property
    def removed(self) -> bool:
        return self._file.removed

    def load(self) -> Account:
        data = self._file.load()
        return Account(str(data.get("token", "")), str(data.get("nick", "")), data.get("renamed") is True)

    def save(self, account: Account) -> None:
        self._file.save({"token": account.token, "nick": account.nick, "renamed": account.renamed,
                         "saved": int(time.time())})

    def clear(self) -> None:
        self._file.clear()
