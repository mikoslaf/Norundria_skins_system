"""Pierwsze uruchomienie, klucz, kolory i sprawdzanie nowej wersji."""

import pytest
import requests

from norundria_skins import terminal, updates, wizard
from norundria_skins.config import load_settings
from norundria_skins.github_store import GitHubError

GOOD = "github_pat_" + "A1" * 20
CODE_ACCESS = wizard.code_access  # prawdziwa funkcja: conftest w każdym teście podmienia ją na atrapę


class Script:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.output = []

    def ask(self, prompt):
        self.output.append(prompt)
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)

    def say(self, text):
        self.output.append(text)

    @property
    def text(self):
        return "\n".join(self.output)


def fake_store(outcomes):
    """Udawany GitHub: kolejne wyniki sprawdzania klucza (None = działa)."""
    class Store:
        def __init__(self, repo, branch, token):
            self.token = token
            self.token_expiration = "2027-12-01"

        def check_write(self):
            outcome = outcomes.pop(0)
            if outcome:
                raise outcome
    return Store


def test_set_env_value_keeps_everything_else(tmp_path):
    env = tmp_path / ".env"
    env.write_bytes("# Opis z polskimi znakami: żółć\r\nGITHUB_TOKEN=\r\nSKIN_FOLDER=npc\r\n".encode("utf-8"))
    wizard.set_env_value(env, "GITHUB_TOKEN", GOOD)
    wizard.set_env_value(env, "UPLOADER_NAME", "Józef Kowal")
    text = env.read_bytes().decode("utf-8")
    assert text == f"# Opis z polskimi znakami: żółć\r\nGITHUB_TOKEN={GOOD}\r\nSKIN_FOLDER=npc\r\nUPLOADER_NAME=\"Józef Kowal\"\r\n"
    settings = load_settings(tmp_path, environ={})
    assert settings.token == GOOD and settings.uploader_name == "Józef Kowal"


def test_set_env_value_ignores_comments_and_old_ansi_files(tmp_path):
    env = tmp_path / ".env"
    env.write_bytes("# GITHUB_TOKEN=przykład\nUPLOADER_NAME=Łucja\n".encode("cp1250"))
    wizard.set_env_value(env, "GITHUB_TOKEN", GOOD)
    assert env.read_text(encoding="utf-8") == f"# GITHUB_TOKEN=przykład\nUPLOADER_NAME=Łucja\nGITHUB_TOKEN={GOOD}\n"


@pytest.mark.parametrize("raw", [f"  {GOOD}  ", f'"{GOOD}"', f"GITHUB_TOKEN={GOOD}", f"Bearer {GOOD}"])
def test_clean_token(raw):
    assert wizard.clean_token(raw) == GOOD


def test_ask_token_retries_until_the_key_works():
    script = Script("nie-klucz", "github_pat_" + "B" * 30, GOOD)
    bad = GitHubError("Klucz jest nieprawidłowy albo wygasł. Poproś administratora o nowy.", 401)
    token = wizard.ask_token("a/b", "main", script.ask, script.say, fake_store([bad, None]))
    assert token == GOOD
    assert "To nie wygląda na klucz" in script.text and "nieprawidłowy" in script.text
    assert "√ Klucz działa i pozwala dodawać skiny (ważny do 2027-12-01)" in script.text


def test_ask_token_without_internet_asks_again_and_enter_waits():
    offline = GitHubError("Brak połączenia z GitHubem. Sprawdź internet.")  # status None: brak odpowiedzi
    script = Script(GOOD, GOOD)
    assert wizard.ask_token("a/b", "main", *_io(script), fake_store([offline, None])) == GOOD
    assert script.text.count("Sprawdzam klucz") == 2 and wizard.OFFLINE in script.text
    assert wizard.ask_token("a/b", "main", *_io(Script("")), fake_store([])) is None


def test_check_token_explains_offline_and_keeps_github_errors():
    with pytest.raises(GitHubError) as offline:
        wizard.check_token("a/b", "main", GOOD, fake_store([GitHubError("ConnectionError")]))
    assert str(offline.value) == wizard.OFFLINE and offline.value.status is None
    rejected = GitHubError("Klucz jest nieprawidłowy albo wygasł.", 401)
    with pytest.raises(GitHubError) as error:
        wizard.check_token("a/b", "main", GOOD, fake_store([rejected]))
    assert error.value is rejected
    assert wizard.check_token("a/b", "main", GOOD, fake_store([None])).token_expiration == "2027-12-01"


def _io(script):
    return script.ask, script.say


def test_ask_nick_until_given():
    script = Script("", " \"#", "  Kasia  #1 ")
    assert wizard.ask_nick(*_io(script)) == "Kasia 1"
    assert script.text.count("Bez nicku nie da się dodawać skinów") == 2
    assert wizard.ask_nick(*_io(Script("")), current="Ola") == "Ola"


def test_create_env_only_the_first_time(tmp_path):
    (tmp_path / ".env.example").write_text("SKIN_FOLDER=gracze\n", encoding="utf-8")
    assert wizard.create_env(tmp_path) is True
    (tmp_path / ".env").write_text("SKIN_FOLDER=moje\n", encoding="utf-8")
    assert wizard.create_env(tmp_path) is False
    assert load_settings(tmp_path, environ={}).skin_folder == "moje"  # istniejące ustawienia zostają
    bare = tmp_path / "bez-wzoru"
    bare.mkdir()
    assert wizard.create_env(bare) and load_settings(bare, environ={}).token == ""


def test_offer_shortcuts(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr(wizard, "create_shortcuts", lambda base, folder=None: made.append(base) or [])
    monkeypatch.setattr(wizard.sys, "platform", "win32")
    script = Script("", "n")
    wizard.offer_shortcuts(tmp_path, *_io(script))
    wizard.offer_shortcuts(tmp_path, *_io(script))
    assert made == [tmp_path] and "Skróty są na pulpicie" in script.text and SHORTCUT_NAMES_TEXT in script.text
    monkeypatch.setattr(wizard.sys, "platform", "linux")
    wizard.offer_shortcuts(tmp_path, *_io(Script()))  # poza Windows nie pyta
    assert made == [tmp_path]


SHORTCUT_NAMES_TEXT = "„Norundria Skins” (galeria) i „Norundria konsola”"


def test_colorize():
    assert terminal.colorize("  √ Gotowe") == "\033[92m  √ Gotowe\033[0m"
    assert terminal.colorize("  × Błąd\n  https://a.pl") == "\033[91m  × Błąd\033[0m\n\033[96m  https://a.pl\033[0m"
    assert terminal.colorize("  !ważne") == "  !ważne"


@pytest.mark.parametrize("tag,current,expected", [
    ("v1.1.0", "1.0.0", True), ("1.0.1", "1.0.0", True), ("v1.0", "1.0.0", False),
    ("v0.9.9", "1.0.0", False), ("v2.0.0-beta", "1.0.0", False), ("", "1.0.0", False),
])
def test_newer(tag, current, expected):
    assert updates.newer(tag, current) is expected


def test_check_updates(monkeypatch):
    class Response:
        status_code = 200

        def __init__(self, data):
            self.data = data

        def json(self):
            return self.data

    page = f"https://github.com/{updates.CODE_REPO}/releases/tag/v9.0.0"
    bot = {"login": updates.RELEASE_BOT}
    monkeypatch.setattr(requests, "get", lambda *a, **k: Response({"tag_name": "v9.0.0", "html_url": page,
                                                                    "author": bot}))
    assert updates.check() == updates.Update("9.0.0", page)
    monkeypatch.setattr(requests, "get", lambda *a, **k: Response({"tag_name": "v9.0.0", "html_url": "https://zla.pl",
                                                                    "author": bot}))
    assert updates.check() is None

    def offline(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "get", offline)
    assert updates.check() is None


def code_repo(outcome):
    """Udawany GitHub dla repo kodu: wynik próbnego zapisu (None = zapis działa) i repozytoria, o które pytano."""
    asked = []

    class Store:
        def __init__(self, repo, branch, token):
            asked.append(repo)

        def check_write(self):
            if outcome:
                raise outcome
    return Store, asked


def test_key_that_can_change_the_program_is_noticed():
    store, asked = code_repo(None)
    assert CODE_ACCESS(GOOD, store) is True and asked == [updates.CODE_REPO]
    assert CODE_ACCESS(GOOD, code_repo(GitHubError("Klucz nie pozwala na zapis", 403))[0]) is False
    assert CODE_ACCESS(GOOD, code_repo(GitHubError("Nie znaleziono repozytorium", 404))[0]) is False
    assert CODE_ACCESS(GOOD, code_repo(GitHubError("Brak połączenia z GitHubem."))[0]) is None  # nie wiadomo
    assert CODE_ACCESS(GOOD, code_repo(GitHubError("GitHub zwrócił błąd 502", 502))[0]) is None

    code_key = wizard.CODE_KEY.format(repo=updates.CODE_REPO)
    assert wizard.key_warnings(GOOD, False) == [] and wizard.key_warnings(GOOD, None) == []
    assert wizard.key_warnings(GOOD, True) == [code_key]
    assert wizard.key_warnings("ghp_" + "x" * 36, None) == [wizard.BROAD_KEY]  # klucz klasyczny: na wszystkie repo
    assert wizard.key_warnings("gho_" + "x" * 36, True) == [wizard.BROAD_KEY, code_key]
    assert wizard.key_warnings("", True) == []
