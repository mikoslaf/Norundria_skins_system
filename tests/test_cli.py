"""Konsola."""

from dataclasses import replace
from datetime import date

import pytest
from conftest import make_skin, make_vault

from norundria_skins import wizard
from norundria_skins.account import Account
from norundria_skins.app import LOCKS, App
from norundria_skins.cli import Console, key_status, parse_line

NEW_KEY = "github_pat_" + "C" * 30


@pytest.mark.parametrize("line,expected", [
    ("", ("empty", "", "")),
    (":folder npc/miasto", ("command", "folder", "npc/miasto")),
    ("exit", ("command", "koniec", "")),
    ("https://a.pl/x.png", ("url", "https://a.pl/x.png", "")),
    ("  <https://a.pl/x.png>  Kowal Józek ", ("url", "https://a.pl/x.png", "Kowal Józek")),
    ("cos tam", ("unknown", "cos", "tam")),
])
def test_parse_line(line, expected):
    assert parse_line(line) == expected


def test_parse_dragged_files(tmp_path):
    spaced = tmp_path / "mój skin.png"
    spaced.write_bytes(b"x")
    assert parse_line(f'"{spaced}" Kowal') == ("file", str(spaced), "Kowal")
    assert parse_line(str(spaced)) == ("file", str(spaced), "")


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


@pytest.fixture
def app(settings, store, uploader):
    return App(settings, store, uploader.catalog, uploader)


def run(app, *lines):
    script = Script(*lines)
    console = Console(app, ask=script.ask, say=script.say)
    console.greet()
    console.run()
    return script


def test_send_file_and_duplicate(app, store, tmp_path):
    source = tmp_path / "straz.png"
    source.write_bytes(make_skin(1))
    script = run(app, str(source), str(source), ":koniec")
    assert "√ Wysłano" in script.text and "już jest w repo" in script.text
    assert store.commits == 1 and script.text.count("https://raw.githubusercontent.com/") == 2
    assert "straz--" in next(iter(store.files))


def test_folder_command_and_errors(app, store, tmp_path):
    source = tmp_path / "a.png"
    source.write_bytes(make_skin(1))
    script = run(app, ":folder ../x", ":folder gracze", str(source), "bzdura", ":nieznane", "", ":koniec", "potem")
    assert next(iter(store.files)).startswith("skins/gracze/")
    assert "Nieprawidłowa nazwa folderu" in script.text and "To nie jest link ani plik" in script.text
    assert "Nie znam polecenia" in script.text
    assert script.answers == ["potem"]  # po :koniec nic więcej nie czytamy


@pytest.mark.parametrize("answer,uploaded", [("t", 1), ("", 0)])
def test_unusual_size_question(app, store, tmp_path, answer, uploaded):
    source = tmp_path / "duzy.png"
    source.write_bytes(make_skin(1, width=100, height=50))
    script = run(app, str(source), answer, ":koniec")
    assert "100×50" in script.text and len(store.files) == uploaded


def test_without_key_the_console_only_lets_you_enter_it(app, store, tmp_path):
    store.can_write = False
    source = tmp_path / "a.png"
    source.write_bytes(make_skin(1))
    script = run(app, str(source), ":historia", ":pomoc", ":koniec")
    assert script.text.count(f"× {LOCKS['missing']} Użyj polecenia :klucz.") == 2  # plik i :historia
    assert ":folder nazwa" in script.text and not store.files  # :pomoc działa


def test_broken_file_does_not_stop_the_program(app, tmp_path):
    source = tmp_path / "zly.png"
    source.write_bytes(b"<html></html>")
    script = run(app, str(source), ":pomoc")
    assert "stronę internetową" in script.text and ":folder nazwa" in script.text


def test_key_status(app, store):
    store.token_expiration = "2027-01-10"
    assert key_status(app, today=date(2026, 12, 13)) == "OK (ważny do 2027-01-10)"
    assert "wygasa za 5 dni" in key_status(app, today=date(2027, 1, 5))
    store.can_write = False
    assert key_status(app) == "brak"


def test_key_history_and_update_notice(app, store, tmp_path, monkeypatch):
    from norundria_skins.updates import Update

    app.vault = make_vault(tmp_path)
    app.vault.save(Account("", "Tester"))
    store.can_write = False
    monkeypatch.setattr(wizard, "ask_token", lambda *args, **kwargs: NEW_KEY)
    app.update = Update("2.0.0", "https://github.com/x/y/releases/tag/v2.0.0")
    script = Script(":klucz", ":historia")
    console = Console(app, ask=script.ask, say=script.say)
    console.greet()
    assert ":klucz" in script.text and "nowa wersja programu (2.0.0)" in script.text
    console.run()
    assert app.store.token == app.settings.token == NEW_KEY and app.vault.load() == Account(NEW_KEY, "Tester")
    assert not app.settings.env_file.exists()  # klucz nie trafia do .env
    assert "Klucz zapisany na tym komputerze" in script.text and "nie wysłano jeszcze" in script.text


def test_console_started_first_asks_for_the_key(app, store, tmp_path, monkeypatch):
    app.vault = make_vault(tmp_path)
    store.can_write = False
    app.uploader.settings = app.settings = replace(app.settings, uploader_name="")
    monkeypatch.setattr(wizard, "ask_token", lambda *args, **kwargs: NEW_KEY)
    script = Script("Kasia")
    console = Console(app, ask=script.ask, say=script.say)
    console.ensure_key()
    console.ensure_nick()
    assert LOCKS["missing"] in script.text and "√ Twój nick: Kasia" in script.text
    assert app.vault.load() == Account(NEW_KEY, "Kasia")


def test_key_question_can_wait_and_foreign_file_is_explained(app, store, tmp_path, monkeypatch):
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "konto.bin").write_bytes(b"z innego komputera")
    app.vault = make_vault(tmp_path)
    app.vault.load()
    store.can_write = False
    monkeypatch.setattr(wizard, "ask_token", lambda *args, **kwargs: None)  # sam Enter = później
    script = Script()
    console = Console(app, ask=script.ask, say=script.say, gallery_url="http://localhost:8765")
    console.ensure_key()
    console.ensure_nick()  # bez klucza o nick nie pytamy
    assert LOCKS["foreign"] in script.text and "Bez klucza program nie działa" in script.text
    assert "albo zrób to w galerii (:g)" in script.text and "Podaj swój nick" not in script.text


def test_key_saved_in_the_gallery_reaches_the_console(app, store, tmp_path):
    app.vault = make_vault(tmp_path)
    store.can_write = False
    source = tmp_path / "a.png"
    source.write_bytes(make_skin(1))
    script = Script(str(source))
    console = Console(app, ask=script.ask, say=script.say)
    console.run()
    assert LOCKS["missing"] in script.text and not store.files
    make_vault(tmp_path).save(Account(NEW_KEY, "Kasia"))  # strona galerii w innym procesie
    script = Script(str(source))
    Console(app, ask=script.ask, say=script.say).run()
    assert "√ Wysłano" in script.text and app.uploader.settings.uploader_name == "Kasia"


def test_too_broad_key_is_reported_in_the_console(app, store, tmp_path, monkeypatch):
    from norundria_skins import CODE_REPO
    from norundria_skins.app import KeyScope

    code_key = wizard.CODE_KEY.format(repo=CODE_REPO)
    store.token = "ghp_" + "D" * 36  # klucz klasyczny, w dodatku z zapisem w repo kodu
    app.key_scope = KeyScope(lambda token: True)
    script = Script()
    Console(app, ask=script.ask, say=script.say).greet()
    assert f"! Klucz: {wizard.BROAD_KEY}" in script.text and f"! Klucz: {code_key}" in script.text

    app.vault = make_vault(tmp_path)
    monkeypatch.setattr(wizard, "ask_token", lambda *args, **kwargs: NEW_KEY)
    script = Script(":klucz")
    Console(app, ask=script.ask, say=script.say).run()
    assert "Klucz zapisany" in script.text and f"! {code_key}" in script.text
    assert wizard.BROAD_KEY not in script.text  # nowy klucz jest fine-grained (github_pat_)
