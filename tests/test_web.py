"""Serwer strony."""

import base64
import io
import threading
import time

import pytest
from conftest import make_image, make_skin
from fastapi.testclient import TestClient
from PIL import Image

from norundria_skins import history, imaging
from norundria_skins.app import App
from norundria_skins.web import migration, server
from norundria_skins.web.server import create_app
from norundria_skins.web.thumbnails import front_view

CLIENT = {"X-Requested-With": "norundria"}


@pytest.fixture
def client(settings, store, uploader):
    app = App(settings, store, uploader.catalog, uploader)
    return TestClient(create_app(app), base_url=f"http://localhost:{settings.web_port}",
                      raise_server_exceptions=False)


@pytest.fixture
def one_skin(uploader):
    return uploader.add(lambda: make_skin(1), name="Kowal Józek").skin


def test_pages_and_assets(client):
    assert "Norundria Skins" in client.get("/").text
    for path in ("/static/app.css", "/static/js/app.js", "/static/vendor/skinview3d.bundle.js"):
        assert client.get(path).status_code == 200, path
    response = client.get("/api/status")
    assert response.json()["can_write"] is True and response.json()["problems"] == []
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_listing_and_files(client, one_skin):
    [skin] = client.get("/api/skins").json()["skins"]
    assert skin["name"] == "Kowal Józek" and skin["link"].endswith(f"--{one_skin.id}.png")
    base = f"/api/skins/{one_skin.id}"
    assert client.get(f"{base}/texture.png").content[:4] == b"\x89PNG"
    thumb = Image.open(io.BytesIO(client.get(f"{base}/thumb.png").content))
    assert thumb.size == (160, 320)
    pixels = client.get(f"{base}/pixels").json()
    assert base64.b64decode(pixels["data"]) == make_image(seed=1).tobytes()
    details = client.get(base).json()
    assert details["page"].startswith("https://github.com/") and details["source"]["type"] == "file"
    assert "0000000000000001" in client.get(f"{base}/link?style=commit").json()["link"]
    assert client.get(f"{base}/link").json()["link"] == details["link"]  # bez stylu: jak w ustawieniach (commit)
    assert "/main/skins/" in client.get(f"{base}/link?style=raw").json()["link"]
    assert client.get(f"{base}/link?style=zly").status_code == 400
    assert client.get("/api/skins/000000000000").status_code == 404
    assert client.get("/api/folders").json() == {"default": "npc", "folders": ["npc"]}
    assert client.get("/api/history").json()["rows"][0]["nazwa"] == "Kowal Józek"


def test_history_comes_in_pages_of_50(client, settings):
    for number in range(1, 121):
        history.record(settings.data_dir, f"https://example.com/{number}.png",
                       f"https://raw.example/{number}.png", "npc", f"Skin {number}")
    first = client.get("/api/history").json()
    assert (first["page"], first["pages"], first["total"], first["per_page"]) == (1, 3, 120, 50)
    assert len(first["rows"]) == 50 and [row["nazwa"] for row in first["rows"][:2]] == ["Skin 120", "Skin 119"]
    second = client.get("/api/history?page=2").json()
    assert [second["rows"][0]["nazwa"], second["rows"][-1]["nazwa"]] == ["Skin 70", "Skin 21"]
    last = client.get("/api/history?page=3").json()
    assert len(last["rows"]) == 20 and last["rows"][-1]["nazwa"] == "Skin 1"
    assert client.get("/api/history?page=99").json()["page"] == 3  # np. zapamiętany numer: najbliższa strona
    assert client.get("/api/history?page=0").json()["page"] == 1
    assert client.get("/api/history?page=x").status_code == 422


def test_empty_history_has_one_page(client):
    assert client.get("/api/history").json() == {"rows": [], "page": 1, "pages": 1, "total": 0, "per_page": 50}


@pytest.mark.parametrize("headers,status", [
    ({"Host": "zla-strona.example"}, 403),
    ({"Host": "localhost:9999"}, 403),
])
def test_foreign_host_is_rejected(client, headers, status):
    assert client.get("/api/status", headers=headers).status_code == status


def test_requests_from_other_sites_are_rejected(client, store):
    body = {"url": "https://example.com/a.png"}
    assert client.post("/api/import/url", json=body).status_code == 403
    assert client.post("/api/import/url", json=body,
                       headers={**CLIENT, "Origin": "https://zla-strona.example"}).status_code == 403
    for method in ("delete", "put", "patch", "options"):
        assert getattr(client, method)("/api/skins").status_code == 405
    assert not store.files


def test_import_file_and_url(client, store, monkeypatch):
    monkeypatch.setattr(imaging, "fetch_url", lambda url, **_: make_skin(3))
    monkeypatch.setattr(imaging, "fetch_image", lambda url, **_: (make_skin(3), url))
    sent = client.post("/api/import/file", headers=CLIENT, files={"file": ("straz.png", make_skin(2))},
                       data={"folder": "gracze", "allow_unusual": "false"}).json()
    assert sent["folder"] == "gracze" and sent["name"] == "straz" and not sent["duplicate"]
    by_url = client.post("/api/import/url", headers=CLIENT, json={"url": "https://a.pl/x.png", "name": "X"}).json()
    assert by_url["link"].endswith(".png") and len(store.files) == 2
    preview = client.post("/api/preview", headers=CLIENT, json={"url": "https://a.pl/x.png"}).json()
    assert preview["width"] == 64 and preview["data"].startswith("data:image/png;base64,")


def test_unusual_size_is_a_question(client, store):
    files = {"file": ("duzy.png", make_skin(1, width=100, height=50))}
    first = client.post("/api/import/file", headers=CLIENT, files=files)
    assert first.status_code == 409 and first.json()["unusual"] == [100, 50] and not store.files
    again = client.post("/api/import/file", headers=CLIENT, files=files, data={"allow_unusual": "true"})
    assert again.status_code == 200 and len(store.files) == 1


def test_bad_inputs(client, store):
    response = client.post("/api/import/file", headers=CLIENT, files={"file": ("a.png", b"<html>")})
    assert response.status_code == 400 and "stronę" in response.json()["error"]
    response = client.post("/api/import/url", headers=CLIENT, json={"url": "http://127.0.0.1/x.png"})
    assert response.status_code == 400 and "lokalnej" in response.json()["error"]
    store.can_write = False
    response = client.post("/api/import/file", headers=CLIENT, files={"file": ("a.png", make_skin(5))})
    assert response.status_code == 403 and response.json()["locked"] == "missing" and not store.files


def pixel_body(image, **extra):
    return {"width": image.width, "height": image.height, "data": base64.b64encode(image.tobytes()).decode(), **extra}


def test_editor_save_keeps_exact_pixels(client, store, one_skin):
    image = make_image(seed=1)
    unchanged = client.post("/api/import/pixels", headers=CLIENT, json=pixel_body(image, name="Kopia")).json()
    assert unchanged["duplicate"] and unchanged["id"] == one_skin.id
    image.putpixel((10, 10), (1, 2, 3, 0))  # kolor przezroczystego piksela też musi przetrwać
    saved = client.post("/api/import/pixels", headers=CLIENT,
                        json=pixel_body(image, name="Kowal Zielony", parent=one_skin.id)).json()
    assert not saved["duplicate"]
    assert base64.b64decode(client.get(f"/api/skins/{saved['id']}/pixels").json()["data"]) == image.tobytes()
    assert client.get(f"/api/skins/{saved['id']}").json()["source"] == {
        "type": "editor", "url": None, "parent": one_skin.id}


def test_editor_save_validation(client):
    image = make_image()
    assert client.post("/api/import/pixels", headers=CLIENT, json=pixel_body(image, name=" ")).status_code == 400
    broken = {**pixel_body(image, name="x"), "height": 32}
    assert client.post("/api/import/pixels", headers=CLIENT, json=broken).status_code == 400


@pytest.mark.parametrize("size", [(64, 64), (64, 32), (128, 128), (100, 40)])
def test_thumbnails_for_all_formats(size):
    image = Image.open(io.BytesIO(front_view(make_skin(1, width=size[0], height=size[1]), "classic")))
    assert image.width <= 160 and image.height <= 320


def test_thumbnail_refuses_huge_image_before_decoding():
    with pytest.raises(imaging.ImageError, match="za duży"):
        front_view(make_skin(1, width=4096, height=1), "classic")


def test_tools_check_restore_backup_and_hide(client, store, one_skin):
    skin_id = client.get("/api/skins").json()["skins"][0]["id"]
    assert client.post("/api/tools/check", headers=CLIENT, json={}).json()["missing"] == []
    assert client.get("/api/status").json()["damaged"] == 0
    saved = client.post("/api/tools/backup", headers=CLIENT, json={}).json()
    assert saved["skins"] == 1 and saved["file"].endswith(".zip")
    assert client.post(f"/api/skins/{skin_id}/hide", headers=CLIENT, json={}).json() == {"hidden": True}
    assert client.get("/api/skins").json()["skins"] == []
    assert client.get("/api/skins?hidden=1").json()["skins"][0]["hidden"] is True
    assert client.post("/api/tools/restore", json={}).status_code == 403  # bez nagłówka strony


def quit_client(settings, store, uploader, monkeypatch, hook=None):
    monkeypatch.setattr(server, "QUIT_DELAY", 0)
    app = App(settings, store, uploader.catalog, uploader, quit=hook)
    return TestClient(create_app(app), base_url=f"http://localhost:{settings.web_port}",
                      raise_server_exceptions=False)


def wait_for(condition, seconds=3.0):
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


def test_quit_button_closes_the_whole_program(settings, store, uploader, monkeypatch):
    calls = []
    closed = threading.Event()
    client = quit_client(settings, store, uploader, monkeypatch, lambda: (calls.append(1), closed.set()))
    assert client.get("/api/status").json()["can_quit"] is True
    assert client.post("/api/quit").status_code == 403  # bez nagłówka strony
    assert client.post("/api/quit", headers=CLIENT).json() == {"ok": True}
    assert closed.wait(3) and calls == [1]
    assert client.post("/api/quit", headers=CLIENT).json() == {"ok": True}  # drugi klik niczego nie powtarza
    time.sleep(0.05)
    assert calls == [1]
    response = client.post("/api/migrate/scan", headers=CLIENT, json={"folder": str(settings.base_dir / "brak")})
    assert response.status_code == 409 and response.json()["error"] == server.QUITTING  # nic nowego nie rusza


def test_quit_works_on_the_welcome_screen(settings, store, uploader, monkeypatch):
    closed = threading.Event()
    store.can_write = False  # bez klucza: ekran powitalny
    client = quit_client(settings, store, uploader, monkeypatch, closed.set)
    status = client.get("/api/status").json()
    assert status["locked"] == "missing" and status["can_quit"] is True
    assert client.post("/api/quit", headers=CLIENT).json() == {"ok": True} and closed.wait(3)


def test_quit_waits_for_migration_and_needs_a_hook(settings, store, uploader, monkeypatch):
    client = quit_client(settings, store, uploader, monkeypatch)
    assert client.get("/api/status").json()["can_quit"] is False
    assert client.post("/api/quit", headers=CLIENT).status_code == 409
    calls = []
    client = quit_client(settings, store, uploader, monkeypatch, lambda: calls.append(1))
    monkeypatch.setattr(migration.Migrations, "running", property(lambda self: True))
    response = client.post("/api/quit", headers=CLIENT)
    assert response.status_code == 409 and response.json()["error"] == server.QUIT_BUSY["migration"]
    time.sleep(0.05)
    assert calls == []


def test_failed_quit_keeps_the_program_usable(settings, store, uploader, monkeypatch):
    def broken():
        raise OSError("ikonka nie odpowiada")

    client = quit_client(settings, store, uploader, monkeypatch, broken)
    assert client.post("/api/quit", headers=CLIENT).json() == {"ok": True}
    errors = settings.data_dir / "errors.log"
    assert wait_for(lambda: errors.is_file() and "ikonka nie odpowiada" in errors.read_text(encoding="utf-8"))
    assert wait_for(lambda: client.post("/api/migrate/scan", headers=CLIENT,
                                        json={"folder": str(settings.base_dir / "brak")}).json().get("error") != server.QUITTING)

