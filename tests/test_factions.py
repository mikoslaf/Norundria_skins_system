"""Kolory frakcji do edytora: moduł factions i /api/colours."""

import json

import pytest
from fastapi.testclient import TestClient

from norundria_skins import factions
from norundria_skins.app import App
from norundria_skins.web.server import create_app

CLIENT = {"X-Requested-With": "norundria"}


@pytest.fixture
def client(settings, store, uploader):
    app = App(settings, store, uploader.catalog, uploader)
    return TestClient(create_app(app), base_url=f"http://localhost:{settings.web_port}",
                      raise_server_exceptions=False)


def test_names_and_colours_are_cleaned():
    items = [
        {"name": "  Granat \t straży  ", "hex": "#1F3A8A"},
        {"name": "GRANAT STRAŻY", "hex": "#000000"},  # ta sama nazwa: zostaje pierwsza
        {"name": "Zła\x00 nazwa", "hex": "#2e8b57"},
        {"name": "", "hex": "#ffffff"},
        {"name": "Bez koloru", "hex": "red"},
        {"name": "Krótki", "hex": "#fff"},
        "nie słownik",
        {"name": "x" * 90, "hex": "#abcdef"},
    ]
    assert factions.clean(items) == [
        {"name": "Granat straży", "hex": "#1f3a8a"},
        {"name": "Zła nazwa", "hex": "#2e8b57"},
        {"name": "x" * factions.MAX_NAME, "hex": "#abcdef"},
    ]
    assert factions.clean(None) == [] and factions.clean({"name": "a"}) == []
    many = [{"name": f"Kolor {number}", "hex": "#123456"} for number in range(80)]
    assert len(factions.clean(many)) == factions.MAX_COLOURS


def test_colours_are_saved_on_this_computer(client, settings):
    assert client.get("/api/colours").json() == {"colours": []}
    body = {"colours": [{"name": "Granat straży", "hex": "#1F3A8A"}, {"name": "granat straży", "hex": "#000000"},
                        {"name": "Zieleń elfów", "hex": "#2e8b57"}]}
    saved = client.post("/api/colours", headers=CLIENT, json=body).json()
    expected = [{"name": "Granat straży", "hex": "#1f3a8a"}, {"name": "Zieleń elfów", "hex": "#2e8b57"}]
    assert saved == {"colours": expected}
    assert client.get("/api/colours").json() == {"colours": expected}
    path = settings.data_dir / factions.FILE_NAME
    assert json.loads(path.read_text(encoding="utf-8")) == {"colours": expected}
    assert "Zieleń" in path.read_text(encoding="utf-8")  # polskie znaki zapisane wprost
    assert not path.with_name(path.name + ".tmp").exists()
    assert client.post("/api/colours", headers=CLIENT, json={"colours": []}).json() == {"colours": []}
    assert client.get("/api/colours").json() == {"colours": []}


def test_broken_requests_are_refused(client):
    for body in ({"colours": [{"name": "A", "hex": "zielony"}]},
                 {"colours": [{"name": "", "hex": "#000000"}]},
                 {"colours": [{"name": f"K{number}", "hex": "#000000"} for number in range(factions.MAX_COLOURS + 1)]},
                 {"kolory": []}):
        assert client.post("/api/colours", headers=CLIENT, json=body).status_code == 422, body
    response = client.post("/api/colours", json={"colours": []})  # bez nagłówka strony programu
    assert response.status_code == 403 and "spoza strony" in response.json()["error"]
    assert client.get("/api/colours").json() == {"colours": []}


def test_colours_need_the_key(client, store):
    store.can_write = False
    assert client.get("/api/colours").json()["locked"] == "missing"
    response = client.post("/api/colours", headers=CLIENT, json={"colours": [{"name": "A", "hex": "#000000"}]})
    assert response.status_code == 403 and response.json()["locked"] == "missing"


def test_broken_file_gives_an_empty_list(client, settings):
    path = settings.data_dir / factions.FILE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    for content in ("{nie json", "[1, 2]", '{"colours": "x"}', '{"colours": [{"name": "A", "hex": "#zzzzzz"}]}'):
        path.write_text(content, encoding="utf-8")
        assert client.get("/api/colours").json() == {"colours": []}, content


def test_disk_failure_is_reported_and_leaves_no_half_file(client, settings, monkeypatch):
    client.post("/api/colours", headers=CLIENT, json={"colours": [{"name": "Stary", "hex": "#111111"}]})

    def broken(*_):
        raise PermissionError(13, "Odmowa dostępu")

    monkeypatch.setattr(factions.os, "replace", broken)
    response = client.post("/api/colours", headers=CLIENT, json={"colours": [{"name": "Nowy", "hex": "#222222"}]})
    assert response.status_code == 400
    assert "Nie udało się zapisać kolorów frakcji" in response.json()["error"]
    path = settings.data_dir / factions.FILE_NAME
    assert not path.with_name(path.name + ".tmp").exists()
    monkeypatch.undo()
    assert client.get("/api/colours").json() == {"colours": [{"name": "Stary", "hex": "#111111"}]}
