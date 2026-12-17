"""Konto na tym komputerze: klucz i nick w zaszyfrowanym pliku, ekran powitalny i blokada bez klucza."""

import json
import sys

import pytest
from conftest import FakeStore, fake_seal, fake_unseal, make_skin, make_vault
from fastapi.testclient import TestClient

from norundria_skins import CODE_REPO, __version__, account, wizard
from norundria_skins.account import Account, SealError, Vault
from norundria_skins.app import LOCKS, App, KeyScope, adopt_env_account, build_app, lock_reason, save_account
from norundria_skins.catalog import Catalog
from norundria_skins.config import Settings, load_settings
from norundria_skins.github_store import GitHubError
from norundria_skins.integrity import Registry
from norundria_skins.uploader import Uploader
from norundria_skins.web.server import APP_ID, create_app, is_gated

CLIENT = {"X-Requested-With": "norundria"}
GOOD = "github_pat_" + "A1" * 20


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in ("NORUNDRIA_GITHUB_TOKEN", "NORUNDRIA_UPLOADER_NAME"):
        monkeypatch.delenv(name, raising=False)


def make_app(tmp_path, store, nick=""):
    """Program z plikiem konta (udawane szyfrowanie). Klucz bierze ze sztucznego magazynu."""
    vault = make_vault(tmp_path)
    if store.token or nick:
        vault.save(Account(store.token, nick))
    settings = Settings(base_dir=tmp_path, token=store.token, data_dir=tmp_path / "data", uploader_name=nick,
                        copy_to_clipboard=False)
    catalog = Catalog(store, settings.data_dir, Registry(settings.data_dir, settings.repo, settings.branch))
    return App(settings, store, catalog, Uploader(settings, store, catalog), vault=vault)


def client_for(app):
    return TestClient(create_app(app), base_url=f"http://localhost:{app.settings.web_port}",
                      raise_server_exceptions=False)


def checked_key(expiration="2099-12-01"):
    """Zamiast wizard.check_token: klucz „działa” na GitHubie."""
    def check(repo, branch, token, make_store=None):
        checked = FakeStore()
        checked.token, checked.token_expiration = token, expiration
        return checked
    return check


def refused(error):
    def check(*args, **kwargs):
        raise error
    return check


# ---------------------------------------------------------------- plik konta

def test_vault_roundtrip_reads_a_changed_file_only_once(tmp_path):
    path = tmp_path / "konto.bin"
    vault = Vault(path, fake_seal, fake_unseal)
    assert vault.load() == Account() and vault.stamp is None
    vault.save(Account(GOOD, "Kasia"))
    assert GOOD.encode() not in path.read_bytes() and vault.stamp is not None
    opened = []
    other = Vault(path, fake_seal, lambda data: opened.append(1) or fake_unseal(data))  # np. drugie okno programu
    assert other.load() == other.load() == Account(GOOD, "Kasia") and opened == [1]
    vault.save(Account(GOOD, "Ola"))
    assert other.load().nick == "Ola" and opened == [1, 1]
    other.clear()
    assert not path.exists() and vault.load() == Account()
    assert not list(tmp_path.glob("*.tmp"))


def test_file_from_another_computer_is_removed(tmp_path):
    path = tmp_path / "konto.bin"
    path.write_bytes(b"zaszyfrowane na innym komputerze")
    vault = Vault(path, fake_seal, fake_unseal)
    assert vault.load() == Account() and vault.removed and not path.exists()
    vault.save(Account(GOOD, "Kasia"))
    assert not vault.removed and vault.load() == Account(GOOD, "Kasia")
    path.write_bytes(fake_seal(b"[1, 2]"))  # odszyfrowany, ale to nie jest konto
    assert vault.load() == Account() and vault.removed and not path.exists()
    vault.clear()
    assert not vault.removed  # usunięty celowo: zwykłe „brak klucza”


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI jest tylko w Windows")
def test_windows_encryption(tmp_path, monkeypatch):
    path = tmp_path / "konto.bin"
    Vault(path).save(Account(GOOD, "Kasia"))
    raw = path.read_bytes()
    assert GOOD.encode() not in raw and b"Kasia" not in raw
    assert Vault(path).load() == Account(GOOD, "Kasia")

    monkeypatch.setattr(account, "_ENTROPY", b"inny program")  # plik innego programu albo innego konta
    foreign = account.seal(b'{"token": "x", "nick": "y"}')
    monkeypatch.undo()
    with pytest.raises(SealError):
        account.unseal(foreign)
    damaged = bytearray(raw)
    damaged[len(damaged) // 2] ^= 0xFF
    path.write_bytes(bytes(damaged))
    fresh = Vault(path)
    assert fresh.load() == Account() and fresh.removed and not path.exists()


def test_account_file_location(tmp_path, monkeypatch):
    monkeypatch.setattr(account.sys, "platform", "win32")
    assert account.default_path(tmp_path / "data") == tmp_path / "data" / "konto.bin"
    monkeypatch.setattr(account.sys, "platform", "linux")  # bez DPAPI: poza folderem programu
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    assert account.default_path(tmp_path / "data") == tmp_path / "cfg" / "norundria-skins" / "konto.json"


def test_key_and_nick_from_env_file_move_to_account_file(tmp_path):
    env = tmp_path / ".env"
    env.write_text(f"# opis\nGITHUB_TOKEN={GOOD}\nUPLOADER_NAME=  Kasia  \nSKIN_FOLDER=gracze\n", encoding="utf-8")
    vault = make_vault(tmp_path)
    assert adopt_env_account(load_settings(tmp_path, environ={}), vault)
    assert vault.load() == Account(GOOD, "Kasia")
    text = env.read_text(encoding="utf-8")
    assert GOOD not in text and "Kasia" not in text and "SKIN_FOLDER=gracze" in text and "# opis" in text
    assert not adopt_env_account(load_settings(tmp_path, environ={}), vault)  # drugi raz nie ma czego przenosić

    env.write_text(f"API_KEY={GOOD}\n", encoding="utf-8")  # klucz GitHuba wpisany pod starą nazwą
    assert adopt_env_account(load_settings(tmp_path, environ={}), vault)
    assert vault.load() == Account(GOOD, "Kasia") and "API_KEY=\n" in env.read_text(encoding="utf-8")
    env.write_text("API_KEY=imgbb123\n", encoding="utf-8")  # stary klucz imgbb to nie nasz klucz
    assert not adopt_env_account(load_settings(tmp_path, environ={}), vault)
    assert "API_KEY=imgbb123" in env.read_text(encoding="utf-8")

    env.write_text("UPLOADER_NAME=Ola\n", encoding="utf-8")  # zapisanego nicku wpis w .env nie zastępuje
    assert adopt_env_account(load_settings(tmp_path, environ={}), vault)
    assert vault.load() == Account(GOOD, "Kasia") and "Ola" not in env.read_text(encoding="utf-8")


def test_build_app_uses_account_file_and_environment_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(account, "default_path", lambda data_dir: data_dir / "konto.bin")
    (tmp_path / ".env").write_text(f"GITHUB_TOKEN={GOOD}\nUPLOADER_NAME=Kasia\n", encoding="utf-8")
    app = build_app(tmp_path)
    assert app.store.token == GOOD and app.uploader.settings.uploader_name == "Kasia" and lock_reason(app) == ""
    assert GOOD not in (tmp_path / ".env").read_text(encoding="utf-8")
    assert build_app(tmp_path).store.token == GOOD  # następne uruchomienie: z pliku konta

    other = "github_pat_" + "E" * 30
    monkeypatch.setenv("NORUNDRIA_GITHUB_TOKEN", other)
    monkeypatch.setenv("NORUNDRIA_UPLOADER_NAME", "Testy")
    pinned = build_app(tmp_path)
    assert pinned.store.token == other and pinned.uploader.settings.uploader_name == "Testy"
    save_account(pinned, nick="Ola")
    assert pinned.vault.load() == Account(GOOD, "Ola")  # zmienne środowiskowe nigdy nie trafiają do pliku
    assert pinned.uploader.settings.uploader_name == "Testy"


# ---------------------------------------------------------------- strona bez klucza

def test_gated_paths():
    assert all(is_gated(path) for path in ("/api/skins", "/api/skins/0123456789ab/thumb.png", "/api/tools/check",
                                           "/api/import/url", "/api/history", "/api/accounts", "/api/pingx",
                                           "/api/migrate", "/api/migrate/scan", "/api/migrate/choose", "/api/update",
                                           "/api/update/install"))
    assert not any(is_gated(path) for path in ("/", "/static/js/app.js", "/api/ping", "/api/status", "/api/account",
                                               "/api/account/forget", "/api/drafts", "/api/drafts/x1/delete"))


def test_without_key_only_the_welcome_screen_works(tmp_path):
    store = FakeStore(can_write=False)
    client = client_for(make_app(tmp_path, store))
    assert client.get("/").status_code == 200 and client.get("/static/js/setup.js").status_code == 200
    status = client.get("/api/status").json()
    assert status["locked"] == "missing" and status["message"] == LOCKS["missing"] and status["can_write"] is False
    assert "damaged" not in status and "key" not in status and status["storage"] == account.storage_note()
    for path in ("/api/skins", "/api/folders", "/api/history", "/api/skins/0123456789ab/thumb.png"):
        response = client.get(path)
        assert response.status_code == 403 and response.json() == {"error": LOCKS["missing"], "locked": "missing"}, path
        assert "default-src 'self'" in response.headers["content-security-policy"]
    response = client.post("/api/import/file", headers=CLIENT, files={"file": ("a.png", make_skin(1))})
    assert response.status_code == 403 and not store.files
    assert client.get("/api/drafts").json() == {"drafts": []}  # szkice edytora działają zawsze
    assert client.get("/api/ping").json() == {"app": APP_ID, "version": __version__, "locked": "missing"}


def test_welcome_screen_checks_and_saves_key_and_nick(tmp_path, monkeypatch):
    store = FakeStore(can_write=False)
    app = make_app(tmp_path, store)
    client = client_for(app)
    monkeypatch.setattr(wizard, "check_token", checked_key())
    response = client.post("/api/account", headers=CLIENT, json={"token": f"  {GOOD} ", "nick": " Kasia  #1 "})
    assert response.status_code == 200 and GOOD not in response.text
    assert response.json() == {"nick": "Kasia 1", "key": "OK (ważny do 2099-12-01)", "locked": "", "warnings": []}
    assert app.vault.load() == Account(GOOD, "Kasia 1") and store.token == GOOD
    status = client.get("/api/status")
    assert status.json()["locked"] == "" and status.json()["nick"] == "Kasia 1" and GOOD not in status.text
    assert client.post("/api/import/file", headers=CLIENT, files={"file": ("a.png", make_skin(1))}).status_code == 200
    [skin] = client.get("/api/skins").json()["skins"]
    assert skin["uploader"] == "Kasia 1"


def test_welcome_screen_explains_problems(tmp_path, monkeypatch):
    app = make_app(tmp_path, FakeStore(can_write=False))
    client = client_for(app)

    def send(token=GOOD, nick="Kasia", headers=CLIENT):
        response = client.post("/api/account", headers=headers, json={"token": token, "nick": nick})
        return response.status_code, response.json().get("field"), response.json()["error"]

    assert send(nick=" \"# ")[:2] == (400, "nick")
    assert send(token="abc") == (400, "token", wizard.NOT_A_TOKEN)
    assert send(token="")[:2] == (400, "token")  # bez zapisanego klucza sam nick nie wystarczy
    monkeypatch.setattr(wizard, "check_token", refused(GitHubError("Klucz jest nieprawidłowy albo wygasł.", 401)))
    assert send() == (400, "token", "Klucz jest nieprawidłowy albo wygasł.")
    monkeypatch.setattr(wizard, "check_token", refused(GitHubError(wizard.OFFLINE)))
    assert send() == (503, "token", wizard.OFFLINE)  # bez internetu nie zapisujemy klucza na ślepo
    assert send(headers={})[0] == 403  # zapytanie z innej strony niż strona programu
    assert not app.vault.path.exists() and lock_reason(app) == "missing"


def test_nick_alone_then_forgetting_the_account(tmp_path):
    app = make_app(tmp_path, FakeStore())  # klucz jest, nicku brak (np. sprzed obowiązkowego nicku)
    client = client_for(app)
    assert client.get("/api/status").json()["locked"] == "nick"
    assert client.get("/api/skins").json()["locked"] == "nick"
    response = client.post("/api/account", headers=CLIENT, json={"nick": "Ola"})
    assert response.status_code == 200 and response.json()["locked"] == ""
    assert client.post("/api/account", headers=CLIENT, json={"nick": "Ola Nowa"}).json()["nick"] == "Ola"
    assert app.vault.load() == Account("t", "Ola")  # zapisanego nicku strona nie zmienia

    assert client.post("/api/account/forget", headers=CLIENT).json() == {"locked": "missing"}
    assert not app.vault.path.exists() and client.get("/api/skins").status_code == 403
    assert client.get("/api/status").json()["nick"] == ""
    assert client.post("/api/account", headers=CLIENT, json={"nick": "Ola"}).status_code == 400


def test_rejected_key_locks_until_a_new_one_is_entered(tmp_path, monkeypatch):
    store = FakeStore()
    client = client_for(make_app(tmp_path, store, nick="Kasia"))
    assert client.get("/api/status").json()["locked"] == ""
    store.rejected_token = store.token  # GitHub odpowiedział 401, np. przy wysyłaniu
    status = client.get("/api/status").json()
    assert status["locked"] == "rejected" and status["message"] == LOCKS["rejected"] and status["nick"] == "Kasia"
    assert client.get("/api/skins").json()["locked"] == "rejected"
    monkeypatch.setattr(wizard, "check_token", checked_key())
    response = client.post("/api/account", headers=CLIENT, json={"token": "t" * 30, "nick": "Ktoś Inny"}).json()
    assert response["locked"] == "" and response["nick"] == "Kasia"  # nowy klucz, nick zostaje
    assert store.can_write and client.get("/api/skins").status_code == 200


def test_key_rejected_while_sending_shows_the_welcome_screen(tmp_path):
    class Rejecting(FakeStore):
        def create_file(self, path, content, message):
            self.rejected_token = self.token  # tak robi GitHubStore przy odpowiedzi 401
            raise GitHubError("Klucz jest nieprawidłowy albo wygasł. Poproś administratora o nowy.", 401)

    store = Rejecting()
    client = client_for(make_app(tmp_path, store, nick="Kasia"))
    response = client.post("/api/import/file", headers=CLIENT, files={"file": ("a.png", make_skin(1))})
    assert response.status_code == 403 and response.json() == {"error": LOCKS["rejected"], "locked": "rejected"}
    assert client.get("/api/status").json()["locked"] == "rejected" and not store.files


def test_key_from_another_computer_is_removed_and_explained(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "konto.bin").write_bytes(b"zaszyfrowane na innym komputerze")  # folder od kogoś innego
    status = client_for(make_app(tmp_path, FakeStore(can_write=False))).get("/api/status").json()
    assert status["locked"] == "foreign" and status["message"] == LOCKS["foreign"]
    assert not (tmp_path / "data" / "konto.bin").exists()


def test_key_typed_in_console_unlocks_the_page(tmp_path):
    app = make_app(tmp_path, FakeStore(can_write=False))
    client = client_for(app)
    assert client.get("/api/status").json()["locked"] == "missing"
    make_vault(tmp_path).save(Account(GOOD, "Kasia"))  # :klucz w konsoli, czyli inny proces
    assert client.get("/api/status").json()["locked"] == "" and app.store.token == GOOD
    make_vault(tmp_path).clear()  # klucz usunięty w innym oknie
    assert client.get("/api/skins").json()["locked"] == "missing"


def test_shortcuts_from_the_page(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr(wizard, "create_shortcuts", lambda base_dir, *args: made.append(base_dir) or [])
    monkeypatch.setattr(wizard, "desktop_shortcuts_missing", lambda: True)
    monkeypatch.setattr(wizard, "check_token", checked_key())
    client = client_for(make_app(tmp_path, FakeStore(can_write=False)))
    assert client.get("/api/status").json()["offer_shortcuts"] is True
    body = {"token": GOOD, "nick": "Kasia", "shortcuts": True}
    warnings = client.post("/api/account", headers=CLIENT, json=body).json()["warnings"]
    if sys.platform == "win32":
        assert warnings == [] and made == [tmp_path]
        assert client.post("/api/tools/shortcuts", headers=CLIENT).json() == {"created": True}
    else:
        assert warnings == ["Skróty na pulpicie są tylko w Windows."] and made == []


def test_page_never_sends_the_key_back(tmp_path):
    store = FakeStore()
    store.token = GOOD
    client = client_for(make_app(tmp_path, store, nick="Kasia"))
    for path in ("/api/status", "/api/ping"):
        assert GOOD not in client.get(path).text
    assert GOOD not in json.dumps(client.post("/api/account", headers=CLIENT, json={"nick": "Kasia"}).json())


def test_too_broad_key_works_but_is_reported(tmp_path, monkeypatch):
    """Klucz klasyczny albo z zapisem w repo kodu: program go przyjmuje, ale ostrzega od razu i na pasku stanu."""
    store = FakeStore(can_write=False)
    app = make_app(tmp_path, store)
    probed = []
    app.key_scope = KeyScope(lambda token: probed.append(token) or True)
    client = client_for(app)
    monkeypatch.setattr(wizard, "check_token", checked_key())
    classic = "ghp_" + "B" * 36
    response = client.post("/api/account", headers=CLIENT, json={"token": classic, "nick": "Kasia"})
    code_key = wizard.CODE_KEY.format(repo=CODE_REPO)
    assert response.status_code == 200 and response.json()["warnings"] == [wizard.BROAD_KEY, code_key]
    assert response.json()["locked"] == "" and app.vault.load() == Account(classic, "Kasia")  # klucz działa
    assert client.get("/api/status").json()["problems"] == [f"Klucz: {wizard.BROAD_KEY}", f"Klucz: {code_key}"]
    assert probed == [classic]  # wynik zapamiętany: pasek stanu nie pyta GitHuba drugi raz
    assert classic not in client.get("/api/status").text


def test_key_scope_is_checked_once_per_key_in_the_background(monkeypatch):
    answers = [None, True]  # najpierw GitHub nie odpowiedział, potem: zapis w repo kodu działa
    asked = []
    scope = KeyScope(lambda token: asked.append(token) or answers.pop(0))
    scope.check(GOOD).join()
    assert asked == [GOOD] and scope.warnings(GOOD) == []
    assert scope.check(GOOD) is None  # następna próba dopiero po RETRY sekundach
    monkeypatch.setattr(KeyScope, "RETRY", 0)
    scope.check(GOOD).join()
    assert scope.warnings(GOOD) == [wizard.CODE_KEY.format(repo=CODE_REPO)]
    assert scope.check(GOOD) is None and asked == [GOOD, GOOD]  # wynik jest: bez kolejnych pytań
    assert scope.check("") is None and scope.warnings("") == []
    assert KeyScope().check(GOOD) is None and KeyScope().warnings("ghp_" + "x" * 36) == []  # bez probe: wyłączone
