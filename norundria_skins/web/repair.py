"""Naprawa klonów z galerii (Narzędzia): foldery klonów na tym komputerze, sprawdzenie i naprawa z kopią.

Samo wycinanie obrysu jest w module clones. Tu jest lista folderów do wyboru, opis dla strony i stan:
ostatni wynik (po przerysowaniu Narzędzi wciąż widać kopię i zmienione pliki) oraz ścieżki, które
strona może otworzyć w Eksploratorze. Naprawa trwa chwilę, więc dzieje się w samym zapytaniu.
Ostatnio sprawdzane foldery są wspólne z migracją NPC.
"""

import os
import threading
from collections.abc import Callable
from pathlib import Path

from .. import clones, world
from ..config import Settings
from ..uploader import UploadError
from .migration import LIST_LIMIT, WORLDS_LIMIT, Conflict, Recent, folder_from, game_folders

PICKER_TITLE = "Wybierz folder z klonami NPC (customnpcs\\clones) albo folder gry lub serwera"
RUNNING = "Naprawa klonów już trwa. Poczekaj chwilę, aż się skończy."
NO_BACKUP = "Nie udało się zrobić kopii folderu ({reason}). Pliki klonów są bez zmian."


def _add_place(found: list[dict], folder: Path, where: str, group: str) -> None:
    files, broken = clones.needs_repair(folder)
    found.append({"path": str(folder), "name": folder.name, "where": where, "group": group,
                  "files": files, "broken": broken})


def _key(folder: Path) -> str:
    return os.path.normcase(os.path.abspath(folder))


def _located(folder: Path) -> Path | None:
    try:
        target = clones.locate(folder)
    except UploadError:
        return None  # świat bez klonów obok
    return target if clones.clone_files(target) else None


def places(settings: Settings, recent: Recent) -> list[dict]:
    """Foldery klonów do wyboru jednym kliknięciem, z liczbą plików do naprawy: klony gry i jej światów,
    NPC_FOLDER z .env i ostatnio sprawdzane (także w migracji: wtedy klony tego świata albo serwera).
    Folder z kilku grup pokazujemy raz, z opisem gry albo ustawień zamiast samej ścieżki."""
    chosen: dict[str, tuple[Path, str, str]] = {}
    for where, root in game_folders():
        if (root / "customnpcs" / "clones").is_dir():
            chosen.setdefault(_key(root / "customnpcs" / "clones"), (root / "customnpcs" / "clones", where, "game"))
        for folder in world.worlds_inside(root / "saves")[:WORLDS_LIMIT]:
            inside = folder / "customnpcs" / "clones"
            if inside.is_dir() and clones.clone_files(inside):  # puste foldery ma prawie każdy świat
                chosen.setdefault(_key(inside), (inside, f"{where}, świat „{folder.name}”", "game"))
    if settings.npc_folder and settings.npc_folder.is_dir() and (target := _located(settings.npc_folder)):
        chosen.setdefault(_key(target), (target, "NPC_FOLDER w pliku .env", "settings"))
    for folder in recent.load():
        if target := _located(folder):
            chosen.setdefault(_key(target), (target, "", "recent"))
    found: list[dict] = []
    for folder, where, group in chosen.values():
        _add_place(found, folder, where, group)
    return found


def _relative(folder: Path, path: Path) -> str:
    try:
        return str(path.relative_to(folder))
    except ValueError:
        return str(path)


def _problems(folder: Path, problems: dict[Path, str]) -> list[dict]:
    return [{"file": _relative(folder, path), "reason": reason} for path, reason in list(problems.items())[:LIST_LIMIT]]


def _config(folder: Path) -> str:
    config = clones.randompatches(folder)
    return str(config) if config else ""


def describe(found: clones.CloneScan, picked: Path) -> dict:
    """Podsumowanie przed naprawą."""
    folder = found.folder
    return {
        "folder": str(folder), "name": folder.name, "picked": str(picked), "files": len(found.files),
        "broken": [{"file": _relative(folder, path), "name": path.stem, "boxes": boxes}
                   for path, boxes in list(found.broken.items())[:LIST_LIMIT]],
        "broken_count": len(found.broken), "boxes": sum(found.broken.values()),
        "unreadable": _problems(folder, found.unreadable), "unreadable_count": len(found.unreadable),
        "randompatches": _config(folder),
    }


def outcome(done: clones.CloneRepair) -> dict:
    folder = done.folder
    return {
        "folder": str(folder), "name": folder.name, "files": done.files, "nothing": not done.backup,
        "repaired": [_relative(folder, path) for path in done.repaired[:LIST_LIMIT]],
        "repaired_count": len(done.repaired), "boxes": done.boxes,
        "failed": _problems(folder, done.failed), "failed_count": len(done.failed),
        "unreadable": _problems(folder, done.unreadable), "unreadable_count": len(done.unreadable),
        "backup": str(done.backup) if done.backup else "", "randompatches": _config(folder),
    }


class Repairs:
    """Jedna naprawa naraz. busy: powód, dla którego teraz nie wolno (trwa migracja albo aktualizacja)."""

    def __init__(self, recent: Recent, busy: Callable[[], str] = lambda: ""):
        self.recent = recent
        self.busy = busy
        self.result: dict | None = None
        self._folder: Path | None = None  # ostatnio sprawdzony albo naprawiony folder klonów
        self._backup: Path | None = None
        self._lock = threading.Lock()
        self._working = threading.Lock()

    @property
    def running(self) -> bool:
        return self._working.locked()

    def state(self, settings: Settings) -> dict:
        return {"places": places(settings, self.recent), "result": self.result}

    def check(self, text: str) -> dict:
        """Sprawdza folder (nic nie zmienia)."""
        picked = folder_from(text)
        folder = clones.locate(picked)
        found = clones.scan(folder)
        self.recent.add(folder)
        with self._lock:
            self._folder = folder
        return describe(found, picked)

    def repair(self, text: str) -> dict:
        if not self._working.acquire(blocking=False):
            raise Conflict(RUNNING)
        try:
            reason = self.busy()
            if reason:
                raise Conflict(reason)
            folder = clones.locate(folder_from(text))
            try:
                done = clones.repair(folder)
            except OSError as error:
                raise UploadError(NO_BACKUP.format(reason=error.strerror or error)) from error
            self.recent.add(folder)
            result = outcome(done)
            with self._lock:
                self._folder, self.result = folder, result
                if done.backup:
                    self._backup = done.backup
            return result
        finally:
            self._working.release()

    def dismiss(self) -> None:
        with self._lock:
            self.result = None

    def target(self, what: str) -> Path | None:
        """Folder klonów albo kopia z ostatniej naprawy, do otwarcia w Eksploratorze (tylko te ścieżki)."""
        with self._lock:
            path = {"folder": self._folder, "backup": self._backup}.get(what)
        return path if path and path.exists() else None
