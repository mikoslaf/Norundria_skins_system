"""Raport z jednej sesji od znalezienia jej na liście do wysłania, a do tego strona, konto i powiadomienia."""

import json
import threading
import time
from dataclasses import replace
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from conftest import fake_seal, fake_unseal, make_vault
from fake_logs import NARRATOR, TEAM, Log, moment
from norundria_skins import background
from norundria_skins.account import Account, SealedFile
from norundria_skins.app import App, forget_account, log_error, sessions_on
from norundria_skins.config import ConfigError, load_settings
from norundria_skins.sessions import ai, discord, service
from norundria_skins.sessions.service import Busy, Missing, SessionError, Sessions
from norundria_skins.sessions.store import Store
from norundria_skins.web.server import create_app

HEADERS = {"X-Requested-With": "norundria"}
WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/" + "tajny-Token_" * 5
POINTS = [f"Dodałeś 3 punktów graczowi {nick}!" for nick in ("Kasia_K", "Tomek99")]


class FakeAI:
    """AI bez internetu. hold: opis powstaje dopiero po zgodzie testu."""

    answers: list = []
    materials: list = []
    asked: list = []  # (klucz, model) każdego zapytania
    hold: threading.Event | None = None

    def __init__(self, key, model):
        self.key, self.model = key, model

    def check(self):
        if self.key == "zły":
            raise ai.AIError("Google nie przyjmuje tego klucza.")

    def write(self, material, now):
        FakeAI.materials.append(material)
        FakeAI.asked.append((self.key, self.model.id))
        now(self.model.name, "")
        if FakeAI.hold:
            FakeAI.hold.wait(5)
        answer = FakeAI.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(autouse=True)
def clean_ai():
    FakeAI.answers, FakeAI.materials, FakeAI.asked, FakeAI.hold = [], [], [], None


def described(title="Napad na bramę", summary="Drużyna obroniła bramę.", rewards=(), model="Gemini Helium",
              why="") -> ai.Description:
    return ai.Description(title, summary, rewards, model, why)


class Clock:
    def __init__(self, now: str):
        self.now = moment(now)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def logs(tmp_path):
    return tmp_path / "logs"


def session_log(start: str, lines: int = 60, team=TEAM) -> Log:
    return Log(start).talk(team, lines)


def make(tmp_path, now="2026-05-20 12:00") -> Sessions:
    data = tmp_path / "data"
    found = Sessions(data, lambda: [tmp_path / "logs"], Store(data, SealedFile(data / "sesje.bin", fake_seal, fake_unseal)),
                     writers=dict.fromkeys(service.WRITERS, FakeAI), clock=Clock(now))
    found.logs.refresh()
    return found


@pytest.fixture
def sessions(tmp_path, logs):
    """Trzy sesje narratora i jedna, w której tylko grał."""
    session_log("2026-05-01 20:00").chat(*POINTS).write(logs, "2026-05-01-1.log.gz")
    guest = session_log("2026-05-03 20:00", team={"Kasia_K": "Baldrik", NARRATOR: "Rurik"})
    guest.write(logs, "2026-05-03-1.log.gz")
    session_log("2026-05-08 20:00").chat(*POINTS, "Przekazałeś do Kasia_K: Sztylet x 1").write(logs, "2026-05-08-1.log.gz")
    session_log("2026-05-09 20:00").chat(*POINTS).write(logs, "2026-05-09-1.log.gz")
    return make(tmp_path)


def ids(overview: dict) -> list[str]:
    return [row["id"][:8] for row in overview["sessions"]]


def wait(found: Sessions) -> dict:
    deadline = time.monotonic() + 5
    while (job := found.job())["state"] == "working" and time.monotonic() < deadline:
        time.sleep(0.005)
    return job


# ---------------------------------------------------------------- lista

def test_first_reading_shows_progress(tmp_path, logs):
    session_log("2026-05-08 20:00").chat(*POINTS).write(logs, "2026-05-08-1.log.gz")
    found = Sessions(tmp_path / "data", lambda: [logs], clock=Clock("2026-05-20 12:00"))
    first = found.overview()
    assert set(first) == {"reading"} and first["reading"]["total"] >= 1
    deadline = time.monotonic() + 5
    while (listed := found.overview())["reading"] and time.monotonic() < deadline:
        time.sleep(0.005)
    assert ids(listed) == ["20260508"] and listed["accounts"] == [NARRATOR]


def test_unreadable_logs_are_reported_and_can_be_retried(tmp_path):
    errors = []

    def folders():
        raise RuntimeError("awaria")

    found = Sessions(tmp_path / "data", folders, on_error=errors.append)
    found.overview()
    found._reader.join(5)
    with pytest.raises(SessionError, match="errors.log"):
        found.overview()
    assert isinstance(errors[0], RuntimeError) and found.overview()["reading"]  # następne wejście próbuje od nowa


def test_names_of_characters_for_the_speller(tmp_path, logs):
    log = session_log("2026-05-08 20:00").say("Zamaskowany", "Zamaskowany13", "Kto idzie?").say("Wojbor", "Ola7", "Ja.")
    log.write(logs, "2026-05-08-1.log.gz")
    found = Sessions(tmp_path / "data", lambda: [logs])
    assert found.known_names() is None  # logi dopiero się czytają
    found._reader.join(5)
    assert found.known_names() == {"Baldrik Miedziobrody", "Mira", "Kapitan Borys", "Wojbor"}  # bez maski


def test_places_mentioned_often_for_the_speller(tmp_path, logs):
    """Pięć razy w środku zdania. Rzadsze słowo może być literówką, a na początku zdania wielką literę ma każde."""
    log = session_log("2026-05-08 20:00").say("Mira", "Tomek99", *["Jutro do Dolmarku, Grzmirogu! Ruszamy."] * 4)
    log.chat("[LocalNar][Trakt prowadzi do Dolmarku.]").write(logs, "2026-05-08-1.log.gz")
    assert make(tmp_path).known_names() == {"Baldrik Miedziobrody", "Mira", "Kapitan Borys", "Dolmarku"}


def test_no_names_when_the_logs_cannot_be_read(tmp_path):
    def folders():
        raise RuntimeError("awaria")

    found = Sessions(tmp_path / "data", folders)
    assert found.known_names() is None
    found._reader.join(5)
    assert found.known_names() == set()


def test_list_is_for_choosing_one_session(sessions):
    listed = sessions.overview()
    assert ids(listed) == ["20260509", "20260508", "20260501"] and listed["total"] == 3
    row = listed["sessions"][1]
    assert row["players"] == ["Baldrik Miedziobrody", "Mira"] and row["state"] == "new" and not row["live"]
    assert ids(sessions.overview(limit=1)) == ["20260509"]
    everything = sessions.overview(everything=True)
    assert ids(everything) == ["20260509", "20260508", "20260503", "20260501"]
    assert [row["mine"] for row in everything["sessions"]] == [True, True, False, True]


def test_session_going_on_right_now(tmp_path, logs):
    log = session_log("2026-05-08 20:00").chat(*POINTS)
    log.write(logs, "latest.log")
    assert make(tmp_path, "2026-05-08 20:40").overview()["sessions"][0]["live"]
    log.quit().write(logs, "latest.log")
    assert not make(tmp_path, "2026-05-08 20:40").overview()["sessions"][0]["live"]


def test_hidden_session_leaves_the_list_and_can_come_back(sessions):
    name = sessions.overview()["sessions"][0]["id"]
    sessions.hide(name, True)
    assert ids(sessions.overview()) == ["20260508", "20260501"]
    assert [row["hidden"] for row in sessions.overview(everything=True)["sessions"]] == [True, False, False, False]
    sessions.hide(name, False)
    assert ids(sessions.overview())[0] == "20260509"


# ---------------------------------------------------------------- raport

NAME = "20260508-200020"


def test_draft_comes_straight_from_the_logs(sessions):
    page = sessions.detail(NAME)
    assert [person["name"] for person in page["players"]] == ["Baldrik Miedziobrody", "Mira"]
    assert [person["name"] for person in page["npcs"]] == ["Kapitan Borys"]
    assert page["rewards"] == ["3 punkty dla każdego", "Baldrik Miedziobrody: +Sztylet"]
    assert len([line for line in page["story"] if line["kind"] == "say"]) == 60
    assert page["parts"][0].startswith("**08.05.2026**\n**Uczestnicy:**\n- Baldrik Miedziobrody")
    assert not (sessions.store.folder / "raporty").exists()  # samo oglądanie niczego nie zapisuje


def test_changes_are_saved_and_survive_a_restart(tmp_path, sessions):
    view = sessions.change(NAME, title="  Napad  na bramę ", summary="Opis.\r\nDalej.\n", notes="krótko")
    assert view["parts"][0].startswith("**08.05.2026 – Napad na bramę**") and view["state"] == "draft"
    sessions.change(NAME, rewards="- 3 punkty dla każdego\n\n-10 litarów\n−1 miecz\n- ")
    page = make(tmp_path).detail(NAME)
    assert (page["title"], page["summary"], page["notes"]) == ("Napad na bramę", "Opis.\nDalej.", "krótko")
    assert page["rewards"] == ["3 punkty dla każdego", "-10 litarów", "−1 miecz"] and page["rewards_edited"]
    page = sessions.change(NAME, automatic_rewards=True)
    assert page["rewards"][1] == "Baldrik Miedziobrody: +Sztylet" and not page["rewards_edited"]


TITLED = "Dodałeś 1 punktów graczowi Kasia_K! Napad na bramę"


def test_title_from_the_game_fills_in_by_itself(tmp_path, logs):
    log = session_log("2026-05-08 20:00").chat(*POINTS)
    log.write(logs, "latest.log")
    found = make(tmp_path)
    assert found.detail(NAME)["title"] == "" and found.overview()["sessions"][0]["title"] == ""
    log.chat(TITLED).write(logs, "latest.log")
    row, page = found.overview()["sessions"][0], found.detail(NAME)
    assert (row["title"], row["state"]) == ("Napad na bramę", "new")
    assert page["title"] == "Napad na bramę" and page["title_told"] and page["title_ideas"] == []
    assert page["parts"][0].startswith("**08.05.2026 – Napad na bramę**")
    assert "Tytuł nadany przez narratora: Napad na bramę" in found.prompt(NAME)

    page = found.change(NAME, title="Oblężenie")  # wpisany na stronie jest ważniejszy
    assert page["title"] == "Oblężenie" and not page["title_told"]
    assert page["title_ideas"] == [{"from": "game", "title": "Napad na bramę"}]
    assert found.change(NAME, title=" ")["title"] == "Napad na bramę"  # puste pole: znowu tytuł z gry
    found.change(NAME, summary="Opis.")
    for path in logs.iterdir():
        path.unlink()
    left = make(tmp_path)
    assert left.overview()["lost"][0]["title"] == left.detail(NAME)["title"] == "Napad na bramę"


def test_title_from_the_game_is_more_important_than_the_one_from_ai(tmp_path, logs):
    log = session_log("2026-05-08 20:00").chat(*POINTS)
    log.write(logs, "latest.log")
    found = with_key(make(tmp_path))
    FakeAI.answers = [described("Walka o bramę")]
    found.write(NAME), wait(found)
    assert found.detail(NAME)["title"] == "Walka o bramę"
    log.chat(TITLED).write(logs, "latest.log")  # narrator podał tytuł, gdy szkic był już gotowy
    page = found.detail(NAME)
    assert page["title"] == "Napad na bramę" and page["title_ideas"] == [{"from": "ai", "title": "Walka o bramę"}]
    assert found.change(NAME, title="Walka o bramę")["title"] == "Walka o bramę"  # „użyj” przy tytule od AI


def test_renaming_a_player_character_works_everywhere(sessions):
    page = sessions.change_person(NAME, "mira", name="Mira z  Doliny")
    assert page["players"][1]["name"] == "Mira z Doliny"
    assert any(line["who"] == "Mira z Doliny" for line in page["story"])
    assert sessions.detail("20260501-200020")["players"][1]["name"] == "Mira z Doliny"
    assert sessions.change_person(NAME, "mira", name="")["players"][1]["name"] == "Mira"  # puste: jak w logach


def test_npc_names_repeat_so_renaming_stays_in_one_session(sessions):
    assert sessions.change_person(NAME, "kapitanborys", name="Kapitan Straży")["npcs"][0]["name"] == "Kapitan Straży"
    assert sessions.detail("20260501-200020")["npcs"][0]["name"] == "Kapitan Borys"


def test_moving_removing_and_adding_people(sessions):
    page = sessions.change_person(NAME, "kapitanborys", side="player")
    assert [person["name"] for person in page["players"]][-1] == "Kapitan Borys" and page["npcs"] == []
    page = sessions.change_person(NAME, "mira", hidden=True)
    assert [person["key"] for person in page["removed"]] == ["mira"] and "- Mira" not in page["parts"][0]
    assert sessions.change_person(NAME, "mira", hidden=False)["removed"] == []

    page = sessions.add_person(NAME, " Duch  Lasu ", "npc")
    assert page["npcs"] == [{"key": "+Duch Lasu", "name": "Duch Lasu", "nick": "", "lines": 0, "masked": False}]
    assert sessions.change_person(NAME, "+Duch Lasu", name="Duch Boru", side="player")["players"][-1]["name"] == "Duch Boru"
    assert sessions.change_person(NAME, "+Duch Boru", hidden=True)["npcs"] == []
    sessions.change_person(NAME, "mira", hidden=True)
    assert sessions.add_person(NAME, "mira", "player")["removed"] == []  # wraca ta sama osoba, nie druga
    for wrong in (lambda: sessions.change_person(NAME, "nikt"), lambda: sessions.change_person(NAME, "+nikt")):
        with pytest.raises(Missing):
            wrong()
    with pytest.raises(SessionError, match="Wpisz imię"):
        sessions.add_person(NAME, "  ", "npc")


def test_unknown_sessions(sessions):
    for name in ("20200101-000000", "bzdura", "../../plik"):
        with pytest.raises(Missing):
            sessions.detail(name)
        with pytest.raises(Missing):
            sessions.change(name, title="x")


# ---------------------------------------------------------------- granice

def test_cutting_the_beginning_and_the_end(sessions):
    sessions.change(NAME, title="Tytuł")
    said = [line["at"] for line in sessions.detail(NAME)["story"] if line["kind"] == "say"]
    kept = sessions.cut(NAME, datetime.fromisoformat(said[10]), "after")
    page = sessions.detail(kept)
    assert kept != NAME and page["story"][0]["at"] == said[10] and page["title"] == "Tytuł"  # raport idzie z sesją
    assert sessions.cut(kept, datetime.fromisoformat(said[49]), "before") == kept
    page = sessions.detail(kept)
    assert page["end"] == said[49] and page["story"][-1]["at"] == said[49]
    near = [(item["before"], item["lines"]) for item in page["neighbours"]]
    assert (True, 10) in near and (False, 10) in near  # odcięte kawałki czekają, gdyby trzeba je było dołączyć
    assert sorted(sessions.store.reports()) == [kept]
    for at, keep in ((said[10], "after"), (said[49], "before")):
        with pytest.raises(SessionError, match="nie ma czego podzielić"):
            sessions.cut(kept, datetime.fromisoformat(at), keep)

    piece = next(item["id"] for item in page["neighbours"] if item["before"] and item["lines"] == 10)
    whole = sessions.join(kept, piece)
    page = sessions.detail(whole)
    assert whole == NAME and page["title"] == "Tytuł" and page["story"][0]["at"] == said[0]


def test_joining_two_evenings_keeps_everything_written(tmp_path, sessions):
    second = "20260509-200020"
    sessions.change(NAME, title="Oblężenie", summary="Piątek.")
    sessions.change(second, summary="Sobota.", rewards="Mira: +Łuk")
    sessions.add_person(second, "Duch", "npc")
    assert {item["id"]: item["before"] for item in sessions.detail(second)["neighbours"]}[NAME]
    whole = sessions.join(second, NAME)
    page = make(tmp_path).detail(whole)
    assert whole == NAME and page["date"] == "08.05.2026 i 09.05.2026" and page["title"] == "Oblężenie"
    assert page["summary"] == "Piątek.\n\nSobota." and page["npcs"][-1]["name"] == "Duch"
    assert page["rewards"] == ["3 punkty dla każdego", "Baldrik Miedziobrody: +Sztylet", "Mira: +Łuk"]
    assert ids(sessions.overview()) == ["20260508", "20260501"] and sorted(sessions.store.reports()) == [NAME]
    assert sessions.detail(second)["id"] == NAME  # stary odnośnik prowadzi do połączonej sesji
    with pytest.raises(SessionError, match="już jest jedna"):
        sessions.join(second, NAME)

    pause = next(line for line in page["story"] if line["kind"] == "pause")
    sessions.cut(whole, datetime.fromisoformat(pause["at"]) - timedelta(minutes=1), "before")  # „Rozdziel tutaj”
    assert ids(sessions.overview()) == ["20260509", "20260508", "20260501"]


def test_joining_keeps_notes_written_before_the_description(sessions):
    sessions.change("20260509-200020", notes="Więcej o Mirze")
    assert sessions.detail(sessions.join(NAME, "20260509-200020"))["notes"] == "Więcej o Mirze"


def test_report_stays_when_the_logs_are_gone(tmp_path, logs, sessions):
    sessions.change("20260501-200020", title="Próba")
    sessions.hide("20260501-200020", True)
    sessions.change(NAME, title="Napad", summary="Opis.")
    for path in logs.iterdir():
        path.unlink()
    left = make(tmp_path)
    listed = left.overview()
    assert listed["sessions"] == [] and [(row["title"], row["state"]) for row in listed["lost"]] == [("Napad", "draft")]
    assert [row["title"] for row in left.overview(everything=True)["lost"]] == ["Napad", "Próba"]  # także ukryty
    page = left.detail(NAME)
    assert page["lost"] and [person["name"] for person in page["players"]] == ["Baldrik Miedziobrody", "Mira"]
    assert left.change(NAME, summary="Poprawiony.")["parts"][0].endswith("**Opis akcji:**\nPoprawiony.")
    assert left.copied(NAME)["done"] == {"at": "2026-05-20T12:00:00.000", "how": "copy", "changed": False}


# ---------------------------------------------------------------- opis od AI

def with_key(found: Sessions) -> Sessions:
    found.change_settings(keys={"google": " klucz "})
    return found


def test_writing_one_session(sessions):
    with pytest.raises(SessionError, match="włącz pisanie"):
        sessions.write(NAME)
    with_key(sessions)
    FakeAI.answers = [described(rewards=("Mira zgubiła łuk", "3 punkty dla każdego"))]
    FakeAI.hold = threading.Event()
    assert sessions.write(NAME)["state"] == "working"
    assert sessions.write(NAME)["session"] == NAME  # drugie kliknięcie, np. w innej karcie, nie zaczyna od nowa
    assert sessions.job()["author"] == {"model": "Gemini Helium", "why": ""}
    with pytest.raises(Busy, match="innej sesji"):  # naraz powstaje jeden opis
        sessions.write("20260501-200020")
    FakeAI.hold.set()
    assert wait(sessions)["state"] == "done"

    page = sessions.detail(NAME)
    assert (page["title"], page["summary"]) == ("Napad na bramę", "Drużyna obroniła bramę.")
    assert page["suggested"] == ["Mira zgubiła łuk"] and not page["can_restore"]  # bez tego, co już jest na liście
    material, = FakeAI.materials
    assert material.date == "08.05.2026" and list(material.players) == ["Baldrik Miedziobrody", "Mira"]
    assert material.transcript.startswith("Baldrik Miedziobrody: Kwestia numer 0.")
    assert FakeAI.asked == [("klucz", "gemini-helium")] and page["author"] == {"model": "Gemini Helium", "why": ""}
    assert sessions.detail("20260501-200020")["summary"] == ""  # inne sesje zostają nietknięte
    assert sessions.change(NAME, suggested=[])["suggested"] == []


def test_writing_again_can_be_undone(sessions):
    with_key(sessions)
    other = {"model": "Gemini 3.6 Flash", "why": "Gemini Helium był przeciążony"}
    FakeAI.answers = [described(), described("Nowy tytuł", "Nowy opis.", **other)]
    sessions.write(NAME), wait(sessions)
    sessions.change(NAME, title="Mój tytuł", notes="Więcej o Mirze")
    sessions.write(NAME), wait(sessions)
    page = sessions.detail(NAME)
    assert (page["title"], page["summary"]) == ("Mój tytuł", "Nowy opis.")
    assert page["title_ideas"] == [{"from": "ai", "title": "Nowy tytuł"}]
    assert FakeAI.materials[1].notes == "Więcej o Mirze" and page["can_restore"] and page["author"] == other
    page = sessions.restore(NAME)
    assert page["summary"] == "Drużyna obroniła bramę." and page["author"] == {"model": "Gemini Helium", "why": ""}
    page = sessions.restore(NAME)
    assert page["summary"] == "Nowy opis." and page["author"] == other
    assert sessions.change(NAME, title="")["title"] == "Nowy tytuł"
    page = sessions.restore(NAME)
    assert (page["title"], page["summary"]) == ("Napad na bramę", "Drużyna obroniła bramę.")
    with pytest.raises(SessionError, match="Nie ma poprzedniego"):
        sessions.restore("20260501-200020")


def test_failed_writing_changes_nothing(sessions):
    with_key(sessions)
    sessions.change(NAME, summary="Mój opis.")
    errors = []
    sessions._on_error = errors.append
    FakeAI.answers = [ai.AIError("Limit."), RuntimeError("awaria")]
    sessions.write(NAME)
    assert wait(sessions)["error"] == "Limit." and errors == []
    sessions.write(NAME)
    assert "errors.log" in wait(sessions)["error"] and len(errors) == 1
    assert sessions.detail(NAME)["summary"] == "Mój opis."


def test_without_a_key_the_command_is_copied_and_the_answer_pasted(sessions):
    sessions.change_settings(style="Krótko.")
    sessions.change(NAME, notes="Podkreśl list.")
    text = sessions.prompt(NAME)
    assert "Krótko." in text and "Podkreśl list." in text and "Kwestia numer 59." in text
    assert not any(nick in text for nick in ("Kasia_K", "Tomek99", NARRATOR))
    page = sessions.answer(NAME, "Tytuł: Napad\nOpis:\nDrużyna obroniła bramę.\nNagrody:\n- Mira zgubiła łuk")
    assert (page["title"], page["summary"], page["suggested"]) == ("Napad", "Drużyna obroniła bramę.", ["Mira zgubiła łuk"])
    with pytest.raises(ai.AIError):
        sessions.answer(NAME, " ")


def test_nick_of_an_unknown_character_stays_out_of_the_command(tmp_path, logs):
    """Gracza, który nigdy nic nie powiedział, raport nazywa nickiem, żeby narrator wiedział, o kogo chodzi."""
    log = session_log("2026-05-08 20:00").chat("Przekazałeś do Cichy_7: Sztylet x 1", *POINTS,
                                               "Dodałeś 5 punktów graczowi Cichy_7!", "Dodałeś 1 punktów graczowi Mistrz!")
    log.write(logs, "2026-05-08-1.log.gz")
    found = make(tmp_path)
    page = found.detail(NAME)
    assert "Cichy_7" in [person["name"] for person in page["players"]] and "Cichy_7: +Sztylet" in page["rewards"]
    found.change(NAME, rewards="\n".join([*page["rewards"], "Cichy_7 dostaje konia"]))
    text = found.prompt(NAME)
    assert "Cichy_7" not in text and "nieznana postać: +Sztylet" in text and "nieznana postać dostaje konia" in text
    assert "[przedmioty] nieznana postać dostaje: Sztylet" in text and "Kapitan Borys" in text


def test_session_that_went_on_after_the_description(tmp_path, logs):
    log = session_log("2026-05-08 20:00").chat(*POINTS)
    log.write(logs, "latest.log")
    found = with_key(make(tmp_path, "2026-05-08 20:30"))
    FakeAI.answers = [described()]
    found.write(NAME), wait(found)
    assert found.detail(NAME)["fresh_lines"] == 0
    log.talk(TEAM, 15).write(logs, "latest.log")
    assert found.detail(NAME)["fresh_lines"] == 15


# ---------------------------------------------------------------- gotowy raport

def test_copied_report_is_done_until_it_changes(sessions):
    sessions.change(NAME, title="Napad", summary="Opis.")
    assert sessions.copied(NAME)["done"] == {"at": "2026-05-20T12:00:00.000", "how": "copy", "changed": False}
    assert [row["state"] for row in sessions.overview()["sessions"]] == ["new", "done", "new"]
    assert sessions.change(NAME, summary="Inny.")["done"]["changed"]


def test_sending_to_discord(sessions, monkeypatch):
    sent, starts = [], []

    def send(address, parts, done=0):
        starts.append(done)
        sent.extend((address, part) for part in parts[done:done + 1])
        if len(starts) == 1:
            raise discord.DiscordError("Wysłane: 1 z 2.", 1)
        sent.extend((address, part) for part in parts[done + 1:])

    monkeypatch.setattr(discord, "send", send)
    monkeypatch.setattr(discord, "check", lambda address: "Raporty")
    with pytest.raises(SessionError, match="dodaj webhook"):
        sessions.send(NAME)
    assert sessions.change_settings(webhook=WEBHOOK)["webhook_name"] == "Raporty"
    with pytest.raises(SessionError, match="nie ma jeszcze opisu"):
        sessions.send(NAME)
    sessions.change(NAME, summary="Zdanie o wydarzeniach. " * 120)
    with pytest.raises(discord.DiscordError):
        sessions.send(NAME)
    assert sessions.detail(NAME)["done"] is None
    page = sessions.send(NAME)  # druga próba wysyła tylko to, czego brakuje
    assert starts == [0, 1] and [part for _, part in sent] == page["parts"] and page["done"]["how"] == "discord"
    assert {address for address, _ in sent} == {WEBHOOK}


def test_report_corrected_while_it_was_being_sent(sessions, monkeypatch):
    monkeypatch.setattr(discord, "check", lambda address: "Raporty")
    monkeypatch.setattr(discord, "send", lambda address, parts, done=0: sessions.change(NAME, summary="Poprawiony."))
    sessions.change_settings(webhook=WEBHOOK)
    sessions.change(NAME, summary="Opis.")
    assert sessions.send(NAME)["done"] == {"at": "2026-05-20T12:00:00.000", "how": "discord", "changed": True}


# ---------------------------------------------------------------- ustawienia

def test_secrets_are_checked_sealed_and_never_shown(tmp_path, sessions, monkeypatch):
    monkeypatch.setattr(discord, "check", lambda address: "Raporty")
    with pytest.raises(ai.AIError):
        sessions.change_settings(keys={"google": "zły"})
    with pytest.raises(discord.DiscordError):
        sessions.change_settings(webhook="https://example.com")
    assert not (tmp_path / "data" / "sesje.bin").exists()
    shown = sessions.change_settings(keys={"google": "bardzo-tajny-klucz"}, webhook=WEBHOOK, auto=True, notify=False,
                                     style=" Krótko. ", nicks="Stare_Konto, Drugie  Trzecie")
    assert shown.pop("models")[0] == {"id": "gemini-helium", "provider": "google", "name": "Gemini Helium",
                                      "note": "zalecany"}
    assert shown == {"ai": True, "model": "gemini-helium", "keys": ["google"], "webhook": True,
                     "webhook_name": "Raporty", "notify": False, "auto": True, "style": "Krótko.",
                     "nicks": "Stare_Konto, Drugie, Trzecie"}
    page = json.dumps([sessions.settings(), sessions.overview(), sessions.detail(NAME)])
    assert "tajny" not in page
    for path in (tmp_path / "data").rglob("*"):
        assert path.is_dir() or b"tajny" not in path.read_bytes()
    without = {"ai": False, "model": "", "keys": [], "auto": False}
    assert sessions.change_settings(keys={"google": ""}).items() >= (shown | without).items()


def test_model_is_chosen_from_those_with_a_key(sessions):
    def now() -> tuple:
        shown = sessions.settings()
        return shown["model"], shown["keys"], shown["auto"]

    with_key(sessions).change_settings(auto=True)
    with pytest.raises(SessionError, match="dodaj klucz"):
        sessions.change_settings(model="claude-opus-5-6")
    sessions.change_settings(model="gemini-3.5-flash-lite")
    assert now() == ("gemini-3.5-flash-lite", ["google"], True)
    sessions.change_settings(keys={"anthropic": "sk-ant-klucz"})  # dodany klucz od razu się przydaje
    assert now() == ("claude-opus-5-6", ["anthropic", "google"], True)
    sessions.change_settings(model="claude-haiku-5-5")
    FakeAI.answers = [described(model="Claude Haiku 5.5")]
    sessions.write(NAME), wait(sessions)
    assert FakeAI.asked == [("sk-ant-klucz", "claude-haiku-5-5")]
    sessions.change_settings(keys={"anthropic": ""})  # zostaje Google
    assert now() == ("gemini-helium", ["google"], True)
    sessions.change_settings(keys={"google": ""})
    assert now() == ("", [], False)


@pytest.mark.parametrize("saved, keys", [
    ({"key": "klucz", "style": "Krótko."}, ["google"]), ({"key": "", "style": "Krótko."}, []),
    ({"keys": ["popsute"], "model": 7, "style": "Krótko."}, []), ({"keys": {"google": None}, "style": "Krótko."}, [])])
def test_settings_saved_by_an_older_version(sessions, saved, keys):
    sessions.store.secrets.save(saved)
    shown = sessions.settings()
    assert shown["keys"] == keys and shown["style"] == "Krótko."
    sessions.change_settings(notify=False)
    assert sessions.settings()["keys"] == keys


def test_nicks_from_another_computer_count_as_the_narrator(tmp_path, logs):
    log = Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik", "Stare_Konto": "Kapitan"}, 30)
    log.say("Wójt", "Stare_Konto", "Tak.").write(logs, "2026-05-08-1.log.gz")
    found = make(tmp_path)
    assert [person["name"] for person in found.detail(NAME)["players"]] == ["Baldrik", "Kapitan", "Wójt"]
    found.change_settings(nicks="Stare_Konto")
    log.say("Kupiec", "Stare_Konto", "Tak.").write(logs, "2026-05-08-1.log.gz")
    page = found.detail(NAME)
    assert [person["name"] for person in page["players"]] == ["Baldrik"] and page["mine"]


def test_damaged_files_do_not_break_the_list(sessions):
    sessions.change(NAME, title="Napad")
    folder = sessions.store.folder
    (folder / "raporty" / "20260501-200020.json").write_text("to nie json", encoding="utf-8")
    (folder / "raporty" / "notatki.json").write_text("{}", encoding="utf-8")
    (folder / "raporty" / "20260509-200020.json").write_text(json.dumps(
        {"title": 5, "people": {"mira": "x"}, "added": [{"name": ""}, "y"], "rewards": "tekst", "hidden": "tak"}),
        encoding="utf-8")
    for name in ("granice.json", "postacie.json", "powiadomienia.json"):
        (folder / name).write_text('{"split": 5, "join": [], "mira": 7, "20260501-200020": "x"}', encoding="utf-8")
    assert ids(sessions.overview()) == ["20260509", "20260508", "20260501"]
    assert sessions.detail("20260509-200020")["title"] == "" and sessions.store.announced() == {}


# ---------------------------------------------------------------- koniec sesji w tle

def test_notice_after_the_game_is_closed_and_only_once(tmp_path, logs):
    log = session_log("2026-05-08 20:00").chat(*POINTS)  # ostatnia linia fabuły o 20:20
    log.write(logs, "latest.log")
    found = make(tmp_path, "2026-05-08 20:30")
    assert found.finished() is None  # sesja jeszcze może trwać
    log.quit().write(logs, "latest.log")
    found._clock.now = log.at + timedelta(minutes=2)
    assert found.finished() is None  # może gra tylko padła
    found._clock.now = log.at + timedelta(minutes=6)
    notice = found.finished()
    assert (notice.session, notice.title) == (NAME, "Sesja skończona") and "20:00–20:20" in notice.text
    assert found.finished() is None and make(tmp_path, "2026-05-08 21:30").finished() is None


def test_notice_after_long_silence_but_not_during_a_break(tmp_path, logs):
    log = session_log("2026-05-08 20:00").chat(*POINTS)
    log.write(logs, "latest.log")
    found = make(tmp_path, "2026-05-08 20:50")
    assert found.finished() is None
    found._clock.now = moment("2026-05-08 21:10")
    assert found.finished().session == NAME
    log.wait(48).talk(TEAM, 40).write(logs, "latest.log")  # jednak wrócili i grali dalej
    found._clock.now = log.at + timedelta(minutes=50)
    assert found.finished().session == NAME


def test_no_notice_when_it_is_not_needed(tmp_path, logs):
    session_log("2026-05-08 20:00", team={"Kasia_K": "Baldrik", NARRATOR: "Rurik"}).write(logs, "2026-05-08-1.log.gz")
    session_log("2026-05-08 22:00", 10).chat(*POINTS).write(logs, "2026-05-08-2.log.gz")
    assert make(tmp_path, "2026-05-08 23:50").finished() is None  # cudza sesja i krótka rozmowa
    session_log("2026-05-09 20:00").chat(*POINTS).write(logs, "2026-05-09-1.log.gz")
    assert make(tmp_path, "2026-05-13 20:00").finished() is None  # dawno temu
    found = make(tmp_path, "2026-05-09 23:00")
    found.change_settings(notify=False)
    assert found.finished() is None
    found.change_settings(notify=True)
    found.copied("20260509-200020")
    assert found.finished() is None  # raport już gotowy


def test_notice_reads_only_recent_files(tmp_path, logs):
    session_log("2026-05-08 20:00").chat(*POINTS).write(logs, "2026-05-08-1.log.gz")
    data = tmp_path / "data"
    found = Sessions(data, lambda: [logs], Store(data, SealedFile(data / "s", fake_seal, fake_unseal)),
                     clock=Clock("2026-05-08 23:00"))
    found.finished()
    assert not found.logs.ready and found._recent.ready


def test_draft_written_by_itself_only_when_asked_for(tmp_path, logs):
    session_log("2026-05-08 20:00").chat(*POINTS).write(logs, "2026-05-08-1.log.gz")
    found = with_key(make(tmp_path, "2026-05-08 23:00"))
    assert found.finished().title == "Sesja skończona" and FakeAI.materials == []  # sam klucz to za mało

    session_log("2026-05-09 20:00").chat(*POINTS).write(logs, "2026-05-09-1.log.gz")
    found._clock.now = moment("2026-05-09 23:00")
    found.change_settings(auto=True)
    FakeAI.answers = [described()]
    notice = found.finished()
    assert notice.title == "Szkic raportu z sesji jest gotowy" and len(FakeAI.materials) == 1
    assert found.detail(notice.session)["summary"] and not found.detail(notice.session)["done"]  # wysyła dopiero człowiek

    session_log("2026-05-10 20:00").chat(*POINTS).write(logs, "2026-05-10-1.log.gz")
    found._clock.now = moment("2026-05-10 23:00")
    FakeAI.answers = [ai.AIError("Limit.")]
    assert found.finished().title == "Sesja skończona"  # nie wyszło: zwykłe powiadomienie


# ---------------------------------------------------------------- strona, konto i ikonka

@pytest.fixture
def app(settings, store, uploader, sessions):
    settings = replace(settings, session_reports=True)
    return App(settings, store, uploader.catalog, uploader, sessions=sessions)


def browser(app) -> TestClient:
    return TestClient(create_app(app), base_url=f"http://localhost:{app.settings.web_port}", headers=HEADERS,
                      raise_server_exceptions=False)


def test_whole_way_through_the_page(app, monkeypatch):
    web = browser(app)
    assert web.get("/api/status").json()["sessions"] is True
    name = web.get("/api/sessions").json()["sessions"][1]["id"]
    assert web.post("/api/sessions/settings", json={"keys": {"google": "klucz"}}).json()["ai"] is True
    assert web.post("/api/sessions/settings", json={"model": "gemini-3.6-flash"}).json()["model"] == "gemini-3.6-flash"
    assert web.get("/api/sessions/settings").json()["ai"] is True
    FakeAI.answers = [described()]
    assert web.post(f"/api/sessions/{name}/write", json={}).json()["job"]["session"] == name
    wait(app.sessions)
    assert web.get("/api/sessions/job").json()["job"]["state"] == "done"
    assert web.get(f"/api/sessions/{name}").json()["summary"] == "Drużyna obroniła bramę."
    assert web.post(f"/api/sessions/{name}", json={"title": "Inny"}).json()["title"] == "Inny"
    assert web.post(f"/api/sessions/{name}/person", json={"key": "mira", "name": "Mirka"}).json()["players"][1]["name"] == "Mirka"
    assert web.post(f"/api/sessions/{name}/person/add", json={"name": "Duch", "side": "npc"}).json()["npcs"][-1]["name"] == "Duch"
    assert "Kwestia numer 3." in web.get(f"/api/sessions/{name}/prompt").json()["text"]
    assert web.post(f"/api/sessions/{name}/answer", json={"text": "Opis: Wklejony."}).json()["summary"] == "Wklejony."
    assert web.post(f"/api/sessions/{name}/restore").json()["summary"] == "Drużyna obroniła bramę."
    assert web.post(f"/api/sessions/{name}/copied").json()["done"]["how"] == "copy"
    at = web.get(f"/api/sessions/{name}").json()["story"][5]["at"]
    kept = web.post(f"/api/sessions/{name}/cut", json={"at": at, "keep": "after"}).json()["id"]
    piece = web.get(f"/api/sessions/{kept}").json()["neighbours"][0]["id"]
    assert web.post(f"/api/sessions/{kept}/join", json={"other": piece}).json()["id"] == name
    assert web.post(f"/api/sessions/{name}/hide", json={"hidden": True}).json() == {"hidden": True}

    for answer, status in ((web.get("/api/sessions/20200101-000000"), 404), (web.get("/api/sessions/bzdura"), 404),
                           (web.post(f"/api/sessions/{name}/send"), 400),
                           (web.post("/api/sessions/settings", json={"keys": {"google": "zły"}}), 400),
                           (web.post("/api/sessions/settings", json={"keys": {"inna": "klucz"}}), 422),
                           (web.post("/api/sessions/settings", json={"model": "claude-opus-5-6"}), 400),
                           (web.post("/api/sessions/settings", json={"webhook": "x"}), 400),
                           (web.post(f"/api/sessions/{name}/cut", json={"at": "wczoraj", "keep": "after"}), 422)):
        assert answer.status_code == status


def test_page_needs_the_key_and_the_tab(app, settings):
    app.store.can_write = False
    for path in ("", "/settings", "/job", f"/{NAME}"):
        assert browser(app).get(f"/api/sessions{path}").status_code == 403
    app.store.can_write = True
    app.settings = replace(app.settings, session_reports=False)
    web = browser(app)
    assert web.get("/api/status").json()["sessions"] is False
    assert web.get("/api/sessions").status_code == 404 and web.post(f"/api/sessions/{NAME}", json={}).status_code == 404


def test_tab_shows_by_itself_only_for_the_owner(app):
    app.settings = replace(app.settings, session_reports=None, repo="Wlasciciel/skiny")
    for nick, shown in (("wlasciciel", True), ("Kasia", False), ("", False)):
        app.uploader.settings = replace(app.uploader.settings, uploader_name=nick)
        assert sessions_on(app) is shown
    assert not sessions_on(replace(app, sessions=None))


def test_env_switch(tmp_path):
    for text, value in (("", None), ("SESSION_REPORTS=", None), ("SESSION_REPORTS=tak", True), ("SESSION_REPORTS=false", False)):
        (tmp_path / ".env").write_text(text, encoding="utf-8")
        assert load_settings(tmp_path, environ={}).session_reports is value
    (tmp_path / ".env").write_text("SESSION_REPORTS=może", encoding="utf-8")
    with pytest.raises(ConfigError, match="SESSION_REPORTS"):
        load_settings(tmp_path, environ={})


def test_forgetting_the_account_forgets_ai_and_discord(app, tmp_path, monkeypatch):
    monkeypatch.setattr(discord, "check", lambda address: "Raporty")
    app.vault = make_vault(tmp_path)
    app.vault.save(Account("github_pat_x", "Kasia"))
    app.sessions.change_settings(keys={"google": "klucz", "anthropic": "sk-ant-klucz"}, webhook=WEBHOOK, auto=True,
                                 style="Krótko.")
    forget_account(app)
    left = app.sessions.settings()
    assert (left["ai"], left["keys"], left["webhook"], left["webhook_name"], left["auto"]) == (False, [], False, "", False)
    assert left["style"] == "Krótko." and left["notify"]


def test_error_log_hides_secrets(app):
    keys = "AIzaSyTajnyKlucz_123-abc, AQ.Ab8tajny_Klucz-1 oraz sk-ant-api03-tajny_Klucz-AA"
    log_error(replace(app.settings, token="klucz-do-skinów"), RuntimeError(f"{WEBHOOK} i {keys}"))
    text = (app.settings.data_dir / "errors.log").read_text(encoding="utf-8")
    assert "tajny" not in text.lower() and "webhooks/123456789012345678/*** i AIza***, AQ.*** oraz sk-ant-***" in text


def test_tray_opens_the_report(app, monkeypatch):
    opened, shown = [], []
    monkeypatch.setattr(background.webbrowser, "open", opened.append)
    monkeypatch.setattr(background, "autostart_enabled", lambda: False)
    controller = background.TrayApp(app, folder=lambda: "npc", gallery_url="http://localhost:8765")
    monkeypatch.setattr(controller, "notify", lambda title, text, error=False: shown.append(title))
    controller.notify_session(service.Notice(NAME, "Sesja skończona", "Trwała 20:00–20:20."))
    controller.open_last()
    next(item for item in controller.menu() if item.label == "Raporty z sesji").action()
    assert shown == ["Sesja skończona"]
    assert opened == [f"http://localhost:8765/#/sessions/{NAME}", "http://localhost:8765/#/sessions"]
    app.settings = replace(app.settings, session_reports=False)
    assert all(item.label != "Raporty z sesji" for item in controller.menu())


def test_watching_goes_on_after_an_error(app, monkeypatch):
    notice = service.Notice(NAME, "Sesja skończona", "")
    answers = [RuntimeError("awaria"), RuntimeError("awaria"), None, notice]
    seen, errors, shown = threading.Event(), [], []

    def finished():
        answer = answers.pop(0) if answers else None
        if isinstance(answer, Exception):
            raise answer
        return answer

    class Controller:
        gallery_url = "http://localhost:8765"

        def notify_session(self, found):
            shown.append(found)
            seen.set()

    monkeypatch.setattr(background, "SESSION_CHECK", 0.001)
    monkeypatch.setattr(background, "log_error", lambda settings, error: errors.append(error))
    monkeypatch.setattr(app.sessions, "finished", finished)
    background.watch_sessions(app, Controller())
    assert seen.wait(5) and shown == [notice] and len(errors) == 1  # ten sam błąd zapisany raz
