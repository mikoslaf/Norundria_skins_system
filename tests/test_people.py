"""Nick osoby, która dodaje skiny, i grupy osób w galerii."""

from dataclasses import replace

import pytest
from conftest import make_skin, make_vault
from fastapi.testclient import TestClient
from test_cli import Script
from test_quick import KeyedStore

from norundria_skins import wizard
from norundria_skins.account import Account
from norundria_skins.app import LOCKS, App
from norundria_skins.catalog import Catalog, Skin
from norundria_skins.cli import Console
from norundria_skins.config import load_settings
from norundria_skins.integrity import Registry
from norundria_skins.uploader import UploadError, Uploader
from norundria_skins.web.server import create_app

CLIENT = {"X-Requested-With": "norundria"}
OWNER = "mikoslaf"  # właściciel domyślnego repo mikoslaf/Norundria_skins


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in ("NORUNDRIA_GITHUB_TOKEN", "NORUNDRIA_UPLOADER_NAME"):
        monkeypatch.delenv(name, raising=False)


def build(settings, store, nick="", vault=None):
    settings = replace(settings, uploader_name=nick)
    catalog = Catalog(store, settings.data_dir, Registry(settings.data_dir, settings.repo, settings.branch))
    return App(settings, store, catalog, Uploader(settings, store, catalog), vault=vault)


@pytest.fixture
def anonymous(settings, store):
    """Klucz jest, nicku brak (np. ustawienia sprzed obowiązkowego nicku)."""
    vault = make_vault(settings.base_dir)
    vault.save(Account(store.token, ""))
    return build(settings, store, vault=vault)


def client_for(app):
    return TestClient(create_app(app), base_url=f"http://localhost:{app.settings.web_port}",
                      raise_server_exceptions=False)


# ---------------------------------------------------------------- nick przy dodawaniu

def test_new_skins_need_a_nick_but_known_ones_do_not(anonymous, uploader, store):
    known = uploader.add(lambda: make_skin(1))
    with pytest.raises(UploadError, match="Bez nicku"):
        anonymous.uploader.add(lambda: make_skin(2))
    assert anonymous.uploader.add(lambda: make_skin(1)).link == known.link
    items = [anonymous.uploader.prepare(make_skin(seed), source_type="migration") for seed in (1, 3)]
    with pytest.raises(UploadError, match="Bez nicku"):
        anonymous.uploader.upload_many(items, "Migracja")
    assert anonymous.uploader.upload_many(items[:1], "Migracja")  # same znane: nick niepotrzebny
    assert store.commits == 1 and len(store.files) == 1


def test_nick_spaces_are_normalised(tmp_path):
    (tmp_path / ".env").write_text("UPLOADER_NAME=  Kasia   Nowak  \n", encoding="utf-8")
    assert load_settings(tmp_path, environ={}).uploader_name == "Kasia Nowak"


# ---------------------------------------------------------------- grupy

@pytest.mark.parametrize("meta,loaded,person,group", [
    ({"uploaded_by": "Kasia", "source": {"type": "file"}}, True, "Kasia", "Kasia"),
    ({"uploaded_by": "", "source": {"type": "migration"}}, True, OWNER, OWNER),  # sprzed obowiązkowego nicku
    ({"uploaded_by": "Kasia", "source": {"type": "world"}}, True, "Kasia", "Kasia (ze świata)"),
    ({"uploaded_by": "", "source": {"type": "world"}}, True, OWNER, f"{OWNER} (ze świata)"),
    ({}, True, OWNER, OWNER),  # PNG bez metadanych, wrzucony ręcznie na GitHubie
    ({"uploaded_by": "Kasia"}, False, "", ""),  # metadane jeszcze się nie wczytały
])
def test_person_and_group(meta, loaded, person, group):
    skin = Skin("skins/npc/a--0123456789ab.png", "0" * 40, "npc", "a", "0123456789ab", meta=meta, loaded=loaded)
    assert (skin.person(OWNER), skin.group(OWNER)) == (person, group)


def test_gallery_gets_person_and_group(settings, store, uploader):
    old = build(settings, store).uploader.prepare(make_skin(1), name="Stary", source_type="migration")
    store.files[old.path] = old.png  # dodany, zanim nick był obowiązkowy
    uploader.add(lambda: make_skin(2), name="Kowal")
    uploader.upload_many([uploader.prepare(make_skin(3), name="Strażnik", source_type="world")], "Migracja")
    client = client_for(App(settings, store, uploader.catalog, uploader))

    skins = {skin["name"]: skin for skin in client.get("/api/skins").json()["skins"]}
    assert {name: (skin["uploader"], skin["group"]) for name, skin in skins.items()} == {
        "Stary": (OWNER, OWNER), "Kowal": ("Tester", "Tester"), "Strażnik": ("Tester", "Tester (ze świata)")}
    assert skins["Stary"]["uploaded_by"] == ""
    details = client.get(f"/api/skins/{skins['Strażnik']['id']}").json()
    assert details["group"] == "Tester (ze świata)" and details["source"]["type"] == "world"


def test_page_without_nick_asks_for_it_and_picks_up_nick_from_console(anonymous, store):
    client = client_for(anonymous)
    status = client.get("/api/status").json()
    assert status["locked"] == "nick" and status["nick"] == "" and status["message"] == LOCKS["nick"]
    files = {"file": ("straz.png", make_skin(2))}
    refused = client.post("/api/import/file", headers=CLIENT, files=files)
    assert refused.status_code == 403 and refused.json()["locked"] == "nick" and not store.files

    make_vault(anonymous.settings.base_dir).save(Account(store.token, "Kasia"))  # nick wpisany w konsoli
    status = client.get("/api/status").json()
    assert status["locked"] == "" and status["nick"] == "Kasia" and status["problems"] == []
    assert client.post("/api/import/file", headers=CLIENT, files=files).status_code == 200
    [skin] = client.get("/api/skins").json()["skins"]
    assert skin["group"] == "Kasia"


# ---------------------------------------------------------------- konsola

def test_console_asks_for_missing_nick(anonymous):
    script = Script("", "  Kasia  ", ":pomoc", ":koniec")
    console = Console(anonymous, ask=script.ask, say=script.say)
    console.ensure_nick()
    console.greet()
    console.run()
    assert "Bez nicku nie da się dodawać skinów" in script.text and "nick: Kasia" in script.text
    assert "Wpisujesz go raz" in script.text and ":nick" not in script.text
    assert anonymous.vault.load() == Account(anonymous.store.token, "Kasia")


def test_nick_changes_once(anonymous):
    anonymous.vault.save(Account(anonymous.store.token, "Kasia"))
    script = Script(":nick", "", ":nick Ola", "n", ":nick :koniec", "", ":nick Ola", "t", ":nick Ela", ":koniec")
    Console(anonymous, ask=script.ask, say=script.say).run()
    assert script.text.count("Nick bez zmian: Kasia") == 3 and "√ Twój nick: Ola" in script.text
    assert "× Nick można zmienić tylko raz. Twój nick: Ola" in script.text
    assert anonymous.uploader.settings.uploader_name == anonymous.settings.uploader_name == "Ola"
    assert anonymous.vault.load() == Account(anonymous.store.token, "Ola", renamed=True)

    again = Script(":nick Ela", ":koniec")  # po ponownym uruchomieniu też nie
    Console(build(anonymous.settings, anonymous.store, "Ola", anonymous.vault), ask=again.ask, say=again.say).run()
    assert "tylko raz" in again.text and anonymous.vault.load().nick == "Ola"
    client = client_for(anonymous)
    assert client.post("/api/account", headers=CLIENT, json={"nick": "Ela"}).json()["nick"] == "Ola"
    assert anonymous.vault.load() == Account(anonymous.store.token, "Ola", renamed=True)


def test_console_without_nick_does_not_send(anonymous, store, tmp_path):
    source = tmp_path / "a.png"
    source.write_bytes(make_skin(1))
    script = Script(":migruj", str(source), ":koniec", ":nick :koniec", ":koniec")
    console = Console(anonymous, ask=script.ask, say=script.say)
    console.greet()
    console.run()
    assert "nick: brak" in script.text and f"! {LOCKS['nick']} Naciśnij Enter, a program o niego zapyta." in script.text
    assert f"× {LOCKS['nick']} Naciśnij Enter" in script.text  # polecenie przy braku nicku: tylko podpowiedź
    assert not store.files and anonymous.vault.load().nick == ""  # polecenie zamiast nicku to nie nick


def test_console_asks_for_nick_and_then_sends(anonymous, store, tmp_path):
    source = tmp_path / "a.png"
    source.write_bytes(make_skin(1))
    script = Script(str(source), "Kasia", ":koniec")
    Console(anonymous, ask=script.ask, say=script.say).run()
    assert anonymous.vault.load().nick == "Kasia" and len(store.files) == 1


def test_nick_is_not_asked_without_key(settings, store):
    store.can_write = False
    app = build(settings, store)
    script = Script()
    console = Console(app, ask=script.ask, say=script.say)
    console.ensure_nick()
    console.greet()
    assert "Podaj swój nick" not in script.text and ":klucz" in script.text


def test_key_command_asks_for_nick(settings, monkeypatch):
    monkeypatch.setattr(wizard, "ask_token", lambda *args, **kwargs: "github_pat_" + "C" * 30)
    app = build(replace(settings, token=""), KeyedStore(), vault=make_vault(settings.base_dir))
    script = Script(":klucz", "Kasia", ":koniec")
    Console(app, ask=script.ask, say=script.say).run()
    assert app.store.can_write and app.uploader.settings.uploader_name == "Kasia"
    assert "√ Twój nick: Kasia" in script.text
    assert app.vault.load() == Account(app.store.token, "Kasia")
    assert not app.settings.env_file.exists()  # ani klucz, ani nick nie trafiają do .env
