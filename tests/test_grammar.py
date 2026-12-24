"""Podpowiedzi do całych zdań w zakładce Pisanie: słownik form, przecinki, złe formy słów i trasa strony."""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import count
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from norundria_skins.app import App
from norundria_skins.grammar import COMMA, END, OTHER, Grammar, split
from norundria_skins.grammar.lexicon import Lexicon
from norundria_skins.web.server import create_app

MARK = re.compile(r"\[(,|[^|\]]+\|[^\]]+)\]")


@pytest.fixture(scope="module")
def lexicon() -> Lexicon:
    return Lexicon.load()


@pytest.fixture(scope="module")
def grammar() -> Grammar:
    return Grammar()


def hints(grammar: Grammar, text: str) -> list[tuple[str, str]]:
    """Podkreślone słowa i pierwsze podpowiedzi. Zdania dzieli tak jak strona: od znaku do znaku."""
    return [(line[hint.at:hint.at + hint.length], hint.hints[0])
            for line in re.findall(r"[^\s.?!…*][^.?!…*]*", text) for hint in grammar.check(line)]


# ---------------------------------------------------------------- słownik form

@pytest.mark.parametrize("word, base, tag", [
    ("rusza", "ruszać", "verb:fin:sg:ter"), ("ruszą", "ruszyć", "verb:fin:pl:ter"), ("kowalowi", "kowal", "subst:sg:dat"),
    ("ze", "z", "prep:"), ("krasnoludy", "krasnolud", "depr:pl:nom"), ("ździebełko", "ździebełko", "subst:sg"),
])
def test_dictionary_knows_what_a_word_is(lexicon, word, base, tag):
    assert any(found == base and label.startswith(tag) for found, label in lexicon.senses(word)), lexicon.senses(word)


def test_dictionary_on_odd_words(lexicon):
    assert [lexicon.senses(word) for word in ("grumboldzik", "", "x;y", "日本", "kow")] == [[]] * 5
    assert lexicon.senses("ladaco")  # opis tego słowa jest dłuższy niż limit rekurencji Pythona
    assert lexicon.word("warszawa").known  # nazwa własna wpisana małą literą


def test_what_is_worth_comparing(lexicon):
    assert lexicon.lookalikes("ruszą") == ["rusza"] and lexicon.lookalikes("rusza") == ["ruszą"]
    assert lexicon.inflections("pije") == ["piją"] and lexicon.lookalikes("pije") == ["piję"]  # czasu nie zmienia
    assert set(lexicon.inflections("kopalnia")) == {"kopalni", "kopalnię"}  # „kopalnią” jest już wśród podobnych
    assert lexicon.inflections("może") == []  # „może” to też „być może”
    assert lexicon.inflections("ostrzy") == []  # ostrzy nóż, ale też ostrzy zawodnicy
    assert lexicon.inflections("boi") == ["boją"] and lexicon.live("boi")[0][0] == "bać"  # a nie „boja” na wodzie
    assert lexicon.lookalikes("kowal") == [] and lexicon.inflections("grumbold") == []


def test_only_names_keep_the_capital_letter(lexicon):
    assert [lexicon.key(word, True) for word in ("Eldrin", "ELDRIN", "Marek", "Miecz", "eldrin")] == [
        "Eldrin", "Eldrin", "marek", "miecz", "eldrin"]  # „marek” na początku zdania może też znaczyć „marki”
    assert [lexicon.key(word, False) for word in ("Eldrin", "Marek", "Miecz")] == ["Eldrin", "Marek", "miecz"]
    assert lexicon.word("Eldrinie").kind == lexicon.word("Janie").kind  # imię, którego słownik nie zna, liczy się tak samo


# ---------------------------------------------------------------- zdania

def test_words_and_marks():
    assert split("„Wiem”, rzekł - 5 osób...") == [(1, "Wiem", OTHER), (8, "rzekł", OTHER), (16, "5", 0), (18, "osób", END)]
    assert [mark for *_, mark in split("a, b c. d (e) f")] == [COMMA, 0, END, OTHER, OTHER, END]
    assert split("... !") == []


@pytest.mark.parametrize("text, expected", [
    ("Wiem że kłamiesz", [("Wiem", "Wiem, że")]),
    ("Krasnolud wstaje i ruszą do drzwi", [("ruszą", "rusza")]),
    ("KIWA GŁOWA I SIADA", [("GŁOWA", "GŁOWĄ")]),
    ("Głowa kiwa z niedowierzaniem", []),
    ("Patrzy na mapę, którą ktoś zostawił na stole", []),
    ("Siedzi w kącie, z dala od innych, i ostrzy nóż", []),
    ("Tak", []), ("", []), ("...", []), ("12 34", []),
])
def test_hints_in_a_sentence(grammar, text, expected):
    assert hints(grammar, text) == expected


def test_place_of_a_hint(grammar):
    [hint] = grammar.check("  „Nie wiem, czy to ty”, mówi i kiwa głowa")
    assert hint == (37, 5, False, ["głową"])


def sentences() -> tuple[list[str], list[tuple[str, tuple[str, str]]]]:
    """Poprawne wersje zdań z pliku i te same zdania z jednym błędem naraz, razem z oczekiwaną podpowiedzią."""
    right, wrong = [], []
    for line in Path(__file__).with_name("rp_sentences.txt").read_text("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        right.append(MARK.sub(lambda mark: mark[1].split("|")[-1], line))
        for number, place in enumerate(MARK.finditer(line)):
            at = count()
            text = MARK.sub(lambda mark: mark[1].split("|")[-1] if next(at) != number
                            else "" if mark[1] == "," else mark[1].split("|")[0], line)
            if place[1] == ",":
                before, after = re.search(r"\w+$", line[:place.start()])[0], re.search(r"\w+", line[place.end():])[0]
                wrong.append((text, (before, f"{before}, {after}")))
            else:
                wrong.append((text, tuple(place[1].split("|"))))
    return right, wrong


def test_most_mistakes_are_found_and_good_text_is_left_alone(grammar):
    right, wrong = sentences()
    alarms = [(text, hint) for text in right for hint in hints(grammar, text)]
    assert len(alarms) <= 4, alarms
    commas = [expected in hints(grammar, text) for text, expected in wrong if "," in expected[1]]
    assert len(commas) > 100 and sum(commas) >= .8 * len(commas), sum(commas)
    alike = str.maketrans("ąćęłńóśźż", "acelnoszz")
    letters = [expected in hints(grammar, text) for text, expected in wrong
               if expected[0].translate(alike) == expected[1].translate(alike)]
    assert len(letters) > 10 and sum(letters) >= .8 * len(letters), sum(letters)


def test_long_list_without_any_mark(grammar):
    began = time.perf_counter()
    assert len(split("krasnolud idzie " * 1500)) == 3000
    grammar.check("krasnolud idzie " * 1500)
    assert time.perf_counter() - began < 20  # po kawałku; w całości rosłoby z kwadratem długości


def test_first_sentences_at_once():
    grammar = Grammar()
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(grammar.check, ["Wiem że kłamiesz"] * 16))
    assert found == [[(0, 4, True, ["Wiem, że"])]] * 16


# ---------------------------------------------------------------- strona

def test_sentences_from_the_page(settings, store, uploader):
    app = App(settings, store, uploader.catalog, uploader)
    web = TestClient(create_app(app), base_url=f"http://localhost:{settings.web_port}",
                     headers={"X-Requested-With": "norundria"}, raise_server_exceptions=False)
    before = sorted(settings.data_dir.rglob("*"))
    answer = web.post("/api/writing/sentences", json={"sentences": ["Wiem że kłamiesz", "Witaj, kowalu"]})
    assert answer.json() == {"hints": [[{"at": 0, "length": 4, "comma": True, "hints": ["Wiem, że"]}], []]}
    answer = web.post("/api/writing/sentences", json={"sentences": ["\N{GRINNING FACE} Wiem że kłamiesz"]})
    assert answer.json()["hints"][0][0]["at"] == 3  # emotka to w przeglądarce dwa znaki
    for body in ({}, {"sentences": [""]}, {"sentences": ["a" * 3001]}, {"sentences": ["a"] * 101}, {"sentences": "a"}):
        assert web.post("/api/writing/sentences", json=body).status_code == 422, body
    assert sorted(settings.data_dir.rglob("*")) == before  # tekst nigdzie nie zostaje
    store.can_write = False
    assert web.post("/api/writing/sentences", json={"sentences": ["Wiem że"]}).status_code == 403
