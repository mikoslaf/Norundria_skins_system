"""Binarny NBT i pliki regionów: odczyt, zapis bajt w bajt, przenoszenie chunków."""

import random
import struct
import zlib

import pytest
from nbt_build import B, C, D, I, L, S, data, region_file

from norundria_skins import nbt

# plik hello_world.nbt z opisu formatu NBT
HELLO = bytes.fromhex("0a000b68656c6c6f20776f726c640800046e616d65000942616e616e72616d6100")


def test_reads_reference_file():
    name, root = nbt.read(HELLO)
    assert name == b"hello world" and root == {b"name": [nbt.STRING, b"Bananrama"]}
    assert nbt.write(name, root) == HELLO


def test_every_type_survives_unchanged():
    document = C(
        byte=B(-5), short=[nbt.SHORT, (-300).to_bytes(2, "big", signed=True)], int=I(2**31 - 1),
        long=[nbt.LONG, (-(2**40)).to_bytes(8, "big", signed=True)], float=[nbt.FLOAT, struct.pack(">f", 1.5)],
        double=D(-2.25), nan=[nbt.DOUBLE, bytes.fromhex("7ff8000000000001")],
        bytes=[nbt.BYTE_ARRAY, bytes((1, 2, 255))], ints=[nbt.INT_ARRAY, bytes(8)],
        longs=[nbt.LONG_ARRAY, bytes(range(16))], text=S("Józef Łucznik 🙂 \0 koniec"),
        empty=L(), nested=L(L(I(1), I(2)), L(S("a"))), compounds=L(C(a=I(1)), C()),
        deep=C(deeper=C(deepest=L(C(SkinUrl=S("https://i.imgur.com/a.png"))))),
    )
    encoded = data(document, b"korzen")
    name, root = nbt.read(encoded)
    assert name == b"korzen" and root == document[1]
    assert nbt.write(name, root) == encoded


def test_java_modified_utf8():
    raw = nbt.encode_text("a\0ą🙂")
    assert raw == b"a\xc0\x80" + "ą".encode() + b"\xed\xa0\xbd\xed\xb9\x82"
    assert nbt.text(raw) == "a\0ą🙂"
    assert nbt.encode_text("https://x.pl/a.png") == b"https://x.pl/a.png"
    assert nbt.text(b"\xff\xfe") == "��"  # śmieci nie wywracają odczytu


@pytest.mark.parametrize("broken", [
    b"", HELLO[:-1], HELLO + b"\x00", b"\x08" + HELLO[1:],
    bytes.fromhex("0a0000" "0100016101" "0100016102" "00"),      # dwa razy to samo pole
    bytes.fromhex("0a0000" "0900016100" "00000002" "00"),        # lista bez typu z elementami
    bytes.fromhex("0a0000" "0b000161" "ffffffff" "00"),          # ujemna długość tablicy
])
def test_broken_data_is_rejected(broken):
    with pytest.raises(nbt.NbtError):
        nbt.read(broken)


def chunks_of(region: nbt.Region) -> dict[int, bytes]:
    return {chunk.index: region.data(chunk) for chunk in region.chunks}


def noise(size: int, seed: int) -> bytes:
    """Dane, których zlib nie skompresuje, żeby panować nad liczbą sektorów."""
    return random.Random(seed).randbytes(size)


def test_region_round_trip(tmp_path):
    chunks = {0: noise(3000, 1), 5: data(C(a=I(1))), 1023: noise(9000, 2)}
    raw, _ = region_file(chunks)
    region = nbt.Region(tmp_path / "r.0.0.mca", raw)
    assert [chunk.index for chunk in region.chunks] == [0, 5, 1023]
    assert chunks_of(region) == chunks
    assert nbt.Region(tmp_path / "r.0.0.mca", b"").chunks == []


def test_changed_chunk_stays_or_moves_to_the_end(tmp_path):
    chunks = {0: noise(3000, 1), 1: noise(3000, 2), 2: noise(9000, 3)}
    raw, _ = region_file(chunks)
    region = nbt.Region(tmp_path / "r.0.0.mca", raw)
    before = {chunk.index: chunk for chunk in region.chunks}

    content, externals = region.updated({0: noise(6000, 4), 2: noise(100, 5)})
    after = nbt.Region(tmp_path / "r.0.0.mca", content)
    moved = {chunk.index: chunk for chunk in after.chunks}
    assert not externals
    assert chunks_of(after) == {0: noise(6000, 4), 1: chunks[1], 2: noise(100, 5)}
    assert moved[0].offset >= before[2].offset + before[2].sectors      # nie zmieścił się: na koniec
    assert (moved[2].offset, moved[2].sectors) == (before[2].offset, 1)  # zmieścił się: w tym samym miejscu
    assert moved[1] == before[1]
    start = before[1].offset * nbt.SECTOR
    assert content[start:start + nbt.SECTOR] == raw[start:start + nbt.SECTOR]
    assert len(content) % nbt.SECTOR == 0
    old_slot = before[0].offset * nbt.SECTOR
    assert content[old_slot:old_slot + nbt.SECTOR] == bytes(nbt.SECTOR)  # stare miejsce wyczyszczone


def test_external_chunks(tmp_path):
    folder = tmp_path / "region"
    folder.mkdir()
    chunks = {33: data(C(a=I(1))), 34: data(C(b=I(2)))}
    raw, externals = region_file(chunks, external={33})
    (folder / "c.-31.1.mcc").write_bytes(externals[33])  # region -1.0, chunk 33 = (1, 1) → świat (-31, 1)
    region = nbt.Region(folder / "r.-1.0.mca", raw)
    assert chunks_of(region) == chunks

    content, written = region.updated({33: data(C(a=I(7)))})
    assert content[:nbt.SECTOR] == raw[:nbt.SECTOR]  # położenia bez zmian, chunk dalej w osobnym pliku
    assert zlib.decompress(written[folder / "c.-31.1.mcc"]) == data(C(a=I(7)))

    huge = noise(1_100_000, 6)  # więcej niż 255 sektorów: gra zapisuje taki chunk osobno
    content, written = region.updated({34: huge})
    assert zlib.decompress(written[folder / "c.-30.1.mcc"]) == huge
    (folder / "c.-30.1.mcc").write_bytes(written[folder / "c.-30.1.mcc"])
    assert chunks_of(nbt.Region(folder / "r.-1.0.mca", content))[34] == huge


def test_unreadable_and_damaged_regions(tmp_path):
    raw, _ = region_file({0: data(C(a=I(1)))})
    lz4 = bytearray(raw)
    lz4[2 * nbt.SECTOR + 4] = 4
    region = nbt.Region(tmp_path / "r.0.0.mca", bytes(lz4))
    with pytest.raises(nbt.NbtError, match="LZ4"):
        region.data(region.chunks[0])

    overlapping = bytearray(raw)
    overlapping[4:8] = overlapping[0:4]  # dwa chunki w tym samym miejscu
    region = nbt.Region(tmp_path / "r.0.0.mca", bytes(overlapping))
    with pytest.raises(nbt.NbtError, match="nachodzą"):
        region.updated({0: data(C(a=I(2)))})

    with pytest.raises(nbt.NbtError):
        nbt.Region(tmp_path / "r.0.0.mca", raw[:100])
    with pytest.raises(nbt.NbtError):
        nbt.Region(tmp_path / "r.0.0.mca", raw).data(nbt.Chunk(0, 9, 1))  # wpis poza plikiem


def test_odd_region_names_only_block_external_chunks(tmp_path):
    raw, _ = region_file({0: data(C(a=I(1)))})
    region = nbt.Region(tmp_path / "kopia.mca", raw)
    assert region.data(region.chunks[0]) == data(C(a=I(1)))
    with pytest.raises(nbt.NbtError, match="nazwa"):
        region.coordinates(region.chunks[0])
