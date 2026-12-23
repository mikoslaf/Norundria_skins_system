"""Jedna sesja z logów: granice, obsada, walka, nagrody, zapis dla AI i tekst na Discorda."""

from datetime import timedelta

import pytest

from fake_logs import NARRATOR, TEAM, Log, moment
from norundria_skins.sessions import detect, report
from norundria_skins.sessions.detect import NPC, PLAYER, Accounts, Names
from norundria_skins.sessions.logs import Logs


class Read:
    """Sesje z podanych logów, razem z tym, co potrzebne do raportu."""

    def __init__(self, folder, *found: Log, split=(), join=None, fixed=None):
        for number, log in enumerate(found, 1):
            log.write(folder, f"{log.at:%Y-%m-%d}-{number}.log.gz")
        logs = Logs(lambda: [folder])
        logs.refresh()
        self.timeline = logs.timeline()
        self.own = Accounts(logs.accounts())
        self.names = Names(self.timeline, self.own)
        self.sessions = detect.find(self.timeline, self.own, split, join or {})
        self.session = self.sessions[0]
        self.cast = detect.cast(self.session, self.own, self.names, fixed or {})

    def side(self, side):
        return [person.name for person in self.cast.side(side)]

    def story(self):
        return report.story(self.session, self.cast, self.names, self.own)

    def transcript(self):
        return report.transcript(self.story())

    def rewards(self):
        return report.rewards(self.session, self.cast, self.names, self.own)

    def fight(self):
        return [line.text for line in self.story() if line.kind == "fight"]


# ---------------------------------------------------------------- granice sesji

def test_one_session_across_restart_midnight_and_long_break(tmp_path):
    """Ktoś stracił połączenie, gra padła, minęła północ i była przerwa: to wciąż jedna sesja."""
    first = Log("2026-05-08 22:00").talk(TEAM, 60).quit()
    second = Log(f"{first.at + timedelta(minutes=6):%Y-%m-%d %H:%M}").talk(TEAM, 40)  # powrót po awarii gry
    third = Log(f"{second.at + timedelta(minutes=50):%Y-%m-%d %H:%M}").talk(TEAM, 60).quit()  # długa, ale ci sami
    after_midnight = Log("2026-05-09 00:03", account="").talk(TEAM, 40)
    read = Read(tmp_path, first, second, third, after_midnight)
    assert [session.lines for session in read.sessions] == [200]
    assert read.session.id == "20260508-220020" and read.session.end.date().isoformat() == "2026-05-09"
    pauses = [line.text for line in read.story() if line.kind == "pause"]
    assert len(pauses) == 1 and pauses[0].startswith("Przerwa: 5")  # krótkie wyjścia z gry niczego nie przerywają


def test_two_sessions_with_different_people_one_evening(tmp_path):
    others = {"Ola7": "Brunhilda", "Piotrek": "Doran", NARRATOR: "Handlarz"}
    read = Read(tmp_path, Log("2026-05-08 18:00").talk(TEAM, 60).wait(27).talk(others, 60))
    assert [session.lines for session in read.sessions] == [60, 60]


def test_long_break_joins_only_the_same_people(tmp_path):
    lonely = Log("2026-05-08 18:00").talk({"Kasia_K": "Baldrik"}, 3).wait(55).talk(TEAM, 60)
    assert [session.lines for session in Read(tmp_path, lonely).sessions] == [3, 60]


def test_break_longer_than_the_limit_starts_a_new_session(tmp_path):
    read = Read(tmp_path, Log("2026-05-08 18:00").talk(TEAM, 60).wait(80).talk(TEAM, 60))
    assert len(read.sessions) == 2


def test_parts_from_different_days_can_be_joined_over_another_session(tmp_path):
    friday = Log("2026-05-08 20:00").talk(TEAM, 60)
    between = Log("2026-05-09 12:00").talk({"Ola7": "Brunhilda", "Piotrek": "Doran"}, 30)
    saturday = Log("2026-05-09 20:00").talk(TEAM, 40)
    apart = Read(tmp_path, friday, between, saturday).sessions
    assert [session.lines for session in apart] == [60, 30, 40]

    read = Read(tmp_path, join={apart[2].start: apart[0].end})
    assert [session.lines for session in read.sessions] == [100, 30]
    whole = read.session
    assert whole.id == apart[0].id and len(whole.parts) == 2 and report.date_label(whole) == "08.05.2026 i 09.05.2026"
    assert whole.holds(detect.anchor(apart[2].id)) and not whole.holds(detect.anchor(apart[1].id))
    assert all(event.who not in ("Brunhilda", "Doran") for event in whole.events)
    assert "[przerwa w grze]" in read.transcript() and any(line.text == "Przerwa: 23 godz. 40 min" for line in read.story())


def test_manual_split_wins_over_everything(tmp_path):
    whole = Read(tmp_path, Log("2026-05-08 20:00").talk(TEAM, 60)).session
    border = whole.events[20].at
    parts = Read(tmp_path, split={border}).sessions
    assert [session.lines for session in parts] == [20, 40] and parts[1].start == border
    assert [s.lines for s in Read(tmp_path, split={border}, join={border: whole.start}).sessions] == [60]


def test_rewards_given_after_the_last_word_belong_to_the_session(tmp_path):
    log = Log("2026-05-08 20:00").talk(TEAM, 30).wait(12).chat("Dodałeś 3 punktów graczowi Kasia_K!")
    log.wait(60).chat("Dodałeś 5 punktów graczowi Tomek99!")  # dużo później: to już inna sprawa
    assert Read(tmp_path, log).rewards() == ["3 punkty: Baldrik Miedziobrody"]


# ---------------------------------------------------------------- kto prowadził i kto był

@pytest.mark.parametrize("voices, renames, points, mine", [
    (["Kapitan"], 0, 0, False), (["Kapitan"], 0, 1, True), (["Kapitan", "Kupiec", "Wójt"], 0, 0, True),
    (["Kapitan", "Kupiec"], 0, 0, False), (["Kapitan", "Kupiec"], 2, 0, True),
])
def test_who_runs_the_session(tmp_path, voices, renames, points, mine):
    log = Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 20)
    for voice in voices:
        log.say(voice, NARRATOR, "Słucham?")
    log.chat(*["Pomyślnie zmieniono nazwę!"] * renames, *["Dodałeś 3 punktów graczowi Kasia_K!"] * points)
    read = Read(tmp_path, log)
    assert read.session.mine is mine


def test_part_cut_off_by_hand_keeps_its_narrator(tmp_path):
    """Punkty są dopiero na końcu, więc początek sam wyglądałby na cudzą sesję."""
    log = Log("2026-05-08 20:00").talk(TEAM, 60).chat("Dodałeś 3 punktów graczowi Kasia_K!")
    border = Read(tmp_path, log).session.events[30].at
    read = Read(tmp_path, split={border})
    assert [session.mine for session in read.sessions] == [True, True]
    assert read.side(PLAYER) == ["Baldrik Miedziobrody", "Mira"] and read.side(NPC) == ["Kapitan Borys"]


def run_by_narrator(log: Log) -> Log:
    return log.say("Kapitan_Borys", NARRATOR, "Stać!").say("Wójt", NARRATOR, "Proszę.").say("Kupiec", NARRATOR, "Tanio!")


def test_narrators_characters_and_players_characters(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "BaldrikMiedziobrody", "Tomek99": "Mira"}, 30))
    log.say("Wieszczka", "Mistrz_v2", "Widzę cię.")  # drugie konto narratora
    log.say("Łotr", "Drugi_Narrator", "Oddawaj!")
    log.chat("*[Baldrik Miedziobrody] podnosi topór.*", "*[Tomek99] kiwa głową.*", "*[Stary Wilk] warczy.*")
    read = Read(tmp_path, log)
    assert read.side(PLAYER) == ["Baldrik Miedziobrody", "Mira"]  # pisownia ze spacją wzięta z akcji
    assert set(read.side(NPC)) == {"Kapitan Borys", "Wójt", "Kupiec", "Wieszczka", "Łotr", "Stary Wilk"}
    assert "* Mira kiwa głową." in read.transcript()  # gracz bez ustawionej postaci w /me to jego postać z rozmowy


def test_player_with_several_characters_is_told_apart_from_a_second_narrator(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30))
    for who in ("Rurik", "Bjorn", "Freya"):
        log.say(who, "Tomek99", "Jestem.").say(f"{who}_NPC", "Pomocnik", "Też jestem.")
    read = Read(tmp_path, log.chat("Dodałeś 3 punktów graczowi Tomek99!"))
    assert read.side(PLAYER) == ["Baldrik", "Rurik", "Bjorn", "Freya"]  # punkty dostaje gracz
    assert {"Rurik NPC", "Bjorn NPC", "Freya NPC"} < set(read.side(NPC))


def test_own_character_is_a_participant_in_someone_elses_session(tmp_path):
    """Gdy właściciel programu tylko gra, jego postać jest uczestnikiem, a NPC to postacie prowadzącego."""
    log = Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik", NARRATOR: "Rurik"}, 30)
    for who in ("Kapłan", "Strażnik", "Herold"):
        log.say(who, "Prowadzacy", "Mówię.")
    log.chat("Mistrz -> Szkielet_1 (Atak)", "Atak udany - 8 Obrażeń od Miecz(1 do 12) + Siła + 0",
             "Otrzymałeś od Prowadzacy: Amulet x 1", "Przekazałeś do Kasia_K: 5 arjonów x 2")
    read = Read(tmp_path, log)
    assert read.side(PLAYER) == ["Baldrik", "Rurik"]
    assert set(read.side(NPC)) == {"Kapłan", "Strażnik", "Herold", "Szkielet"}  # jeden przeciwnik: bez numeru
    assert "Rurik – zadane rany: 1" in read.fight()[-1]
    assert read.rewards() == ["+Amulet, −10 arjonów"]  # w cudzej sesji log pokazuje tylko własne rzeczy


def test_player_character_that_only_acts_is_still_a_participant(tmp_path):
    """Bez ani jednego słowa w tej sesji. Czyja to postać, wiadomo z innych sesji."""
    earlier = Log("2026-05-01 20:00").talk({"Kasia_K": "Baldrik", NARRATOR: "Stary_Wilk"}, 6)
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Tomek99": "Mira"}, 30))
    log.chat("*[Baldrik] milczy.*", "*[Stary Wilk] warczy.*", "*[Kruk] kracze.*", "Dodałeś 2 punktów graczowi Kasia_K!")
    read = Read(tmp_path, earlier, log)
    cast = detect.cast(read.sessions[1], read.own, read.names)
    assert [person.name for person in cast.side(PLAYER)] == ["Mira", "Baldrik"] and cast.unknown == []
    assert {"Stary Wilk", "Kruk"} < {person.name for person in cast.side(NPC)}
    assert report.rewards(read.sessions[1], cast, read.names, read.own) == ["2 punkty: Baldrik"]


def test_corrections_and_names_from_other_sessions(tmp_path):
    earlier = Log("2026-05-01 20:00").talk({"Kasia_K": "Baldrik"}, 5).chat("*[Baldrik] wstaje.*")
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Tomek99": "Mira"}, 30))
    log.chat("Dodałeś 2 punktów graczowi Tomek99!", "Dodałeś 2 punktów graczowi Kasia_K!",
             "Dodałeś 2 punktów graczowi Nowy_1!")
    read = Read(tmp_path, earlier, log)
    session = read.sessions[1]
    cast = detect.cast(session, read.own, read.names, {"mira": {"name": "Mira z Doliny"}, "wójt": {"side": PLAYER}})
    assert [person.name for person in cast.side(PLAYER)] == ["Mira z Doliny", "Wójt", "Baldrik", "Nowy_1"]


def masked(log: Log, number: int, lines: int = 3) -> Log:
    return log.say("Zamaskowany", f"Zamaskowany{number}", *["Milcz."] * lines)


def test_mask_and_its_silent_player(tmp_path):
    """Punkty dostał ktoś, kto pod swoim imieniem nic nie powiedział: to on nosił maskę."""
    log = masked(run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30)), 13)
    log.chat("*[Zamaskowany13] ucieka.*", "Dodałeś 3 punktów graczowi Kasia_K!", "Dodałeś 3 punktów graczowi Tomek99!")
    read = Read(tmp_path, log)
    assert read.side(PLAYER) == ["Baldrik", "Zamaskowany"] and read.cast.unknown == []
    assert read.rewards() == ["3 punkty dla każdego"] and "* Zamaskowany ucieka." in read.transcript()


def test_mask_with_a_visible_nick_does_not_give_the_player_away(tmp_path):
    """Czasem gra zostawia przy masce zwykły nick. Program wie wtedy, kto ją nosił, ale raport tego nie zdradza."""
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30)).say("Zamaskowany", "Tomek99", "Cicho.")
    log.chat("*[Tomek99] chowa się w cieniu.*", *(f"Dodałeś 3 punktów graczowi {nick}!" for nick in ("Kasia_K", "Tomek99")))
    read = Read(tmp_path, log)
    assert read.side(PLAYER) == ["Baldrik", "Zamaskowany"] and read.cast.unknown == []
    assert [person.nick for person in read.cast.side(PLAYER)] == ["Kasia_K", "Tomek99"]  # narrator to widzi
    assert "Zamaskowany: Cicho." in read.transcript() and "* Zamaskowany chowa się w cieniu." in read.transcript()
    assert read.rewards() == ["3 punkty dla każdego"] and "Tomek99" not in read.transcript()


def test_mask_of_a_player_who_also_speaks_as_themselves(tmp_path):
    people = {"Kasia_K": "Baldrik", "Tomek99": "Mira"}
    log = masked(run_by_narrator(Log("2026-05-08 20:00").talk(people, 30)), 2)
    log.say("Zamaskowany", "Tomek99", "Cicho.").say("Zamaskowany", "Ola7", "Cicho!").say("Zamaskowany", NARRATOR, "Hej!")
    log.chat("Dodałeś 4 punktów graczowi Kasia_K!", "Dodałeś 3 punktów graczowi Tomek99!")
    read = Read(tmp_path, log)
    assert set(read.side(PLAYER)) == {"Baldrik", "Mira", "Zamaskowany 1", "Zamaskowany 3"}
    assert {"Zamaskowany 2", "Zamaskowany 4"} < set(read.side(NPC))  # bez nagrody i z konta narratora
    assert read.rewards() == ["4 punkty: Baldrik", "3 punkty: Mira"]  # postać bez maski jest ważniejsza


def test_masked_is_only_the_name_given_by_the_game(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30))
    log.chat("*[Zamaskowany_jeździec] dobywa miecza.*", "Kasia_K -> Zamaskowany_zbir2 (Atak)")
    read = Read(tmp_path, log)
    assert read.side(PLAYER) == ["Baldrik"]
    assert {"Zamaskowany jeździec", "Zamaskowany zbir"} < set(read.side(NPC))


def test_silent_player_who_fought_and_got_points_is_a_participant(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30))
    read = Read(tmp_path, log.chat("Nowy_1 -> Szkielet (Atak)", "Dodałeś 3 punktów graczowi Nowy_1!"))
    assert read.side(PLAYER) == ["Baldrik", "Nowy_1"] and "Szkielet" in read.side(NPC)


def test_mask_nobody_was_rewarded_for_is_the_narrator(tmp_path):
    log = masked(run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30)), 13)
    read = Read(tmp_path, log.chat("Dodałeś 3 punktów graczowi Kasia_K!"))
    assert read.side(PLAYER) == ["Baldrik"] and "Zamaskowany" in read.side(NPC)


def test_several_masks_are_left_for_the_narrator_to_decide(tmp_path):
    log = masked(masked(run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30)), 13), 7)
    log.chat("Dodałeś 3 punktów graczowi Kasia_K!", "Dodałeś 4 punktów graczowi Tomek99!")
    read = Read(tmp_path, log)
    assert read.cast.unknown == ["Tomek99"] and set(read.side(PLAYER)) == {"Baldrik", "Zamaskowany 13", "Zamaskowany 7"}
    assert read.rewards() == ["4 punkty: Tomek99", "3 punkty: Baldrik"]


# ---------------------------------------------------------------- walka

# Ta sama walka w trzech zapisach: narrator na starszym serwerze, gracz i najnowszy serwer.
OLD = ("Kasia_K wylosował 19 ( 1 do 30 ) + Walka bronią sieczną(10) + Mistrz wojny:Wojownik(3) + Postawa(1) + 0",
       "Atak udany - {} [x2]Obrażeń od Miecz jednoręczny(4) + Siła(3) + Umiejętności(2) - Pancerz(3) + 0")
PLAYERS = ("Kasia_K wylosował 19 ( 1 do 30 ) + Walka bronią sieczną + Mistrz wojny:Wojownik + Postawa(1) + 0",
           "Atak udany - {} Obrażeń od Miecz jednoręczny(1 do 12) + Siła + Umiejętności - Pancerz(100) + Broń(1) + 0")
NEWEST = ("Kasia_K wylosował 19 ( 1 do 30 ) + modyfikatory", "Atak udany - {}|99 [1/2][1/1 p.ręka]Obrażeń")


def fight(log: Log, style: tuple[str, str], heading: str = "Inicjatywa:") -> Log:
    roll, hit = style
    log.chat("Wartownik_1 dołącza do walki", "Wartownik_2 dołącza do walki", "Kasia_K dołącza do walki",
             heading, "Kasia_K(21), Wartownik_1(12), Wartownik_2(3),", "Tura Kasia_K",
             "Kasia_K -> Wartownik_1 (Atak)", "Kasia_K <- Wartownik_1 (Blok tarczą)", roll, hit.format(5))
    log.say("BaldrikMiedziobrody", "Kasia_K", "Giń!")
    log.chat("Wartownik_2 -> Kasia_K (Atak)", "Wartownik_2 <- Kasia_K (Unik)", roll, "Atak nieudany",
             "Wartownik_2 -> Kasia_K (Półmieczowanie)", "Brak reakcji", roll, hit.format(7),
             "Wartownik_2 -> Kasia_K (Atak)", "Wartownik_2 <- Kasia_K (Kontratak)", roll,
             hit.format(9).replace("Atak", "Kontratak"),
             "Kasia_K -> Wartownik_1 (Atak)", "Kasia_K <- Wartownik_1 (Riposta)", roll, "Riposta udana",
             "Kasia_K -> Wartownik_1 (Atak)", "Brak reakcji", roll, hit.format(11),
             "Wartownik_1 - padł nieprzytomny od ran", "Wartownik_1 - pominięty, nieprzytomny od ran",
             "Wartownik_2 opuszcza walkę.")
    return log


@pytest.mark.parametrize("style, heading", [(OLD, "Inicjatywa:"), (PLAYERS, "Inicjatywa:"), (NEWEST, "Inicjatywa")])
def test_fight_reads_the_same_in_every_format(tmp_path, style, heading):
    log = run_by_narrator(Log("2026-05-08 20:00", step=5).talk({"Kasia_K": "BaldrikMiedziobrody"}, 30))
    read = Read(tmp_path, fight(log, style, heading).say("BaldrikMiedziobrody", "Kasia_K", "Po wszystkim."))
    assert read.fight() == [
        "Zaczyna się walka. Biorą w niej udział: Wartownik (2), Baldrik Miedziobrody.",
        "Wartownik 1 pada bez przytomności. Ostatni cios: Baldrik Miedziobrody.",
        "Bilans walki: Wartownik (2) – zadane rany: 1, otrzymane: 3 (25 obrażeń), nieprzytomni: 1; "
        "Baldrik Miedziobrody – zadane rany: 3, otrzymane: 1 (7 obrażeń)."]
    assert "Wartownik (2)" in read.side(NPC)
    text = read.transcript()
    assert "wylosował" not in text and "Kasia_K" not in text and "modyfikatory" not in text
    lines = text.splitlines()
    assert lines[-1] == "Baldrik Miedziobrody: Po wszystkim." and lines[-2].startswith("[walka] Bilans walki")


def test_players_without_a_word_still_take_part_in_the_fight(tmp_path):
    earlier = Log("2026-05-01 20:00").talk({"Tomek99": "Mira"}, 5)
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30))
    log.chat("Tomek99 -> Mistrz (Atak)", "Atak udany - 0 Obrażeń", "Mistrz -> Tomek99 (Atak)", "Atak udany - 4 Obrażeń",
             "Tomek99 - padł nieprzytomny od ran")
    read = Read(tmp_path, earlier, log)
    cast = detect.cast(read.sessions[1], read.own, read.names)
    assert [person.name for person in cast.side(PLAYER)] == ["Baldrik", "Mira"]
    lines = [line.text for line in report.story(read.sessions[1], cast, read.names, read.own) if line.kind == "fight"]
    assert lines[1] == "Mira pada bez przytomności. Ostatni cios: postać narratora."
    assert "Mira – zadane rany: 0, otrzymane: 1 (4 obrażenia), utrata przytomności" in lines[2]


def test_two_fights_and_joining_without_fighting(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00").talk({"Kasia_K": "Baldrik"}, 30))
    log.chat("Wilk_1 dołącza do walki", "Wilk_1 opuszcza walkę.").wait(3)  # próba narratora, nie walka
    log.chat("Walka skończona - brak przytomnych uczestników.")
    for _ in range(2):
        log.chat("Kasia_K -> Wilk_1 (Atak)", "Atak udany - 3 Obrażeń", "Walka skończona - brak przytomnych uczestników.")
        log.say("Baldrik", "Kasia_K", "Uf.")
    assert [text.split(".")[0].split(":")[0] for text in Read(tmp_path, log).fight()] == [
        "Zaczyna się walka", "Bilans walki", "Zaczyna się walka", "Bilans walki"]


# ---------------------------------------------------------------- nagrody

def rewarded(tmp_path, *messages, people=None) -> list[str]:
    log = run_by_narrator(Log("2026-05-08 20:00").talk(people or {"Kasia_K": "Baldrik", "Tomek99": "Mira"}, 30))
    return Read(tmp_path, log.chat(*messages)).rewards()


def test_points(tmp_path):
    assert rewarded(tmp_path / "1", "Dodałeś 3 punktów graczowi Kasia_K!",
                    "Dodałeś 3 punktów graczowi Tomek99!") == ["3 punkty dla każdego"]
    assert rewarded(tmp_path / "2", "Dodałeś 3 punktów graczowi Kasia_K!") == ["3 punkty: Baldrik"]
    assert rewarded(tmp_path / "3", "Dodałeś 1 punktów graczowi Kasia_K!", "Dodałeś 12 punktów graczowi Tomek99!",
                    "Dodałeś -7 punktów graczowi Tomek99!") == ["5 punktów: Mira", "1 punkt: Baldrik"]
    assert rewarded(tmp_path / "4", "Dodałeś 9 punktów graczowi Kasia_K!",
                    "Dodałeś -9 punktów graczowi Kasia_K!") == []


def told(folder, *messages) -> str:
    log = run_by_narrator(Log("2026-05-08 20:00")).talk(TEAM, 30).chat(*messages)
    read = Read(folder, log)
    return report.title(read.session, read.own)


def award(nick: str, text: str, count: int = 3) -> str:
    return f"Dodałeś {count} punktów graczowi {nick}!{text}"


def test_title_given_with_the_points(tmp_path):
    assert told(tmp_path / "1", award("Kasia_K", ""), award("Tomek99", "")) == ""
    assert told(tmp_path / "2", award("Cichy_7", " Bonus za pomysł z drabiną"), award("Kasia_K", " Napad na bramę"),
                award("Tomek99", " Napad na bramę")) == "Napad na bramę"  # ten sam opis u większości
    assert told(tmp_path / "3", award("Kasia_K", " Pomyłka w liczbie", -3), award("Kasia_K", " Narada")) == "Narada"


def test_title_from_a_command_that_reached_the_chat(tmp_path):
    def typed(nick: str, text: str) -> str:
        return f"[L][Kapitan_Borys][{nick}]: punkty dodaj Kasia_K 3 {text}"

    assert told(tmp_path / "1", typed("Mistrz", "sesja"), typed("Mistrz", "Napad na bramę"), typed("Kasia_K", "Nuda"),
                typed("Kasia_K", "Nuda")) == "Napad na bramę"  # „sesja” to nie tytuł, a graczy nie słuchamy
    assert told(tmp_path / "2", "[OOC][Mistrz]:(Tytuł: Napad na mur)", "[OOC][Mistrz]:(punkty dodaj Kasia_K 3 Napad)") == ""


@pytest.mark.parametrize("typed, title", [
    ("napad na bramę", "Napad na bramę"), ("Opis: Napad na bramę.", "Napad na bramę"),
    ("sesja „Napad na bramę”", "Napad na bramę"), ("Sesja: „Napad na bramę”", "Napad na bramę"),
    ("za sesję Napad na bramę", "Napad na bramę"), ("(Napad na bramę)", "Napad na bramę"),
    ("Sesja w karczmie", "Sesja w karczmie"), ("Narada „Pod Dębem”", "Narada „Pod Dębem”"), ("Cisza...", "Cisza..."),
    ("za sesję", ""), ("Sesja", ""), ("aktywność", ""), ("+3", ""), ("!", ""), ("", "")])
def test_title_without_decorations(typed, title):
    assert report._subject(typed) == title


def test_items_and_coins(tmp_path):
    assert rewarded(tmp_path, "Przekazałeś do Kasia_K: Sztylet x 1", "Przekazałeś do Kasia_K: 10 arjonów x 2",
                    "Przekazałeś do Kasia_K: Arjon x 2", "Otrzymałeś od Kasia_K: Litar x 1",
                    "Otrzymałeś od Tomek99: Duch_Puszczy x 3", "Przekazałeś do Kasia_K: Chleb x 1",
                    "Otrzymałeś od Kasia_K: Chleb x 1", "Kasia_K przekazuje do Tomek99: Topór x 1") == [
        "Baldrik: +Sztylet, +22 arjony, −1 litar", "Mira: −Duch Puszczy (3)"]


# ---------------------------------------------------------------- zapis dla AI

def test_transcript_has_the_story_and_nothing_private(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00", step=5))
    log.say("BaldrikMiedziobrody", "Kasia_K", "Witajcie.", "*siada* Zimno tu.")
    log.say("Mira", "Tomek99", "Kto idzie?!", how="K").say("Mira", "Tomek99", "Anar kaluva.", speech="elf")
    log.say("Mira", "Tomek99", "xqz wrf gtu", "pqw rty", speech="nzn").say("Mira", "Tomek99", "hjk", speech="nzl")
    log.chat("[OOC][Kasia_K]: idę po herbatę", "[Tomek99 -> ja]: sekret", "**[Mira] Drzwi są uchylone.**",
             "[LocalNar][Zapada zmrok.]", "[PrivNar][Czujesz chłód.]", "*[Mistrz] czeka.*",
             "Przekazałeś do Kasia_K: Klucz x 1", "Dodałeś 3 punktów graczowi Kasia_K!")
    assert Read(tmp_path, log).transcript().splitlines() == [
        "Kapitan Borys: Stać!", "Wójt: Proszę.", "Kupiec: Tanio!",
        "Baldrik Miedziobrody: Witajcie. *siada* Zimno tu.",
        "Mira (krzyczy): Kto idzie?!", "Mira (po elficku): Anar kaluva.",
        "Mira mówi coś w nieznanym języku (nie wiadomo co).",
        "Opis (Mira): Drzwi są uchylone.", "Narracja: Zapada zmrok.",
        "Narracja (tylko dla jednej osoby): Czujesz chłód.", "* Narrator czeka.",
        "[przedmioty] Baldrik Miedziobrody dostaje: Klucz"]


def test_unknown_language_never_shows_its_random_letters(tmp_path):
    log = run_by_narrator(Log("2026-05-08 20:00")).say("Mira", "Tomek99", "xqz wrf gtu", speech="nzn")
    line = Read(tmp_path, log).story()[-1]
    assert (line.text, line.unclear, line.person.name) == ("mówi coś w nieznanym języku", True, "Mira")


# ---------------------------------------------------------------- tekst na Discorda

def test_report_layout():
    assert report.compose("22.12.2026", " Napad na  bramę ", ["Baldrik", "_Nick_"], ["Kapitan"], ["3 punkty dla każdego"],
                          "Pierwszy akapit.\n\nDrugi.") == """\
**22.12.2026 – Napad na bramę**
**Uczestnicy:**
- Baldrik
- \\_Nick\\_

**Zaangażowane NPC:**
- Kapitan

**Nagrody/straty:**
- 3 punkty dla każdego

**Opis akcji:**
Pierwszy akapit.

Drugi."""
    assert report.compose("22.12.2026", "", [], [], [], "") == "**22.12.2026**"
    assert report.compose("22.12.2026", "", [], [], [], "Opis.") == "**22.12.2026**\n**Opis akcji:**\nOpis."


def test_long_report_is_split_for_discord():
    paragraphs = [f"Akapit {number}. " + "Zdanie o wydarzeniach. " * 30 for number in range(6)]
    text = report.compose("22.12.2026", "Tytuł", ["Baldrik"], [], [], "\n\n".join(paragraphs))
    parts = report.split(text)
    assert len(parts) == 3 and all(report.length(part) <= report.LIMIT for part in parts)
    assert parts[0].startswith("**22.12.2026") and all(part.endswith(".") for part in parts)
    assert "".join("".join(parts).split()) == "".join(text.split())  # nic nie zginęło

    lonely = report.split("**Tytuł**\n" + "- pozycja\n" * 190 + "\n**Opis akcji:**\n" + "Zdanie. " * 100)
    assert lonely[1].startswith("**Opis akcji:**")  # nagłówek idzie razem ze swoim tekstem
    assert report.split("x" * 4500) == ["x" * 2000, "x" * 2000, "x" * 500]
    assert all(report.length(part) <= 2000 for part in report.split("🐉" * 1500)) and report.split("") == []


@pytest.mark.parametrize("count, word", [(1, "1 punkt"), (2, "2 punkty"), (5, "5 punktów"), (12, "12 punktów"),
                                         (22, "22 punkty"), (0, "0 punktów"), (112, "112 punktów")])
def test_polish_plurals(count, word):
    assert report.points(count) == word


def test_session_ids(tmp_path):
    assert detect.anchor("20260508-200020") == moment("2026-05-08 20:00") + timedelta(seconds=20)
    for wrong in ("20260508", "20269908-200020", "../../plik", "20260508-200020/.."):
        with pytest.raises(ValueError):
            detect.anchor(wrong)
