"""Migracja plików klonów CustomNPC."""

import csv
import threading
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import make_skin
from test_cli import Script

from norundria_skins import imaging, migrate
from norundria_skins.app import App
from norundria_skins.cli import Console

OWN = "https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/npc/x--0123456789ab.png"
LINKS = {
    "https://i.imgur.com/a.png": make_skin(1),
    "https://i.ibb.co/x/a-kopia.png": make_skin(1),      # ten sam obraz pod innym adresem
    "https://i.ibb.co/x/b.png": make_skin(2),
    "https://i.imgur.com/removed-like.png": make_skin(3, width=161, height=81),
}


def clone(url: str, extra: str = "") -> bytes:
    """Tak wygląda klon CustomNPC: tekstowy NBT, nie JSON (1b bez cudzysłowów)."""
    return ('{\r\n    "Name": "Józek",\r\n    "ReturnToStart": 1b,\r\n'
            f'    "SkinUrl": "{url}",\r\n{extra}    "Size": 5\r\n}}\r\n').encode("utf-8")


@pytest.fixture(autouse=True)
def fake_downloads(monkeypatch):
    def fetch(url, **_):
        if "przeciazony" in url:
            raise imaging.ImageError("Serwer z obrazkiem nie odpowiada.", temporary=True)
        if url not in LINKS:
            raise imaging.ImageError("Serwer odpowiedział błędem 404.")
        return LINKS[url]

    monkeypatch.setattr(imaging, "fetch_url", fetch)


@pytest.fixture
def clones(tmp_path):
    folder = tmp_path / "serwer" / "clones"
    files = {
        "1/Kowal.json": clone("https://i.imgur.com/a.png"),
        "1/Kowal Drugi.json": clone("https://i.ibb.co/x/a-kopia.png"),
        "2/Straz.json": clone("https://i.ibb.co/x/b.png",
                              extra='    "Riders": [{"SkinUrl": "https://i.imgur.com/a.png"}],\r\n'),
        "2/Martwy.json": clone("https://i.imgur.com/brak.png"),
        "2/Nasz.json": clone(OWN),
        "2/Pusty.json": clone(""),
        "2/Nietypowy.json": clone("https://i.imgur.com/removed-like.png"),
    }
    for name, content in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)
    return folder


def snapshot(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def report_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def test_analysis_changes_nothing(uploader, store, clones):
    before = snapshot(clones)
    calls = []
    plan = migrate.analyze(uploader, clones, lambda done, total: calls.append((done, total)))
    assert calls[0] == (0, 5) and calls[-1] == (5, 5) and len(calls) == 6  # od początku pobierania
    assert plan.files == 7 and len(plan.links) == 6
    assert len(plan.ready) == 4 and len(plan.dead) == 1 and plan.own == {OWN}
    assert list(plan.unusual) == ["https://i.imgur.com/removed-like.png"]
    assert snapshot(clones) == before and not store.files


def test_apply_replaces_only_the_address(uploader, store, clones):
    before = snapshot(clones)
    plan = migrate.analyze(uploader, clones)
    report = migrate.apply(uploader, plan)

    assert snapshot(report.backup) == before
    assert store.commits == 1 and len(store.files) == 2  # dwa różne obrazy
    assert report.moved == 3 and report.files_changed == 3

    after = snapshot(clones)
    link_a = next(row["nowy link"] for row in report_rows(report.report) if row["stary link"].endswith("/a.png"))
    assert after["1/Kowal.json"] == before["1/Kowal.json"].replace(b"https://i.imgur.com/a.png", link_a.encode())
    pinned = f"raw.githubusercontent.com/mikoslaf/Norundria_skins/{'0' * 39}1/skins/npc/".encode()  # commit wysyłki
    assert after["2/Straz.json"].count(pinned) == 2
    for unchanged in ("Martwy.json", "Nasz.json", "Pusty.json", "Nietypowy.json"):
        assert after[f"2/{unchanged}"] == before[f"2/{unchanged}"]
    assert not list(clones.rglob("*.tmp"))

    statuses = {row["stary link"]: row["status"] for row in report_rows(report.report)}
    assert statuses[OWN] == "już z GitHuba"
    assert statuses["https://i.imgur.com/brak.png"].startswith("nie działa")
    assert statuses["https://i.imgur.com/removed-like.png"] == "pominięto: nietypowe wymiary 161×81"


def test_clone_skins_stay_under_the_nick(uploader, store, clones):
    migrate.apply(uploader, migrate.analyze(uploader, clones))
    skins = uploader.catalog.skins()
    uploader.catalog.load_details(skins)
    assert len(skins) == 2 and {skin.meta["source"]["type"] for skin in skins} == {"migration"}
    assert {skin.group("mikoslaf") for skin in skins} == {"Tester"}


def test_second_run_finds_nothing_to_move(uploader, store, clones):
    migrate.apply(uploader, migrate.analyze(uploader, clones), include_unusual=True)
    before = snapshot(clones)
    plan = migrate.analyze(uploader, clones)
    assert not plan.ready and len(plan.own) >= 3
    report = migrate.apply(uploader, plan)
    assert report.moved == 0 and report.backup is None and snapshot(clones) == before and store.commits == 1


@pytest.mark.parametrize("answers,changed", [(("t", "t"), 4), (("n", "t"), 3), (("n", "n"), 0)])
def test_console_command(settings, store, uploader, clones, answers, changed):
    script = Script(f':migruj "{clones}"', *answers, ":koniec")
    console = Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say)
    before = snapshot(clones)
    console.run()
    after = snapshot(clones)
    assert sum(before[key] != after[key] for key in before) == changed
    if not changed:
        assert "Nic nie zmieniono" in script.text and not list(clones.parent.glob("clones_kopia_*"))


def test_console_requires_key(settings, store, uploader, clones):
    store.can_write = False
    script = Script(f":migruj {clones}", ":koniec")
    Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say).run()
    assert "Użyj polecenia :klucz" in script.text


def test_console_requires_nick(settings, store, uploader, clones):
    uploader.settings = replace(uploader.settings, uploader_name="")
    before = snapshot(clones)
    script = Script(f":migruj {clones}", ":koniec")
    Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say).run()
    assert "Podaj jeszcze swój nick" in script.text and snapshot(clones) == before and not store.files


def test_silent_server_is_not_called_dead(settings, store, uploader, clones):
    (clones / "3").mkdir()
    (clones / "3" / "Cichy.json").write_bytes(clone("https://i.ibb.co/x/przeciazony.png"))
    plan = migrate.analyze(uploader, clones)
    assert list(plan.busy) == ["https://i.ibb.co/x/przeciazony.png"] and "przeciazony" not in str(plan.dead)
    report = migrate.apply(uploader, plan)
    rows = {row["plik"]: row["status"] for row in report_rows(report.report)}
    assert "jeszcze raz" in rows[str(Path("3/Cichy.json"))]
    assert b"przeciazony" in (clones / "3" / "Cichy.json").read_bytes()  # plik bez zmian

    script = Script(f':migruj "{clones}"', "n", "n", ":koniec")
    Console(App(settings, store, uploader.catalog, uploader), ask=script.ask, say=script.say).run()
    assert "serwer nie odpowiadał: 1" in script.text


class Stop(Exception):
    """Jak przycisk „Przerwij” w galerii: wyjątek z progress albo stage."""


def test_apply_reports_stages_and_changed_files(uploader, store, clones):
    plan = migrate.analyze(uploader, clones)
    stages = []
    report = migrate.apply(uploader, plan, stage=stages.append)
    assert stages == ["backup", "upload", "rewrite"] and plan.backup == report.backup
    assert report.changed_files == sorted(clones / name for name in ("1/Kowal.json", "1/Kowal Drugi.json", "2/Straz.json"))


def test_stopped_before_rewriting_changes_no_npc_file(uploader, store, clones):
    before = snapshot(clones)
    plan = migrate.analyze(uploader, clones)

    def stage(name):
        if name == "rewrite":
            raise Stop

    with pytest.raises(Stop):
        migrate.apply(uploader, plan, stage=stage)
    assert snapshot(clones) == before and snapshot(plan.backup) == before  # została tylko kopia


def test_stopped_analysis_does_not_download_the_rest(uploader, tmp_path, monkeypatch):
    folder = tmp_path / "klony"
    folder.mkdir()
    urls = [f"https://i.imgur.com/{number:02}.png" for number in range(20)]
    for number, url in enumerate(urls):
        (folder / f"{number:02}.json").write_bytes(clone(url))
    fetched, release = [], threading.Event()

    def fetch(url, **_):
        fetched.append(url)
        if url != urls[0]:
            release.wait(10)
        return make_skin(1)

    def stop(done, total):
        if done:  # pierwszy obrazek gotowy
            threading.Timer(0.3, release.set).start()  # pobierania w toku kończą się dopiero po przerwaniu
            raise Stop

    monkeypatch.setattr(imaging, "fetch_url", fetch)
    with pytest.raises(Stop):
        migrate.analyze(uploader, folder, stop)
    assert len(fetched) == 5  # 4 naraz i jedno zaczęte po pierwszym; pozostałych 15 już nie


def test_names_skip_ordering_marks(tmp_path):
    files = [tmp_path / "!!!!!!.json", tmp_path / ".Rewolucjonista2.json", tmp_path / "!!!Gorrot Mumrit.json"]
    assert [migrate.npc_name(path) for path in files] == ["", "Rewolucjonista2", "Gorrot Mumrit"]
    places = [migrate.Place(path, path.name, migrate.npc_name(path)) for path in files]
    assert migrate.name_source(places) == places[1]
    assert migrate.name_source(places[:1]) == places[0]
