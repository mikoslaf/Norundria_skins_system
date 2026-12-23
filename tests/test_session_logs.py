"""Odczyt logów gry: rozpoznawanie linii, pliki spakowane i dopisywane, północ, ucięte archiwa."""

import gzip
import os
import sys
import time
from datetime import datetime, timedelta

import pytest

from fake_logs import NARRATOR, TEAM, Log, moment
from norundria_skins.sessions import logs
from norundria_skins.sessions.logs import Logs, parse


@pytest.mark.parametrize("message, expected", [
    ("[L][BaldrikMiedziobrody][Kasia_K](wsp): Witajcie. *siada przy ogniu*",
     {"kind": "say", "who": "BaldrikMiedziobrody", "nick": "Kasia_K", "how": "L", "speech": "wsp",
      "text": "Witajcie. *siada przy ogniu*"}),
    ("[K][&6Mira§r][Tomek99](elf):  Uwaga!  ", {"kind": "say", "who": "Mira", "nick": "Tomek99", "how": "K",
                                                "speech": "elf", "text": "Uwaga!"}),
    ("[S][Mira][Tomek99]: Cicho", {"kind": "say", "who": "Mira", "nick": "Tomek99", "how": "S", "speech": "",
                                   "text": "Cicho"}),
    ("*[Baldrik Miedziobrody] podnosi topór.*", {"kind": "me", "who": "Baldrik Miedziobrody", "text": "podnosi topór."}),
    ("**[Mira] Na stole leży list.**", {"kind": "do", "who": "Mira", "text": "Na stole leży list."}),
    ("[LocalNar][Brama otwiera się z hukiem.]", {"kind": "nar", "how": "Local", "text": "Brama otwiera się z hukiem."}),
    ("[PrivNar][Słyszysz szept.]", {"kind": "nar", "how": "Priv", "text": "Słyszysz szept."}),
    ("[GlobalNar][Nad krainą zapada zmrok.]", {"kind": "nar", "how": "Global", "text": "Nad krainą zapada zmrok."}),
    ("Dodałeś 3 punktów graczowi Kasia_K!", {"kind": "points", "nick": "Kasia_K", "text": "3", "how": ""}),
    ("Dodałeś -9 punktów graczowi Kasia_K!", {"kind": "points", "nick": "Kasia_K", "text": "-9", "how": ""}),
    ("Dodałeś 3 punktów graczowi Kasia_K! Opis:  Napad na bramę",
     {"kind": "points", "nick": "Kasia_K", "text": "3", "how": "Opis: Napad na bramę"}),
    ("[OOC][Mistrz]:(punkty dodaj Kasia_K 3 Napad na bramę)", {"kind": "title", "nick": "Mistrz", "text": "Napad na bramę"}),
    ("[OOC][Mistrz]:(- /Punkty daj Kasia_K 3 Napad (część 2))",
     {"kind": "title", "nick": "Mistrz", "text": "Napad (część 2)"}),
    ("[OOC][Mistrz]:(Tytuł: Napad (część 2)", {"kind": "title", "nick": "Mistrz", "text": "Napad (część 2)"}),
    ("[OOC][Mistrz]: tytuł sesji – Napad na bramę", {"kind": "title", "nick": "Mistrz", "text": "Napad na bramę"}),
    ("[L][Kapitan_Borys][Mistrz](wsp): punkty dodaj Kasia_K 3 Napad na bramę",
     {"kind": "title", "nick": "Mistrz", "text": "Napad na bramę"}),
    ("Przekazałeś do Kasia_K: Sztylet x 1", {"kind": "gave", "nick": "Kasia_K", "text": "Sztylet x 1"}),
    ("Otrzymałeś od Tomek99: 10 arjonów x 2", {"kind": "got", "nick": "Tomek99", "text": "10 arjonów x 2"}),
    ("Kasia_K przekazuje do Tomek99: Chleb x 3", {"kind": "paid", "nick": "Kasia_K", "who": "Tomek99",
                                                  "text": "Chleb x 3"}),
    ("Pomyślnie zmieniono nazwę!", {"kind": "renamed"}),
    ("Wartownik_2 dołącza do walki", {"kind": "fights", "who": "Wartownik_2"}),
    ("Wartownik_2 - padł nieprzytomny od ran", {"kind": "faints", "who": "Wartownik_2"}),
    ("Walka skończona - brak przytomnych uczestników.", {"kind": "over"}),
])
def test_known_lines(message, expected):
    assert parse(message) == expected


@pytest.mark.parametrize("message", [
    "[OOC][Kasia_K]: zaraz wracam", "[Tomek99 -> ja]: prywatna wiadomość", "[ja -> Tomek99]: odpowiedź",
    "[OOC][Kasia_K]:(jaki tytuł miała sesja?)", "[OOC][Kasia_K]:(punkty daj mi, proszę)", "[Tomek99 -> ja]: Tytuł: sekret",
    "[+] Kasia_K", "[-] Kasia_K", "*Szepcze coś.*", "Tura Wartownik_2", "Następna tura", "Atak nieudany",
    "Riposta udana", "Kasia_K wylosował 19 ( 1 do 30 ) + 2", "Teleported Kasia_K to Mistrz",
    "[L][Mira][Tomek99](wsp): ", "Kasia_K <- Wartownik_2 (Blok tarczą)", "Atak udany - 5 Kondycji od Pięść(1) + 0",
])
def test_other_lines_never_leave_the_file(message):
    """Rozmowy poza fabułą, wiadomości prywatne i technikalia odpadają przy odczycie."""
    assert parse(message) is None


@pytest.mark.parametrize("message, wounds, back", [
    # narrator, starszy serwer: widać wartości rzutów
    ("Atak udany - 4 [x2]Obrażeń od Miecz jednoręczny(4) + Siła(3) + Umiejętności(2) - Pancerz(5) + 0", "4", ""),
    ("Kontratak udany - 2 Obrażeń od Pięść(1) + Siła(1) + 0", "2", "back"),
    ("Atak ledwo udany - 0 Obrażeń od Łuk(4) + Umiejętności(1) - Pancerz(23) + 0", "0", ""),
    # gracz: zamiast wartości same zakresy
    ("Atak udany - 23 Obrażeń od Miecz dwuręczny(1 do 12) + Siła + Umiejętności + Broń(1) + 0", "23", ""),
    ("Atak częściowo udany - 6|12 [1/2][1/1 p.ręka]Obrażeń od Łuk refleksyjny(1 do 8) + Umiejętności + 0", "6", ""),
    # najnowszy serwer: sam wynik
    ("Atak ledwo udany - 1 Obrażeń", "1", ""),
    ("Atak udany - 1|3 [1/2][1/1 p.ręka]Obrażeń", "1", ""),
    ("Kontratak częściowo udany - 7 [x2]Obrażeń", "7", "back"),
])
def test_hits_from_every_version_and_role(message, wounds, back):
    assert parse(message) == {"kind": "hit", "text": wounds, "how": back}


@pytest.mark.parametrize("message", ["Kasia_K -> Wartownik_2 (Atak)", "Kasia_K -> Wartownik_2 (Półmieczowanie)"])
def test_attacks(message):
    assert parse(message) == {"kind": "attack", "who": "Kasia_K", "nick": "Wartownik_2"}


def reader(folder, **options) -> Logs:
    found = Logs(lambda: [folder], **options)
    found.refresh()
    return found


def texts(found: Logs) -> list[str]:
    return [event.text for event in found.timeline() if event.kind == "say"]


def test_files_make_one_timeline_whatever_their_numbers(tmp_path):
    Log("2026-05-08 23:50").say("Mira", "Tomek99", "przed północą").write(tmp_path, "2026-05-08-7.log.gz")
    Log("2026-05-09 00:05", account="").say("Mira", "Tomek99", "po północy").write(tmp_path, "2026-05-09-1.log.gz")
    Log("2026-05-08 18:00").say("Mira", "Tomek99", "wieczorem").quit().write(tmp_path, "2026-05-08-12.log")
    Log("2026-05-09 12:00").say("Mira", "Tomek99", "dziś").write(tmp_path, "latest.log")
    Log("2026-05-09 12:00").say("Mira", "Tomek99", "dziś").write(tmp_path, "debug.log")  # ten sam czat drugi raz
    Log("2026-05-09 12:00").say("Mira", "Tomek99", "dziś").write(tmp_path, "debug-1.log.gz")

    found = reader(tmp_path)

    assert texts(found) == ["wieczorem", "przed północą", "po północy", "dziś"]
    assert found.accounts() == {NARRATOR}
    assert [event.kind for event in found.timeline()].count("stop") == 1


def test_polish_letters_in_both_encodings_and_english_months(tmp_path):
    Log("2026-10-01 20:00").say("Mira", "Tomek99", "Zażółć gęślą jaźń").write(tmp_path, "2026-10-01-1.log.gz")
    Log("2026-10-02 20:00").say("Mira", "Tomek99", "Pchnąć w tę łódź").write(tmp_path, "2026-10-02-1.log.gz", "utf-8")
    english = Log("2026-10-03 20:00").say("Mira", "Tomek99", "Po angielsku").text().replace("paź.", "Oct")
    (tmp_path / "2026-10-03-1.log").write_text(english, encoding="utf-8")

    assert texts(reader(tmp_path)) == ["Zażółć gęślą jaźń", "Pchnąć w tę łódź", "Po angielsku"]


def test_game_writing_right_now_is_read_piece_by_piece(tmp_path):
    log = Log("2026-05-09 20:00").say("Mira", "Tomek99", "pierwsza")
    log.write(tmp_path, "latest.log")
    found = reader(tmp_path)
    version = found.version
    found.refresh()
    assert texts(found) == ["pierwsza"] and found.version == version  # nic nowego

    row = log.say("Mira", "Tomek99", "druga").rows[-1].encode("cp1250")
    with (tmp_path / "latest.log").open("ab") as handle:
        handle.write(row[:60])  # gra zapisała dopiero pół linii
    found.refresh()
    assert texts(found) == ["pierwsza"]
    with (tmp_path / "latest.log").open("ab") as handle:
        handle.write(row[60:] + b"\r\n")
    found.refresh()
    assert texts(found) == ["pierwsza", "druga"] and found.version > version


def test_rotation_does_not_repeat_or_lose_lines(tmp_path):
    """O północy i przy starcie gra pakuje latest.log pod inną nazwą i zaczyna nowy."""
    log = Log("2026-05-09 23:50").say("Mira", "Tomek99", "stary plik")
    path = log.write(tmp_path, "latest.log")
    found = reader(tmp_path)
    log.say("Mira", "Tomek99", "ostatnia przed północą").write(tmp_path, "2026-05-09-1.log.gz")
    path.unlink()
    Log("2026-05-10 00:00", account="").say("Mira", "Tomek99", "nowy plik").write(tmp_path, "latest.log")
    found.refresh()
    assert texts(found) == ["stary plik", "ostatnia przed północą", "nowy plik"]


def test_cut_off_archive_gives_what_it_can(tmp_path):
    log = Log("2026-05-09 20:00").talk(TEAM, 400)
    data = gzip.compress(log.text().encode("cp1250"))
    (tmp_path / "2026-05-09-1.log.gz").write_bytes(data[:len(data) // 2])
    (tmp_path / "2026-05-09-2.log.gz").write_bytes(b"to nie jest archiwum")
    found = reader(tmp_path)
    assert found.ready and 0 <= len(texts(found)) < 400
    (tmp_path / "2026-05-09-1.log.gz").write_bytes(data)  # gra skończyła pakować
    found.refresh()
    assert len(texts(found)) == 400


def test_long_file_is_read_in_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(logs, "_BLOCK", 1000)  # linie wypadają na granicach bloków
    Log("2026-05-09 20:00").talk(TEAM, 200).quit().write(tmp_path, "2026-05-09-1.log.gz")
    found = reader(tmp_path)
    assert len(texts(found)) == 200 and [event.kind for event in found.timeline()][-1] == "stop"


def test_two_games_at_once_do_not_double_the_chat(tmp_path):
    """Drugie konto narratora w osobnym folderze gry widzi ten sam czat."""
    first = Log("2026-05-09 20:00").say("Mira", "Tomek99", "raz", "tak", "tak")
    first.write(tmp_path / "a", "latest.log")
    second = Log("2026-05-09 20:00", account="Mistrz_v2")
    second.at += timedelta(seconds=1)
    second.say("Mira", "Tomek99", "raz", "tak", "tak").write(tmp_path / "b", "latest.log")
    found = Logs(lambda: [tmp_path / "a", tmp_path / "b", tmp_path / "nie ma"])
    found.refresh()
    assert texts(found) == ["raz", "tak", "tak"]  # powtórzenie w jednym logu zostaje
    assert found.accounts() == {NARRATOR, "Mistrz_v2"}


def test_only_recent_files_when_asked(tmp_path):
    Log("2026-05-09 20:00").say("Mira", "Tomek99", "stara").write(tmp_path, "2026-05-09-1.log.gz")
    fresh = Log("2026-05-09 20:00").say("Mira", "Tomek99", "świeża").write(tmp_path, "latest.log")
    os.utime(fresh, (time.time(), time.time()))
    assert texts(reader(tmp_path, newer_than=timedelta(days=3))) == ["świeża"]


def test_progress_reaches_the_end(tmp_path):
    for day in range(1, 5):
        Log(f"2026-05-0{day} 20:00").talk(TEAM, 20).write(tmp_path, f"2026-05-0{day}-1.log.gz")
    seen = []
    Logs(lambda: [tmp_path]).refresh(lambda done, total: seen.append((done, total)))
    assert len(seen) == 4 and seen[0][0] == 0 and [done for done, _ in seen] == sorted(done for done, _ in seen)
    assert all(done < total for done, total in seen)


@pytest.mark.skipif(sys.platform != "win32", reason="Blokady plików w Windows")
def test_game_can_rename_the_file_while_we_read(tmp_path):
    path = Log("2026-05-09 20:00").say("Mira", "Tomek99", "raz").write(tmp_path, "latest.log")
    with logs.open_shared(path) as handle:
        path.rename(tmp_path / "2026-05-09-1.log")
        assert b"raz" in handle.read()
    with pytest.raises(OSError):
        logs.open_shared(tmp_path / "nie ma.log")


def test_moments_keep_milliseconds(tmp_path):
    log = Log("2026-05-09 20:00")
    log.at = datetime(2026, 5, 9, 20, 0, 5, 123000)
    log.say("Mira", "Tomek99", "raz").write(tmp_path, "latest.log")
    assert reader(tmp_path).timeline()[-1].at == datetime(2026, 5, 9, 20, 0, 5, 123000) > moment("2026-05-09 20:00")
