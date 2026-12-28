"""Zestawy pancerzy NPC, wspólne dla wszystkich: pliki JSON w repozytorium skinów (skins/.pancerze/).

Zestaw to części pancerza i ich jakość, nigdy gotowe liczby. Te strona liczy z web/static/armour.json, więc gdy
wartości w systemie walki się zmienią, stare zestawy same pokażą nowe.

W repozytorium plików nie da się zmieniać ani usuwać. Każdy zapis to więc nowa wersja w osobnym pliku
(<id>-<wersja>.json) i liczy się najwyższa, a usunięcie zestawu to wersja z polem „removed”. Pliki mógł dodać każdy
z kluczem, dlatego ich treści nie ufamy (clean).
"""

import json
import re
import secrets
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .github_store import FileExists, GitHubError, TooLarge
from .naming import ARMOUR_PREFIX, armour_path
from .uploader import Uploader, clean_name

ID = r"[0-9a-f]{12}"
WORD = r"[a-z0-9-]{1,40}"  # miejsce na postaci, przedmiot i jakość, np. „right-arm2”, „helm-stozkowy”, „dobra”
MAX_SLOTS = 40  # miejsc jest 14; zapas na nowe w kolejnych wersjach programu
MAX_BYTES = 20_000  # pełny zestaw ma ok. 2 KB
MAX_LABELS = 8
_LABEL_LENGTH = 30
_MAX_VERSIONS = 50  # tyle ostatnich wersji jednego zestawu można przejrzeć
_FILE = re.compile(rf"{re.escape(ARMOUR_PREFIX)}({ID})-([1-9][0-9]{{0,4}})\.json")
_WORD = re.compile(WORD)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_REFRESH_AGE = 15  # sekundy: tyle ufamy liście plików; zajęty numer wersji i tak wykryje GitHub

FOREIGN = "To zestaw osoby „{author}”. Kliknij „Klonuj”, żeby mieć własny i móc go zmieniać."
GONE = "Tego zestawu już nie ma na liście. Kliknij „Klonuj”, żeby zapisać go jako nowy."
CHANGED = ("Ten zestaw ma już nowszą wersję, zapisaną w innym oknie albo na innym komputerze. Otworzysz ją z listy, "
           "a swoje zmiany zapiszesz osobno przyciskiem „Klonuj”.")


class ArmourError(Exception):
    """Komunikat przeznaczony dla użytkownika."""


class Missing(ArmourError):
    pass


class Conflict(ArmourError):
    pass


def _text(value) -> str:
    return value if isinstance(value, str) else ""


def _word(value) -> bool:
    return _WORD.fullmatch(_text(value)) is not None


def _labels(values) -> list[str]:
    """Etykiety bez pustych i powtórzonych (wielkość liter nie ma znaczenia). Przecinek je rozdziela, więc w nich go nie ma."""
    labels: dict[str, str] = {}
    for value in values if isinstance(values, list) else []:
        label = clean_name(_text(value).replace(",", " "))[:_LABEL_LENGTH].strip()
        if label:
            labels.setdefault(label.casefold(), label)
    return list(labels.values())[:MAX_LABELS]


def clean(data: bytes) -> dict | None:
    """Zestaw z pliku w repozytorium, bez niepoprawnych wpisów. None, gdy to w ogóle nie jest zestaw."""
    try:
        saved = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(saved, dict) or not isinstance(saved.get("slots"), dict):
        return None
    slots = {}
    for slot, piece in saved["slots"].items():
        if (len(slots) < MAX_SLOTS and _word(slot) and isinstance(piece, dict)
                and _word(piece.get("item")) and _word(piece.get("quality"))):
            slots[slot] = {"item": piece["item"], "quality": piece["quality"]}
    created_at = _text(saved.get("created_at"))
    return {"name": clean_name(_text(saved.get("name"))) or "Bez nazwy", "author": clean_name(_text(saved.get("author"))),
            "labels": _labels(saved.get("labels")), "created_at": created_at if _DATE.fullmatch(created_at) else "",
            "removed": saved.get("removed") is True, "slots": slots}


class Builds:
    def __init__(self, uploader: Uploader):
        self.uploader = uploader
        self.catalog = uploader.catalog
        self._read: dict[str, dict | None] = {}  # suma git → zestaw z tego pliku (treść pod sumą się nie zmienia)

    # ---------------------------------------------------------------- odczyt

    def _files(self) -> Iterator[tuple[str, tuple[int, str, str]]]:
        """Wszystkie wersje wszystkich zestawów: id, (numer wersji, ścieżka, suma git)."""
        for path, sha in self.catalog.files(ARMOUR_PREFIX).items():
            if match := _FILE.fullmatch(path):
                yield match[1], (int(match[2]), path, sha)

    def _newest(self) -> dict[str, tuple[int, str, str]]:
        """Najnowsza wersja każdego zestawu."""
        newest: dict[str, tuple[int, str, str]] = {}
        for build_id, file in self._files():
            newest[build_id] = max(file, newest.get(build_id, file))
        return newest

    def _load(self, path: str, sha: str) -> dict | None:
        if sha not in self._read:
            try:
                self._read[sha] = clean(self.catalog.file(path, sha, MAX_BYTES))
            except TooLarge:  # takiego pliku program nie zapisał
                self._read[sha] = None
        return self._read[sha]

    def _mine(self, build: dict) -> bool:
        return build["author"].casefold() == clean_name(self.uploader.settings.uploader_name).casefold()

    def _shown(self, build_id: str, version: int, build: dict) -> dict:
        return {"id": build_id, "version": version, "name": build["name"], "labels": build["labels"],
                "author": build["author"], "mine": self._mine(build), "created_at": build["created_at"],
                "slots": build["slots"]}

    def all(self) -> tuple[list[dict], str]:
        """(zestawy wszystkich osób, ostrzeżenie). Przy kłopotach z GitHubem: te, które już są na tym komputerze."""
        warning = ""
        try:
            self.catalog.refresh(max_age=_REFRESH_AGE)
        except GitHubError as error:
            warning = str(error)

        def load(entry: tuple[str, tuple[int, str, str]]) -> dict | None:
            build_id, (version, path, sha) = entry
            build = self._load(path, sha)
            return None if build is None or build["removed"] else self._shown(build_id, version, build)

        builds, failed = [], 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            for loading in [pool.submit(load, entry) for entry in self._newest().items()]:
                try:
                    builds.append(loading.result())
                except (GitHubError, OSError):
                    failed += 1
        if failed and not warning:
            warning = f"Nie udało się pobrać części zestawów ({failed}). Odśwież stronę za chwilę."
        return [build for build in builds if build], warning

    def versions(self, build_id: str) -> list[dict]:
        """Zapisane wersje jednego zestawu, od najnowszej. Treść starszych pobieramy dopiero tutaj."""
        self.catalog.refresh(max_age=_REFRESH_AGE)
        files = sorted((file for each, file in self._files() if each == build_id), reverse=True)[:_MAX_VERSIONS]
        with ThreadPoolExecutor(max_workers=8) as pool:
            found = list(pool.map(lambda file: self._load(*file[1:]), files))
        if not found or found[0] is None or found[0]["removed"]:
            raise Missing(GONE)
        return [self._shown(build_id, version, build) for (version, _, _), build in zip(files, found) if build]

    # ---------------------------------------------------------------- zapis (zawsze nowy plik)

    def save(self, name: str, slots: dict[str, dict], labels: list[str], build_id: str = "", version: int = 0) -> dict:
        """Nowy zestaw albo, z build_id, następna wersja własnego. version: którą jego wersję ktoś zmieniał."""
        name = clean_name(name)
        if not name:
            raise ArmourError("Podaj nazwę zestawu.")
        if build_id:
            self._own(build_id, version)
        else:
            build_id, version = secrets.token_hex(6), 0
        build = {"name": name, "labels": _labels(labels), "slots": slots}
        return self._write(build_id, version + 1, build, f"Zapisano zestaw pancerza: {name}")

    def remove(self, build_id: str, version: int) -> None:
        build = self._own(build_id, version)
        self._write(build_id, version + 1, {**build, "removed": True}, f"Usunięto zestaw pancerza: {build['name']}")

    def _own(self, build_id: str, version: int) -> dict:
        """Najnowsza wersja zestawu, jeśli wolno ją teraz zmienić."""
        self.catalog.refresh(max_age=_REFRESH_AGE)
        newest, path, sha = self._newest().get(build_id, (0, "", ""))
        build = self._load(path, sha) if newest else None
        if build is None or build["removed"]:
            raise Missing(GONE)
        if not self._mine(build):
            raise ArmourError(FOREIGN.format(author=build["author"]))
        if newest != version:
            raise Conflict(CHANGED)
        return build

    def _write(self, build_id: str, version: int, build: dict, message: str) -> dict:
        saved = {"schema": 1, "name": build["name"], "labels": build["labels"],
                 "author": self.uploader.settings.uploader_name,
                 "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 **({"removed": True} if build.get("removed") else {}), "slots": build["slots"]}
        data = json.dumps(saved, ensure_ascii=False, indent=2).encode()
        path = armour_path(build_id, version)
        try:
            _, sha = self.uploader.store.create_file(path, data, message)
        except FileExists as error:  # ktoś zapisał tę wersję w ostatniej chwili
            self.catalog.refresh()
            raise Conflict(CHANGED) from error
        self.catalog.add_file(path, sha, data)
        return self._shown(build_id, version, clean(data))
