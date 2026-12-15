"""Pierwsze uruchomienie, klucz, kolory i sprawdzanie nowej wersji."""

import pytest
import requests

from norundria_skins import terminal, updates, wizard
from norundria_skins.config import load_settings
from norundria_skins.github_store import GitHubError

GOOD = "github_pat_" + "A1" * 20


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


def test_ask_token_without_internet_saves_anyway_and_enter_skips():
    offline = GitHubError("Brak połączenia z GitHubem. Sprawdź internet.")
    assert wizard.ask_token("a/b", "main", *_io(Script(GOOD)), fake_store([offline])) == GOOD
    assert wizard.ask_token("a/b", "main", *_io(Script("")), fake_store([])) is None


def _io(script):
    return script.ask, script.say


def test_first_run_writes_answers(tmp_path, monkeypatch):
    (tmp_path / ".env.example").write_text("GITHUB_TOKEN=\nUPLOADER_NAME=\nSKIN_FOLDER=npc\n", encoding="utf-8")
    monkeypatch.setattr(wizard, "GitHubStore", fake_store([None]))
    made = []
    monkeypatch.setattr(wizard, "create_shortcuts", lambda base, folder=None: made.append(base) or [])
    monkeypatch.setattr(wizard.sys, "platform", "win32")
    script = Script(GOOD, "Kasia #1", "")
    wizard.first_run(tmp_path, script.ask, script.say)
    settings = load_settings(tmp_path, environ={})
    assert settings.token == GOOD and settings.uploader_name == "Kasia 1" and made == [tmp_path]
    assert "Skróty są na pulpicie" in script.text


def test_first_run_with_key_needs_a_nick(tmp_path, monkeypatch):
    (tmp_path / ".env.example").write_text("GITHUB_TOKEN=\nUPLOADER_NAME=\n", encoding="utf-8")
    monkeypatch.setattr(wizard, "GitHubStore", fake_store([None]))
    monkeypatch.setattr(wizard.sys, "platform", "linux")
    script = Script(GOOD, "", " \"#", "Kasia")
    wizard.first_run(tmp_path, script.ask, script.say)
    assert load_settings(tmp_path, environ={}).uploader_name == "Kasia"
    assert script.text.count("Bez nicku nie da się dodawać skinów") == 2


def test_first_run_can_be_skipped(tmp_path, monkeypatch):
    (tmp_path / ".env.example").write_text("GITHUB_TOKEN=\n", encoding="utf-8")
    monkeypatch.setattr(wizard.sys, "platform", "linux")
    script = Script("", "")
    wizard.first_run(tmp_path, *_io(script))
    assert load_settings(tmp_path, environ={}).token == ""
    assert "nick nie jest potrzebny" in script.text and script.answers == [""]  # bez klucza nie pytamy o nick
    wizard.first_run(tmp_path / "..", *_io(Script()))  # okno zamknięte w trakcie (EOF) też nie szkodzi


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
    monkeypatch.setattr(requests, "get", lambda *a, **k: Response({"tag_name": "v9.0.0", "html_url": page}))
    assert updates.check() == updates.Update("9.0.0", page)
    monkeypatch.setattr(requests, "get", lambda *a, **k: Response({"tag_name": "v9.0.0", "html_url": "https://zla.pl"}))
    assert updates.check() is None

    def offline(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "get", offline)
    assert updates.check() is None
