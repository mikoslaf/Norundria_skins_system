"""Migracja NPC z galerii (Narzędzia): /api/migrate*, wybór folderu, praca w tle i przerywanie."""

import os
import subprocess
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
# clones, fake_downloads, game i test_world to fixtures z tamtych testów
from test_migrate import OWN, clone, clones, fake_downloads, report_rows, snapshot  # noqa: F401
from test_world import EXTERNAL, LINKED, MAIN, NETHER, PLAYER, build, game, test_world, without_lock  # noqa: F401

from norundria_skins import imaging, migrate
from norundria_skins.app import App
from norundria_skins.uploader import UploadError
from norundria_skins.web import migration
from norundria_skins.web.server import create_app

pytestmark = pytest.mark.usefixtures("fake_downloads")

CLIENT = {"X-Requested-With": "norundria"}
A, A_COPY, B_LINK = "https://i.imgur.com/a.png", "https://i.ibb.co/x/a-kopia.png", "https://i.ibb.co/x/b.png"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Udawany komputer: APPDATA i folder domowy w folderze testu, bez prawdziwych światów."""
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
    client = client_for(App(settings, store, uploader.catalog, uploader))
    yield client
    jobs = client.app.state.migrations  # migracja w tle nie może przeżyć testu (folder testu znika)
    if jobs.job and jobs.job.stage in migration.RUNNING:
        jobs.job.stop.set()
        wait(client, "cancelled", "failed", "done", "ready")


def post(client, path, **body):
    return client.post(path, headers=CLIENT, json=body)


def job_of(client) -> dict | None:
    return client.get("/api/migrate/job").json()["job"]


def wait(client, *stages) -> dict:
    """Czeka, aż migracja w tle dojdzie do jednego z etapów."""
    deadline, job = time.monotonic() + 20, None
    while time.monotonic() < deadline:
        job = job_of(client)
        if job and job["stage"] in stages:
            return job
        time.sleep(0.01)
    raise AssertionError(f"Migracja nie doszła do {stages}: {job}")


def scan(client, folder: Path) -> dict:
    response = post(client, "/api/migrate/scan", folder=str(folder))
    assert response.status_code == 200, response.text
    return response.json()["job"]


def confirm(client, job: dict, include_unusual=False) -> dict:
    response = post(client, "/api/migrate/apply", id=job["id"], include_unusual=include_unusual)
    assert response.status_code == 200, response.text
    return response.json()["job"]


# ---------------------------------------------------------------- całe migracje

def test_clones_from_the_gallery(client, store, clones, monkeypatch):
    before = snapshot(clones)
    started = scan(client, clones)
    assert started["folder"] == str(clones) and started["name"] == "clones" and started["world"] is False

    ready = wait(client, "ready")
    summary = ready["summary"]
    assert (summary["files"], summary["links"], summary["move_count"], summary["own"], summary["dead_count"]) == (7, 6, 3, 1, 1)
    assert {item["url"] for item in summary["move"]} == {A, A_COPY, B_LINK}
    assert summary["dead"][0]["url"] == "https://i.imgur.com/brak.png"
    assert summary["dead"][0]["where"] == [str(Path("2/Martwy.json"))]
    assert summary["unusual_count"] == 1 and summary["unusual_sample"] == "161×81" and not summary["worlds_inside"]
    assert ready["cancellable"] is False and ready["running"] is False
    assert snapshot(clones) == before and not store.files  # samo sprawdzenie niczego nie zmienia

    assert confirm(client, ready)["stage"] in (*migration.RUNNING, "done")
    done = wait(client, "done")
    result = done["result"]
    assert (result["moved"], result["entries"], result["files_changed"], result["failed_count"]) == (3, 4, 3, 0)
    assert result["changed"] == [str(Path(name)) for name in ("1/Kowal Drugi.json", "1/Kowal.json", "2/Straz.json")]
    assert result["changed_count"] == 3 and not result["nothing"] and done["summary"] is None
    backup, report = Path(result["backup"]), Path(result["report"])
    assert backup.parent == clones.parent and backup.name.startswith("clones_kopia_") and snapshot(backup) == before
    assert {row["stary link"] for row in report_rows(report)} >= {A, A_COPY, B_LINK, OWN}
    after = snapshot(clones)
    assert after["2/Nietypowy.json"] == before["2/Nietypowy.json"] and b"raw.githubusercontent" in after["1/Kowal.json"]
    assert store.commits == 1 and len(store.files) == 2

    opened = []
    monkeypatch.setattr(migration, "open_path", opened.append)
    for what, path in (("backup", backup), ("report", report), ("folder", clones)):
        response = post(client, "/api/migrate/open", what=what)
        assert response.status_code == 200 and response.json() == {"opened": str(path)}
    assert opened == [backup, report, clones]
    assert post(client, "/api/migrate/open", what="C:\\Windows").status_code == 422  # tylko ścieżki tej migracji

    assert post(client, "/api/migrate/dismiss").json() == {"job": None}
    assert post(client, "/api/migrate/open", what="backup").status_code == 404
    state = client.get("/api/migrate").json()
    assert state["job"] is None
    assert [(item["path"], item["kind"]) for item in state["places"] if item["group"] == "recent"] == [(str(clones), "clones")]


def test_unusual_sizes_only_when_asked(client, store, clones):
    scan(client, clones)
    confirm(client, wait(client, "ready"), include_unusual=True)
    result = wait(client, "done")["result"]
    assert result["moved"] == 4 and str(Path("2/Nietypowy.json")) in result["changed"]

    scan(client, clones)  # drugi raz: wszystko już z GitHuba, sam raport bez pytania o zgodę
    again = wait(client, "done")
    assert again["result"]["nothing"] and again["result"]["moved"] == 0 and again["result"]["backup"] == ""
    assert Path(again["result"]["report"]).is_file() and store.commits == 1


def test_world_from_the_gallery(client, store, test_world, tmp_path):
    clones = tmp_path / "customnpcs" / "clones"  # gra: klony obok folderu saves
    (clones / "1").mkdir(parents=True)
    (clones / "1" / "Kowal.json").write_bytes(clone(A))
    before = snapshot(test_world)
    assert scan(client, test_world)["world"] is True

    ready = wait(client, "ready")
    summary = ready["summary"]
    assert summary["world"] and (summary["places"], summary["links"], summary["move_count"]) == (9, 5, 3)
    assert summary["dead_count"] == 1 and summary["own"] == 1 and summary["unusual_count"] == 0
    assert snapshot(test_world) == before

    confirm(client, ready)
    done = wait(client, "done")
    result = done["result"]
    assert result["world"] and (result["moved"], result["entries"], result["files_changed"]) == (3, 7, 4)
    changed = [MAIN, EXTERNAL, NETHER, PLAYER, LINKED]  # z osobnym chunkiem regionu: wszystkie do wgrania na serwer
    assert result["changed"] == [str(path) for path in sorted(changed)] and result["changed_count"] == 5
    backup = Path(result["backup"])
    assert backup.parent == test_world.parent and backup.name.startswith("Test_kopia_")
    assert snapshot(backup) == {path.as_posix(): before[path.as_posix()] for path in changed}
    assert done["related"] == [{"path": str(clones), "kind": "clones", "name": str(Path("customnpcs/clones"))}]
    assert store.commits == 1


def test_nothing_to_move_ends_with_a_report(client, store, tmp_path):
    folder = tmp_path / "klony"
    (folder / "1").mkdir(parents=True)
    (folder / "1" / "Nasz.json").write_bytes(clone(OWN))
    (folder / "1" / "Martwy.json").write_bytes(clone("https://i.imgur.com/brak.png"))
    before = snapshot(folder)
    scan(client, folder)
    done = wait(client, "done")
    result = done["result"]
    assert result["nothing"] and (result["moved"], result["dead"], result["backup"]) == (0, 1, "")
    statuses = {row["stary link"]: row["status"] for row in report_rows(Path(result["report"]))}
    assert statuses[OWN] == "już z GitHuba" and statuses["https://i.imgur.com/brak.png"].startswith("nie działa")
    assert snapshot(folder) == before and not list(tmp_path.glob("klony_kopia_*")) and not store.files


# ---------------------------------------------------------------- otwarty świat, przerywanie i błędy

def test_open_world_is_not_changed(client, store, test_world, game):
    assert game() == "zablokowany"
    before = without_lock(test_world)
    scan(client, test_world)
    failed = wait(client, "failed")
    assert "otwarty" in failed["error"] and failed["error"].endswith(migration.UNCHANGED) and failed["backup"] == ""
    assert without_lock(test_world) == before and not store.files


def test_world_opened_after_checking_is_not_changed(client, store, test_world, game):
    scan(client, test_world)
    ready = wait(client, "ready")
    before = without_lock(test_world)
    assert game() == "zablokowany"  # ktoś włączył świat między sprawdzeniem a zgodą
    confirm(client, ready)
    failed = wait(client, "failed")
    assert "otwarty" in failed["error"] and failed["error"].endswith(migration.UNCHANGED)
    assert without_lock(test_world) == before and not store.files and not list(test_world.parent.glob("Test_kopia_*"))


def test_one_migration_at_a_time_and_stopping_while_checking(client, store, clones, tmp_path, monkeypatch):
    release, asked = threading.Event(), threading.Event()
    fetch = imaging.fetch_url

    def slow(url, **options):
        asked.set()
        release.wait(10)
        return fetch(url, **options)

    monkeypatch.setattr(imaging, "fetch_url", slow)
    before = snapshot(clones)
    try:
        job = scan(client, clones)
        assert asked.wait(10) and job_of(client)["cancellable"]
        other = post(client, "/api/migrate/scan", folder=str(tmp_path))
        assert other.status_code == 409 and "trwa" in other.json()["error"]
        assert post(client, "/api/migrate/dismiss").status_code == 409
        assert post(client, "/api/migrate/apply", id=job["id"], include_unusual=False).status_code == 409
        stopping = post(client, "/api/migrate/cancel").json()["job"]
        assert stopping["cancelling"] and stopping["running"]
    finally:
        release.set()
    stopped = wait(client, "cancelled")
    assert not stopped["running"] and stopped["backup"] == "" and stopped["error"] == ""
    assert snapshot(clones) == before and not store.files

    scan(client, clones)  # „Sprawdź jeszcze raz”
    assert wait(client, "ready")["summary"]["move_count"] == 3


def test_stopping_while_uploading_keeps_npc_files(client, store, clones, monkeypatch):
    hold, uploading = threading.Event(), threading.Event()
    commit = store.commit_files

    def slow_commit(files, message, progress=None):
        for number in range(1, len(files) + 1):
            progress(number, len(files))
            uploading.set()
            hold.wait(10)
        return commit(files, message)

    monkeypatch.setattr(store, "commit_files", slow_commit)
    before = snapshot(clones)
    scan(client, clones)
    ready = wait(client, "ready")
    try:
        confirm(client, ready)
        assert uploading.wait(10)
        job = job_of(client)
        assert (job["stage"], job["done"], job["total"], job["cancellable"]) == ("upload", 1, 2, True)
        assert post(client, "/api/migrate/cancel").json()["job"]["cancelling"]
    finally:
        hold.set()
    stopped = wait(client, "cancelled")
    backup = Path(stopped["backup"])
    assert snapshot(clones) == before and snapshot(backup) == before and not store.files

    opened = []
    monkeypatch.setattr(migration, "open_path", opened.append)
    assert post(client, "/api/migrate/open", what="backup").status_code == 200 and opened == [backup]
    assert post(client, "/api/migrate/open", what="report").status_code == 404


def test_changing_files_cannot_be_stopped(uploader, tmp_path):
    jobs = migration.Migrations(uploader, tmp_path, lambda error: None)
    jobs.job = migration.Job(tmp_path, False, stage="rewrite")
    assert jobs.cancel()["cancellable"] is False and not jobs.job.stop.is_set()
    with pytest.raises(migration.Conflict):
        jobs.dismiss()


def test_errors_are_shown_and_unexpected_ones_logged(client, settings, clones, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("awaria")  # bez litery „t”: tak w testach brzmi klucz, który log zamienia na ***

    monkeypatch.setattr(migrate, "analyze", broken)
    scan(client, clones)
    assert wait(client, "failed")["error"] == f"{migration.UNEXPECTED} {migration.UNCHANGED}"
    assert "awaria" in (settings.data_dir / "errors.log").read_text(encoding="utf-8")

    def denied(*args, **kwargs):
        raise PermissionError(13, "Odmowa dostępu", "C:\\Serwer\\world\\level.dat")

    monkeypatch.setattr(migrate, "analyze", denied)
    scan(client, clones)
    assert wait(client, "failed")["error"] == ("Błąd dostępu do pliku: Odmowa dostępu (C:\\Serwer\\world\\level.dat) "
                                               f"{migration.UNCHANGED}")


# ---------------------------------------------------------------- foldery do wyboru

def test_places_on_this_computer(client, home):
    appdata, user = home
    game_root = appdata / ".minecraft"
    newer = build(game_root / "saves" / "Nowy")
    older = build(game_root / "saves" / "Stary")
    os.utime(older / "level.dat", (1_600_000_000, 1_600_000_000))
    (game_root / "customnpcs" / "clones").mkdir(parents=True)
    build(appdata / "PrismLauncher" / "instances" / "Paczka" / "minecraft" / "saves" / "Wyspa")
    build(appdata / "ModrinthApp" / "profiles" / "Forge 1.20" / "saves" / "Góry")
    build(user / "curseforge" / "minecraft" / "Instances" / "Mody" / "saves" / "Las")

    state = client.get("/api/migrate").json()
    assert state["job"] is None
    places = state["places"]
    assert [(item["name"], item["where"]) for item in places if item["group"] == "worlds"] == [
        ("Nowy", "Minecraft"), ("Stary", "Minecraft"), ("Wyspa", "Prism Launcher: Paczka"), ("Góry", "Modrinth: Forge 1.20"),
        ("Las", "CurseForge: Mody")]
    assert [(item["path"], item["kind"]) for item in places if item["group"] == "clones"] == [
        (str(game_root / "customnpcs" / "clones"), "clones")]
    assert next(item for item in places if item["name"] == "Stary")["modified"].startswith("2020-09-13")

    scan(client, newer)
    wait(client, "ready", "done")
    places = client.get("/api/migrate").json()["places"]
    assert [(item["path"], item["kind"]) for item in places if item["group"] == "recent"] == [(str(newer), "world")]
    assert str(newer) not in [item["path"] for item in places if item["group"] == "worlds"]  # bez powtórek


def test_npc_folder_from_settings_is_offered(settings, store, uploader, home, clones):
    client = client_for(App(replace(settings, npc_folder=clones), store, uploader.catalog, uploader))
    places = client.get("/api/migrate").json()["places"]
    assert [(item["path"], item["kind"], item["group"]) for item in places] == [(str(clones), "clones", "settings")]


def test_recent_folders(tmp_path):
    recent = migration.Recent(tmp_path / "data")
    folders = [tmp_path / f"folder{number}" for number in range(7)]
    for folder in folders:
        folder.mkdir()
        recent.add(folder)
    assert recent.load() == folders[:1:-1]  # najnowsze najpierw, najwyżej 5
    recent.add(folders[3])
    folders[6].rmdir()
    assert recent.load() == [folders[3], folders[5], folders[4], folders[2]]
    recent.path.write_text("{zepsute", encoding="utf-8")
    assert recent.load() == []


def test_inspect_folders(client, tmp_path):
    server = tmp_path / "serwer"
    world_folder = build(server / "world")
    (server / "server.properties").write_text("level-name=world\n", encoding="utf-8")
    (server / "customnpcs" / "clones" / "1").mkdir(parents=True)
    clones = server / "customnpcs" / "clones"

    found = post(client, "/api/migrate/inspect", folder=str(server)).json()
    assert found == {"folder": str(server), "name": "serwer", "kind": "folder", "server": True, "choices": [
        {"path": str(world_folder), "kind": "world", "name": "world"},
        {"path": str(clones), "kind": "clones", "name": str(Path("customnpcs/clones"))}]}
    pasted = post(client, "/api/migrate/inspect", folder=f'"{world_folder / "level.dat"}"').json()
    assert (pasted["folder"], pasted["kind"], pasted["choices"]) == (str(world_folder), "world", [])
    inside = post(client, "/api/migrate/inspect", folder=str(server / "customnpcs")).json()
    assert inside["choices"] == [{"path": str(clones), "kind": "clones", "name": "clones"}]

    game_root = build(tmp_path / ".minecraft" / "saves" / "Nowy").parent.parent
    choices = post(client, "/api/migrate/inspect", folder=str(game_root)).json()["choices"]
    assert choices == [{"path": str(game_root / "saves" / "Nowy"), "kind": "world", "name": str(Path("saves/Nowy"))}]

    response = post(client, "/api/migrate/inspect", folder="world")
    assert response.status_code == 400 and "pełną ścieżkę" in response.json()["error"]
    assert post(client, "/api/migrate/scan", folder=str(tmp_path / "brak")).status_code == 400
    assert job_of(client) is None


def test_folder_from_pasted_text(tmp_path, monkeypatch):
    world_folder = build(tmp_path / "Mój świat")
    assert migration.folder_from(f'  "{world_folder}"  ') == world_folder
    assert migration.folder_from(str(world_folder / "level.dat")) == world_folder
    monkeypatch.setenv("NORUNDRIA_TEST", str(tmp_path))
    assert migration.folder_from("$NORUNDRIA_TEST/Mój świat") == world_folder
    for text, message in (("  ", "Wybierz folder"), ("world", "pełną ścieżkę"),
                          (str(tmp_path / "brak"), "Nie ma takiego folderu"),
                          (str(world_folder / "session.lock"), "To plik, a nie folder")):
        with pytest.raises(UploadError, match=message):
            migration.folder_from(text)


# ---------------------------------------------------------------- okno wyboru folderu

def test_choose_folder_window(client, tmp_path, monkeypatch):
    calls, answers = [], [subprocess.CompletedProcess([], 0, "C:/Gry/Mój świat".encode(), b"")]

    def run(command, **options):
        calls.append((command, options))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(migration.subprocess, "run", run)
    response = post(client, "/api/migrate/choose", folder=str(tmp_path))
    assert response.status_code == 200 and response.json() == {"folder": str(Path("C:/Gry/Mój świat"))}
    command, options = calls[0]
    assert command[1:3] == ["-I", "-c"] and command[-2:] == [migration.PICKER_TITLE, str(tmp_path)]
    assert options["capture_output"] and options["timeout"] >= 600

    answers.append(subprocess.CompletedProcess([], 0, b"", b""))  # okno zamknięte bez wyboru
    assert post(client, "/api/migrate/choose", folder=str(tmp_path / "brak")).json() == {"folder": ""}
    assert calls[1][0][-1] == ""  # nieistniejący folder: okno zaczyna w zwykłym miejscu

    for answer in (subprocess.CompletedProcess([], 1, b"", b"ModuleNotFoundError: tkinter"), FileNotFoundError()):
        answers.append(answer)
        response = post(client, "/api/migrate/choose", folder="")
        assert response.status_code == 400 and response.json()["error"] == migration.NO_PICKER

    with migration._picking:  # okno już otwarte (drugi klik albo druga karta)
        response = post(client, "/api/migrate/choose", folder="")
    assert response.status_code == 409 and response.json()["error"] == migration.PICKER_BUSY
    assert len(calls) == 4
