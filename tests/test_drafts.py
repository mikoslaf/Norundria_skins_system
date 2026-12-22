"""Szkice edytora na dysku i obsługa skinów HD."""

import base64
import io
import random
from urllib.parse import urlencode

import pytest
from conftest import make_image, make_skin
from fastapi.testclient import TestClient
from PIL import Image

from norundria_skins import imaging
from norundria_skins.app import App
from norundria_skins.cli import Console
from norundria_skins.drafts import Draft, DraftError, Drafts
from norundria_skins.uploader import UploadError
from norundria_skins.web.server import create_app
from norundria_skins.web.thumbnails import SIZE, front_view

CLIENT = {"X-Requested-With": "norundria"}
ID = "a3f9c1e07b42"


def pixels(width=64, height=64, seed=0) -> bytes:
    image = make_image(width, height, seed=seed)
    image.putpixel((0, 0), (1, 2, 3, 0))  # kolor przezroczystego piksela też musi przetrwać
    return image.tobytes()


@pytest.fixture
def drafts(tmp_path):
    return Drafts(tmp_path / "data")


def test_draft_keeps_exact_pixels_and_details(drafts):
    data = pixels(256, 256)
    assert drafts.save(Draft(ID, 256, 256, data, name="Kowal Józek (kopia)", folder="npc/miasto", model="slim", at=5))
    loaded = drafts.load(ID)
    assert loaded.pixels == data and (loaded.width, loaded.height) == (256, 256)
    assert (loaded.name, loaded.folder, loaded.model, loaded.at) == ("Kowal Józek (kopia)", "npc/miasto", "slim", 5)
    with Image.open(drafts.folder / f"{ID}.png") as image:  # zwykły PNG: da się go otworzyć gdziekolwiek
        assert image.size == (256, 256)
    assert not list(drafts.folder.glob("*.tmp"))


def test_older_draft_does_not_overwrite_newer(drafts):
    drafts.save(Draft(ID, 64, 64, pixels(seed=1), at=200))
    assert drafts.save(Draft(ID, 64, 64, pixels(seed=2), at=100)) is False  # spóźnione zapytanie
    assert drafts.load(ID).pixels == pixels(seed=1)
    assert drafts.save(Draft(ID, 64, 64, pixels(seed=3), at=300))
    assert drafts.load(ID).pixels == pixels(seed=3)


def test_list_and_delete(drafts):
    assert drafts.list() == []
    drafts.save(Draft(ID, 64, 64, pixels(), name="Starszy", at=1))
    drafts.save(Draft("b" * 12, 128, 64, pixels(128, 64), name="Nowszy", at=2))
    (drafts.folder / ("c" * 12 + ".png")).write_bytes(b"uszkodzony")
    (drafts.folder / "obcy.png").write_bytes(make_skin(1))
    assert [(draft.name, draft.width, draft.pixels) for draft in drafts.list()] == [("Nowszy", 128, b""), ("Starszy", 64, b"")]
    drafts.delete(ID)
    drafts.delete(ID)  # drugi raz też bez błędu
    assert drafts.load(ID) is None and [draft.name for draft in drafts.list()] == ["Nowszy"]


@pytest.mark.parametrize("draft,message", [
    (Draft("../../etc", 64, 64, b""), "identyfikator"),
    (Draft(ID, 2048, 64, b""), "najwyżej"),
    (Draft(ID, 64, 64, b"\x00" * 10), "Niepełne"),
])
def test_bad_drafts_are_refused(drafts, draft, message):
    with pytest.raises(DraftError, match=message):
        drafts.save(draft)


def test_disk_problem_is_explained(drafts, monkeypatch):
    def broken(*_):
        raise PermissionError(13, "Odmowa dostępu")

    monkeypatch.setattr("norundria_skins.drafts.os.replace", broken)
    with pytest.raises(DraftError, match="Odmowa dostępu"):
        drafts.save(Draft(ID, 64, 64, pixels(), at=1))


# ---------------------------------------------------------------- przez stronę


@pytest.fixture
def client(settings, store, uploader):
    app = App(settings, store, uploader.catalog, uploader)
    return TestClient(create_app(app), base_url=f"http://localhost:{settings.web_port}",
                      raise_server_exceptions=False)


def post_draft(client, data, draft_id=ID, **meta):
    query = urlencode({"width": 64, "height": 64, "at": 1, **meta})
    return client.post(f"/api/drafts/{draft_id}?{query}", content=data,
                       headers={**CLIENT, "Content-Type": "application/octet-stream"})


def test_draft_api_round_trip(client, settings):
    data = pixels(1024, 1024)  # największy HD: 4 MB bez base64 mieści się w limicie zapytania
    saved = post_draft(client, data, width=1024, height=1024, at=10, name="Łucznik (kopia)", model="slim")
    assert saved.json() == {"saved": True}
    assert (settings.data_dir / "szkice" / f"{ID}.png").is_file()
    [listed] = client.get("/api/drafts").json()["drafts"]
    assert listed == {"id": ID, "width": 1024, "height": 1024, "name": "Łucznik (kopia)", "folder": "",
                      "model": "slim", "at": 10, "entity": ""}
    loaded = client.get(f"/api/drafts/{ID}").json()
    assert base64.b64decode(loaded["data"]) == data and loaded["name"] == "Łucznik (kopia)"
    assert post_draft(client, data, width=1024, height=1024, at=5).json() == {"saved": False}
    assert client.post(f"/api/drafts/{ID}/delete", headers=CLIENT, json={}).json() == {"deleted": True}
    assert client.get(f"/api/drafts/{ID}").status_code == 404
    assert client.get("/api/drafts").json() == {"drafts": []}


def test_draft_api_refuses_bad_requests(client):
    assert post_draft(client, b"\x00" * 7).status_code == 400
    assert post_draft(client, pixels(), draft_id="zly").status_code == 400
    assert client.post(f"/api/drafts/{ID}?width=64&height=64&at=1", content=pixels()).status_code == 403  # obca strona
    assert client.get("/api/drafts/zly").status_code == 400


def test_console_reminds_about_drafts(settings, store, uploader):
    said = []
    console = Console(App(settings, store, uploader.catalog, uploader), ask=lambda _: "", say=said.append)
    console.greet()
    assert not any("szkic" in line for line in said)
    Drafts(settings.data_dir).save(Draft(ID, 64, 64, pixels(), name="Kowal (kopia)", at=1))
    console.greet()
    assert any("niezapisany szkic „Kowal (kopia)”" in line and ":g" in line for line in said)


# ---------------------------------------------------------------- HD


def test_skin_too_big_for_customnpc_is_refused(uploader, store):
    generator = random.Random(4)  # szum prawie się nie kompresuje: ~4 MB
    noise = Image.frombytes("RGBA", (1024, 1024), generator.randbytes(1024 * 1024 * 4))
    buffer = io.BytesIO()
    noise.save(buffer, "PNG")
    with pytest.raises(UploadError, match="CustomNPC na serwerze nie pobierze"):
        uploader.add(buffer.getvalue)
    assert not store.files
    assert imaging.MAX_SKIN_BYTES == 2_000_000  # granica z CustomNPCs (ImageDownloadAlt), nie 2 MiB


def test_hd_skin_upload_keeps_size_and_model(uploader):
    result = uploader.add(lambda: make_skin(2, width=512, height=512, slim=True), name="Elf HD")
    assert (result.width, result.height, result.model) == (512, 512, "slim")


def test_hd_thumbnail_averages_instead_of_dropping_pixels():
    image = Image.new("RGBA", (1024, 1024))  # warstwa zewnętrzna pusta, wewnętrzna w grze i tak czarna
    for x in range(8 * 16, 16 * 16, 2):  # przód głowy w pionowe paski co 1 piksel HD
        for y in range(8 * 16, 16 * 16):
            image.putpixel((x, y), (255, 255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    thumb = Image.open(io.BytesIO(front_view(buffer.getvalue(), "classic"))).convert("RGBA")
    assert thumb.size == SIZE
    grey = thumb.getpixel((80, 40))  # środek głowy: pół na pół białe i czarne
    assert 90 < grey[0] < 165 and grey[3] == 255
