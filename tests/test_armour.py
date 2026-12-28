"""Wspólne zestawy pancerzy NPC: moduł armour i /api/armour."""

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from norundria_skins import armour, integrity
from norundria_skins.app import App
from norundria_skins.catalog import Catalog
from norundria_skins.github_store import GitHubError, TooLarge
from norundria_skins.uploader import Uploader
from norundria_skins.web.server import create_app

from conftest import FakeStore, make_skin

CLIENT = {"X-Requested-With": "norundria"}
SLOTS = {"head2": {"item": "armet", "quality": "dobra"}, "right-arm2": {"item": "nareczaki", "quality": "slaba"}}
OTHER = {"torso3": {"item": "kirys", "quality": "unikatowa"}}


@pytest.fixture
def person(settings, store, tmp_path):
    """Program innej osoby (albo ta sama osoba na innym komputerze): własny folder danych i własne połączenie
    z GitHubem (client.github), ale to samo repozytorium (store.files)."""
    def start(nick, folder=None):
        own = replace(settings, data_dir=tmp_path / (folder or nick), uploader_name=nick)
        github = FakeStore()
        github.files = store.files
        uploader = Uploader(own, github, Catalog(github, own.data_dir))
        client = TestClient(create_app(App(own, github, uploader.catalog, uploader)), headers=CLIENT,
                            base_url=f"http://localhost:{own.web_port}", raise_server_exceptions=False)
        client.github = github
        return client
    return start


def saved(client, **body):
    response = client.post("/api/armour/save", json={"name": "Straż", "slots": SLOTS, **body})
    assert response.status_code == 200, response.text
    return response.json()["build"]


def builds(client):
    answer = client.get("/api/armour").json()
    assert answer["warning"] == ""
    return answer["builds"]


def files(store):
    return sorted(path for path in store.files if path.startswith("skins/.pancerze/"))


def test_build_is_saved_as_parts_without_numbers(person, store):
    build = saved(person("Tester"), name="  Straż \n bramy  ", labels=["  Straż   miejska ", "", "Miasto, port", "straż miejska"])
    assert build["name"] == "Straż bramy" and build["version"] == 1 and build["mine"]
    assert files(store) == [f"skins/.pancerze/{build['id']}-1.json"]
    text = store.files[files(store)[0]].decode()
    content = json.loads(text)
    assert content.pop("created_at") == build["created_at"]
    assert content == {"schema": 1, "name": "Straż bramy", "labels": ["Straż miejska", "Miasto port"], "author": "Tester", "slots": SLOTS}
    assert "Straż bramy" in text  # polskie znaki zapisane wprost


def test_everybody_sees_the_builds_but_only_the_author_changes_them(person, store):
    build = saved(person("Tester"))
    other = person("Druga")
    assert builds(other) == [{**build, "mine": False}]
    change = {"id": build["id"], "version": 1}
    refused = other.post("/api/armour/save", json={"name": "Moje", "slots": OTHER, **change})
    assert refused.status_code == 400 and "„Tester”" in refused.json()["error"]
    assert other.post("/api/armour/remove", json=change).status_code == 400
    clone = saved(other, name="Straż (kopia)")
    assert clone["id"] != build["id"] and clone["author"] == "Druga"
    assert len(files(store)) == 2


def test_every_change_is_a_new_file(person, store):
    client = person("Tester")
    first = saved(client)
    before = store.files[f"skins/.pancerze/{first['id']}-1.json"]
    second = saved(client, id=first["id"], version=1, name="Straż nocna", slots=OTHER)
    assert (second["id"], second["version"], second["slots"]) == (first["id"], 2, OTHER)
    assert files(store) == [f"skins/.pancerze/{first['id']}-{number}.json" for number in (1, 2)]
    assert store.files[files(store)[0]] == before
    assert builds(client) == [second] and builds(person("tester", "laptop")) == [second]  # wielkość liter bez znaczenia


def test_versions_are_compared_as_numbers(person, store):
    for version in (2, 9, 10):
        store.files[f"skins/.pancerze/0123456789ab-{version}.json"] = json.dumps(
            {"name": f"Wersja {version}", "author": "Tester", "slots": SLOTS}).encode()
    assert [(build["name"], build["version"]) for build in builds(person("Tester"))] == [("Wersja 10", 10)]


def test_older_versions_can_be_seen_from_the_newest(person, store, monkeypatch):
    client = person("Tester")
    build = saved(client, labels=["Straż"])
    for version, name in enumerate(("Druga nazwa", "Trzecia nazwa"), start=1):
        newest = saved(client, id=build["id"], version=version, name=name, slots=OTHER)
    saved(client, name="Inny zestaw")
    client.get("/api/armour")

    other = person("Druga")  # widzi też wersje cudzego zestawu; treść starszych pobiera dopiero teraz
    assert len(builds(other)) == 2 and other.github.downloads == 2
    versions = other.get(f"/api/armour/{build['id']}").json()["versions"]
    assert versions == [{**each, "mine": False} for each in (newest, {**newest, "version": 2, "name": "Druga nazwa",
                        "created_at": versions[1]["created_at"]}, build)]
    assert other.github.downloads == 4

    store.files[f"skins/.pancerze/{build['id']}-2.json"] = b"{uszkodzony"
    monkeypatch.setattr(armour, "_REFRESH_AGE", 0)
    assert [each["version"] for each in client.get(f"/api/armour/{build['id']}").json()["versions"]] == [3, 1]
    monkeypatch.setattr(armour, "_MAX_VERSIONS", 1)
    assert [each["version"] for each in client.get(f"/api/armour/{build['id']}").json()["versions"]] == [3]


def test_versions_of_a_missing_build(person, store, monkeypatch):
    client = person("Tester")
    build = saved(client)
    client.post("/api/armour/remove", json={"id": build["id"], "version": 1})
    for build_id in (build["id"], "0123456789ab"):
        gone = client.get(f"/api/armour/{build_id}")
        assert gone.status_code == 404 and "już nie ma" in gone.json()["error"]
    assert client.get("/api/armour/..%2Fskins").status_code in (404, 422)

    def offline(*_, **__):
        raise GitHubError("Brak połączenia z GitHubem.")

    monkeypatch.setattr(armour, "_REFRESH_AGE", 0)
    monkeypatch.setattr(client.github, "get_tree", offline)
    failed = client.get(f"/api/armour/{build['id']}")
    assert failed.status_code == 502 and failed.json()["error"] == "Brak połączenia z GitHubem."


def test_newer_version_from_another_computer_is_not_lost(person, store):
    desktop, laptop = person("Tester"), person("Tester", "laptop")
    build = saved(desktop)
    assert builds(desktop) == builds(laptop) == [build]
    newer = saved(laptop, id=build["id"], version=1, name="Z laptopa")
    # Ten komputer widzi jeszcze starą listę plików, więc zajęty numer wersji wykrywa dopiero GitHub.
    late = desktop.post("/api/armour/save", json={"name": "Spóźniona", "slots": OTHER, "id": build["id"], "version": 1})
    assert late.status_code == 409 and "nowszą wersję" in late.json()["error"]
    assert builds(desktop) == [newer]  # lista od razu świeża
    for version in (1, 7):  # starsza i zmyślona
        late = desktop.post("/api/armour/remove", json={"id": build["id"], "version": version})
        assert late.status_code == 409 and len(files(store)) == 2, version


def test_removed_build_disappears_but_its_files_stay(person, store):
    client = person("Tester")
    build = saved(client)
    assert client.post("/api/armour/remove", json={"id": build["id"], "version": 1}).json() == {"removed": True}
    assert builds(client) == [] and builds(person("Druga")) == []
    last = json.loads(store.files[f"skins/.pancerze/{build['id']}-2.json"])
    assert last["removed"] is True and last["slots"] == SLOTS and len(files(store)) == 2
    for path, body in (("save", {"name": "Straż", "slots": SLOTS}), ("remove", {})):
        again = client.post(f"/api/armour/{path}", json={**body, "id": build["id"], "version": 2})
        assert again.status_code == 404 and "Klonuj" in again.json()["error"]


def test_fresh_build_is_visible_before_github_lists_it(person, store, monkeypatch):
    monkeypatch.setattr(armour, "_REFRESH_AGE", 0)
    client = person("Tester")
    monkeypatch.setattr(client.github, "get_tree", lambda: ([], True))  # drzewo GitHuba potrafi się spóźnić
    build = saved(client)
    assert builds(client) == [build]
    assert saved(client, id=build["id"], version=1)["version"] == 2


def test_files_from_strangers_cannot_break_the_list(person, store, monkeypatch):
    client = person("Tester")
    labels = ["Straż", 5, None, "x" * 99, "straż"] + [f"nr {number}" for number in range(20)]
    good = {"name": "Dobry\x00 zestaw", "author": "Obcy", "created_at": "wczoraj", "labels": labels, "slots": {
        "head2": {"item": "armet", "quality": "dobra", "points": [99, 99, 99]}, "head1": {"item": "../x", "quality": "dobra"},
        "torso2": "kolcza-koszula", "torso3": {"item": "kirys"}, "<b>": {"item": "armet", "quality": "dobra"}}}
    contents = {"0" * 12: json.dumps(good).encode(), "1" * 12: b"{nie json", "2" * 12: b"[" * 15_000, "3" * 12: b"[]",
                "4" * 12: b'{"slots": []}', "5" * 12: b"\xff\xfe\x00",
                "6" * 12: b'{"name": 5, "author": null, "labels": "Straz", "slots": {}}'}
    for build_id, content in contents.items():
        store.files[f"skins/.pancerze/{build_id}-1.json"] = content
    for name in ("skins/.pancerze/zly.json", "skins/.pancerze/0123456789ab-0.json", "skins/.pancerze/a/0123456789ab-1.json"):
        store.files[name] = json.dumps(good).encode()
    huge = "skins/.pancerze/777777777777-1.json"
    store.files[huge] = b"x"
    download = client.github.download_raw

    def limited(path, limit):
        assert limit == armour.MAX_BYTES
        if path == huge:
            raise TooLarge("Za dużo danych do pobrania.", 413)
        return download(path, limit)

    monkeypatch.setattr(client.github, "download_raw", limited)
    first, last = builds(client)
    assert first == {"id": "0" * 12, "version": 1, "name": "Dobry zestaw", "author": "Obcy", "mine": False, "created_at": "",
                     "labels": ["Straż", "x" * 30, *(f"nr {number}" for number in range(6))],
                     "slots": {"head2": {"item": "armet", "quality": "dobra"}}}
    assert (last["id"], last["name"], last["author"], last["labels"], last["slots"]) == ("6" * 12, "Bez nazwy", "", [], {})


def test_known_builds_stay_when_github_does_not_answer(person, store, monkeypatch):
    monkeypatch.setattr(armour, "_REFRESH_AGE", 0)
    client = person("Tester")
    build = saved(client)
    assert builds(client) == [build]
    restarted = person("Tester")
    assert builds(restarted) == [build] and restarted.github.downloads == 0  # po ponownym uruchomieniu: z dysku

    store.files["skins/.pancerze/0123456789ab-1.json"] = json.dumps({"name": "Nowy", "slots": SLOTS}).encode()
    def offline(*_, **__):
        raise GitHubError("Brak połączenia z GitHubem.")

    monkeypatch.setattr(client.github, "download_raw", offline)
    answer = client.get("/api/armour").json()
    assert answer["builds"] == [build] and "części zestawów (1)" in answer["warning"]

    monkeypatch.setattr(client.github, "get_tree", offline)
    answer = client.get("/api/armour").json()
    assert answer == {"builds": [build], "warning": "Brak połączenia z GitHubem."}
    failed = client.post("/api/armour/save", json={"name": "Straż", "slots": SLOTS, "id": build["id"], "version": 1})
    assert failed.status_code == 502 and len(files(store)) == 2


def test_download_different_from_the_repository_is_not_used(person, store, monkeypatch):
    saved(person("Druga"))
    client = person("Tester")
    monkeypatch.setattr(client.github, "download_raw", lambda *_, **__: b'{"name": "Podmieniony", "slots": {}}')
    answer = client.get("/api/armour").json()
    assert answer["builds"] == [] and "części zestawów (1)" in answer["warning"]


def test_builds_do_not_mix_with_skins(settings, store, uploader):
    uploader.upload(uploader.prepare(make_skin(1), name="Straż"))
    client = TestClient(create_app(App(settings, store, uploader.catalog, uploader)), headers=CLIENT,
                        base_url=f"http://localhost:{settings.web_port}")
    saved(client)
    uploader.catalog.refresh()
    assert [skin["name"] for skin in client.get("/api/skins?hidden=true").json()["skins"]] == ["Straż"]
    assert client.get("/api/folders").json()["folders"] == ["npc"]
    del store.files[files(store)[0]]
    uploader.catalog.refresh()
    assert integrity.damaged(store, uploader.catalog.registry) == 0  # alarm jest tylko o skiny; zestaw przywraca strażnik


def test_broken_requests_are_refused(person, store):
    client = person("Tester")
    good = {"name": "Straż", "slots": SLOTS}
    piece = SLOTS["head2"]
    for change in ({"slots": {}}, {"slots": {"Głowa": piece}}, {"slots": {"head2": {"item": "armet"}}},
                   {"slots": {"head2": {"item": "../armet", "quality": "dobra"}}},
                   {"slots": {f"slot-{number}": piece for number in range(armour.MAX_SLOTS + 1)}},
                   {"id": "../../README"}, {"id": "0123456789ab", "version": 0}, {"name": "x" * 201}, {"name": None},
                   {"labels": "Straż"}, {"labels": [5]}, {"labels": ["x" * 201]}, {"labels": ["x"] * 51}):
        assert client.post("/api/armour/save", json=good | change).status_code == 422, change
    nameless = client.post("/api/armour/save", json={**good, "name": " \t"})
    assert nameless.status_code == 400 and "nazwę" in nameless.json()["error"]
    stranger = client.post("/api/armour/save", json=good, headers={"X-Requested-With": ""})
    assert stranger.status_code == 403
    client.github.can_write = False
    assert client.get("/api/armour").json()["locked"] == "missing"
    assert client.post("/api/armour/save", json=good).json()["locked"] == "missing"
    assert store.files == {}
