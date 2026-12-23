"""Raport z jednej sesji: czytelny zapis rozmowy, tytuł podany w grze, nagrody i gotowy tekst na Discorda.

Zapis (story) widać na stronie obok szkicu i z niego powstaje tekst dla AI, więc narrator i AI widzą to samo.
Walka to w logu setki linii z rzutami. Zostaje z niej tylko to, co liczy się w opisie: kto walczył, kto padł
i kto wyszedł z niej ranny.
"""

import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .detect import PLAYER, QUIET, Accounts, Cast, Names, Person, Session, fighters
from .logs import FIGHT, STORY, Event

LIMIT = 2000  # tyle znaków mieści jedna wiadomość na Discordzie
_FIGHT_BREAK = timedelta(minutes=20)  # po takiej przerwie to już następna walka
_LOUDNESS = {"K": "krzyczy", "S": "szepcze"}
_SPEECH = {"elf": "po elficku", "kra": "po krasnoludzku", "lud": "po ludzku", "mig": "językiem migowym",
           "atl": "po atlamirsku"}
# „(nzn)”: tego języka postać narratora nie zna, więc gra zamiast słów pokazuje losowe znaki
_UNKNOWN_SPEECH = "nz"
_UNCLEAR = "mówi coś w nieznanym języku"
_NARRATION = {"Priv": "tylko dla jednej osoby", "Global": "na cały serwer"}


def plural(count: int, one: str, few: str, many: str) -> str:
    """„1 punkt”, „3 punkty”, „5 punktów”, „12 punktów”."""
    units, tens = abs(count) % 10, abs(count) % 100
    word = one if abs(count) == 1 else few if 2 <= units <= 4 and not 12 <= tens <= 14 else many
    return f"{count} {word}"


def points(count: int) -> str:
    return plural(count, "punkt", "punkty", "punktów")


# ----------------------------------------------------------------- przedmioty

_COIN = re.compile(r"(?:(\d+) )?(arjon|litar)\w*", re.IGNORECASE)


def amount(item: str) -> tuple[str, int]:
    """„Sztylet x 1” → („Sztylet”, 1), „10 arjonów x 2” → („arjon”, 20)."""
    match = re.fullmatch(r"(.+?) x (\d+)", item)
    name, count = (match[1], int(match[2])) if match else (item, 1)
    if coin := _COIN.fullmatch(name):
        return coin[2].lower(), int(coin[1] or 1) * count
    return name.replace("_", " "), count


def things(name: str, count: int) -> str:
    if name in ("arjon", "litar"):
        return plural(count, name, f"{name}y", f"{name}ów")
    return name if count == 1 else f"{name} ({count})"


# ------------------------------------------------------------- zapis rozmowy

@dataclass(frozen=True)
class Line:
    """Jeden wiersz zapisu. Rodzaje: say, me, do, nar jak w logach, a poza tym fight, item, points i pause."""
    at: datetime
    kind: str
    text: str
    person: Person | None = None
    how: str = ""  # np. „krzyczy, po elficku”
    unclear: bool = False  # nieznany język: nie wiadomo, co ta osoba powiedziała


@dataclass
class _Tally:
    name: str
    group: bool
    dealt: int = 0
    taken: int = 0
    damage: int = 0
    fell: int = 0

    def text(self) -> str:
        parts = [f"zadane rany: {self.dealt}", f"otrzymane: {self.taken}" + (
            f" ({plural(self.damage, 'obrażenie', 'obrażenia', 'obrażeń')})" if self.taken else "")]
        if self.fell:
            parts.append(f"nieprzytomni: {self.fell}" if self.group else "utrata przytomności")
        return f"{self.name} – {', '.join(parts)}"


@dataclass
class _Fight:
    first: int  # numer pierwszego zdarzenia walki
    last: int = 0
    attacks: int = 0
    people: dict[str, _Tally] = field(default_factory=dict)  # klucz osoby → jej bilans
    fallen: dict[int, str] = field(default_factory=dict)  # numer zdarzenia → zdanie o tym, kto padł


def _fights(events: Sequence[Event], cast: Cast) -> dict[int, list[str]]:
    """Numer zdarzenia → zdania o walce, które należą w to miejsce."""
    fights: list[_Fight] = []
    current: _Fight | None = None
    attack: tuple[str, str] | None = None  # ostatni atak bez wyniku
    struck: dict[str, str] = {}  # raniony → kto go ostatnio ranił

    def tally(name: str) -> _Tally:
        person = cast.named(name)
        key = person.key if person else ""
        return current.people.setdefault(key, _Tally(person.name if person else "postać narratora",
                                                     bool(person and person.group)))

    for index, event in enumerate(events):
        if event.kind not in FIGHT:
            continue
        if current is None or event.at - events[current.last].at > _FIGHT_BREAK:
            current, attack = _Fight(index, index), None
            struck.clear()
            fights.append(current)
        current.last = index
        for name in fighters(event):
            tally(name)
        if event.kind == "attack":
            current.attacks += 1
            attack = event.who, event.nick
        elif event.kind == "hit" and attack:
            winner, loser = reversed(attack) if event.how == "back" else attack
            attack = None
            if damage := int(event.text):
                tally(winner).dealt += 1
                tally(loser).taken += 1
                tally(loser).damage += damage
                struck[loser] = winner
        elif event.kind == "faints":
            tally(event.who).fell += 1
            person = cast.named(event.who)
            name = person.name if person and not person.group else event.who.replace("_", " ")
            by = f" Ostatni cios: {tally(struck[event.who]).name}." if event.who in struck else ""
            current.fallen[index] = f"{name} pada bez przytomności.{by}"
        elif event.kind == "over":
            current = None

    result: dict[int, list[str]] = {}
    for fight in fights:
        if fight.attacks:
            names = ", ".join(person.name for person in fight.people.values())
            result.setdefault(fight.first, []).append(f"Zaczyna się walka. Biorą w niej udział: {names}.")
        for index, text in fight.fallen.items():
            result.setdefault(index, []).append(text)
        if fight.attacks:
            balance = "; ".join(person.text() for person in fight.people.values())
            result.setdefault(fight.last, []).append(f"Bilans walki: {balance}.")
    return result


def _pause(length: timedelta) -> str:
    minutes = round(length.total_seconds() / 60)
    if minutes < 60:
        return f"Przerwa: {plural(minutes, 'minuta', 'minuty', 'minut')}"
    hours, rest = divmod(minutes, 60)
    if hours < 24:
        return f"Przerwa: {hours} godz." + (f" {rest} min" if rest else "")
    return f"Przerwa: {plural(round(hours / 24), 'dzień', 'dni', 'dni')}"


def _holder(cast: Cast, names: Names, nick: str, at: datetime) -> str:
    """Imię postaci tego gracza, a gdy nic o nim nie wiadomo, sam nick."""
    if person := cast.of_nick(nick):
        return person.name
    character = names.character_of(nick, at)
    return names.display(character) if character else nick


def story(session: Session, cast: Cast, names: Names, own: Accounts) -> list[Line]:
    lines: list[Line] = []
    fights = _fights(session.events, cast)
    previous: datetime | None = None
    for index, event in enumerate(session.events):
        if event.kind in STORY:
            if previous and event.at - previous > QUIET:
                lines.append(Line(event.at, "pause", _pause(event.at - previous)))
            previous = event.at
        if event.kind == "say" and event.speech.startswith(_UNKNOWN_SPEECH):
            lines.append(Line(event.at, "say", _UNCLEAR, cast.speaker(event), unclear=True))
        elif event.kind == "say":
            how = ", ".join(filter(None, (_LOUDNESS.get(event.how, ""), "" if event.speech in ("", "wsp") else
                                          _SPEECH.get(event.speech, f"język: {event.speech}"))))
            lines.append(Line(event.at, "say", event.text, cast.speaker(event), how))
        elif event.kind in ("me", "do"):
            lines.append(Line(event.at, event.kind, event.text, cast.speaker(event)))
        elif event.kind == "nar":
            lines.append(Line(event.at, "nar", event.text, how=_NARRATION.get(event.how, "")))
        elif event.kind == "points" and event.nick not in own:
            lines.append(Line(event.at, "points", f"{points(int(event.text))}: "
                                                  f"{_holder(cast, names, event.nick, event.at)}"))
        elif event.kind in ("gave", "got", "paid"):
            item = things(*amount(event.text))
            who = _holder(cast, names, event.nick, event.at)
            if event.kind == "paid":
                text = f"{who} przekazuje: {item}, dla: {_holder(cast, names, event.who, event.at)}"
            else:
                text = f"{who} {'dostaje' if event.kind == 'gave' else 'oddaje'}: {item}"
            lines.append(Line(event.at, "item", text))
        lines += [Line(event.at, "fight", text) for text in fights.get(index, ())]
    return lines


_JOINED = timedelta(seconds=90)


def transcript(lines: Sequence[Line]) -> str:
    """Zapis dla AI: same imiona postaci, bez nicków i punktów."""
    result: list[str] = []
    last: Line | None = None
    for line in lines:
        name = line.person.name if line.person else "Narrator"
        if line.kind == "say":
            if last and last.kind == "say" and line.at - last.at <= _JOINED \
                    and (last.person, last.how, last.unclear) == (line.person, line.how, line.unclear):
                result[-1] += "" if line.unclear else f" {line.text}"
            elif line.unclear:
                result.append(f"{name} {_UNCLEAR} (nie wiadomo co).")
            else:
                result.append(f"{name}{f' ({line.how})' if line.how else ''}: {line.text}")
        elif line.kind == "me":
            result.append(f"* {name} {line.text}")
        elif line.kind == "do":
            result.append(f"Opis ({name}): {line.text}")
        elif line.kind == "nar":
            result.append(f"Narracja{f' ({line.how})' if line.how else ''}: {line.text}")
        elif line.kind == "fight":
            result.append(f"[walka] {line.text}")
        elif line.kind == "item":
            result.append(f"[przedmioty] {line.text}")
        elif line.kind == "pause":
            result.append("[przerwa w grze]")
        last = line if line.kind != "points" else last
    return "\n".join(result)


def without_nicks(session: Session, cast: Cast, names: Names, own: Accounts) -> Callable[[str], str]:
    """Nick stoi w raporcie tylko tam, gdzie nie wiadomo, jaką postacią grał ten gracz. Do AI idzie bez niego."""
    nicks = {nick for event in session.events if event.kind in ("points", "gave", "got", "paid")
             for nick in (event.nick, event.who) if nick not in own and _holder(cast, names, nick, event.at) == nick}
    pattern = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, sorted(nicks - {''}))) or '(?!)'})(?!\w)")
    return lambda text: pattern.sub("nieznana postać", text)


# --------------------------------------------------------------------- tytuł

_LABEL = re.compile(r"^(?:(?:opis|powód|tytuł|(?:za )?sesj[aęi])(?: sesji)?\s*(?:[:–-]\s*|(?=[„”\"«]))|za sesję\s+)",
                    re.IGNORECASE)
_WRAPPED = re.compile(r"[„”\"'«»(\[]([^„”\"«»()\[\]]+)[”“\"'«»)\]]")
_GENERAL = re.compile(r"(?:za )?(?:sesj\w*|udział\w*|aktywność|rp|bonus\w*|poprawk\w*|test\w*)", re.IGNORECASE)


def _subject(text: str) -> str:
    """Tytuł z tego, co narrator wpisał w grze: „sesja: „napad na bramę”.” → „Napad na bramę”. Pusty, gdy to nie tytuł."""
    text = _LABEL.sub("", text.strip(" :–-"))
    text = re.sub(r"(?<!\.)\.$", "", text.strip())  # sama kropka na końcu; wielokropek zostaje
    if wrapped := _WRAPPED.fullmatch(text):
        text = wrapped[1].strip()
    if _GENERAL.fullmatch(text) or len(re.findall(r"[^\W\d_]", text)) < 3:
        return ""
    return (text[:1].upper() + text[1:])[:200]


def title(session: Session, own: Accounts) -> str:
    """Tytuł, który narrator podał w grze. Z czatu liczy się ostatni, bo mógł go poprawić. Opisy przyznanych punktów
    bywają różne (np. za dobry pomysł), więc z nich wygrywa najczęstszy."""
    said = [_subject(event.text) for event in session.events if event.kind == "title" and event.nick in own]
    if said := [text for text in said if text]:
        return said[-1]
    given = Counter(_subject(event.how) for event in session.events
                    if event.kind == "points" and not event.text.startswith("-"))
    del given[""]
    return given.most_common(1)[0][0] if given else ""


# -------------------------------------------------------------------- nagrody

def _signed(items: Counter[str]) -> str:
    gained = [f"+{things(name, count)}" for name, count in items.items() if count > 0]
    lost = [f"−{things(name, -count)}" for name, count in items.items() if count < 0]
    return ", ".join(gained + lost)


def rewards(session: Session, cast: Cast, names: Names, own: Accounts) -> list[str]:
    """Punkty i przedmioty, które w tej sesji zmieniły właściciela. W cudzej sesji log pokazuje tylko własne
    przedmioty, a punktów wcale."""
    given: Counter[str] = Counter()
    items: dict[str, Counter[str]] = {}
    for event in session.events:
        if event.kind == "points" and event.nick not in own:
            given[event.nick] += int(event.text)
        elif event.kind in ("gave", "got") and event.nick not in own:
            name, count = amount(event.text)
            owner = _holder(cast, names, event.nick, event.at) if session.mine else ""
            items.setdefault(owner, Counter())[name] += count if (event.kind == "gave") == session.mine else -count

    result = []
    given = Counter({nick: count for nick, count in given.items() if count})
    if given:
        rewarded = {nick.casefold() for nick in given}
        keys = {cast.by_nick[nick] for nick in rewarded if nick in cast.by_nick}
        players = cast.side(PLAYER)
        nameless = [person for person in players if person.masked and not person.nick]
        missed = [person for person in players if person not in nameless
                  and person.key not in keys and person.nick.casefold() not in rewarded]
        masks = sum(person.key not in keys for person in nameless)
        if len(given) > 1 and len(set(given.values())) == 1 and not missed and masks <= len(cast.unknown):
            result.append(f"{points(next(iter(given.values())))} dla każdego")
        else:
            for count in sorted(set(given.values()), reverse=True):
                holders = dict.fromkeys(_holder(cast, names, nick, session.end)
                                        for nick, value in given.items() if value == count)
                result.append(f"{points(count)}: {', '.join(holders)}")
    for owner, changes in items.items():
        if text := _signed(changes):
            result.append(f"{owner}: {text}" if owner else text)
    return result


# ------------------------------------------------------------ tekst na Discorda

def date_label(session: Session) -> str:
    """„22.12.2026”, a gdy sesję dokończono innego dnia: „22.12.2026 i 23.12.2026”."""
    days, previous = [], None
    for first, last in session.parts:
        if previous is None or first - previous > timedelta(hours=12):
            days.append(f"{first:%d.%m.%Y}")
        previous = last
    days = list(dict.fromkeys(days))
    return " i ".join(filter(None, (", ".join(days[:-1]), days[-1])))


def _plain(text: str) -> str:
    """Podkreślenia z nicków („_Nick_”) Discord zamieniłby na kursywę."""
    return re.sub(r"(?<!\\)_", r"\\_", " ".join(text.split()))


def compose(date: str, title: str, players: Sequence[str], npcs: Sequence[str], gains: Sequence[str],
            summary: str) -> str:
    """Raport w układzie używanym dotąd na serwerze. Puste części są pominięte."""
    parts = [f"**{date} – {' '.join(title.split())}**" if title.strip() else f"**{date}**"]
    for heading, items in (("Uczestnicy", players), ("Zaangażowane NPC", npcs), ("Nagrody/straty", gains)):
        rows = [f"- {_plain(item)}" for item in items if item.strip()]
        if rows:
            parts.append("\n".join([f"**{heading}:**", *rows]))
    if summary.strip():
        parts.append(f"**Opis akcji:**\n{summary.strip()}")
    first, *rest = parts
    return "\n\n".join([f"{first}\n{rest[0]}", *rest[1:]]) if rest else first


def length(text: str) -> int:
    """Długość liczona tak jak w polu wiadomości Discorda (emoji to dwa znaki)."""
    return len(text.encode("utf-16-le")) // 2


def split(text: str, limit: int = LIMIT) -> list[str]:
    """Tekst podzielony na wiadomości, w miarę możności między akapitami albo zdaniami."""
    parts = []
    text = text.strip()
    while length(text) > limit:
        room = text[:limit]
        while length(room) > limit:
            room = room[:-1]
        cut = 0
        for mark, least in (("\n\n", 0.5), ("\n", 0.5), (". ", 0.4), (" ", 0)):
            position = room.rfind(mark)
            if position > least * len(room):
                cut = position + (1 if mark == ". " else 0)
                break
        head = room[:cut or len(room)]
        *before, final = head.rstrip().split("\n")
        if before and re.fullmatch(r"\*\*[^*]+:\*\*", final):  # nagłówek nie może zostać sam na końcu
            head = "\n".join(before)
        parts.append(head.strip())
        text = text[len(head):].strip()
    return [*parts, text] if text else parts
