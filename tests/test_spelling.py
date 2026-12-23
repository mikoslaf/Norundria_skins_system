"""Korektor pisowni zakładki Pisanie: błędy i podpowiedzi, odmiana imion, własny słownik i trasy strony."""

import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from norundria_skins import account
from norundria_skins.app import App, build_app, writing_on
from norundria_skins.sessions.service import Sessions
from norundria_skins.spelling import MAX_HINTS, NAMES_AGE, Mistake, Spelling, SpellingError, SystemChecker, Unavailable, Words
from norundria_skins.web.server import create_app

HEADERS = {"X-Requested-With": "norundria"}


class FakeChecker:
    """Zamiast korektora Windows: zna tylko podane słowa i ma gotowe podpowiedzi (rozdzielone kreską)."""

    def __init__(self, known: str = "", hints: dict[str, str] | None = None):
        self.known = set(known.split())
        self.ready = hints or {}

    def mistakes(self, text):
        """Jak w Windows: „Hej,chodź” bez spacji to jeden błąd, a interpunkcja wokół słowa do niego nie należy."""
        return [(word.start(), len(word[0])) for word in re.finditer(r"[^\W\d_](?:\S*[^\W\d_])?", text)
                if word[0].casefold() not in self.known]

    def hints(self, word):
        return self.ready[word].split("|") if word in self.ready else []


def make(tmp_path, known="", hints=None, names=tuple, **options) -> Spelling:
    return Spelling(tmp_path / "data", names, lambda: FakeChecker(known, hints), **options)


def found(spelling: Spelling, chunk: str) -> list[tuple[str, list[str]]]:
    """Błędy w jednym kawałku: podkreślone litery i podpowiedzi."""
    [[*mistakes]], _ = spelling.check([chunk])
    return [(chunk[at:at + length], hints) for at, length, hints in mistakes]


# ---------------------------------------------------------------- znane słowa

@pytest.mark.parametrize("name, cases", [
    ("Baldrik", "Baldrika Baldrikowi Baldrikiem Baldriku"),
    ("Miedziobrody", "Miedziobrodego Miedziobrodemu Miedziobrodym"),
    ("Józek", "Józka Józkowi Józkiem Józku"),
    ("Paweł", "Pawła Pawłowi Pawłem Pawle"),
    ("Albert", "Alberta Albertowi Albertem Albercie"),
    ("Olga", "Olgi Oldze Olgę Olgą Olgo"),
    ("Elka", "Elki Elce Elkę Elką Elko"),
    ("Norundria", "Norundrii Norundrię Norundrią"),
    ("krasnoludzki", "krasnoludzka krasnoludzkiego krasnoludzkich krasnoludzkimi"),
    ("przeszywanica", "przeszywanicy przeszywanicę przeszywanic"),
])
def test_word_is_known_in_every_case(name, cases):
    words = Words([name])
    assert [word for word in [name, name.upper(), *cases.split()] if word not in words] == []
    assert name[:-3] not in words and f"{name}owaty" not in words


def test_names_need_a_capital_letter(tmp_path):
    spelling = make(tmp_path, names=lambda: ["Baldrik Miedziobrody", "Kowal", "mistrz gry", "Al"])
    assert [found(spelling, word) for word in ("Baldrikowi,", "Miedziobrodego", "Kowalu!")] == [[], [], []]
    assert found(spelling, "baldrika.") == [("baldrika", ["Baldrika"])]
    assert found(spelling, "Baldirk") == [("Baldirk", ["Baldrik"])]  # literówka w imieniu
    assert found(spelling, "Gry") and found(spelling, "Ala")  # małą literą to nie imię, a dwie litery to za mało


def test_sounds_and_words_from_the_game_are_not_mistakes(tmp_path):
    spelling = make(tmp_path)
    for word in ("Hmm,", "ekhem", "Nieee!", "krasnoludzkiej", "Norundrii.", "przeszywanicę"):
        assert found(spelling, word) == [], word
    assert spelling.check(["...", "😀", "hej😀"]) == ([[], [], []], True)


# ---------------------------------------------------------------- podpowiedzi

def test_same_sound_goes_before_the_order_from_windows(tmp_path):
    spelling = make(tmp_path, hints={"żeka": "żelka|deka|rzeka", "Karczmaż": "Karczma|Karczmarz"})
    assert found(spelling, "„żeka”…") == [("żeka", ["rzeka", "żelka", "deka"])]
    assert found(spelling, "Karczmaż") == [("Karczmaż", ["Karczmarz", "Karczma"])]


def test_words_written_together(tmp_path):
    spelling = make(tmp_path, "końcu wiem", {"wkońcu": "wrońcu|końcu", "niewiem": "nieciem", "nieznam": "nieznany"})
    assert found(spelling, "wkońcu") == [("wkońcu", ["w końcu", "wrońcu", "końcu"])]
    assert found(spelling, "Niewiem?") == [("Niewiem", ["Nie wiem"])]
    assert found(spelling, "nieznam") == [("nieznam", ["nieznany"])]  # „znam” korektor musi znać, żeby je rozdzielić
    assert found(spelling, "Hej,chodź...no") == [("Hej,chodź...no", ["Hej, chodź... no"])]


def test_common_mistakes_that_are_also_real_words(tmp_path):
    spelling = make(tmp_path, "musze wiec niema")
    assert found(spelling, "musze") == [("musze", ["muszę"])] and found(spelling, "Wiec,") == [("Wiec", ["Więc"])]
    assert found(spelling, "(niema") == [("niema", ["nie ma"])]
    assert found(spelling, "NIEMA") == []  # wielkimi literami ktoś krzyczy słowo, które korektor zna


def test_hints_do_not_repeat_and_there_are_few(tmp_path):
    spelling = make(tmp_path, hints={"kto": "a|b|a|c|d|e|f"})
    assert found(spelling, "kto") == [("kto", list("abcde"))] and MAX_HINTS == 5


def test_place_of_every_mistake(tmp_path):
    spelling = make(tmp_path, "witaj", {"xx": "x", "yy": "y"})
    assert spelling.check(["xx-witaj", "witaj", "(xx"])[0] == [[Mistake(0, 8, [])], [], [Mistake(1, 2, ["x"])]]


# ---------------------------------------------------------------- imiona z logów

def test_names_come_later_and_new_ones_are_noticed(tmp_path):
    now, names, asked = [100.0], [None], []

    def from_logs():
        asked.append(now[0])
        return names[0]

    spelling = make(tmp_path, names=from_logs, clock=lambda: now[0])
    assert spelling.check(["Baldrika"]) == ([[Mistake(0, 8, [])]], False)  # logi dopiero się czytają
    names[0] = {"Baldrik Miedziobrody"}
    assert spelling.check(["Baldrika", "Borysa"]) == ([[], [Mistake(0, 6, [])]], True)
    names[0] = {"Baldrik Miedziobrody", "Borys"}
    now[0] += NAMES_AGE
    assert spelling.check(["Borysa"])[0] == [[Mistake(0, 6, [])]] and len(asked) == 2  # jeszcze nie pora pytać
    now[0] += 1
    assert spelling.check(["Borysa"])[0] == [[]]
    names[0] = None  # nawet gdy nie da się ich teraz odczytać, stare zostają
    now[0] += NAMES_AGE + 1
    assert spelling.check(["Borysa", "Baldrika"]) == ([[], []], True)


# ---------------------------------------------------------------- własny słownik

def test_own_dictionary(tmp_path):
    spelling = make(tmp_path)
    assert spelling.words() == [] and found(spelling, "goblińskiego")
    assert spelling.add(" gobliński ") == ["gobliński"] and spelling.add("Rum-Bar") == ["gobliński", "Rum-Bar"]
    assert spelling.add("GOBLIŃSKI") == ["gobliński", "Rum-Bar"]  # już jest
    assert [found(spelling, word) for word in ("goblińskiego", "Goblińska", "rum-baru")] == [[], [], []]
    assert (tmp_path / "data" / "slownik.txt").read_text(encoding="utf-8") == "gobliński\nRum-Bar\n"
    assert make(tmp_path).words() == ["gobliński", "Rum-Bar"]
    assert spelling.remove("Gobliński") == ["Rum-Bar"] and spelling.remove("nie ma takiego") == ["Rum-Bar"]
    assert found(spelling, "goblińskiego") and [path.name for path in (tmp_path / "data").iterdir()] == ["slownik.txt"]


@pytest.mark.parametrize("word", ["", "dwa słowa", "Hej,chodź", "123", "/nar", "a" * 61, "wiersz\nwiersz"])
def test_only_a_single_word_can_be_added(tmp_path, word):
    with pytest.raises(SpellingError, match="pojedyncze słowo"):
        make(tmp_path).add(word)
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1250"])
def test_dictionary_corrected_in_notepad(tmp_path, encoding):
    path = tmp_path / "data" / "slownik.txt"
    path.parent.mkdir()
    path.write_bytes("gobliński\r\n\r\n  żmijowiec \r\nGobliński".encode(encoding))
    spelling = make(tmp_path)
    assert spelling.words() == ["Gobliński", "żmijowiec"] and found(spelling, "żmijowca") == []
    path.write_bytes("ważka\r\n".encode(encoding))  # zmieniony, gdy program działa
    assert found(spelling, "ważkę") == [] and found(spelling, "żmijowca")
    assert spelling.add("łątka") == ["ważka", "łątka"] and path.read_text(encoding="utf-8") == "ważka\nłątka\n"


def test_nothing_is_lost_when_the_disk_fails(tmp_path, monkeypatch):
    spelling = make(tmp_path)
    spelling.add("gobliński")

    def refuse(action):
        raise PermissionError(13, "Odmowa dostępu")

    monkeypatch.setattr(account, "retry", refuse)
    with pytest.raises(SpellingError, match=r"zapisać słownika na dysku \(Odmowa dostępu\)"):
        spelling.add("ważka")
    assert spelling.words() == ["gobliński"] and [path.name for path in (tmp_path / "data").iterdir()] == ["slownik.txt"]

    def unreadable(path):
        raise PermissionError(13, "Odmowa dostępu")

    monkeypatch.setattr(Path, "read_bytes", unreadable)
    for action in (spelling.words, lambda: spelling.add("ważka"), lambda: spelling.remove("gobliński")):
        with pytest.raises(SpellingError, match="odczytać słownika"):
            action()  # niczego nie zapisuje, bo skasowałoby to słowa, których nie widzi


# ---------------------------------------------------------------- korektor Windows

IN_THREADS = """
import sys, threading
from pathlib import Path
from norundria_skins.spelling import Spelling
spelling = Spelling(Path(sys.argv[1]), lambda: ["Baldrik"])
answers = []
for _ in range(3):  # wątek, w którym korektor powstał, kończy się przed następnym sprawdzeniem
    thread = threading.Thread(target=lambda: answers.append(spelling.check(["Idę", "z", "Baldrikiem", "nad", "żekę."])[0]))
    thread.start()
    thread.join()
found = answers[0][4][0]
print(answers[0] == answers[1] == answers[2], answers[0][:4] == [[]] * 4, (found.at, found.length), "rzekę" in found.hints)
"""


def test_windows_speller_in_many_threads_until_the_program_ends(tmp_path):
    try:
        SystemChecker()
    except Unavailable as reason:
        pytest.skip(str(reason))
    result = subprocess.run([sys.executable, "-c", IN_THREADS, str(tmp_path)], capture_output=True, text=True, timeout=60,
                            cwd=Path(__file__).parent.parent)
    assert (result.returncode, result.stdout.strip()) == (0, "True True (0, 4) True"), result.stderr


# ---------------------------------------------------------------- strona

@pytest.fixture
def app(settings, store, uploader, tmp_path):
    settings = replace(settings, repo="Wlasciciel/skiny")
    uploader.settings = replace(settings, uploader_name="wlasciciel")
    return App(settings, store, uploader.catalog, uploader,
               spelling=make(tmp_path, "witaj", {"wtaj": "witaj"}, lambda: ["Baldrik"]))


def browser(app) -> TestClient:
    return TestClient(create_app(app), base_url=f"http://localhost:{app.settings.web_port}", headers=HEADERS,
                      raise_server_exceptions=False)


def test_checking_from_the_page(app):
    web = browser(app)
    assert web.get("/api/status").json()["writing"] is True
    assert web.get("/api/writing").json() == {"spelling": True, "words": []}
    assert web.post("/api/writing/check", json={"chunks": ["Wtaj", "wtaj,", "Baldriku!"]}).json() == {
        "mistakes": [[{"at": 0, "length": 4, "hints": []}], [{"at": 0, "length": 4, "hints": ["witaj"]}], []],
        "complete": True}
    assert web.post("/api/writing/words", json={"word": "Wtaj"}).json() == {"words": ["Wtaj"]}
    assert web.post("/api/writing/check", json={"chunks": ["wtaj"]}).json()["mistakes"] == [[]]
    assert web.get("/api/writing").json()["words"] == ["Wtaj"]
    assert web.post("/api/writing/words/remove", json={"word": "Wtaj"}).json() == {"words": []}

    refused = web.post("/api/writing/words", json={"word": "dwa słowa"})
    assert refused.status_code == 400 and "pojedyncze" in refused.json()["error"]
    for body in ({}, {"chunks": [""]}, {"chunks": ["a" * 301]}, {"chunks": ["a"] * 2001}, {"chunks": "a"}):
        assert web.post("/api/writing/check", json=body).status_code == 422, body
    assert [path.name for path in app.spelling.path.parent.iterdir()] == ["slownik.txt"]  # tekst nigdzie nie zostaje


def test_only_the_owner_has_the_tab(app):
    for nick, shown in (("WLASCICIEL", True), ("", False), ("Kasia", False)):
        app.uploader.settings = replace(app.uploader.settings, uploader_name=nick)
        assert writing_on(app) is shown
    web = browser(app)
    assert web.get("/api/status").json()["writing"] is False
    for answer in (web.get("/api/writing"), web.post("/api/writing/check", json={"chunks": ["wtaj"]}),
                   web.post("/api/writing/words", json={"word": "wtaj"}),
                   web.post("/api/writing/words/remove", json={"word": "wtaj"})):
        assert answer.status_code == 404 and "Pisanie jest wyłączona" in answer.json()["error"]
    app.uploader.settings = replace(app.uploader.settings, uploader_name="wlasciciel")
    assert not writing_on(replace(app, spelling=None))
    app.store.can_write = False
    assert browser(app).get("/api/writing").status_code == 403


def test_computer_without_the_polish_speller(app, tmp_path):
    def missing():
        raise Unavailable

    app.spelling = Spelling(tmp_path / "data", checker=missing)
    web = browser(app)
    assert web.get("/api/writing").json() == {"spelling": False, "words": []}
    answer = web.post("/api/writing/check", json={"chunks": ["wtaj"]})
    assert answer.status_code == 400 and "nie ma polskiego korektora" in answer.json()["error"]


def test_program_takes_names_from_its_own_logs(tmp_path, monkeypatch):
    monkeypatch.setattr(account, "default_path", lambda data_dir: data_dir / "konto.bin")
    monkeypatch.setattr(Sessions, "character_names", lambda self: {"Baldrik"})
    spelling = build_app(tmp_path).spelling
    assert spelling.path == tmp_path / "data" / "slownik.txt" and spelling._find_names() == {"Baldrik"}
