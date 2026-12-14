"""Budowanie danych NBT i plików regionów w testach. Każda funkcja zwraca wpis [typ, wartość]."""

import struct
import zlib

from norundria_skins import nbt


def S(text: str):
    return [nbt.STRING, nbt.encode_text(text)]


def B(value: int):
    return [nbt.BYTE, value.to_bytes(1, "big", signed=True)]


def I(value: int):  # noqa: E743 - krótkie nazwy jak typy NBT
    return [nbt.INT, value.to_bytes(4, "big", signed=True)]


def D(value: float):
    return [nbt.DOUBLE, struct.pack(">d", value)]


def C(**fields):
    return [nbt.COMPOUND, {name.encode(): entry for name, entry in fields.items()}]


def L(*entries):
    return [nbt.LIST, [entries[0][0] if entries else nbt.END, [entry[1] for entry in entries]]]


def data(entry, name: bytes = b"") -> bytes:
    return nbt.write(name, entry[1])


def region_file(chunks: dict[int, bytes], external=(), extra_sectors: int = 0) -> tuple[bytes, dict[int, bytes]]:
    """(plik regionu, {indeks: dane do pliku .mcc}) dla rozpakowanych danych chunków, tak jak zapisuje gra."""
    header = bytearray(2 * nbt.SECTOR)
    body = bytearray()
    externals = {}
    for index, chunk in chunks.items():
        payload = zlib.compress(chunk)
        if index in external:
            externals[index] = payload
            record = (1).to_bytes(4, "big") + bytes((nbt.ZLIB | nbt.EXTERNAL,))
        else:
            record = (len(payload) + 1).to_bytes(4, "big") + bytes((nbt.ZLIB,)) + payload
        sectors = -(-len(record) // nbt.SECTOR) + extra_sectors
        offset = 2 + len(body) // nbt.SECTOR
        header[index * 4:index * 4 + 4] = (offset << 8 | sectors).to_bytes(4, "big")
        header[nbt.SECTOR + index * 4:nbt.SECTOR + index * 4 + 4] = (1_700_000_000).to_bytes(4, "big")
        body += record.ljust(sectors * nbt.SECTOR, b"\0")
    return bytes(header + body), externals
