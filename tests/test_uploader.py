"""Przepływ wysyłania i katalog."""

from dataclasses import replace

import pytest
from conftest import FakeStore, encode, make_image, make_skin

from norundria_skins.catalog import Catalog
from norundria_skins.history import read_history
from norundria_skins.uploader import UnusualSize, UploadError, Uploader


def test_new_skin(uploader, store):
    result = uploader.add(lambda: make_skin(1), name="Kowal Józek")
    assert result.skin.path.startswith("skins/npc/kowal-jozek--") and result.skin.path.endswith(".png")
    commit = "0" * 39 + "1"  # link przypięty do commita, który dodał plik (domyślny LINK_STYLE=commit)
    assert result.link == f"https://raw.githubusercontent.com/mikoslaf/Norundria_skins/{commit}/{result.skin.path}"
    assert not result.duplicate and store.commits == 1
    assert result.skin.meta["uploaded_by"] == "Tester" and result.model == "classic"
    assert read_history(uploader.settings.data_dir)[0]["link"] == result.link


def test_same_pixels_give_same_link_without_new_commit(uploader, store):
    first = uploader.add(lambda: make_skin(1), name="Pierwsza nazwa")
    second = uploader.add(lambda: encode(make_image(seed=1), "BMP"), name="Inna nazwa", folder="gracze")
    assert second.duplicate and second.link == first.link and store.commits == 1


def test_name_from_url_and_credentials_removed(uploader):
    prepared = uploader.prepare(make_skin(2), source_type="url",
                                source_url="https://user:haslo@example.com/Straz%20Miejska.png")
    assert prepared.path.startswith("skins/npc/straz-miejska--")
    assert b"haslo" not in prepared.png and prepared.source == "https://example.com/Straz%20Miejska.png"


def test_without_key_only_existing_links_work(settings, store, uploader):
    existing = uploader.add(lambda: make_skin(1))
    store.can_write = False
    assert uploader.add(lambda: make_skin(1)).link == existing.link
    with pytest.raises(UploadError, match=":klucz"):
        uploader.add(lambda: make_skin(2))
    assert store.commits == 1


def test_unusual_size_needs_consent(uploader, store):
    data = make_skin(1, width=100, height=50)
    with pytest.raises(UnusualSize):
        uploader.add(lambda: data)
    with pytest.raises(UnusualSize):
        uploader.add(lambda: data, confirm=lambda w, h: False)
    asked = []
    result = uploader.add(lambda: data, confirm=lambda w, h: asked.append((w, h)) or True)
    assert asked == [(100, 50)] and result.model == "unknown" and store.commits == 1


def test_file_added_by_someone_else_meanwhile(uploader, store):
    uploader.catalog.refresh()
    other = Uploader(uploader.settings, store, Catalog(store, uploader.settings.data_dir / "inny"))
    first = other.add(lambda: make_skin(9), name="x")
    second = uploader.upload(uploader.prepare(make_skin(9), name="x"))
    assert second.duplicate and second.link == first.link


@pytest.mark.parametrize("style,fragment", [
    ("raw", "raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/"),
    ("commit", "raw.githubusercontent.com/mikoslaf/Norundria_skins/0000000000000000000000000000000000000001/skins/"),
    ("jsdelivr", "cdn.jsdelivr.net/gh/mikoslaf/Norundria_skins@0000000000000000000000000000000000000001/skins/"),
])
def test_link_styles(settings, store, style, fragment):
    uploader = Uploader(replace(settings, link_style=style), store, Catalog(store, settings.data_dir))
    assert fragment in uploader.add(lambda: make_skin(1)).link


def test_upload_many_is_one_commit_and_deduplicates(uploader, store):
    existing = uploader.add(lambda: make_skin(1))
    items = [uploader.prepare(make_skin(seed), name=f"npc {seed}", source_type="migration")
             for seed in (1, 2, 2, 3)]
    skins = uploader.upload_many(items, "Migracja")
    assert store.commits == 2 and len(store.files) == 3
    assert set(skins) == {item.skin_id for item in items}
    assert skins[items[0].skin_id].path == existing.skin.path


def test_catalog_loads_many_skins_with_one_download(settings, store, uploader):
    items = [uploader.prepare(make_skin(seed), name=f"npc {seed}") for seed in range(25)]
    uploader.upload_many(items, "partia")
    fresh = Catalog(store, settings.data_dir / "nowy-komputer")
    fresh.refresh()
    fresh.load_details(fresh.skins())
    assert len(fresh.skins()) == 25 and all(skin.loaded and skin.width == 64 for skin in fresh.skins())
    assert store.zipballs == 1 and store.downloads == 0


def test_hidden_marker_and_manual_files(store, settings):
    store.files = {"skins/npc/a--0123456789ab.png": make_skin(1), "skins/npc/b.png": make_skin(2),
                   "skins/.hidden/0123456789ab.json": b"{}", "README.md": b"x"}
    catalog = Catalog(store, settings.data_dir)
    catalog.refresh()
    assert [skin.name for skin in catalog.skins()] == ["b"]
    assert len(catalog.skins(include_hidden=True)) == 2
    assert catalog.folders() == ["npc"]


def test_csv_formulas_are_neutralised(uploader):
    uploader.add(lambda: make_skin(1), name="=HYPERLINK(1)")
    assert read_history(uploader.settings.data_dir)[0]["nazwa"] == "'=HYPERLINK(1)"


def test_duplicate_of_fake_store_is_reported():
    store = FakeStore()
    store.create_file("skins/a.png", b"1", "m")
    with pytest.raises(Exception, match="istnieje"):
        store.create_file("skins/a.png", b"2", "m")


def test_page_link_is_accepted_only_with_a_real_skin(uploader, store, monkeypatch):
    from norundria_skins import imaging
    from norundria_skins.uploader import UploadError

    pages = {"https://imgur.com/abc": ("https://i.imgur.com/abc.png", make_skin(seed=31)),
             "https://skiny.pl/abc": ("https://skiny.pl/render.png", make_skin(seed=32, width=300, height=300))}
    monkeypatch.setattr(imaging, "fetch_image", lambda url, **_: pages[url][::-1])
    result = uploader.add_url("https://imgur.com/abc", name="Ze strony")
    assert any("użyto obrazka" in warning for warning in result.warnings)
    assert result.skin.meta["source"]["url"] == "https://i.imgur.com/abc.png"
    with pytest.raises(UploadError, match="nie jest plik skina"):
        uploader.add_url("https://skiny.pl/abc", confirm=lambda *_: True)
    assert len(store.files) == 1


def test_files_that_cannot_be_skins_are_neither_downloaded_nor_shown(store, settings):
    from norundria_skins.catalog import InvalidSkin

    store.files = {"skins/npc/ok--0123456789ab.png": make_skin(1),
                   "skins/npc/olbrzym--0123456789ac.png": b"\x89PNG" + b"\x00" * 2_000_000,  # ponad 2 MB
                   "skins/npc/bomba--0123456789ad.png": make_skin(2, width=4096, height=1)}  # wymiary ponad limit
    catalog = Catalog(store, settings.data_dir)
    catalog.refresh()
    assert sorted(skin.slug for skin in catalog.skins()) == ["bomba", "ok"]  # za dużego nawet nie ma na liście
    catalog.load_details(catalog.skins())
    bomb = catalog.find("0123456789ad")
    assert not bomb.loaded and catalog.find("0123456789ab").loaded
    with pytest.raises(InvalidSkin):
        catalog.png(bomb)
    catalog.load_details(catalog.skins())
    assert store.downloads == 2  # zły plik pobrany raz, potem już tylko odrzucany


def test_squatted_id_with_other_pixels_is_not_a_duplicate(uploader, store):
    from norundria_skins import metadata

    prepared = uploader.prepare(make_skin(1), name="prawdziwy")
    other = uploader.prepare(make_skin(2), name="inny")
    fake = metadata.encode_png(make_image(seed=99), {"id": prepared.skin_id, "sha256": prepared.digest})
    store.files[f"skins/npc/podrobka--{prepared.skin_id}.png"] = fake  # metadane przepisane z oryginału
    with pytest.raises(UploadError, match="ten sam identyfikator"):
        uploader.upload(prepared)
    skins = uploader.upload_many([prepared, other], "Migracja")
    assert set(skins) == {other.skin_id}  # NPC z podróbką migracja zostawia bez zmian
    assert store.commits == 1 and store.files[f"skins/npc/podrobka--{prepared.skin_id}.png"] == fake


def test_too_big_repository_is_loaded_file_by_file(settings, store, uploader, monkeypatch):
    from norundria_skins import catalog as catalog_module

    uploader.upload_many([uploader.prepare(make_skin(seed), name=f"npc {seed}") for seed in range(25)], "partia")
    monkeypatch.setattr(catalog_module, "_ZIPBALL_LIMIT", 1000)
    fresh = Catalog(store, settings.data_dir / "nowy-komputer")
    fresh.refresh()
    fresh.load_details(fresh.skins())
    assert all(skin.loaded for skin in fresh.skins())
    assert store.zipballs == 0 and store.downloads == 25
