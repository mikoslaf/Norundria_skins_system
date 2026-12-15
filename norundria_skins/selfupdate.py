"""Aktualizacja programu na miejscu: paczka z wydania na GitHubie, sprawdzenie, podmiana plików i ponowny start.

Kolejność: paczka trafia do data/aktualizacja, rozpakowuje się obok i dopiero cała sprawdzona podmienia
pliki programu. Zmieniają się tylko pliki, które są w nowej wersji inne, a każdy podmieniany albo usuwany
plik najpierw trafia do kopii (folder poprzednia-<wersja>), więc błąd w połowie cofa wszystko. Plik konta,
ustawienia (.env), dane (data/) i .venv zostają nietknięte.

Uruchomiony program ma swój kod w pamięci, a Windows nie blokuje plików .py, więc podmiana działa przy
działającym programie. Nowa wersja rusza po ponownym uruchomieniu: konsolę uruchamia od nowa start.bat
(kod RESTART_CODE), a proces w tle osobny mały proces, który czeka, aż ten się zakończy.
"""

import errno
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import requests

from . import CODE_REPO

PACKAGE = "Norundria_Skins.zip"  # paczka dla użytkowników w każdym wydaniu (workflow release.yml)
OWNED = "norundria_skins"  # w tym folderze paczka jest kompletna: pliki spoza niej to pozostałości
REQUIRED = (f"{OWNED}/__init__.py", f"{OWNED}/__main__.py")
PROTECTED = {".env", "data", ".venv", ".git"}  # tego paczka nie może zmienić
RESTART_CODE = 75  # start.bat i start.sh uruchamiają wtedy program jeszcze raz, w tym samym oknie
MAX_DOWNLOAD = 50 * 1024 * 1024
MAX_UNPACKED = 200 * 1024 * 1024
MAX_FILES = 5000
USER_AGENT = "norundria-skins"
_ATTEMPTS = 20  # plik chwilowo zajęty (np. czyta go antywirus): kolejne próby co 0,15 s
_VERSION = re.compile(r"""^__version__\s*=\s*["']([^"']+)["']""", re.MULTILINE)
_RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)
CREATE_NEW_PROCESS_GROUP, CREATE_BREAKAWAY_FROM_JOB, CREATE_NO_WINDOW = 0x200, 0x01000000, 0x08000000

GIT_FOLDER = ("To folder z kodem programu (repozytorium git), więc przycisk go nie zaktualizuje. "
              "Użyj polecenia git pull.")
NO_FILES = "W folderze programu brakuje jego plików. Zaktualizuj program ręcznie (PORADNIK, rozdział 14)."
OFFLINE = "Nie udało się pobrać nowej wersji: brak połączenia z GitHubem. Sprawdź internet i spróbuj ponownie."
DAMAGED = "Pobrana paczka jest uszkodzona. Spróbuj ponownie."
NOT_OURS = "Pobrany plik nie jest paczką programu Norundria Skins. Zgłoś to administratorowi."


class UpdateError(Exception):
    """Komunikat przeznaczony dla użytkownika."""


def blocker(base_dir: Path) -> str:
    """Dlaczego tego folderu nie da się zaktualizować przyciskiem (pusty napis: da się)."""
    if (base_dir / ".git").exists():
        return GIT_FOLDER
    if not all((base_dir / name).is_file() for name in REQUIRED):
        return NO_FILES
    return ""


def writable(base_dir: Path) -> str:
    """Czy program może zmieniać swoje pliki. Pusty napis albo opis problemu."""
    for folder in (base_dir, base_dir / OWNED):
        probe = folder / f".proba-zapisu-{os.getpid()}.tmp"
        try:
            probe.write_bytes(b"")
            probe.unlink()
        except OSError:
            return (f"Program nie może zmieniać plików w folderze {folder}. Przenieś folder programu "
                    "w zwykłe miejsce (np. C:\\NorundriaSkins) albo zaktualizuj program ręcznie.")
    return ""


def file_problem(error: OSError) -> str:
    """Błąd pliku w zrozumiałych słowach."""
    where = f" ({error.filename})" if error.filename else ""
    if isinstance(error, PermissionError):
        return f"plik jest używany przez inny program albo brak uprawnień{where}"
    return f"{error.strerror or error}{where}"


# ---------------------------------------------------------------- pobranie

def download(url: str, target: Path, *, size: int = 0, digest: str = "",
             progress: Callable[[int, int], None] = lambda done, total: None) -> Path:
    """Pobiera paczkę z wydania do pliku target i sprawdza rozmiar oraz sumę SHA-256 podaną przez GitHub."""
    if not url.startswith(f"https://github.com/{CODE_REPO}/releases/download/"):
        raise UpdateError(NOT_OURS)
    if size > MAX_DOWNLOAD:
        raise UpdateError(NOT_OURS)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    checksum = hashlib.sha256()
    done = 0
    try:
        with requests.get(url, stream=True, timeout=(10, 60), headers={"User-Agent": USER_AGENT}) as response:
            if response.status_code != 200:
                raise UpdateError(f"GitHub nie oddał paczki (błąd {response.status_code}). Spróbuj ponownie później.")
            total = size or int(response.headers.get("Content-Length") or 0)
            with partial.open("wb") as handle:
                for chunk in response.iter_content(64 * 1024):
                    done += len(chunk)
                    if done > MAX_DOWNLOAD:
                        raise UpdateError(NOT_OURS)
                    handle.write(chunk)
                    checksum.update(chunk)
                    progress(done, max(total, done))
        if size and done != size:
            raise UpdateError("Paczka pobrała się niecała. Spróbuj ponownie.")
        algorithm, _, expected = digest.partition(":")
        if algorithm == "sha256" and expected.lower() != checksum.hexdigest():
            raise UpdateError(DAMAGED)
        os.replace(partial, target)
    except requests.RequestException as error:
        partial.unlink(missing_ok=True)
        raise UpdateError(OFFLINE) from error
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return target


# ---------------------------------------------------------------- sprawdzenie i rozpakowanie

def _member_name(info: zipfile.ZipInfo) -> str:
    """Bezpieczna ścieżka pliku z paczki (z „/”) albo UpdateError: bez „..”, dysków, dowiązań i nazw,
    których Windows nie pozwala utworzyć."""
    name = info.filename
    parts = name.split("/")
    unsafe = ("\\" in name or ":" in name or any(not part or part in (".", "..") for part in parts)
              or any(part != part.rstrip(". ") or _RESERVED.fullmatch(part) or any(ord(char) < 32 for char in part)
                     for part in parts))
    link = (info.external_attr >> 16) & 0o170000 == 0o120000
    if unsafe or link or parts[0].casefold() in PROTECTED:
        raise UpdateError(NOT_OURS)
    return name


def package_version(text: str) -> str:
    found = _VERSION.search(text)
    return found[1] if found else ""


def unpack(archive: Path, folder: Path, version: str) -> list[str]:
    """Sprawdza paczkę i rozpakowuje ją do pustego folderu. Zwraca ścieżki plików (z „/”).

    Paczka musi zawierać program w wersji version, inaczej po aktualizacji program dalej widziałby
    „nową wersję” i proponował ją bez końca.
    """
    shutil.rmtree(folder, ignore_errors=True)
    try:
        with zipfile.ZipFile(archive) as package:
            members = [info for info in package.infolist() if not info.is_dir()]
            if len(members) > MAX_FILES or sum(info.file_size for info in members) > MAX_UNPACKED:
                raise UpdateError(NOT_OURS)
            names, seen = [], set()
            for info in members:
                name = _member_name(info)
                if name.casefold() in seen:
                    raise UpdateError(NOT_OURS)
                seen.add(name.casefold())
                names.append(name)
            if not set(REQUIRED) <= set(names):
                raise UpdateError(NOT_OURS)
            found = package_version(package.read(REQUIRED[0]).decode("utf-8", "replace"))
            if found != version:
                raise UpdateError(f"Paczka na GitHubie zawiera wersję {found or 'nieznaną'} zamiast {version}. "
                                  "Zgłoś to administratorowi.")
            for info, name in zip(members, names):
                target = folder.joinpath(*name.split("/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.open(info) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError) as error:
        raise UpdateError(DAMAGED) from error
    return names


# ---------------------------------------------------------------- podmiana plików

@dataclass(frozen=True)
class Installed:
    changed: int  # podmienione albo dodane
    removed: int  # pozostałości poprzedniej wersji
    backup: Path


class InstallError(UpdateError):
    """Podmiana się nie udała. restored: czy wszystko wróciło na miejsce."""

    def __init__(self, message: str, restored: bool):
        super().__init__(message)
        self.restored = restored


def _replace(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(_ATTEMPTS):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == _ATTEMPTS - 1:
                raise
            time.sleep(0.15)
        except OSError as error:
            if error.errno != errno.EXDEV and getattr(error, "winerror", None) != 17:  # 17: inny dysk
                raise
            shutil.move(source, target)  # DATA_DIR na innym dysku: kopia zamiast przeniesienia
            return


def _owned_files(base_dir: Path) -> list[str]:
    found = []
    for folder, directories, names in os.walk(base_dir / OWNED):
        directories[:] = [name for name in directories if name != "__pycache__"]
        found += [Path(folder, name).relative_to(base_dir).as_posix() for name in names]
    return found


def _differs(new: Path, old: Path) -> bool:
    try:
        if not old.is_file() or old.stat().st_size != new.stat().st_size:
            return True
        return old.read_bytes() != new.read_bytes()
    except OSError:
        return True


def _prune(root: Path) -> None:
    """Usuwa puste foldery po pozostałościach (bez samego root)."""
    for folder, directories, names in os.walk(root, topdown=False):
        if Path(folder) != root and not names:
            try:
                Path(folder).rmdir()
            except OSError:
                pass


def install(base_dir: Path, staging: Path, files: list[str], backup: Path) -> Installed:
    """Podmienia pliki programu na rozpakowane w staging. Stare pliki (i pozostałości w folderze OWNED,
    których nowa wersja już nie ma) trafiają do kopii backup. Przy błędzie wszystko wraca na miejsce."""
    keep = {name.casefold() for name in files}
    stale = [name for name in _owned_files(base_dir) if name.casefold() not in keep]
    changed = [name for name in files if _differs(staging / name, base_dir / name)]
    done: list[tuple[Path, Path]] = []

    def move(source: Path, target: Path) -> None:
        _replace(source, target)
        done.append((source, target))

    try:
        for name in stale:
            move(base_dir / name, backup / name)
        for name in changed:
            current = base_dir / name
            if current.is_dir():
                raise OSError(errno.EISDIR, "w tym miejscu jest folder", str(current))
            if current.exists():
                move(current, backup / name)
            move(staging / name, current)
    except OSError as error:
        left = 0
        for source, target in reversed(done):
            try:
                _replace(target, source)
            except OSError:
                left += 1
        reason = file_problem(error)
        if left:
            raise InstallError(f"Nie udało się podmienić plików programu: {reason}. Nie udało się też przywrócić "
                               f"plików poprzedniej wersji ({left}), więc program może nie działać. Pobierz go "
                               f"ręcznie (PORADNIK, rozdział 14). Poprzednie pliki są w {backup}.", False) from error
        raise InstallError(f"Nie udało się podmienić plików programu: {reason}. Nic się nie zmieniło. "
                           "Spróbuj ponownie.", True) from error
    _prune(base_dir / OWNED)
    return Installed(len(changed), len(stale), backup)


# ---------------------------------------------------------------- ponowne uruchomienie w tle (Windows)

# Osobny proces (sam Python bez .venv, bez bibliotek programu, więc niczego w .venv nie blokuje): czeka,
# aż poprzednia wersja się zakończy, i uruchamia nową przez start.bat (ten sam sposób co skrót, razem
# z doinstalowaniem składników przez uv). Gdy coś pójdzie nie tak, pokazuje okienko.
_RELAUNCHER = r"""
import ctypes
import subprocess
import sys
from ctypes import wintypes

pids, command, folder, log, stuck, failed = sys.argv[1:7]
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
user32 = ctypes.WinDLL("user32")
user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]


def still_running(pid, milliseconds):
    handle = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return False
    try:
        return kernel32.WaitForSingleObject(handle, milliseconds) == 0x102  # WAIT_TIMEOUT
    finally:
        kernel32.CloseHandle(handle)


def tell(text):
    user32.MessageBoxW(None, text, "Norundria Skins", 0x10 | 0x10000 | 0x40000)


program, *others = [int(pid) for pid in pids.split(",") if pid]
if still_running(program, 60000):
    tell(stuck)
    sys.exit(1)
for pid in others:
    still_running(pid, 10000)  # pośrednik z .venv kończy się zaraz po programie
with open(log, "ab") as output:
    code = subprocess.call(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                           creationflags=0x08000000)
if code:
    tell(failed)
"""

STUCK = ("Norundria Skins zaktualizował się, ale poprzednia wersja programu nie zakończyła się w ciągu minuty.\n\n"
         "Zakończ program (ikonka przy zegarze → Zakończ) i uruchom go ponownie skrótem „Norundria Skins”.")
NOT_STARTED = ("Norundria Skins zaktualizował się, ale nie uruchomił się ponownie.\n\n"
               "Zamknij czarne okno konsoli programu, jeśli jest otwarte, i uruchom program skrótem "
               "„Norundria Skins”.\nSzczegóły: {log}")


def relaunch(base_dir: Path, log: Path) -> None:
    """Gdy ten proces się zakończy, uruchamia program w tle od nowa (start.bat --w-tle --cicho). Tylko Windows.
    OSError, gdy nie da się uruchomić procesu, który na to czeka."""
    if sys.platform != "win32":
        raise OSError("Ponowne uruchomienie w tle działa tylko w Windows.")
    python = Path(getattr(sys, "_base_executable", "") or sys.executable)
    if not python.is_file():
        python = Path(sys.executable)
    pids = [os.getpid()]
    if os.path.normcase(str(python)) != os.path.normcase(sys.executable):
        pids.append(os.getppid())  # pośrednik z .venv, który uruchomił ten proces
    shell = os.environ.get("COMSPEC") or "cmd.exe"
    command = f'"{shell}" /d /s /c ""{base_dir / "start.bat"}" --w-tle --cicho"'
    log.parent.mkdir(parents=True, exist_ok=True)
    environment = {key: value for key, value in os.environ.items() if key.upper() != "__PYVENV_LAUNCHER__"}
    arguments = [str(python), "-I", "-c", _RELAUNCHER, ",".join(map(str, pids)), command, str(base_dir), str(log),
                 STUCK, NOT_STARTED.format(log=log)]
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    options = dict(cwd=base_dir, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, close_fds=True)
    try:
        subprocess.Popen(arguments, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:  # zadanie (job) nie pozwala się odłączyć: zwykły start też przeżyje ten proces
        subprocess.Popen(arguments, creationflags=flags, **options)
