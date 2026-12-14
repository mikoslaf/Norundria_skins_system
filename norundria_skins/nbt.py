"""Binarny NBT Minecrafta i pliki regionów (.mca), bez zewnętrznych bibliotek.

Drzewo trzyma liczby, tablice i napisy jako surowe bajty, dzięki czemu zapis odtwarza dane bajt w bajt
i zmienia się tylko to, co celowo podmienimy. COMPOUND to słownik {nazwa: [typ, wartość]}, a LIST to
[typ elementów, [wartości]]. Napisy są w „zmodyfikowanym UTF-8” Javy: służą do tego text() i encode_text().
"""

import gzip
import time
import zlib
from dataclasses import dataclass
from pathlib import Path

END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTE_ARRAY, STRING, LIST, COMPOUND, INT_ARRAY, LONG_ARRAY = range(13)
_FIXED = {BYTE: 1, SHORT: 2, INT: 4, LONG: 8, FLOAT: 4, DOUBLE: 8}
_ITEM = {BYTE_ARRAY: 1, INT_ARRAY: 4, LONG_ARRAY: 8}

SECTOR = 4096
_HEADER = 2 * SECTOR
GZIP, ZLIB, RAW = 1, 2, 3
EXTERNAL = 0x80     # bit sposobu kompresji: chunk większy niż 1 MB leży w osobnym pliku c.X.Z.mcc
_MAX_SECTORS = 255


class NbtError(ValueError):
    """Dane nie są poprawnym NBT albo plikiem regionu. Komunikat jest przeznaczony dla użytkownika."""


# ------------------------------------------------------------------ napisy

def text(raw: bytes) -> str:
    """Napis NBT jako str. Java zapisuje \\0 jako C0 80, a znaki spoza BMP jako dwa surogaty po 3 bajty."""
    try:
        decoded = raw.replace(b"\xc0\x80", b"\x00").decode("utf-8", "surrogatepass")
    except UnicodeDecodeError:
        return raw.decode("utf-8", "replace")
    return decoded.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def encode_text(value: str) -> bytes:
    """Odwrotność text()."""
    if value.isascii() and "\0" not in value:
        return value.encode()
    out = bytearray()
    for char in value:
        code = ord(char)
        if code == 0:
            out += b"\xc0\x80"
        elif code > 0xFFFF:
            code -= 0x10000
            out += chr(0xD800 + (code >> 10)).encode("utf-8", "surrogatepass")
            out += chr(0xDC00 + (code & 0x3FF)).encode("utf-8", "surrogatepass")
        else:
            out += char.encode("utf-8", "surrogatepass")
    return bytes(out)


# ------------------------------------------------------------------ drzewo NBT

def _need(data: bytes, end: int) -> None:
    if end > len(data):
        raise NbtError("dane NBT są ucięte")


def _count(data: bytes, pos: int) -> int:
    _need(data, pos + 4)
    count = int.from_bytes(data[pos:pos + 4], "big", signed=True)
    if count < 0:
        raise NbtError("ujemna długość w danych NBT")
    return count


def _read(data: bytes, pos: int, kind: int):
    size = _FIXED.get(kind)
    if size:
        _need(data, pos + size)
        return data[pos:pos + size], pos + size
    if kind == STRING:
        _need(data, pos + 2)
        end = pos + 2 + int.from_bytes(data[pos:pos + 2], "big")
        _need(data, end)
        return data[pos + 2:end], end
    if kind in _ITEM:
        end = pos + 4 + _count(data, pos) * _ITEM[kind]
        _need(data, end)
        return data[pos + 4:end], end
    if kind == LIST:
        _need(data, pos + 1)
        item_kind = data[pos]
        count = _count(data, pos + 1)
        if count and item_kind == END:
            raise NbtError("lista NBT bez typu elementów")
        pos += 5
        items = []
        for _ in range(count):
            item, pos = _read(data, pos, item_kind)
            items.append(item)
        return [item_kind, items], pos
    if kind == COMPOUND:
        entries = {}
        while True:
            _need(data, pos + 1)
            tag = data[pos]
            if tag == END:
                return entries, pos + 1
            name, pos = _read(data, pos + 1, STRING)
            if name in entries:
                raise NbtError("powtórzona nazwa w danych NBT")
            value, pos = _read(data, pos, tag)
            entries[name] = [tag, value]
    raise NbtError(f"nieznany typ w danych NBT ({kind})")


def read(data: bytes) -> tuple[bytes, dict]:
    """(nazwa korzenia, korzeń). Korzeniem jest zawsze COMPOUND."""
    if not data or data[0] != COMPOUND:
        raise NbtError("to nie są dane NBT")
    try:
        name, pos = _read(data, 1, STRING)
        root, end = _read(data, pos, COMPOUND)
    except RecursionError as error:
        raise NbtError("dane NBT są zbyt głęboko zagnieżdżone") from error
    if end != len(data):
        raise NbtError("nadmiarowe bajty po danych NBT")
    return name, root


def _write(out: list, kind: int, value) -> None:
    if kind in _FIXED:
        out.append(value)
    elif kind == STRING:
        if len(value) > 0xFFFF:
            raise NbtError("napis w danych NBT jest za długi")
        out += (len(value).to_bytes(2, "big"), value)
    elif kind in _ITEM:
        out += ((len(value) // _ITEM[kind]).to_bytes(4, "big"), value)
    elif kind == LIST:
        item_kind, items = value
        out += (bytes((item_kind,)), len(items).to_bytes(4, "big"))
        for item in items:
            _write(out, item_kind, item)
    elif kind == COMPOUND:
        for name, (tag, item) in value.items():
            out.append(bytes((tag,)))
            _write(out, STRING, name)
            _write(out, tag, item)
        out.append(b"\x00")
    else:
        raise NbtError(f"nieznany typ w danych NBT ({kind})")


def write(name: bytes, root: dict) -> bytes:
    out = [bytes((COMPOUND,))]
    _write(out, STRING, name)
    _write(out, COMPOUND, root)
    return b"".join(out)


# ------------------------------------------------------------------ pliki regionów

def decompress(method: int, payload: bytes) -> bytes:
    try:
        if method == ZLIB:
            return zlib.decompress(payload)
        if method == GZIP:
            return gzip.decompress(payload)
    except (zlib.error, OSError, EOFError) as error:
        raise NbtError("nie da się rozpakować danych") from error
    if method == RAW:
        return bytes(payload)
    raise NbtError(f"nieznany sposób kompresji ({method}), np. LZ4 z nowszych wersji gry")


@dataclass(frozen=True)
class Chunk:
    index: int    # x + 32·z w obrębie regionu
    offset: int   # pierwszy sektor
    sectors: int


class Region:
    """Plik regionu Anvil: 1024 położenia i 1024 czasy zapisu, potem chunki w sektorach po 4 KiB."""

    def __init__(self, path: Path, raw: bytes | None = None):
        self.path = path
        self.raw = path.read_bytes() if raw is None else raw
        if self.raw and len(self.raw) < _HEADER:
            raise NbtError("nagłówek pliku regionu jest ucięty")
        self.chunks = []
        for index in range(1024 if self.raw else 0):
            location = int.from_bytes(self.raw[index * 4:index * 4 + 4], "big")
            if location:
                self.chunks.append(Chunk(index, location >> 8, location & 0xFF))

    def coordinates(self, chunk: Chunk) -> tuple[int, int]:
        """Numer chunka w świecie, z nazwy pliku r.X.Z.mca."""
        try:
            _, x, z, _ = self.path.name.split(".")
            return int(x) * 32 + chunk.index % 32, int(z) * 32 + chunk.index // 32
        except ValueError as error:
            raise NbtError(f"nietypowa nazwa pliku regionu: {self.path.name}") from error

    def external_path(self, chunk: Chunk) -> Path:
        x, z = self.coordinates(chunk)
        return self.path.with_name(f"c.{x}.{z}.mcc")

    def _record(self, chunk: Chunk) -> tuple[int, bytes]:
        """(sposób kompresji razem z bitem EXTERNAL, skompresowane dane zapisane w tym pliku)."""
        start = chunk.offset * SECTOR
        if chunk.offset < 2 or not chunk.sectors or start + 5 > len(self.raw):
            raise NbtError("wpis chunka wskazuje poza plik regionu")
        length = int.from_bytes(self.raw[start:start + 4], "big")
        if not 1 <= length <= chunk.sectors * SECTOR - 4 or start + 4 + length > len(self.raw):
            raise NbtError("chunk jest ucięty")
        return self.raw[start + 4], self.raw[start + 5:start + 4 + length]

    def data(self, chunk: Chunk) -> bytes:
        method, payload = self._record(chunk)
        if method & EXTERNAL:
            path = self.external_path(chunk)
            try:
                payload = path.read_bytes()
            except OSError as error:
                raise NbtError(f"nie da się odczytać pliku {path.name} ({error.strerror or error})") from error
        return decompress(method & ~EXTERNAL, payload)

    def _check_layout(self) -> None:
        """Zmieniamy chunki w miejscu, więc żaden nie może nachodzić na inny ani na nagłówek."""
        end = 2
        for chunk in sorted(self.chunks, key=lambda item: item.offset):
            if chunk.offset < end:
                raise NbtError("plik regionu jest uszkodzony (chunki nachodzą na siebie)")
            end = chunk.offset + chunk.sectors

    def updated(self, changed: dict[int, bytes]) -> tuple[bytes, dict[Path, bytes]]:
        """Nowa treść pliku i chunki do osobnych plików .mcc. Niczego nie zapisuje na dysku.

        Tak jak w grze: zmieniony chunk zostaje na swoim miejscu, jeśli się mieści, a jeśli nie, trafia
        na koniec pliku. Pozostałe chunki zostają bajt w bajt. Wynik jest sprawdzany przed zwróceniem.
        """
        self._check_layout()
        chunks = {chunk.index: chunk for chunk in self.chunks}
        out = bytearray(self.raw)
        end = max([-(-len(out) // SECTOR)] + [chunk.offset + chunk.sectors for chunk in self.chunks])
        out += bytes(end * SECTOR - len(out))  # nowe miejsca tylko za wszystkim, co już jest zajęte
        externals: dict[Path, bytes] = {}
        now = int(time.time()).to_bytes(4, "big")
        for index, data in changed.items():
            chunk = chunks[index]
            method, _ = self._record(chunk)
            payload = zlib.compress(data)
            record = (len(payload) + 1).to_bytes(4, "big") + bytes((ZLIB,)) + payload
            sectors = -(-len(record) // SECTOR)
            if method & EXTERNAL or sectors > _MAX_SECTORS:
                externals[self.external_path(chunk)] = payload
                record, sectors = (1).to_bytes(4, "big") + bytes((ZLIB | EXTERNAL,)), 1
            start = chunk.offset * SECTOR
            if sectors <= chunk.sectors:
                out[start:start + chunk.sectors * SECTOR] = record.ljust(chunk.sectors * SECTOR, b"\0")
                offset = chunk.offset
            else:
                out[start:start + chunk.sectors * SECTOR] = bytes(chunk.sectors * SECTOR)
                offset = len(out) // SECTOR
                out += record.ljust(sectors * SECTOR, b"\0")
            out[index * 4:index * 4 + 4] = (offset << 8 | sectors).to_bytes(4, "big")
            out[SECTOR + index * 4:SECTOR + index * 4 + 4] = now
        content = bytes(out)
        Region(self.path, content)._verify(self, changed, externals)
        return content, externals

    def _verify(self, old: "Region", changed: dict[int, bytes], externals: dict[Path, bytes]) -> None:
        mine = {chunk.index: chunk for chunk in self.chunks}
        problem = mine.keys() != {chunk.index for chunk in old.chunks}
        if not problem:
            self._check_layout()
            for chunk in old.chunks:
                new = mine[chunk.index]
                if chunk.index not in changed:  # bajt w bajt, także chunk uszkodzony, którego nie umiemy czytać
                    start = chunk.offset * SECTOR
                    before = old.raw[start:start + chunk.sectors * SECTOR]
                    problem = new != chunk or self.raw[start:start + len(before)] != before
                else:
                    method, payload = self._record(new)
                    if method & EXTERNAL:
                        payload = externals[self.external_path(new)]
                    problem = decompress(method & ~EXTERNAL, payload) != changed[chunk.index]
                if problem:
                    break
        if problem:
            raise NbtError("kontrola nowego pliku regionu nie przeszła, plik zostaje bez zmian")
