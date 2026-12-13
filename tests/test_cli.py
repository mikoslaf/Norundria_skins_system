"""Konsola."""

from datetime import date

import pytest
from conftest import make_skin

from norundria_skins.app import App
from norundria_skins.cli import Console, key_status, parse_line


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


def test_read_only_mode(app, store, tmp_path):
    store.can_write = False
    source = tmp_path / "a.png"
    source.write_bytes(make_skin(1))
    script = run(app, str(source))
    assert "GITHUB_TOKEN" in script.text and not store.files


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
    assert "tylko podgląd" in key_status(app)


def test_key_history_and_update_notice(app, store, tmp_path, monkeypatch):
    from norundria_skins import wizard
    from norundria_skins.updates import Update

    store.can_write = False
    app.store.token = ""
    monkeypatch.setattr(wizard, "ask_token", lambda *args, **kwargs: "github_pat_" + "C" * 30)
    app.update = Update("2.0.0", "https://github.com/x/y/releases/tag/v2.0.0")
    script = Script(":klucz", ":historia")
    console = Console(app, ask=script.ask, say=script.say)
    console.greet()
    assert ":klucz" in script.text and "nowa wersja programu (2.0.0)" in script.text
    console.run()
    assert app.store.token == "github_pat_" + "C" * 30 and app.settings.token == app.store.token
    assert f"GITHUB_TOKEN={app.store.token}" in app.settings.env_file.read_text(encoding="utf-8")
    assert "nie wysłano jeszcze" in script.text
