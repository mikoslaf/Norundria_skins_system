"""Naprawa klonów z Mob Clonera, które po postawieniu znikają: NPC wraca tam, gdzie go sklonowano.

Przyczyna: mod RandomPatches (opcja fix_mc-2025 w config/randompatches.toml) zapisuje w danych
każdego stworzenia jego obrys, czyli pole "BoundingBox" z sześcioma liczbami, i przy wczytaniu
zawsze go przywraca. Mob Cloner zapisuje klon bez pozycji i przy postawieniu daje mu nową, ale
obrys zostaje stary. Przy pierwszym ruchu NPC przeskakuje więc na miejsce, w którym go
sklonowano. Bez tego pola gra liczy obrys od nowa z pozycji, więc wystarczy je usunąć z pliku
klonu. Mob Cloner czyta plik przy każdym postawieniu, więc naprawa działa bez restartu gry.
Klony zapisane później przy włączonej opcji znów mają to pole.

Pliki klonów to tekstowy zapis NBT (np. 1b), a nie czysty JSON. Wycinamy tylko bajty wpisu z
obrysem (z przecinkiem i wcięciem), a reszta pliku zostaje bez zmian, także kodowanie i końce linii.
Każdy plik czytamy przed zmianą i po niej. Po zmianie musi mieć wszystko poza obrysem dokładnie tak
jak przedtem, inaczej zostaje bez zmian.
"""

import codecs
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import migrate, world
from .uploader import UploadError

KEY = b"BoundingBox"
BACKUP_MARK = "_kopia_"  # kopie robione przez program leżą obok folderu, z datą w nazwie
MAX_DEPTH = 256  # w plikach klonów jest kilkanaście poziomów; więcej to nie zapis z gry
NUMBER = re.compile(rb"-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?[dD]?")
TOKEN = re.compile(rb"""
    (?P<space>\s+)
  | (?P<string>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<typed>\[\s*[BIL]\s*;)
  | (?P<open>[{\[])
  | (?P<close>[}\]])
  | (?P<comma>,)
  | (?P<colon>:)
  | (?P<word>[^\s{}\[\],:"']+)
  | (?P<bad>.)
""", re.VERBOSE | re.DOTALL)
FIX_OPTION = re.compile(rb'^[ \t]*"?fix_mc-2025"?[ \t]*=[ \t]*true\b', re.MULTILINE | re.IGNORECASE)
NO_CLONES = ("To folder świata, a w nim ani obok nie ma klonów NPC. Wybierz folder customnpcs\\clones "
             "gry albo serwera.")


class CloneError(ValueError):
    """Pliku nie da się bezpiecznie zmienić (np. nie wygląda jak zapis klonu): zostaje bez zmian."""


# ---------------------------------------------------------------- odczyt zapisu NBT

def _unquote(raw: bytes) -> bytes:
    if raw[:1] in (b'"', b"'"):
        return re.sub(rb"\\(.)", rb"\1", raw[1:-1], flags=re.DOTALL)
    return raw


def _is_box(key: bytes, value) -> bool:
    """Obrys z RandomPatches: "BoundingBox" z listą sześciu liczb."""
    return (_unquote(key) == KEY and isinstance(value, tuple) and value[0] == b"[" and len(value[1]) == 6
            and all(isinstance(item, bytes) and NUMBER.fullmatch(item) for item in value[1]))


class _Parser:
    """Czyta zapis do porównania: obiekt to (b"{", ((klucz, wartość), ...)), lista to (b"[" + typ, (...)),
    a liczba albo tekst to jego bajty. Przy okazji zapisuje, które bajty wyciąć razem z każdym obrysem."""

    def __init__(self, data: bytes, start: int):
        self.data = data
        self.tokens = []
        for match in TOKEN.finditer(data, start):
            kind = match.lastgroup
            if kind == "bad":
                raise CloneError(f"nieoczekiwany znak w bajcie {match.start()}")
            if kind != "space":
                self.tokens.append((kind, match.start(), match.end()))
        self.index = 0
        self.cuts: list[tuple[int, int]] = []

    def take(self) -> tuple[str, int, int]:
        if self.index >= len(self.tokens):
            raise CloneError("plik się urywa")
        token = self.tokens[self.index]
        self.index += 1
        return token

    def closes(self, char: bytes) -> bool:
        if self.index < len(self.tokens):
            kind, start, end = self.tokens[self.index]
            if kind == "close" and self.data[start:end] == char:
                self.index += 1
                return True
        return False

    def value(self, depth: int):
        if depth > MAX_DEPTH:
            raise CloneError("za dużo zagnieżdżeń")
        kind, start, end = self.take()
        text = self.data[start:end]
        if kind == "open":
            return self.compound(end, depth) if text == b"{" else self.listing(b"", depth)
        if kind == "typed":
            return self.listing(re.search(rb"[BIL]", text)[0], depth)
        if kind in ("string", "word"):
            return text
        raise CloneError(f"nieoczekiwany znak w bajcie {start}")

    def compound(self, lead: int, depth: int) -> tuple:
        entries, before = [], None  # before: przecinek przed bieżącym wpisem
        if self.closes(b"}"):
            return b"{", ()
        while True:
            kind, start, end = self.take()
            if kind not in ("string", "word"):
                raise CloneError(f"brak nazwy pola w bajcie {start}")
            key = self.data[start:end]
            if self.take()[0] != "colon":
                raise CloneError(f"brak dwukropka po polu {_unquote(key).decode('utf-8', 'replace')}")
            value = self.value(depth + 1)
            value_end = self.tokens[self.index - 1][2]
            kind, start, end = self.take()
            if _is_box(key, value):
                if kind == "comma":  # dalej są inne pola: wycinamy wcięcie, wpis i przecinek po nim
                    self.cuts.append((lead, end))
                else:  # ostatnie pole: wycinamy przecinek przed nim (jeśli jest), wcięcie i wpis
                    self.cuts.append((before[0] if before else lead, value_end))
            entries.append((key, value))
            if kind == "comma":
                lead, before = end, (start, end)
            elif kind == "close" and self.data[start:end] == b"}":
                return b"{", tuple(entries)
            else:
                raise CloneError(f"brak przecinka albo nawiasu w bajcie {start}")

    def listing(self, kind_of_array: bytes, depth: int) -> tuple:
        items = []
        if self.closes(b"]"):
            return b"[" + kind_of_array, ()
        while True:
            items.append(self.value(depth + 1))
            kind, start, end = self.take()
            if kind == "close" and self.data[start:end] == b"]":
                return b"[" + kind_of_array, tuple(items)
            if kind != "comma":
                raise CloneError(f"brak przecinka albo nawiasu w bajcie {start}")


def _parse(data: bytes) -> tuple[tuple, list[tuple[int, int]]]:
    parser = _Parser(data, len(codecs.BOM_UTF8) if data.startswith(codecs.BOM_UTF8) else 0)
    try:
        tree = parser.value(0)
    except RecursionError as error:
        raise CloneError("za dużo zagnieżdżeń") from error
    if parser.index != len(parser.tokens):
        raise CloneError("po końcu zapisu są jeszcze jakieś dane")
    if tree[:1] != (b"{",):
        raise CloneError("to nie jest zapis NPC")
    return tree, parser.cuts


def _without_boxes(node):
    if not isinstance(node, tuple):
        return node
    kind, items = node
    if kind == b"{":
        return kind, tuple((key, _without_boxes(value)) for key, value in items if not _is_box(key, value))
    return kind, tuple(_without_boxes(item) for item in items)


def strip(data: bytes) -> tuple[bytes, int]:
    """Zapis klonu bez obrysów i ich liczba (także u jeźdźców w "Passengers"). Bez obrysu: te same bajty i 0.
    CloneError, gdy plik ma pole "BoundingBox", ale nie da się go bezpiecznie wyciąć."""
    if KEY not in data:
        return data, 0
    tree, cuts = _parse(data)
    if not cuts:
        return data, 0
    result, position = bytearray(), 0
    for start, end in sorted(cuts):
        if start < position:
            raise CloneError("dwa obrysy w jednym miejscu")
        result += data[position:start]
        position = end
    result += data[position:]
    changed = bytes(result)
    try:
        after, left = _parse(changed)
    except CloneError as error:
        raise CloneError(f"po wycięciu obrysu plik byłby uszkodzony ({error})") from error
    if left or after != _without_boxes(tree):
        raise CloneError("po wycięciu obrysu plik różniłby się od oryginału")
    return changed, len(cuts)


# ---------------------------------------------------------------- foldery i pliki

def _subfolders(folder: Path) -> list[Path]:
    try:
        return sorted(child for child in folder.iterdir() if child.is_dir() and BACKUP_MARK not in child.name)
    except OSError:
        return []


def clone_files(folder: Path) -> list[Path]:
    """Pliki klonów: *.json w folderze i w podfolderach zakładek Mob Clonera (clones/1, clones/2…),
    bez kopii zrobionych przez program."""
    found = []
    for place in (folder, *_subfolders(folder)):
        try:
            found += [path for path in place.glob("*.json") if path.is_file()]
        except OSError:
            continue
    return sorted(found)


def _has_clones(folder: Path) -> bool:
    return folder.is_dir() and bool(clone_files(folder))


def locate(folder: Path) -> Path:
    """Folder klonów dla wybranego folderu: sam folder klonów (także pobrany z serwera albo jedna
    zakładka), folder customnpcs, gry, serwera albo świata."""
    inside = folder / "customnpcs" / "clones"
    candidates = [folder / "clones"] if folder.name.lower() == "customnpcs" else []
    candidates.append(inside)
    if world.is_world(folder):  # klony obok świata: na serwerze w folderze serwera, w grze nad saves
        candidates += [folder.parent / "customnpcs" / "clones", folder.parent.parent / "customnpcs" / "clones"]
    for candidate in candidates:
        if _has_clones(candidate):
            return candidate
    if inside.is_dir():
        return inside  # pusty folder klonów gry albo serwera: pokażemy, że nie ma tam plików
    if world.is_world(folder):
        raise UploadError(NO_CLONES)
    return folder


def needs_repair(folder: Path) -> tuple[int, int]:
    """(pliki klonów, pliki z polem "BoundingBox") bez dokładnego sprawdzania: do listy folderów."""
    files = clone_files(folder)
    broken = 0
    for path in files:
        try:
            broken += KEY in path.read_bytes()
        except OSError:
            continue
    return len(files), broken


def randompatches(folder: Path) -> Path | None:
    """Ustawienia RandomPatches z włączoną opcją fix_mc-2025 w grze albo na serwerze tych klonów."""
    for root in list(folder.parents)[:4]:
        config = root / "config" / "randompatches.toml"
        try:
            if FIX_OPTION.search(config.read_bytes()):
                return config
        except OSError:
            continue
    return None


# ---------------------------------------------------------------- sprawdzenie i naprawa

@dataclass
class CloneScan:
    folder: Path
    files: list[Path] = field(default_factory=list)            # wszystkie pliki klonów
    broken: dict[Path, int] = field(default_factory=dict)      # plik -> liczba obrysów do wycięcia
    unreadable: dict[Path, str] = field(default_factory=dict)  # plik -> powód, dla którego zostanie bez zmian


@dataclass
class CloneRepair:
    folder: Path
    files: int
    repaired: list[Path] = field(default_factory=list)
    boxes: int = 0
    failed: dict[Path, str] = field(default_factory=dict)      # nie udało się zapisać: plik bez zmian
    unreadable: dict[Path, str] = field(default_factory=dict)
    backup: Path | None = None


def _plan(folder: Path) -> tuple[CloneScan, dict[Path, tuple[bytes, bytes]]]:
    """Sprawdzenie i gotowe nowe treści plików do naprawy: plik -> (bajty teraz, bajty bez obrysu)."""
    found, planned = CloneScan(folder, clone_files(folder)), {}
    for path in found.files:
        try:
            data = path.read_bytes()
            changed, boxes = strip(data)
        except CloneError as error:
            found.unreadable[path] = str(error)
        except OSError as error:
            found.unreadable[path] = f"błąd odczytu ({error.strerror or error})"
        else:
            if boxes:
                found.broken[path] = boxes
                planned[path] = (data, changed)
    return found, planned


def scan(folder: Path) -> CloneScan:
    """Sprawdza wszystkie pliki klonów w folderze. Niczego nie zmienia."""
    return _plan(folder)[0]


def _write(path: Path, data: bytes) -> None:
    """Zapis przez plik tymczasowy, żeby nie zostawić połówki pliku."""
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def repair(folder: Path) -> CloneRepair:
    """Kopia całego folderu obok niego, a potem wycięcie obrysów z plików, które je mają.
    OSError: nie udało się zrobić kopii (wtedy żaden plik się nie zmienił)."""
    found, planned = _plan(folder)
    result = CloneRepair(folder, len(found.files), unreadable=found.unreadable)
    if not planned:
        return result
    result.backup = migrate.backup_folder(folder)  # najpierw kopia, dopiero potem jakiekolwiek zmiany
    for path, (data, changed) in planned.items():
        boxes = found.broken[path]
        try:
            current = path.read_bytes()
            if current != data:  # plik zmienił się po sprawdzeniu (ktoś zapisał klon od nowa)
                changed, boxes = strip(current)
            if boxes:
                _write(path, changed)
        except CloneError as error:
            result.failed[path] = str(error)
        except OSError as error:
            result.failed[path] = f"błąd zapisu ({error.strerror or error})"
        else:
            if boxes:
                result.repaired.append(path)
                result.boxes += boxes
    return result
