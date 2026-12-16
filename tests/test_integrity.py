import io
import json
import threading
import zipfile
from pathlib import Path

import pytest
import yaml
from conftest import make_skin

from norundria_skins import integrity
from norundria_skins.app import App
from norundria_skins.catalog import Catalog, git_blob_sha
from norundria_skins.cli import Console
from norundria_skins.github_store import ForbiddenOperation, GitHubError, GitHubStore, TreeEntry
from norundria_skins.uploader import Uploader


def make_app(settings, store):
    """Jak przy starcie programu: nowy katalog i rejestr czytany z dysku."""
    store._seen = None  # nowy proces nie ma ETaga, więc dostaje pełną listę
    registry = integrity.Registry(settings.data_dir, settings.repo, settings.branch)
    catalog = Catalog(store, settings.data_dir, registry)
    return App(settings, store, catalog, Uploader(settings, store, catalog))


@pytest.fixture
def app(settings, store):
    return make_app(settings, store)


def add(app, seed, name):
    return app.uploader.add(lambda: make_skin(seed=seed), name=name).skin


def test_deleted_skin_is_noticed_after_restart_and_restored(app, settings, store):
    skin = add(app, 1, "Kowal")
    original = store.files.pop(skin.path)

    fresh = make_app(settings, store)
    report = integrity.check(store, fresh.catalog)
    assert report.missing == [skin.path] and report.total == 0

    assert integrity.restore(store, fresh.catalog) == ([skin.path], [])
    assert store.files[skin.path] == original
    assert integrity.check(store, fresh.catalog).missing == []


def test_restore_without_local_copy_uses_repository_history(app, settings, store):
    skin = add(app, 2, "Bez kopii")
    app.catalog.refresh()
    original = store.files.pop(skin.path)
    app.catalog.cache_file(skin.sha).unlink()
    fresh = make_app(settings, store)
    integrity.check(store, fresh.catalog)
    assert integrity.restore(store, fresh.catalog) == ([skin.path], [])
    assert store.files[skin.path] == original


def test_changed_skin_is_reported_but_never_overwritten(app, store):
    skin = add(app, 3, "Podmieniony")
    store.files[skin.path] = make_skin(seed=99)
    report = integrity.check(store, app.catalog)
    assert report.changed == [skin.path] and report.missing == []
    assert integrity.restore(store, app.catalog) == ([], [])
    assert store.files[skin.path] == make_skin(seed=99)


def test_fresh_upload_is_not_missing_while_github_lags(app, store):
    skin = add(app, 4, "Świeży")
    listing = store.get_tree
    store.get_tree = lambda: ([TreeEntry("README.md", "0" * 40)], True)  # drzewo jeszcze bez nowego pliku
    assert integrity.check(store, app.catalog).missing == []
    store.get_tree = listing
    assert integrity.check(store, app.catalog).missing == [] and skin.path in store.files


def test_broken_registry_is_set_aside(app, settings, store):
    registry = app.catalog.registry
    registry.path.parent.mkdir(parents=True, exist_ok=True)
    registry.path.write_text("{to nie json", encoding="utf-8")
    skin = add(app, 5, "Po awarii")
    assert registry.path.with_suffix(".uszkodzony").is_file()
    assert skin.path in json.loads(registry.path.read_text(encoding="utf-8"))[registry.key]


def test_registry_is_separate_for_each_repository(app, settings, store):
    add(app, 6, "Tutaj")
    other = integrity.Registry(settings.data_dir, "ktos/inne", "main")
    other.observe({})
    assert other.missing == {}


def test_backup_contains_all_skins(app, settings, store):
    add(app, 7, "Pierwszy")
    add(app, 8, "Drugi")
    target, count = integrity.backup(store, settings.data_dir)
    assert count == 2 and target.parent == settings.data_dir / "backup"
    with zipfile.ZipFile(target) as archive:
        assert len(archive.namelist()) == 2


def test_broken_backup_is_not_saved(settings, store):
    store.download_zipball = lambda out, limit: out.write(b"<html>")
    with pytest.raises(GitHubError):
        integrity.backup(store, settings.data_dir)
    assert not (settings.data_dir / "backup").exists()
    assert list(settings.data_dir.glob("*.part")) == []  # niedokończone pobranie też znika


def test_protection_needs_linear_history(store):
    assert integrity.is_protected(store)
    store.rules = lambda: {"deletion", "non_fast_forward"}  # bez niej merge mógłby oszukać strażnika
    assert not integrity.is_protected(store)


def test_hiding_only_adds_a_marker(app, store):
    skin = add(app, 9, "Pomyłka")
    before = dict(store.files)
    integrity.hide(store, app.catalog, skin, "Tester")
    integrity.hide(store, app.catalog, skin, "Tester")  # drugi raz niczego nie psuje
    assert {path: data for path, data in store.files.items() if path in before} == before
    marker = json.loads(store.files[f"skins/.hidden/{skin.id}.json"])
    assert marker["id"] == skin.id and marker["hidden_by"] == "Tester"
    assert app.catalog.skins() == []
    assert app.catalog.skins(include_hidden=True)[0].path == skin.path


def test_console_check_and_backup(app, settings, store):
    skin = add(app, 10, "Konsolowy")
    del store.files[skin.path]
    said, answers = [], iter(["t"])
    console = Console(make_app(settings, store), ask=lambda _: next(answers), say=said.append)
    console.greet()
    assert any(":sprawdz" in line for line in said)
    console.handle(":sprawdź")
    assert skin.path in store.files and any("Przywrócono: 1" in line for line in said)
    console.handle(":sprawdz")
    assert any("Nic nie zniknęło" in line for line in said)
    console.handle(":kopia")
    assert any("Kopia zapasowa (skinów: 1)" in line for line in said)


def test_history_blobs_may_only_be_read():
    github = GitHubStore("a/b", "main", "t")
    github._check_allowed("GET", "/git/blobs/" + "a" * 40, None)
    for method in ("DELETE", "PATCH"):
        with pytest.raises(ForbiddenOperation):
            github._check_allowed(method, "/git/blobs/" + "a" * 40, None)


def test_get_blob_decodes_wrapped_base64():
    data = bytes(range(200))

    class Response:
        status_code = 200
        headers = {}

        def json(self):
            import base64
            return {"content": base64.encodebytes(data).decode()}  # z podziałem na linie, jak GitHub

    class Session:
        def request(self, *args, **kwargs):
            return Response()

    assert GitHubStore("a/b", "main", session=Session()).get_blob(git_blob_sha(data)) == data


GUARD = Path(__file__).resolve().parents[1] / "skins_repo" / ".github" / "workflows" / "append-only-guard.yml"


@pytest.mark.parametrize("value", [
    '""',
    '"skins/npc/a--0123456789ab.png"',
    "|\n            skins/npc/a--0123456789ab.png\n            skins/x/b--0123456789ac.png\n",
])
def test_exceptions_are_read_like_the_guard_reads_them(value):
    workflow = GUARD.read_text(encoding="utf-8").replace('WYJATKI: ""', f"WYJATKI: {value}")
    steps = yaml.safe_load(workflow)["jobs"]["straznik"]["steps"]
    expected = {line.strip() for line in steps[1]["env"]["WYJATKI"].splitlines() if line.strip()}
    assert integrity.parse_exceptions(workflow) == expected


def test_intentional_removal_is_not_reported_or_restored(app, settings, store):
    keep, removed = add(app, 11, "Zostaje"), add(app, 12, "Usuniety")
    workflow = GUARD.read_text(encoding="utf-8").replace('WYJATKI: ""', f'WYJATKI: "{removed.path}"')
    store.files[integrity.GUARD_FILE] = workflow.encode()
    del store.files[removed.path]
    fresh = make_app(settings, store)
    unchecked = make_app(settings, store).catalog
    unchecked.refresh()  # program widzi brak, ale nikt nie uruchomił :sprawdz
    assert unchecked.registry.suspicious and unchecked.registry.ignored is None
    assert integrity.restore(store, unchecked) == ([], [])
    report = integrity.check(store, fresh.catalog)
    assert report.missing == [] and integrity.damaged(store, fresh.catalog.registry) == 0
    assert integrity.restore(store, fresh.catalog) == ([], [])
    assert removed.path not in store.files and keep.path in store.files

    del store.files[keep.path]  # zwykłe usunięcie nadal jest wykrywane
    assert integrity.check(store, make_app(settings, store).catalog).missing == [keep.path]


def nudged(store) -> list[str]:
    """Puste commity programu (szturchnięcia strażnika), po zakończeniu wątków, które je robią."""
    for thread in threading.enumerate():
        if thread.name == "szturchniecie-straznika":
            thread.join(5)
    return store.nudges


def test_damage_nudges_the_guard_once_per_incident(app, settings, store, monkeypatch):
    skin = add(app, 1, "Kowal")
    other = add(app, 2, "Straż")
    original = store.files.pop(skin.path)  # np. push z „[skip ci]”, który strażnika nie uruchomił
    fresh = make_app(settings, store)
    assert integrity.check(store, fresh.catalog).missing == [skin.path]
    assert nudged(store) == [integrity.NUDGE_MESSAGE]
    assert integrity.damaged(store, fresh.catalog.registry) == 1 and integrity.check(store, fresh.catalog).missing
    assert len(nudged(store)) == 1  # ta sama szkoda: strażnik już ruszył

    store.files[skin.path] = original  # strażnik przywrócił plik
    fresh.catalog.refresh()
    store.files[other.path] = make_skin(seed=99)  # nowa szkoda
    assert integrity.check(store, fresh.catalog).changed == [other.path]
    assert len(nudged(store)) == 1  # od ostatniego szturchnięcia nie minęło NUDGE_EVERY
    monkeypatch.setattr(integrity, "NUDGE_EVERY", 0)
    assert integrity.damaged(store, fresh.catalog.registry) == 1
    assert len(nudged(store)) == 2


def test_no_nudge_without_damage_or_write_access(app, settings, store):
    add(app, 1, "Kowal")
    assert integrity.check(store, app.catalog).missing == [] and integrity.damaged(store, app.catalog.registry) == 0
    store.files.clear()
    store.can_write = False  # klucz odrzucony albo bez zapisu: commita i tak by nie było
    assert integrity.check(store, make_app(settings, store).catalog).missing
    assert nudged(store) == []


def test_failed_nudge_is_quiet(app, settings, store):
    skin = add(app, 1, "Kowal")
    del store.files[skin.path]

    def offline(message):
        raise GitHubError("Brak połączenia z GitHubem. Sprawdź internet.")

    store.empty_commit = offline
    assert integrity.check(store, make_app(settings, store).catalog).missing == [skin.path]
    assert nudged(store) == []  # bez internetu: strażnik sprawdzi repo sam w ciągu 15 minut
