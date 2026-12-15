"""Naprawa klonów z Mob Clonera (pole BoundingBox z RandomPatches): moduł clones i /api/clones*."""

import codecs
import os
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from norundria_skins import clones, migrate
from norundria_skins.app import App
from norundria_skins.uploader import UploadError
from norundria_skins.web import migration, repair, server
from norundria_skins.web.server import create_app

CLIENT = {"X-Requested-With": "norundria"}
BOX = ('    "BoundingBox": [\n        679.1999999880791d,\n        66.19999992847443d,\n        -595.8000000119209d,\n'
       '        679.8000000119209d,\n        67.66299986839294d,\n        -1.0E-4d\n    ],\n')


def npc(name="Józek", box=True, newline="\r\n", extra="") -> bytes:
    """Tak wygląda klon z Mob Clonera: tekstowy NBT, a obrys (z RandomPatches) w środku pliku."""
    text = ('{\n    "ReturnToStart": 1b,\n    "Brain": {\n        "memories": {\n        }\n    },\n'
            f'    "Name": "{name}",\n    "pImpact": 0,\n' + (BOX if box else "") + extra
            + '    "MoveState": 0,\n    "Speed": 1.5f,\n    "Lines": [\n        -2L,\n        0s\n    ],\n    "Size": 5\n}\n')
    return text.replace("\n", newline).encode("utf-8")


def make_clones(folder: Path, files: dict[str, bytes]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)
    return folder


def snapshot(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def make_world(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "level.dat").write_bytes(b"")
    return folder


# ---------------------------------------------------------------- wycinanie obrysu

@pytest.mark.parametrize("newline", ["\r\n", "\n"])
def test_only_the_box_is_cut(newline):
    data = npc(newline=newline)
    assert clones.strip(data) == (npc(box=False, newline=newline), 1)  # reszta bajt w bajt, z końcami linii
    assert clones.strip(npc(box=False, newline=newline)) == (npc(box=False, newline=newline), 0)
    assert "Józek".encode() in clones.strip(data)[0]


def test_box_in_every_place_of_an_object():
    numbers = "[1.0d, 2.0d, 3.0d, 4.0d, 5.0d, 6.0d]"
    last = f'{{\n    "Size": 5,\n    "BoundingBox": {numbers}\n}}\n'.encode()
    assert clones.strip(last) == (b'{\n    "Size": 5\n}\n', 1)  # ostatnie pole: bez przecinka przed nim
    only = f'{{\r\n    "BoundingBox": {numbers}\r\n}}'.encode()
    assert clones.strip(only) == (b"{\r\n}", 1)
    first = f'{{"BoundingBox":{numbers},"a":1b}}'.encode()
    assert clones.strip(first) == (b'{"a":1b}', 1)
    compact = b'{"a":1b,"BoundingBox":[1d,2d,3d,4d,5d,6d],"b":"x"}'
    assert clones.strip(compact) == (b'{"a":1b,"b":"x"}', 1)


def test_boxes_of_riders_are_cut_too():
    rider = '{\n "id": "minecraft:chicken",\n "BoundingBox": [1d,2d,3d,4d,5d,6d],\n "Age": 0\n}'
    data = ('{\n  "id": "minecraft:zombie",\n  "Passengers": [\n' + rider
            + '\n  ],\n  "BoundingBox": [1.5d, 2d, 3d, 4d, 5d, 6.25d]\n}\n').encode()
    assert clones.strip(data) == (b'{\n  "id": "minecraft:zombie",\n  "Passengers": [\n'
                                  b'{\n "id": "minecraft:chicken",\n "Age": 0\n}\n  ]\n}\n', 2)


def test_text_that_only_mentions_the_box_is_left_alone():
    data = ('{\n    "Script": "npc.say(\\"BoundingBox\\": [1d, 2d, 3d, 4d, 5d, 6d]) // \' {",\n'
            "    \"Line\": 'Rzekł \"BoundingBox\": [1d, 2d, 3d, 4d, 5d, 6d], i \\'poszedł\\' ]',\n"
            '    "Data": {"BoundingBox": "tekst", "Other": [1d, 2d]},\n'
            '    "Two": {"BoundingBox": [1.0d, 2.0d]},\n'
            '    "Words": {"BoundingBox": ["a", "b", "c", "d", "e", "f"]}\n}\n').encode()
    assert clones.strip(data) == (data, 0)


def test_typed_arrays_and_bom():
    data = codecs.BOM_UTF8 + b'{\n "UUID": [I; 1, -2, 3, 4],\n "BoundingBox": [1d,2d,3d,4d,5d,6d],\n "Bytes": [B;1b,0b]\n}'
    assert clones.strip(data) == (codecs.BOM_UTF8 + b'{\n "UUID": [I; 1, -2, 3, 4],\n "Bytes": [B;1b,0b]\n}', 1)


@pytest.mark.parametrize(("data", "reason"), [
    (npc()[:-40], "urywa"),
    (npc() + b"{}", "po końcu"),
    (npc().replace(b'"Size": 5', b'"Size" 5'), "dwukropka"),
    (b'["BoundingBox"]', "nie jest zapis NPC"),
    (b'{"BoundingBox": [1d,2d,3d,4d,5d,6d],}', "nazwy pola"),
    (b'{"BoundingBox": [1d,2d,3d,4d,5d,6d] "a": 1}', "przecinka"),
    (b'{"BoundingBox": "bez ko\xc5\x84ca}', "nieoczekiwany znak"),
    (b'{"a": 1, "BoundingBox": [1d,2d,3d,4d,5d,6d], "BoundingBox": [1d,2d,3d,4d,5d,6d]}', "dwa obrysy"),
    (b'{"BoundingBox": "x", "a": ' + b'{"a": ' * 300 + b"1" + b"}" * 301, "zagnieżdżeń"),
])
def test_files_that_cannot_be_changed_safely(data, reason):
    with pytest.raises(clones.CloneError, match=reason):
        clones.strip(data)


def test_result_is_checked_before_writing(monkeypatch):
    monkeypatch.setattr(clones, "_without_boxes", lambda node: node)  # udajemy błąd w wycinaniu
    with pytest.raises(clones.CloneError, match="różniłby się"):
        clones.strip(npc())


# ---------------------------------------------------------------- foldery

def test_clone_files_in_tabs(tmp_path):
    folder = make_clones(tmp_path / "clones", {
        "luzem.json": npc(), "1/Kowal.json": npc(), "1/głęboko/inny.json": npc(), "1/opis.txt": b"x",
        "1_kopia_2026-12-15_2200/Kowal.json": npc(), "2/Straż.json": npc(box=False)})
    assert clones.clone_files(folder) == [folder / "1" / "Kowal.json", folder / "2" / "Straż.json", folder / "luzem.json"]
    assert clones.needs_repair(folder) == (3, 2)
    tab = folder / "1"  # wybrana jedna zakładka: jej podfoldery to już drugi poziom
    assert clones.clone_files(tab) == [tab / "głęboko" / "inny.json", tab / "Kowal.json"]
    assert clones.clone_files(tmp_path / "brak") == []


def test_locate_the_clones(tmp_path):
    game = tmp_path / ".minecraft"
    game_clones = make_clones(game / "customnpcs" / "clones", {"1/A.json": npc()})
    for picked in (game, game / "customnpcs", game_clones):
        assert clones.locate(picked) == game_clones
    assert clones.locate(game_clones / "1") == game_clones / "1"
    assert clones.locate(make_world(game / "saves" / "Świat")) == game_clones  # w grze: nad saves

    server_root = tmp_path / "serwer"
    server_clones = make_clones(server_root / "customnpcs" / "clones", {"2/B.json": npc()})
    assert clones.locate(make_world(server_root / "world")) == server_clones  # na serwerze: obok świata
    own = make_clones(server_root / "world" / "customnpcs" / "clones", {"3/C.json": npc()})
    assert clones.locate(server_root / "world") == own  # świat z własnymi klonami

    with pytest.raises(UploadError, match="folder świata"):
        clones.locate(make_world(tmp_path / "osobno" / "świat"))
    empty = tmp_path / "pusta gra"
    (empty / "customnpcs" / "clones").mkdir(parents=True)
    assert clones.locate(empty) == empty / "customnpcs" / "clones"
    downloaded = make_clones(tmp_path / "Pobrane" / "klony z serwera", {"1/A.json": npc()})
    assert clones.locate(downloaded) == downloaded


def test_randompatches_setting(tmp_path):
    root = tmp_path / ".minecraft"
    folder = make_clones(root / "customnpcs" / "clones", {"1/A.json": npc()})
    assert clones.randompatches(folder) is None
    config = root / "config" / "randompatches.toml"
    config.parent.mkdir()
    config.write_text("\t[misc.bug_fixes]\n\t\t# Default: true\n\t\tfix_mc-2025 = true\n", encoding="utf-8")
    assert clones.randompatches(folder) == config and clones.randompatches(folder / "1") == config
    config.write_text("\t[misc.bug_fixes]\n\t\tfix_mc-2025 = false\n", encoding="utf-8")
    assert clones.randompatches(folder) is None


# ---------------------------------------------------------------- sprawdzenie i naprawa

def test_repair_keeps_a_backup_and_only_cuts_the_box(tmp_path):
    folder = make_clones(tmp_path / "customnpcs" / "clones", {
        "1/Kowal.json": npc("Kowal"), "1/Straż.json": npc("Straż", newline="\n"),
        "2/Dobry.json": npc("Dobry", box=False), "2/Zepsuty.json": npc("Zepsuty")[:-30]})
    before = snapshot(folder)
    found = clones.scan(folder)
    assert len(found.files) == 4 and found.broken == {folder / "1" / "Kowal.json": 1, folder / "1" / "Straż.json": 1}
    assert list(found.unreadable) == [folder / "2" / "Zepsuty.json"] and "urywa" in found.unreadable[folder / "2" / "Zepsuty.json"]
    assert snapshot(folder) == before  # samo sprawdzenie niczego nie zmienia

    done = clones.repair(folder)
    assert done.repaired == [folder / "1" / "Kowal.json", folder / "1" / "Straż.json"]
    assert (done.boxes, done.files, done.failed, list(done.unreadable)) == (2, 4, {}, [folder / "2" / "Zepsuty.json"])
    assert done.backup.parent == folder.parent and done.backup.name.startswith("clones_kopia_")
    assert snapshot(done.backup) == before
    after = snapshot(folder)
    assert after["1/Kowal.json"] == npc("Kowal", box=False) and after["1/Straż.json"] == npc("Straż", box=False, newline="\n")
    assert after["2/Dobry.json"] == before["2/Dobry.json"] and after["2/Zepsuty.json"] == before["2/Zepsuty.json"]
    assert not list(tmp_path.rglob("*.tmp"))

    again = clones.repair(folder)
    assert not again.repaired and again.backup is None  # nic do naprawy: bez kolejnej kopii
    assert len(list(folder.parent.iterdir())) == 2


def test_clone_saved_again_during_the_repair(tmp_path, monkeypatch):
    folder = make_clones(tmp_path / "clones", {"1/Kowal.json": npc("Kowal")})
    real = migrate.backup_folder

    def backup_and_save_again(target):
        copy = real(target)
        (folder / "1" / "Kowal.json").write_bytes(npc("Kowal Nowy"))  # ktoś zapisał klon od nowa w tej chwili
        return copy

    monkeypatch.setattr(clones.migrate, "backup_folder", backup_and_save_again)
    done = clones.repair(folder)
    assert done.repaired == [folder / "1" / "Kowal.json"]
    assert (folder / "1" / "Kowal.json").read_bytes() == npc("Kowal Nowy", box=False)


def test_write_failure_leaves_the_file(tmp_path, monkeypatch):
    folder = make_clones(tmp_path / "clones", {"1/A.json": npc("A"), "1/B.json": npc("B")})
    real = os.replace

    def denied(source, target):
        if Path(target).name == "B.json":
            raise PermissionError(13, "Odmowa dostępu")
        return real(source, target)

    monkeypatch.setattr(clones.os, "replace", denied)
    done = clones.repair(folder)
    assert done.repaired == [folder / "1" / "A.json"] and list(done.failed) == [folder / "1" / "B.json"]
    assert done.failed[folder / "1" / "B.json"] == "błąd zapisu (Odmowa dostępu)"
    assert (folder / "1" / "B.json").read_bytes() == npc("B") and not list(folder.rglob("*.tmp"))


def test_no_backup_no_changes(tmp_path, monkeypatch):
    folder = make_clones(tmp_path / "clones", {"1/A.json": npc()})
    before = snapshot(folder)

    def full(target):
        raise OSError(28, "Brak miejsca na dysku")

    monkeypatch.setattr(clones.migrate, "backup_folder", full)
    with pytest.raises(OSError):
        clones.repair(folder)
    assert snapshot(folder) == before


# ---------------------------------------------------------------- galeria: /api/clones*

@pytest.fixture
def home(tmp_path, monkeypatch):
    """Udawany komputer: APPDATA i folder domowy w folderze testu, bez prawdziwych klonów."""
    appdata, user = tmp_path / "appdata", tmp_path / "dom"
    appdata.mkdir()
    user.mkdir()
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setenv("USERPROFILE", str(user))
    monkeypatch.setenv("HOME", str(user))
    return appdata, user


def client_for(app: App) -> TestClient:
    return TestClient(create_app(app), base_url=f"http://localhost:{app.settings.web_port}",
                      raise_server_exceptions=False)


@pytest.fixture
def client(settings, store, uploader, home):
    return client_for(App(settings, store, uploader.catalog, uploader))


def post(client, path, **body):
    return client.post(path, headers=CLIENT, json=body)


def test_clone_folders_on_this_computer(client, home, settings, store, uploader, tmp_path):
    appdata, _ = home
    game = appdata / ".minecraft"
    game_clones = make_clones(game / "customnpcs" / "clones", {"1/A.json": npc("A"), "1/B.json": npc("B", box=False)})
    (make_world(game / "saves" / "Pusty") / "customnpcs" / "clones").mkdir(parents=True)  # taki ma prawie każdy świat
    own = make_clones(make_world(game / "saves" / "Stary") / "customnpcs" / "clones", {"3/C.json": npc("C", box=False)})
    prism = appdata / "PrismLauncher" / "instances" / "Paczka" / "minecraft" / "customnpcs" / "clones"
    prism.mkdir(parents=True)

    state = client.get("/api/clones").json()
    assert state["result"] is None
    assert [(item["path"], item["name"], item["where"], item["group"], item["files"], item["broken"])
            for item in state["places"]] == [
        (str(game_clones), "clones", "Minecraft", "game", 2, 1),
        (str(own), "clones", "Minecraft, świat „Stary”", "game", 1, 0),
        (str(prism), "clones", "Prism Launcher: Paczka", "game", 0, 0)]

    server_clones = make_clones(tmp_path / "serwer" / "customnpcs" / "clones", {"1/D.json": npc("D")})
    with_setting = client_for(App(replace(settings, npc_folder=server_clones.parent.parent), store, uploader.catalog, uploader))
    assert [(item["path"], item["group"], item["where"]) for item in with_setting.get("/api/clones").json()["places"]][-1] == (
        str(server_clones), "settings", "NPC_FOLDER w pliku .env")


def test_check_and_repair_from_the_gallery(client, home, monkeypatch):
    appdata, _ = home
    game = appdata / ".minecraft"
    folder = make_clones(game / "customnpcs" / "clones", {
        "1/Kowal.json": npc("Kowal"), "2/Dobry.json": npc("Dobry", box=False), "2/Zły.json": b'{"BoundingBox": [1d,'})
    config = game / "config" / "randompatches.toml"
    config.parent.mkdir()
    config.write_text("[misc.bug_fixes]\n\t\tfix_mc-2025 = true\n", encoding="utf-8")
    before = snapshot(folder)

    summary = post(client, "/api/clones/check", folder=str(game)).json()  # folder gry: klony program znajdzie sam
    assert summary == {
        "folder": str(folder), "name": "clones", "picked": str(game), "files": 3,
        "broken": [{"file": str(Path("1/Kowal.json")), "name": "Kowal", "boxes": 1}], "broken_count": 1, "boxes": 1,
        "unreadable": [{"file": str(Path("2/Zły.json")), "reason": "plik się urywa"}], "unreadable_count": 1,
        "randompatches": str(config)}
    assert snapshot(folder) == before
    places = client.get("/api/clones").json()["places"]
    assert [(item["path"], item["group"]) for item in places] == [(str(folder), "game")]  # bez powtórek
    assert client.get("/api/migrate").json()["places"][0]["path"] == str(folder)  # lista wspólna z migracją

    result = post(client, "/api/clones/repair", folder=str(folder)).json()
    assert (result["repaired"], result["repaired_count"], result["boxes"], result["files"]) == (
        [str(Path("1/Kowal.json"))], 1, 1, 3)
    assert not result["nothing"] and result["failed_count"] == 0 and result["unreadable_count"] == 1
    assert result["randompatches"] == str(config)
    backup = Path(result["backup"])
    assert backup.parent == folder.parent and snapshot(backup) == before
    assert snapshot(folder)["1/Kowal.json"] == npc("Kowal", box=False)
    assert client.get("/api/clones").json()["result"] == result  # po przerysowaniu Narzędzi wynik zostaje

    opened = []
    monkeypatch.setattr(migration, "open_path", opened.append)
    for what, path in (("backup", backup), ("folder", folder)):
        response = post(client, "/api/clones/open", what=what)
        assert response.status_code == 200 and response.json() == {"opened": str(path)}
    assert opened == [backup, folder]
    assert post(client, "/api/clones/open", what="report").status_code == 422  # tylko te dwie ścieżki

    again = post(client, "/api/clones/repair", folder=str(folder)).json()
    assert again["nothing"] and again["backup"] == "" and again["repaired"] == []
    assert post(client, "/api/clones/open", what="backup").json() == {"opened": str(backup)}  # kopia z ostatniej naprawy
    assert post(client, "/api/clones/dismiss").json() == {"result": None}
    assert client.get("/api/clones").json()["result"] is None


def test_clone_errors(client, tmp_path, monkeypatch):
    lone = make_world(tmp_path / "świat")
    response = post(client, "/api/clones/check", folder=str(lone))
    assert response.status_code == 400 and response.json()["error"] == clones.NO_CLONES
    response = post(client, "/api/clones/check", folder="clones")
    assert response.status_code == 400 and "pełną ścieżkę" in response.json()["error"]
    response = post(client, "/api/clones/repair", folder=str(tmp_path / "brak"))
    assert response.status_code == 400 and "Nie ma takiego folderu" in response.json()["error"]
    (tmp_path / "pusty").mkdir()
    empty = post(client, "/api/clones/check", folder=str(tmp_path / "pusty")).json()
    assert (empty["files"], empty["broken"], empty["broken_count"]) == (0, [], 0)
    assert post(client, "/api/clones/open", what="backup").status_code == 404  # jeszcze żadnej naprawy

    folder = make_clones(tmp_path / "clones", {"1/A.json": npc()})
    before = snapshot(folder)

    def full(target):
        raise OSError(28, "Brak miejsca na dysku")

    monkeypatch.setattr(clones.migrate, "backup_folder", full)
    response = post(client, "/api/clones/repair", folder=str(folder))
    assert response.status_code == 400
    assert response.json()["error"] == repair.NO_BACKUP.format(reason="Brak miejsca na dysku")
    assert snapshot(folder) == before and client.get("/api/clones").json()["result"] is None


def test_repair_waits_for_other_work(client, tmp_path, monkeypatch):
    folder = make_clones(tmp_path / "clones", {"1/A.json": npc()})
    before = snapshot(folder)
    state = client.app.state
    with state.repairs._working:  # druga naprawa naraz (np. druga karta)
        response = post(client, "/api/clones/repair", folder=str(folder))
        assert response.status_code == 409 and response.json()["error"] == repair.RUNNING
        response = post(client, "/api/migrate/scan", folder=str(folder))
        assert response.status_code == 409 and response.json()["error"] == server.CLONES_BUSY["repair"]
        assert state.updater.busy() == server.REPAIR_RUNNING
    assert state.updater.busy() == ""

    state.migrations.job = migration.Job(folder, False, stage="checking")
    response = post(client, "/api/clones/repair", folder=str(folder))
    assert response.status_code == 409 and response.json()["error"] == server.CLONES_BUSY["migration"]
    state.migrations.job = None

    monkeypatch.setattr(type(state.updater), "running", property(lambda self: True))
    response = post(client, "/api/clones/repair", folder=str(folder))
    assert response.status_code == 409 and response.json()["error"] == server.UPDATE_RUNNING
    assert snapshot(folder) == before


def test_clones_need_the_key_and_the_page(client, store, tmp_path):
    folder = make_clones(tmp_path / "clones", {"1/A.json": npc()})
    before = snapshot(folder)
    response = client.post("/api/clones/repair", json={"folder": str(folder)})  # bez nagłówka strony programu
    assert response.status_code == 403 and "spoza strony" in response.json()["error"]
    store.can_write = False  # bez klucza
    for path in ("/api/clones/check", "/api/clones/repair", "/api/clones/choose", "/api/clones/open"):
        response = post(client, path, folder=str(folder), what="folder")
        assert response.status_code == 403 and response.json()["locked"] == "missing", path
    assert client.get("/api/clones").json()["locked"] == "missing"
    assert snapshot(folder) == before


def test_choose_clone_folder(client, tmp_path, monkeypatch):
    calls = []

    def run(command, **options):
        calls.append(command)
        return subprocess.CompletedProcess([], 0, "C:/Serwer/customnpcs/clones".encode(), b"")

    monkeypatch.setattr(migration.subprocess, "run", run)
    response = post(client, "/api/clones/choose", folder=str(tmp_path))
    assert response.status_code == 200 and response.json() == {"folder": str(Path("C:/Serwer/customnpcs/clones"))}
    assert calls[0][-2:] == [repair.PICKER_TITLE, str(tmp_path)]
    with migration._picking:  # okno wyboru otwarte już przez migrację: jedno naraz
        response = post(client, "/api/clones/choose", folder="")
    assert response.status_code == 409 and response.json()["error"] == migration.PICKER_BUSY
