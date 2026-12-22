"""NPC zapisane w świecie Minecrafta: wyszukiwanie linków do skinów i ich bezpieczna podmiana.

Przeglądamy pliki regionów (.mca: chunki z blokami i bytami, a od wersji 1.17 też osobne pliki bytów)
oraz pliki .dat (np. ekwipunek graczy). Pola SkinUrl szukamy w całym drzewie NBT, więc znajdziemy też
NPC w spawnerach, w przedmiotach i jadące na innych bytach. Pliki tekstowe (np. customnpcs/linkednpcs)
obsługuje migracja klonów.
"""

import gzip
import math
import os
import struct
import sys
import zlib
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import nbt
from .uploader import UploadError

SKIN_KEY = b"SkinUrl"
LOCK_FILE = "session.lock"
IN_USE = ("Świat jest otwarty w grze albo na serwerze. Wyjdź z niego do menu gry albo zatrzymaj serwer "
          "i spróbuj ponownie.")


class WorldInUse(UploadError):
    pass


@dataclass(frozen=True)
class Found:
    path: Path
    label: str  # do raportu: plik, nazwa NPC, pozycja
    name: str
    url: str
    entity: str = ""  # model z NpcModelData.EntityName; pusty: model gracza


def is_world(folder: Path) -> bool:
    return (folder / "level.dat").is_file()


def worlds_inside(folder: Path) -> list[Path]:
    """Światy w podfolderach (np. ktoś podał folder saves zamiast jednego świata)."""
    try:
        return sorted(child for child in folder.iterdir() if child.is_dir() and is_world(child))
    except OSError:
        return []


# ------------------------------------------------------------------ blokada świata

if sys.platform == "win32":
    import msvcrt

    def _lock(handle) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(handle) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(handle) -> None:
        fcntl.lockf(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(handle) -> None:
        fcntl.lockf(handle, fcntl.LOCK_UN)


@contextmanager
def locked(world: Path) -> Iterator[None]:
    """Zajmuje świat tak jak gra, która od wersji 1.16 blokuje plik session.lock. Otwarty świat: WorldInUse.

    Póki trzymamy blokadę, gra ani serwer nie otworzą tego świata. Starsze wersje gry pliku nie blokują,
    więc otwartego świata w nich nie wykryjemy.
    """
    path = world / LOCK_FILE
    if not path.is_file():
        yield
        return
    try:
        handle = path.open("r+b")
    except PermissionError as error:
        raise WorldInUse(f"Nie mogę zająć świata: brak dostępu do pliku {LOCK_FILE}.") from error
    with handle:
        try:
            _lock(handle)
        except OSError as error:
            raise WorldInUse(IN_USE) from error
        try:
            yield
        finally:
            try:
                _unlock(handle)
            except OSError:
                pass  # zamknięcie pliku i tak zwalnia blokadę


# ------------------------------------------------------------------ szukanie NPC

def _position(compound: dict) -> tuple[int, int, int] | None:
    """Pozycja bytu (Pos) albo bloku (x, y, z), jeśli ten COMPOUND ją ma."""
    pos = compound.get(b"Pos")
    if pos and pos[0] == nbt.LIST and pos[1][0] == nbt.DOUBLE and len(pos[1][1]) == 3:
        try:
            return tuple(math.floor(struct.unpack(">d", raw)[0]) for raw in pos[1][1])
        except (ValueError, OverflowError):
            return None
    coordinates = [compound.get(key) for key in (b"x", b"y", b"z")]
    if all(entry and entry[0] == nbt.INT for entry in coordinates):
        return tuple(int.from_bytes(entry[1], "big", signed=True) for entry in coordinates)
    return None


def npc_compounds(root: dict) -> Iterator[tuple[dict, tuple[int, int, int] | None]]:
    """Każdy COMPOUND z napisem SkinUrl, z najbliższą znaną pozycją (jego własną albo bytu, który go niesie)."""
    stack = [(nbt.COMPOUND, root, None)]
    while stack:
        kind, value, position = stack.pop()
        if kind == nbt.LIST:
            item_kind, items = value
            if item_kind in (nbt.COMPOUND, nbt.LIST):
                stack.extend((item_kind, item, position) for item in reversed(items))
            continue
        position = _position(value) or position
        entry = value.get(SKIN_KEY)
        if entry and entry[0] == nbt.STRING:
            yield value, position
        stack.extend((tag, item, position) for tag, item in reversed(value.values())
                     if tag in (nbt.COMPOUND, nbt.LIST))


def _string(compound: dict, key: bytes) -> str:
    entry = compound.get(key)
    return nbt.text(entry[1]).strip() if entry and entry[0] == nbt.STRING else ""


def _read_dat(path: Path) -> tuple[bytes, bool]:
    """(dane, czy plik był spakowany gzipem)."""
    raw = path.read_bytes()
    if raw[:2] != b"\x1f\x8b":
        return raw, False
    try:
        return gzip.decompress(raw), True
    except (OSError, EOFError, zlib.error) as error:
        raise nbt.NbtError("nie da się rozpakować pliku") from error


def _parse(data: bytes) -> tuple[bytes, dict]:
    name, root = nbt.read(data)
    if nbt.write(name, root) != data:  # zmieniamy tylko to, co umiemy zapisać z powrotem bajt w bajt
        raise nbt.NbtError("nietypowy zapis danych NBT, nie zmieniam go")
    return name, root


def _find(path: Path, relative: str, data: bytes) -> list[Found]:
    found = []
    for compound, position in npc_compounds(_parse(data)[1]):
        url = _string(compound, SKIN_KEY)
        if url:
            name = _string(compound, b"Name")
            where = f" ({position[0]} {position[1]} {position[2]})" if position else ""
            model = compound.get(b"NpcModelData")
            entity = _string(model[1], b"EntityName") if model and model[0] == nbt.COMPOUND else ""
            found.append(Found(path, f"{relative}: {name or 'NPC bez nazwy'}{where}", name, url, entity))
    return found


def _chunk_label(relative: str, region: nbt.Region, chunk: nbt.Chunk) -> str:
    try:
        x, z = region.coordinates(chunk)
    except nbt.NbtError:
        return f"{relative}, chunk nr {chunk.index}"
    return f"{relative}, chunk {x} {z}"


def _scan_file(world: Path, path: Path) -> tuple[list[Found], list[tuple[str, str]]]:
    relative = str(path.relative_to(world))
    found, problems = [], []
    try:
        if path.suffix == ".mca":
            region = nbt.Region(path)
            for chunk in region.chunks:
                try:
                    data = region.data(chunk)
                    if SKIN_KEY in data:
                        found += _find(path, relative, data)
                except nbt.NbtError as error:
                    problems.append((_chunk_label(relative, region, chunk), str(error)))
        else:
            data, _ = _read_dat(path)
            if SKIN_KEY in data:
                found += _find(path, relative, data)
    except nbt.NbtError as error:
        problems.append((relative, str(error)))
    except OSError as error:
        problems.append((relative, f"nie da się odczytać pliku ({error.strerror or error})"))
    return found, problems


def scan(world: Path, progress: Callable[[int, int], None] | None = None
         ) -> tuple[int, list[Found], list[tuple[str, str]]]:
    """Przegląda pliki .mca i .dat świata: (liczba plików, znalezione NPC, [(miejsce, powód)] nie do odczytania)."""
    files = sorted(path for path in world.rglob("*") if path.suffix in (".mca", ".dat") and path.is_file())
    found: list[Found] = []
    problems: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:  # zlib działa poza GIL
        try:
            for done, (items, errors) in enumerate(pool.map(lambda path: _scan_file(world, path), files), start=1):
                found += items
                problems += errors
                if progress:
                    progress(done, len(files))  # może przerwać przeglądanie wyjątkiem
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)  # przerwane: reszty plików już nie czytamy
            raise
    return len(files), found, problems


# ------------------------------------------------------------------ podmiana

class _CheckFailed(nbt.NbtError):
    """Zmienione dane nie przeszły kontroli. W przeciwieństwie do nieczytelnego chunka to zatrzymuje cały plik."""


def _replace(data: bytes, links: dict[str, str]) -> tuple[bytes, int]:
    """Nowe dane i liczba zmienionych NPC. Po cofnięciu podmian muszą wyjść dokładnie stare bajty."""
    name, root = _parse(data)
    replaced = []
    for compound, _ in list(npc_compounds(root)):
        old = compound[SKIN_KEY][1]
        new = links.get(nbt.text(old).strip())
        if new is not None:
            compound[SKIN_KEY] = [nbt.STRING, nbt.encode_text(new)]
            replaced.append((compound, old))
    if not replaced:
        return data, 0
    result = nbt.write(name, root)
    for compound, old in replaced:
        compound[SKIN_KEY] = [nbt.STRING, old]
    if nbt.write(name, root) != data or nbt.read(result)[0] != name:
        raise _CheckFailed("kontrola zmienionych danych nie przeszła, plik zostaje bez zmian")
    return result, len(replaced)


def _write_atomic(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def rewrite(path: Path, links: dict[str, str]) -> int:
    """Podmienia linki SkinUrl w jednym pliku .mca albo .dat. Zwraca liczbę zmienionych NPC."""
    if path.suffix != ".mca":
        data, packed = _read_dat(path)
        new, count = _replace(data, links)
        if count:
            _write_atomic(path, gzip.compress(new, mtime=0) if packed else new)
        return count
    region = nbt.Region(path)
    changed: dict[int, bytes] = {}
    count = 0
    for chunk in region.chunks:
        try:
            data = region.data(chunk)
            if SKIN_KEY not in data:
                continue
            new, replaced = _replace(data, links)
        except _CheckFailed:
            raise
        except nbt.NbtError:
            continue  # nieczytelny albo nietypowy chunk zostaje, jaki był (jest w raporcie z przeglądu)
        if replaced:
                changed[chunk.index] = new
                count += replaced
    if changed:
        content, externals = region.updated(changed)
        for external, payload in externals.items():
            _write_atomic(external, payload)
        _write_atomic(path, content)
    return count


def files_to_back_up(path: Path) -> list[Path]:
    """Plik świata, a dla regionu także jego chunki zapisane osobno (c.X.Z.mcc), bo też mogą się zmienić."""
    if path.suffix != ".mca":
        return [path]
    try:
        _, x, z, _ = path.name.split(".")
        region = int(x), int(z)
    except ValueError:
        return [path]
    extra = []
    for external in path.parent.glob("c.*.mcc"):
        try:
            _, chunk_x, chunk_z, _ = external.name.split(".")
            if (int(chunk_x) // 32, int(chunk_z) // 32) == region:
                extra.append(external)
        except ValueError:
            continue
    return [path, *sorted(extra)]
