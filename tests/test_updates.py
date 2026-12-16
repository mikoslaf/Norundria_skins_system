"""Nowa wersja programu: sprawdzanie wydania, paczka, podmiana plików z kopią, aktualizacja z galerii i restart."""

import hashlib
import io
import json
import re
import subprocess
import sys
import threading
import time
import tomllib
import types
import zipfile
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient

from norundria_skins import CODE_REPO, __version__, selfupdate, updates
from norundria_skins.app import App
from norundria_skins.cli import Console
from norundria_skins.selfupdate import UpdateError
from norundria_skins.web.server import create_app

ROOT = Path(__file__).resolve().parents[1]
CLIENT = {"X-Requested-With": "norundria"}
NEW = "9.0.0"
PAGE = f"https://github.com/{CODE_REPO}/releases/tag/v{NEW}"
ASSET = f"https://github.com/{CODE_REPO}/releases/download/v{NEW}/Norundria_Skins.zip"


def init(version: str) -> bytes:
    return f'"""Norundria Skins."""\n\n__version__ = "{version}"\nCODE_REPO = "{CODE_REPO}"\n'.encode()


def package(version: str = NEW, extra: dict[str, bytes] | None = None, drop: tuple[str, ...] = ()) -> bytes:
    """Paczka jak z release.yml (git archive): pliki programu w głównym folderze ZIP-a, z wpisami folderów."""
    files = {
        "norundria_skins/__init__.py": init(version),
        "norundria_skins/__main__.py": b"print('nowa')\n",
        "norundria_skins/web/static/app.js": b"// nowy\n",
        "norundria_skins/nowy.py": b"# dopiero w nowej wersji\n",
        "start.bat": b"@echo off\r\nrem nowy\r\n",
        "README.md": b"# bez zmian\n",
        ".env.example": b"SKIN_FOLDER=npc\n",
        **(extra or {}),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("norundria_skins/", b"")
        for name, data in files.items():
            if name not in drop:
                archive.writestr(name, data)
    return buffer.getvalue()


@pytest.fixture
def program(tmp_path) -> Path:
    """Folder programu rozpakowany z paczki, z danymi użytkownika, których aktualizacja nie może ruszyć."""
    base = tmp_path
    files = {
        "norundria_skins/__init__.py": init(__version__),
        "norundria_skins/__main__.py": b"print('stara')\n",
        "norundria_skins/web/static/app.js": b"// stary\n",
        "norundria_skins/stary.py": b"# nie ma go w nowej wersji\n",
        "norundria_skins/web/static/stare/usuniety.js": b"//\n",
        "norundria_skins/__pycache__/stary.cpython-313.pyc": b"pyc",
        "start.bat": b"@echo off\r\nrem stary\r\n",
        "README.md": b"# bez zmian\n",
        ".env": b"SKIN_FOLDER=moje\n",
        ".env.example": b"SKIN_FOLDER=npc\n",
        "data/konto.bin": b"sekret",
        "data/history.csv": b"historia",
        ".venv/pyvenv.cfg": b"home = x",
        "tools/moje.py": b"# dodane przez kogos",
    }
    for name, data in files.items():
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        (base / name).write_bytes(data)
    return base


def read(base: Path, name: str) -> bytes:
    return (base / name).read_bytes()


# ---------------------------------------------------------------- wydanie na GitHubie

class Answer:
    def __init__(self, status=200, data=None):
        self.status_code = status
        self.data = data

    def json(self):
        if isinstance(self.data, Exception):
            raise self.data
        return self.data


BOT = {"login": "github-actions[bot]", "type": "Bot"}  # tak GitHub podpisuje wydanie z workflow release.yml


def release(**changes) -> dict:
    data = {"tag_name": f"v{NEW}", "html_url": PAGE, "published_at": "2026-12-20T13:05:00Z", "author": BOT,
            "assets": [{"name": "inne.txt", "browser_download_url": "https://x"},
                       {"name": "Norundria_Skins.zip", "browser_download_url": ASSET, "size": 1234,
                        "state": "uploaded", "digest": "sha256:" + "ab" * 32, "uploader": BOT}]}
    return {**data, **changes}


def answer_with(monkeypatch, *answers):
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        result = answers[min(len(calls), len(answers)) - 1]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(requests, "get", fake_get)
    return calls


def test_latest_release_with_package(monkeypatch):
    calls = answer_with(monkeypatch, Answer(data=release()))
    latest = updates.fetch_latest()
    assert latest == updates.Update(NEW, PAGE, ASSET, 1234, "sha256:" + "ab" * 32, "2026-12-20T13:05:00Z")
    assert calls[0][0] == f"https://api.github.com/repos/{CODE_REPO}/releases/latest"
    assert "Authorization" not in calls[0][1]["headers"]  # klucz do skinów nie wychodzi do innego repo
    assert updates.check() == latest


@pytest.mark.parametrize("assets", [
    [],
    [{"name": "Norundria_Skins.zip", "browser_download_url": "https://zla.pl/Norundria_Skins.zip", "size": 9,
      "uploader": BOT}],
    [{"name": "Norundria_Skins.zip", "browser_download_url": ASSET, "state": "starter", "uploader": BOT}],  # wgrywa się
    # paczkę dołożył ktoś inny niż workflow wydań (np. kluczem z dostępem do repo kodu)
    [{"name": "Norundria_Skins.zip", "browser_download_url": ASSET, "size": 9, "uploader": {"login": "mikoslaf"}}],
    [{"name": "Norundria_Skins.zip", "browser_download_url": ASSET, "size": 9, "uploader": "github-actions[bot]"}],
])
def test_release_without_usable_package(monkeypatch, assets):
    answer_with(monkeypatch, Answer(data=release(assets=assets)))
    latest = updates.fetch_latest()
    assert latest.version == NEW and latest.download == "" and latest.size == 0 and latest.digest == ""


def test_odd_digest_is_ignored(monkeypatch):
    answer_with(monkeypatch, Answer(data=release(assets=[
        {"name": "Norundria_Skins.zip", "browser_download_url": ASSET, "size": 5, "digest": "md5:abc",
         "uploader": BOT}])))
    assert updates.fetch_latest().digest == ""


def test_no_releases_and_problems(monkeypatch):
    answer_with(monkeypatch, Answer(404))
    assert updates.fetch_latest() is None
    answer_with(monkeypatch, Answer(data=release(html_url="https://zla.pl/x")))
    assert updates.fetch_latest() is None  # odpowiedź nie z repozytorium programu
    answer_with(monkeypatch, Answer(data=release(tag_name="nocna")))
    assert updates.fetch_latest() is None
    for author in ({"login": "mikoslaf", "type": "User"}, None, "github-actions[bot]"):
        answer_with(monkeypatch, Answer(data=release(author=author)))
        assert updates.fetch_latest() is None  # wydanie nie z workflow (np. ręczne albo cudzym kluczem): pomijamy
    for problem, message in ((Answer(403), updates.LIMITED), (requests.ConnectionError(), updates.OFFLINE),
                             (Answer(data=ValueError("zly json")), "niezrozumiałym")):
        answer_with(monkeypatch, problem)
        with pytest.raises(UpdateError, match=re.escape(message)):
            updates.fetch_latest()
        assert updates.check() is None  # przy starcie to nie jest błąd


def test_same_or_older_release_is_no_update(monkeypatch):
    answer_with(monkeypatch, Answer(data=release(tag_name=f"v{__version__}")))
    assert updates.fetch_latest().version == __version__ and updates.check() is None


# ---------------------------------------------------------------- pobranie paczki

class Download:
    def __init__(self, data: bytes, status=200, broken=False):
        self.data, self.status_code, self.broken = data, status, broken
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def iter_content(self, size):
        for start in range(0, len(self.data), 100):
            if self.broken and start:
                raise requests.ConnectionError("zerwane")
            yield self.data[start:start + 100]


def test_download_checks_size_and_checksum(tmp_path, monkeypatch):
    data = package()
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    seen = []
    answer_with(monkeypatch, Download(data))
    target = selfupdate.download(ASSET, tmp_path / "a" / "p.zip", size=len(data), digest=digest,
                                 progress=lambda done, total: seen.append((done, total)))
    assert target.read_bytes() == data and seen[-1] == (len(data), len(data)) and len(seen) > 1
    for answer, kwargs, message in (
            (Download(data), {"digest": "sha256:" + "0" * 64}, "uszkodzona"),
            (Download(data), {"size": len(data) + 1}, "niecała"),
            (Download(data, broken=True), {}, "brak połączenia"),
            (Download(b"", status=404), {}, "błąd 404"),
            (requests.ConnectionError(), {}, "brak połączenia")):
        answer_with(monkeypatch, answer)
        with pytest.raises(UpdateError, match=message):
            selfupdate.download(ASSET, tmp_path / "b" / "p.zip", **kwargs)
        assert not list((tmp_path / "b").glob("*"))  # bez połówek paczki
    with pytest.raises(UpdateError):
        selfupdate.download("https://zla.pl/Norundria_Skins.zip", tmp_path / "c.zip")


# ---------------------------------------------------------------- sprawdzenie paczki

def write(folder: Path, data: bytes) -> Path:
    path = folder / "paczka.zip"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_unpack_good_package(tmp_path):
    files = selfupdate.unpack(write(tmp_path, package()), tmp_path / "nowa", NEW)
    assert "norundria_skins/nowy.py" in files and "norundria_skins/" not in files
    assert (tmp_path / "nowa" / "norundria_skins" / "__init__.py").read_bytes() == init(NEW)


@pytest.mark.parametrize("name", [
    "../poza.py", "norundria_skins/../../poza.py", "/bezwzgledna.py", "C:/Windows/zly.py",
    "norundria_skins\\..\\..\\poza.py",  # Windows czyta „\” jako „/”, inne systemy odrzucają sam znak
    ".env", "data/konto.bin", ".venv/Scripts/python.exe", ".git/config", "norundria_skins/con.py",
    "norundria_skins/kropka.", "norundria_skins/a:strumien",
])
def test_unpack_rejects_dangerous_names(tmp_path, name):
    with pytest.raises(UpdateError, match="nie jest paczką"):
        selfupdate.unpack(write(tmp_path, package(extra={name: b"x"})), tmp_path / "nowa", NEW)
    assert not (tmp_path / "poza.py").exists() and not (tmp_path.parent / "poza.py").exists()


def test_unpack_rejects_links_and_duplicates(tmp_path):
    link = zipfile.ZipInfo("norundria_skins/link.py")
    link.external_attr = 0o120777 << 16
    data = io.BytesIO(package())
    with zipfile.ZipFile(data, "a") as archive:
        archive.writestr(link, "/etc/passwd")
    with pytest.raises(UpdateError):
        selfupdate.unpack(write(tmp_path, data.getvalue()), tmp_path / "nowa", NEW)
    with pytest.raises(UpdateError):
        selfupdate.unpack(write(tmp_path, package(extra={"README.MD": b"inny"})), tmp_path / "nowa", NEW)


def test_unpack_wants_our_program_in_the_right_version(tmp_path):
    with pytest.raises(UpdateError, match="nie jest paczką"):
        selfupdate.unpack(write(tmp_path, package(drop=("norundria_skins/__main__.py",))), tmp_path / "nowa", NEW)
    with pytest.raises(UpdateError, match=f"wersję 8.0.0 zamiast {NEW}"):
        selfupdate.unpack(write(tmp_path, package("8.0.0")), tmp_path / "nowa", NEW)
    with pytest.raises(UpdateError, match="uszkodzona"):
        selfupdate.unpack(write(tmp_path, package()[:-40]), tmp_path / "nowa", NEW)
    with pytest.raises(UpdateError, match="uszkodzona"):
        selfupdate.unpack(write(tmp_path, b"to nie zip"), tmp_path / "nowa", NEW)


def test_unpack_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(selfupdate, "MAX_UNPACKED", 100)
    with pytest.raises(UpdateError):
        selfupdate.unpack(write(tmp_path, package(extra={"duzy.bin": b"0" * 200})), tmp_path / "nowa", NEW)


# ---------------------------------------------------------------- podmiana plików

def staged(tmp_path, data: bytes | None = None) -> tuple[Path, list[str]]:
    staging = tmp_path / "data" / "aktualizacja" / "nowa"
    return staging, selfupdate.unpack(write(tmp_path / "data" / "aktualizacja", data or package()), staging, NEW)


def test_install_replaces_only_changed_files_and_keeps_user_data(program):
    readme = (program / "README.md").stat().st_mtime_ns
    staging, files = staged(program)
    backup = program / "data" / "aktualizacja" / "poprzednia-1.0.0"
    result = selfupdate.install(program, staging, files, backup)
    assert read(program, "norundria_skins/__init__.py") == init(NEW)
    assert read(program, "norundria_skins/nowy.py") == b"# dopiero w nowej wersji\n"
    assert read(program, "start.bat") == b"@echo off\r\nrem nowy\r\n"
    assert (program / "README.md").stat().st_mtime_ns == readme  # ten sam plik: nietknięty
    assert not (program / "norundria_skins" / "stary.py").exists()  # pozostałość starej wersji
    assert not (program / "norundria_skins" / "web" / "static" / "stare").exists()  # pusty folder też znika
    assert (program / "norundria_skins" / "__pycache__" / "stary.cpython-313.pyc").exists()
    for name, data in ((".env", b"SKIN_FOLDER=moje\n"), ("data/konto.bin", b"sekret"), ("data/history.csv", b"historia"),
                       (".venv/pyvenv.cfg", b"home = x"), ("tools/moje.py", b"# dodane przez kogos")):
        assert read(program, name) == data, name
    assert read(backup, "norundria_skins/__init__.py") == init(__version__)
    assert read(backup, "norundria_skins/stary.py") == b"# nie ma go w nowej wersji\n"
    assert read(backup, "start.bat") == b"@echo off\r\nrem stary\r\n"
    assert not (backup / "README.md").exists()
    assert (result.changed, result.removed) == (5, 2)


def test_failed_install_puts_everything_back(program, monkeypatch):
    before = {path: path.read_bytes() for path in program.rglob("*") if path.is_file()}
    staging, files = staged(program)
    real, calls = selfupdate._replace, []

    def flaky(source, target):
        calls.append(target)
        if len(calls) == 6:
            raise PermissionError(13, "Odmowa dostępu", str(target))
        real(source, target)

    monkeypatch.setattr(selfupdate, "_replace", flaky)
    with pytest.raises(selfupdate.InstallError, match="Nic się nie zmieniło") as failure:
        selfupdate.install(program, staging, files, program / "data" / "aktualizacja" / "poprzednia-1.0.0")
    assert failure.value.restored
    after = {path: path.read_bytes() for path in program.rglob("*") if path.is_file()
             if "aktualizacja" not in path.parts}
    assert after == {path: data for path, data in before.items() if "aktualizacja" not in path.parts}


def test_install_reports_files_it_could_not_restore(program, monkeypatch):
    staging, files = staged(program)
    real, calls = selfupdate._replace, []

    def broken(source, target):
        calls.append(target)
        if len(calls) >= 4:
            raise PermissionError(13, "Odmowa dostępu", str(target))
        real(source, target)

    monkeypatch.setattr(selfupdate, "_replace", broken)
    with pytest.raises(selfupdate.InstallError, match="może nie działać") as failure:
        selfupdate.install(program, staging, files, program / "data" / "aktualizacja" / "poprzednia-1.0.0")
    assert not failure.value.restored


def test_busy_file_is_tried_again(tmp_path, monkeypatch):
    source, target = tmp_path / "a", tmp_path / "b"
    source.write_bytes(b"x")
    real, attempts = selfupdate.os.replace, []

    def busy_twice(old, new):
        attempts.append(1)
        if len(attempts) < 3:
            raise PermissionError(13, "Plik jest używany")
        real(old, new)

    monkeypatch.setattr(selfupdate.os, "replace", busy_twice)
    monkeypatch.setattr(selfupdate, "time", types.SimpleNamespace(sleep=lambda seconds: None))
    selfupdate._replace(source, target)
    assert target.read_bytes() == b"x" and len(attempts) == 3


def test_blocker_and_writable(program):
    assert selfupdate.blocker(program) == "" and selfupdate.writable(program) == ""
    (program / ".git").mkdir()
    assert "git pull" in selfupdate.blocker(program)
    (program / ".git").rmdir()
    (program / "norundria_skins" / "__main__.py").unlink()
    assert selfupdate.blocker(program) == selfupdate.NO_FILES


# ---------------------------------------------------------------- aktualizacja z galerii (Updater)

@pytest.fixture
def app(program, settings, store, uploader):
    return App(settings, store, uploader.catalog, uploader)


@pytest.fixture
def fake_github(monkeypatch):
    """Wydanie NEW na GitHubie i jego paczka do pobrania."""
    data = package()

    def fake_get(url, **kwargs):
        if url == updates.API:
            return Answer(data=release(assets=[{"name": "Norundria_Skins.zip", "browser_download_url": ASSET,
                                                "size": len(data), "state": "uploaded", "uploader": BOT,
                                                "digest": "sha256:" + hashlib.sha256(data).hexdigest()}]))
        assert url == ASSET and kwargs.get("stream")
        return Download(data)

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(updates, "RESTART_DELAY", 0)
    return data


def finished(updater, timeout=20) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = updater.snapshot()["job"]
        if job and not job["running"]:
            return job
        time.sleep(0.02)
    raise AssertionError("aktualizacja się nie skończyła")


def test_check_then_install_and_restart(app, program, fake_github):
    restarts = []
    app.restart = lambda note: restarts.append(note)
    updater = updates.Updater(app)
    state = updater.snapshot()
    assert state["stale"] and state["update"] is None and state["current"] == __version__ and state["auto"]
    state = updater.check()
    assert state["update"]["version"] == NEW and state["can_install"] and not state["stale"]
    assert app.update.version == NEW and state["checked_at"]
    updater.install(NEW)
    deadline = time.monotonic() + 20
    while not restarts and time.monotonic() < deadline:
        time.sleep(0.02)
    assert restarts and updater.snapshot()["job"]["stage"] == "restart"
    assert read(program, "norundria_skins/__init__.py") == init(NEW) and app.update is None
    folder = program / "data" / "aktualizacja"
    assert sorted(item.name for item in folder.iterdir()) == ["ostatnia.json", f"poprzednia-{__version__}"]
    marker = json.loads((folder / "ostatnia.json").read_text(encoding="utf-8"))
    assert (marker["from"], marker["to"]) == (__version__, NEW)
    assert updates.last_update(app.settings.data_dir) is None  # dopiero nowa wersja uzna ją za swoją


def test_install_without_restart_hook_asks_to_restart(app, program, fake_github):
    updater = updates.Updater(app)
    updater.check()
    updater.install(NEW)
    job = finished(updater)
    assert job["stage"] == "installed" and job["error"] == ""
    assert read(program, "start.bat") == b"@echo off\r\nrem nowy\r\n"


def test_failed_restart_is_reported(app, fake_github):
    def broken(note):
        raise OSError("nie da się")

    app.restart = broken
    updater = updates.Updater(app)
    updater.check()
    updater.install(NEW)
    job = finished(updater)
    assert job["stage"] == "installed" and job["error"] == updates.NOT_RESTARTED


def test_unwritable_marker_does_not_fail_the_update(app, program, fake_github):
    (program / "data" / "aktualizacja" / "ostatnia.json.tmp").mkdir(parents=True)  # ślad się nie zapisze
    updater = updates.Updater(app)
    updater.check()
    updater.install(NEW)
    job = finished(updater)
    assert job["stage"] == "installed" and job["error"] == ""
    assert read(program, "norundria_skins/__init__.py") == init(NEW)


def test_install_refuses(app, program, fake_github):
    updater = updates.Updater(app, busy=lambda: "Trwa migracja NPC.")
    with pytest.raises(updates.Conflict, match="nie jest już dostępna"):
        updater.install(NEW)  # jeszcze nie sprawdzono
    updater.check()
    with pytest.raises(updates.Conflict, match="nie jest już dostępna"):
        updater.install("9.9.9")
    with pytest.raises(updates.Conflict, match="migracja"):
        updater.install(NEW)
    updater.busy = lambda: ""
    app.update = replace(app.update, download="")
    with pytest.raises(updates.Conflict, match="Norundria_Skins.zip"):
        updater.install(NEW)
    updater.check()
    (program / ".git").mkdir()
    assert not updater.snapshot()["can_install"] and "git pull" in updater.snapshot()["blocker"]
    with pytest.raises(updates.Conflict, match="git pull"):
        updater.install(NEW)
    assert read(program, "norundria_skins/__init__.py") == init(__version__)


def test_bad_package_leaves_program_alone(app, program, monkeypatch, fake_github):
    bad = package("8.0.0")
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: (
        Answer(data=release(assets=[{"name": "Norundria_Skins.zip", "browser_download_url": ASSET,
                                     "size": len(bad), "uploader": BOT}])) if url == updates.API else Download(bad)))
    updater = updates.Updater(app)
    updater.check()
    updater.install(NEW)
    job = finished(updater)
    assert job["stage"] == "failed" and "8.0.0" in job["error"] and job["restored"]
    assert read(program, "norundria_skins/__init__.py") == init(__version__)
    assert app.update.version == NEW  # można spróbować ponownie albo pobrać ręcznie
    assert updater.dismiss()["job"] is None


def test_offline_check_keeps_what_was_known(app, monkeypatch, fake_github):
    updater = updates.Updater(app)
    updater.check()
    answer_with(monkeypatch, requests.ConnectionError())
    state = updater.check()
    assert state["error"] == updates.OFFLINE and state["update"]["version"] == NEW


def test_last_update_and_just_updated(settings):
    marker = settings.data_dir / "aktualizacja" / "ostatnia.json"
    marker.parent.mkdir(parents=True)
    assert updates.last_update(settings.data_dir) is None
    marker.write_text(json.dumps({"from": "0.9.0", "to": __version__, "at": "2026-01-02T14:05:00"}), encoding="utf-8")
    assert updates.last_update(settings.data_dir) == {"from": "0.9.0", "to": __version__, "at": "2026-01-02T14:05:00"}
    assert updates.just_updated(settings.data_dir) == ""  # dawno temu
    for when, expected in ((datetime.now(), "0.9.0"), (datetime.now() + timedelta(days=3), "")):  # zegar w przyszłości
        marker.write_text(json.dumps({"from": "0.9.0", "to": __version__, "at": when.isoformat()}), encoding="utf-8")
        assert updates.just_updated(settings.data_dir) == expected
    marker.write_text("zepsuty", encoding="utf-8")
    assert updates.last_update(settings.data_dir) is None and updates.just_updated(settings.data_dir) == ""


# ---------------------------------------------------------------- strona

@pytest.fixture
def client(app):
    return TestClient(create_app(app), base_url=f"http://localhost:{app.settings.web_port}",
                      raise_server_exceptions=False)


def test_update_api(client, app, program, fake_github):
    assert client.get("/api/ping").json()["version"] == __version__
    state = client.get("/api/update").json()
    assert state["current"] == __version__ and state["update"] is None and state["stale"]
    assert client.post("/api/update/check").status_code == 403  # bez nagłówka strony programu
    state = client.post("/api/update/check", headers=CLIENT).json()
    assert state["update"]["version"] == NEW and state["can_install"]
    assert client.get("/api/status").json()["update"]["version"] == NEW  # pasek u góry też wie
    assert client.post("/api/update/install", headers=CLIENT, json={"version": "1.2.3"}).status_code == 409
    response = client.post("/api/update/install", headers=CLIENT, json={"version": NEW})
    assert response.status_code == 200 and response.json()["job"]["version"] == NEW
    job = finished(client.app.state.updater)
    assert job["stage"] == "installed" and read(program, "norundria_skins/__init__.py") == init(NEW)


def test_update_and_migration_exclude_each_other(client, app, fake_github, monkeypatch):
    client.post("/api/update/check", headers=CLIENT)
    jobs = client.app.state.migrations
    monkeypatch.setattr(type(jobs), "running", property(lambda self: True))
    response = client.post("/api/update/install", headers=CLIENT, json={"version": NEW})
    assert response.status_code == 409 and "migracja" in response.json()["error"].lower()
    monkeypatch.setattr(type(jobs), "running", property(lambda self: False))
    updater = client.app.state.updater
    monkeypatch.setattr(type(updater), "running", property(lambda self: True))
    response = client.post("/api/migrate/scan", headers=CLIENT, json={"folder": str(app.settings.base_dir)})
    assert response.status_code == 409 and "aktualizacja" in response.json()["error"].lower()


def test_update_api_needs_key(client, store):
    store.can_write = False
    assert client.get("/api/update").status_code == 403


# ---------------------------------------------------------------- ponowne uruchomienie

def test_console_restarts_only_between_commands(app):
    started, release_command = threading.Event(), threading.Event()
    lines = iter([":pomoc", ":pomoc"])

    def ask(prompt):
        try:
            return next(lines)
        except StopIteration:
            threading.Event().wait()  # jak czekanie na kolejną linię w prawdziwej konsoli

    console = Console(app, ask=ask, say=lambda text: None)
    real = console.handle

    def slow(line):
        started.set()
        release_command.wait(5)
        return real(line)

    console.handle = slow
    threading.Thread(target=console.run, daemon=True).start()
    assert started.wait(5) and console.busy
    closed = threading.Event()
    threading.Thread(target=lambda: (console.close_for_restart(), closed.set()), daemon=True).start()
    assert not closed.wait(0.3)  # polecenie jeszcze trwa
    release_command.set()
    assert closed.wait(5) and not console.busy
    time.sleep(0.2)
    assert not console.busy  # druga linia nie ruszyła


def test_console_follows_an_update_made_elsewhere(app):
    """Program w tle zaktualizował się z galerii, a obok działa konsola: ma w pamięci stary kod."""
    said, restarts = [], []
    marker = app.settings.data_dir / "aktualizacja" / "ostatnia.json"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({"from": __version__, "to": NEW, "at": ""}), encoding="utf-8")
    console = Console(app, ask=input, say=said.append)
    console._started = marker.stat().st_mtime + 1  # ślad sprzed startu konsoli (np. potem cofnięta wersja)
    console.follow_update("x")
    assert said == []
    console._started = marker.stat().st_mtime - 30  # aktualizacja w trakcie pracy konsoli
    console.follow_update("")
    console.follow_update(":pomoc")
    assert len(said) == 1 and "Zamknij to okno" in said[0]  # bez start.bat: tylko napis, raz

    app.restart = restarts.append
    answers = [":pomoc"]

    def ask(prompt):
        if not answers:
            raise EOFError
        return answers.pop()

    console = Console(app, ask=ask, say=said.append)
    console._started = marker.stat().st_mtime - 30
    console.run()
    assert len(restarts) == 1 and "Uruchamiam konsolę ponownie. Potem wpisz to jeszcze raz." in "\n".join(said)
    marker.write_text(json.dumps({"from": "0.9.0", "to": __version__}), encoding="utf-8")
    assert updates.updated_since(app.settings.data_dir, 0) == ""  # ta wersja już działa


def test_console_restart_runs_once(app, monkeypatch):
    from norundria_skins import __main__ as entry

    exits, said = [], []
    monkeypatch.setattr(entry, "_restarting", threading.Lock())
    monkeypatch.setattr(entry.os, "_exit", exits.append)
    console = Console(app, ask=input, say=said.append)
    entry.restart_console(app, console, None, said.append, lambda note: None)
    assert exits == [selfupdate.RESTART_CODE] and "Uruchamiam go ponownie" in said[-1]
    second = threading.Thread(target=entry.restart_console, daemon=True,
                              args=(app, console, None, said.append, lambda note: None))
    second.start()
    second.join(0.3)
    assert second.is_alive() and exits == [selfupdate.RESTART_CODE]  # drugi wątek czeka na koniec procesu



def test_quit_from_gallery_in_background_and_console(app, monkeypatch):
    from norundria_skins import __main__ as entry
    from norundria_skins import background

    class Controller:
        stopped = 0

        def stop(self):
            self.stopped += 1

    controller = Controller()
    background.quit_background(app, controller)  # jak „Zakończ” w menu ikonki
    assert controller.stopped == 1 and not app.uploader.pause(0.05)  # trwająca wysyłka skończona, nowe czekają
    app.uploader.resume()

    exits, said = [], []
    monkeypatch.setattr(entry, "_restarting", threading.Lock())
    monkeypatch.setattr(entry.os, "_exit", exits.append)
    console = Console(app, ask=input, say=said.append)
    entry.quit_console(app, console, controller, said.append)
    assert exits == [0] and controller.stopped == 2 and "zamknięty" in said[-1]  # kod 0: okno start.bat się zamyka

def test_uploader_pause(uploader):
    assert uploader.pause(1)
    assert not uploader.pause(0.05)  # kolejna wysyłka poczeka
    uploader.resume()


def test_start_bat_survives_its_own_replacement():
    lines = (ROOT / "start.bat").read_bytes().decode().splitlines()
    run = [line for line in lines if "python -m norundria_skins" in line]
    assert run == ["uv run --frozen --no-dev python -m norundria_skins --petla %* && exit /b 0 || goto :po_programie"]
    assert ":uruchom" in lines and ":po_programie" in lines
    after = lines[lines.index(":po_programie") + 1:]
    assert f"if errorlevel {selfupdate.RESTART_CODE} goto :uruchom" in after
    assert (ROOT / "start.bat").read_bytes().count(b"\r\n") == len(lines)  # CRLF: goto w cmd działa pewnie
    shell = (ROOT / "start.sh").read_text(encoding="utf-8")
    assert "while :; do" in shell and f'[ "$code" -eq {selfupdate.RESTART_CODE} ]' in shell and "exec " not in shell


def test_versions_match():
    """Wersja programu ma być wszędzie ta sama (tag wydania sprawdza release.yml)."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    locked = next(item["version"] for item in lock["package"] if item["name"] == project["name"])
    assert project["version"] == locked == __version__
    assert selfupdate.package_version((ROOT / "norundria_skins" / "__init__.py").read_text(encoding="utf-8")) == __version__


@pytest.mark.skipif(sys.platform != "win32", reason="ponowne uruchomienie w tle jest tylko w Windows")
def test_relauncher_waits_for_the_old_program(tmp_path):
    old = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"])
    flag = tmp_path / "nowa wersja.txt"
    command = f'"{sys.executable}" -c "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text(\'ok\')" "{flag}"'
    python = getattr(sys, "_base_executable", sys.executable)
    helper = subprocess.Popen([python, "-I", "-c", selfupdate._RELAUNCHER, str(old.pid), command, str(tmp_path),
                               str(tmp_path / "restart.log"), "utknął", "nie ruszył"])
    time.sleep(0.8)
    assert old.poll() is None and not flag.exists()  # stary program jeszcze działa: nowy czeka
    assert helper.wait(30) == 0 and old.poll() is not None
    assert flag.read_text() == "ok"
