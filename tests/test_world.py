"""Migracja NPC postawionych w świecie (pliki regionów i .dat)."""

import gzip
import os
import subprocess
import threading
import sys
from pathlib import Path

import pytest
from nbt_build import B, C, D, I, L, S, data, region_file
from test_cli import Script
from test_migrate import OWN, Stop, clone, fake_downloads, report_rows, snapshot  # noqa: F401 - fake_downloads to fixture

from norundria_skins import migrate, nbt, world
from norundria_skins.app import App
from norundria_skins.cli import Console

pytestmark = pytest.mark.usefixtures("fake_downloads")

A, A_COPY, B_LINK, DEAD = ("https://i.imgur.com/a.png", "https://i.ibb.co/x/a-kopia.png",
                           "https://i.ibb.co/x/b.png", "https://i.imgur.com/brak.png")
MAIN = Path("region/r.0.0.mca")
NETHER = Path("DIM-1/region/r.-1.0.mca")
PLAYER = Path("playerdata/17d42706-5d02-4070-bc5f-f4df7cd9ebb0.dat")
LINKED = Path("customnpcs/linkednpcs/Strażnik.json")
EXTERNAL = Path("region/c.0.2.mcc")  # chunk 64 regionu 0.0, zapisany osobno jak bardzo duże chunki


def npc(name, url, pos=None):
    fields = dict(id=S("customnpcs:customnpc"), Name=S(name), Title=S(""), SkinUrl=S(url), UsingSkinUrl=B(2),
                  Texture=S("customnpcs:textures/entity/humanmale/steve.png"))
    if pos:
        fields["Pos"] = L(*(D(value) for value in pos))
    return C(**fields)


def chunk(*entities, tiles=()):
    return data(C(DataVersion=I(2586), Level=C(
        xPos=I(0), zPos=I(0), Entities=L(*entities), TileEntities=L(*tiles),
        Sections=L(C(Y=B(0), BlockStates=[nbt.LONG_ARRAY, bytes(range(64)) * 4])))))


def world_files(url=lambda link: link) -> dict[Path, bytes]:
    """Pliki świata testowego. url pozwala zbudować ten sam świat z nowymi linkami (oczekiwany wynik)."""
    zombie = C(id=S("minecraft:zombie"), Pos=L(D(8.2), D(70.0), D(9.9)), Passengers=L(npc("Jeździec", url(B_LINK))))
    spawner = C(id=S("minecraft:mob_spawner"), x=I(5), y=I(60), z=I(-6), SpawnData=npc("W spawnerze", url(A_COPY)))
    main, externals = region_file({
        0: chunk(npc("Kowal", url(A), (1.5, 64.0, -2.5)), npc("Nasz", OWN, (3.0, 64.0, 3.0)), zombie,
                 tiles=[spawner]),
        2: chunk(npc("Martwy", DEAD, (40.0, 64.0, 1.0)), npc("Pusty", "", (41.0, 64.0, 1.0))),
        33: chunk(C(id=S("minecraft:cow"), Pos=L(D(20.0), D(64.0), D(20.0)))),
        64: chunk(npc("Olbrzym", url(B_LINK), (2.0, 64.0, 33.0))),
    }, external={64})
    nether, _ = region_file({31: chunk(npc("Piekielny", url(A), (-10.5, 40.0, 3.5)))})
    item = C(id=S("minecraft:villager_spawn_egg"), Count=B(1), tag=C(EntityTag=npc("W kieszeni", url(B_LINK))))
    return {
        Path("level.dat"): gzip.compress(data(C(Data=C(LevelName=S("Test")))), mtime=0),
        Path("session.lock"): "☃".encode(),
        MAIN: main,
        EXTERNAL: externals[64],
        NETHER: nether,
        PLAYER: gzip.compress(data(C(Inventory=L(item))), mtime=0),
        LINKED: clone(url(B_LINK)),
        Path("advancements/17d42706.json"): b"{}",
    }


def build(folder: Path, url=lambda link: link) -> Path:
    for relative, content in world_files(url).items():
        (folder / relative).parent.mkdir(parents=True, exist_ok=True)
        (folder / relative).write_bytes(content)
    return folder


@pytest.fixture
def test_world(tmp_path):
    return build(tmp_path / "saves" / "Test")


def chunks(path: Path) -> dict[int, bytes]:
    region = nbt.Region(path)
    return {item.index: region.data(item) for item in region.chunks}


def test_analysis_finds_npcs_everywhere_and_changes_nothing(uploader, store, test_world):
    before = snapshot(test_world)
    plan = migrate.analyze(uploader, test_world)
    assert plan.world and plan.places == 9 and not plan.unreadable
    assert len(plan.links) == 5 and list(plan.ready) == [A, B_LINK, A_COPY]
    assert list(plan.dead) == [DEAD] and plan.own == {OWN}
    assert [place.label for place in plan.links[A]] == [f"{NETHER}: Piekielny (-11 40 3)", f"{MAIN}: Kowal (1 64 -3)"]
    assert sorted(place.label for place in plan.links[B_LINK]) == sorted([
        f"{MAIN}: Jeździec (8 70 9)", f"{MAIN}: Olbrzym (2 64 33)", f"{PLAYER}: W kieszeni", str(LINKED)])
    assert [place.label for place in plan.links[A_COPY]] == [f"{MAIN}: W spawnerze (5 60 -6)"]
    assert plan.ready[A].name == "Piekielny"
    assert snapshot(test_world) == before and not store.files


def test_apply_changes_only_skin_links(uploader, store, test_world, tmp_path):
    before = snapshot(test_world)
    report = migrate.apply(uploader, migrate.analyze(uploader, test_world))
    rows = report_rows(report.report)
    new = {row["stary link"]: row["nowy link"] for row in rows if row["status"] == "zamieniono"}
    assert set(new) == {A, A_COPY, B_LINK} and new[A] == new[A_COPY] and store.commits == 1
    assert (report.moved, report.entries, report.files_changed, report.failed) == (3, 7, 4, {})

    expected = build(tmp_path / "oczekiwany", lambda link: new.get(link, link))
    after = snapshot(test_world)
    for region in (MAIN, NETHER):
        assert chunks(test_world / region) == chunks(expected / region)
    assert gzip.decompress(after[PLAYER.as_posix()]) == gzip.decompress((expected / PLAYER).read_bytes())
    assert after[LINKED.as_posix()] == (expected / LINKED).read_bytes()
    for unchanged in ("level.dat", "session.lock", "advancements/17d42706.json"):
        assert after[unchanged] == before[unchanged]

    old, new_region = nbt.Region(test_world / MAIN, before[MAIN.as_posix()]), nbt.Region(test_world / MAIN)
    for index in (2, 33):  # chunki bez zmian: te same bajty w tym samym miejscu
        item = next(item for item in old.chunks if item.index == index)
        start, end = item.offset * nbt.SECTOR, (item.offset + item.sectors) * nbt.SECTOR
        assert item in new_region.chunks and new_region.raw[start:end] == old.raw[start:end]

    changed = [MAIN, EXTERNAL, NETHER, PLAYER, LINKED]
    assert snapshot(report.backup) == {path.as_posix(): before[path.as_posix()] for path in changed}
    assert report.changed_files == sorted(test_world / path for path in changed)  # z osobnym chunkiem .mcc
    assert report.backup.parent == test_world.parent and report.backup.name.startswith("Test_kopia_")
    assert not list(test_world.rglob("*.tmp"))

    statuses = {row["plik"]: row["status"] for row in rows}
    assert statuses[f"{MAIN}: Martwy (40 64 1)"].startswith("nie działa")
    assert statuses[f"{MAIN}: Nasz (3 64 3)"] == "już z GitHuba"


def test_world_skins_have_their_own_group_in_the_gallery(uploader, store, test_world):
    migrate.apply(uploader, migrate.analyze(uploader, test_world))
    skins = uploader.catalog.skins()
    uploader.catalog.load_details(skins)
    assert len(skins) == 2 and {skin.meta["source"]["type"] for skin in skins} == {"world"}
    assert {skin.group("mikoslaf") for skin in skins} == {"Tester (ze świata)"}


def test_second_run_changes_nothing(uploader, store, test_world):
    migrate.apply(uploader, migrate.analyze(uploader, test_world))
    before = snapshot(test_world)
    plan = migrate.analyze(uploader, test_world)
    assert not plan.ready and len(plan.own) == 3
    report = migrate.apply(uploader, plan)
    assert report.moved == 0 and report.backup is None and snapshot(test_world) == before and store.commits == 1


def test_damaged_chunk_is_reported_and_the_rest_is_migrated(uploader, test_world):
    region = nbt.Region(test_world / MAIN)
    cow = next(item for item in region.chunks if item.index == 33)
    damaged = bytearray(region.raw)
    damaged[cow.offset * nbt.SECTOR + 5:cow.offset * nbt.SECTOR + 15] = b"zepsute!!!"
    (test_world / MAIN).write_bytes(bytes(damaged))

    plan = migrate.analyze(uploader, test_world)
    assert plan.unreadable == [(f"{MAIN}, chunk 1 1", "nie da się rozpakować danych")]
    report = migrate.apply(uploader, plan)
    assert report.entries == 7 and not report.failed
    after = nbt.Region(test_world / MAIN)
    start = cow.offset * nbt.SECTOR
    assert after.raw[start:start + nbt.SECTOR] == bytes(damaged[start:start + nbt.SECTOR])
    assert any(row["status"].startswith("nie udało się odczytać") for row in report_rows(report.report))


def test_unparsable_chunk_does_not_block_the_rest_of_its_file(uploader, test_world):
    region = nbt.Region(test_world / MAIN)
    datas = {item.index: region.data(item) for item in region.chunks}
    datas[2] = chunk(npc("Zepsuty", A, (40.0, 64.0, 1.0))) + b"\x00"  # nadmiarowy bajt: tego nie zapiszemy 1:1
    raw, externals = region_file(datas, external={64})
    (test_world / MAIN).write_bytes(raw)
    (test_world / EXTERNAL).write_bytes(externals[64])

    plan = migrate.analyze(uploader, test_world)
    assert plan.unreadable == [(f"{MAIN}, chunk 2 0", "nadmiarowe bajty po danych NBT")]
    report = migrate.apply(uploader, plan)
    assert not report.failed and report.entries == 7
    after = nbt.Region(test_world / MAIN)
    data_after = {item.index: after.data(item) for item in after.chunks}
    assert data_after[2] == datas[2] and A.encode() not in data_after[0]


# ---------------------------------------------------------------- świat otwarty w grze

HOLD = r"""
import sys
handle = open(sys.argv[1], "r+b")
try:
    if sys.platform == "win32":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 2**31 - 1)  # jak gra: cały plik
    else:
        import fcntl
        fcntl.lockf(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    print("zajety", flush=True)
    sys.exit()
print("zablokowany", flush=True)
sys.stdin.read()
"""


@pytest.fixture
def game(test_world):
    """Drugi proces, który trzyma świat tak jak gra. Zwalnia go po zamknięciu wejścia."""
    processes = []

    def start() -> str:
        process = subprocess.Popen([sys.executable, "-c", HOLD, str(test_world / "session.lock")],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        processes.append(process)
        return process.stdout.readline().strip()

    yield start
    for process in processes:
        process.stdin.close()
        process.wait(timeout=10)


def without_lock(folder: Path) -> dict[str, bytes]:
    """Jak snapshot, ale bez session.lock: zablokowanego przez grę pliku Windows nie da nawet przeczytać."""
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in folder.rglob("*") if path.is_file() and path.name != "session.lock"}


def test_open_world_is_refused(uploader, store, test_world, game):
    plan = migrate.analyze(uploader, test_world)
    before = without_lock(test_world)
    assert game() == "zablokowany"
    with pytest.raises(world.WorldInUse, match="otwarty"):
        migrate.analyze(uploader, test_world)
    with pytest.raises(world.WorldInUse):
        migrate.apply(uploader, plan)  # gra włączona między sprawdzeniem a zgodą
    assert without_lock(test_world) == before and not list(test_world.parent.glob("Test_kopia_*"))
    assert not store.files


def test_game_cannot_open_world_during_migration(test_world, game):
    with world.locked(test_world):
        assert game() == "zajety"
    assert game() == "zablokowany"


def test_stopped_world_scan_reads_no_more_files(tmp_path, monkeypatch):
    region = tmp_path / "Duży" / "region"
    region.mkdir(parents=True)
    for number in range(40):
        (region / f"r.{number}.0.mca").write_bytes(b"")
    first = sorted(region.iterdir())[0]
    read, release = [], threading.Event()

    def scan_file(folder, path):
        read.append(path)
        if path != first:
            release.wait(10)
        return [], []

    def stop(done, total):
        threading.Timer(0.3, release.set).start()
        raise Stop

    monkeypatch.setattr(world, "_scan_file", scan_file)
    with pytest.raises(Stop):
        world.scan(region.parent, stop)
    assert len(read) <= min(8, os.cpu_count() or 1) + 1  # zaczęte przed przerwaniem; pozostałych już nie


def test_world_without_lock_file(uploader, test_world):
    (test_world / "session.lock").unlink()
    assert migrate.analyze(uploader, test_world).places == 9


# ---------------------------------------------------------------- konsola

def test_console_migrates_world(settings, store, uploader, test_world):
    script = Script(f':migruj "{test_world}"', "t", ":koniec")
    Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say).run()
    assert f"Świat: {test_world}" in script.text
    assert "NPC z linkiem do skina: 9. Różnych linków: 5" in script.text
    assert "te NPC zostaną bez zmian" in script.text
    assert "Kopia zmienianych plików:" in script.text and "NPC ze zmienionym skinem: 7" in script.text


def test_console_points_from_saves_to_a_world(settings, store, uploader, test_world):
    script = Script(f':migruj "{test_world.parent}"', ":koniec")
    Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say).run()
    assert "W tym folderze są zapisy świata" in script.text and str(test_world) in script.text


def test_console_reports_open_world(settings, store, uploader, test_world, game):
    assert game() == "zablokowany"
    script = Script(f':migruj "{test_world}"', ":koniec")
    Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say).run()
    assert "× Świat jest otwarty w grze albo na serwerze" in script.text
