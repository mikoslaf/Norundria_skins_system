"""Sesje RP z osi czasu: gdzie się zaczynają i kończą i kto w nich był.

Sesja nie ma w logach żadnego znacznika, więc wyznacza ją cisza. Krótka przerwa niczego nie dzieli, nawet jeśli
w tym czasie wyłączyła się gra albo minęła północ. Dłuższa jest przerwą w tej samej sesji, gdy po obu jej
stronach są ci sami gracze (ktoś stracił połączenie i wszyscy na niego czekali). Resztę poprawia się ręcznie:
podział i połączenie wskazane przez narratora mają pierwszeństwo przed tymi zasadami. Połączyć można też części
z różnych dni, nawet jeśli pomiędzy nimi była inna sesja.
"""

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from itertools import count

from .logs import STORY, Event

QUIET = timedelta(minutes=15)  # tak długa cisza jeszcze niczego nie dzieli
PAUSE = timedelta(minutes=45)  # dzieli tylko dwie wyraźnie różne sesje
RETURN = timedelta(minutes=75)  # łączy tylko wtedy, gdy wróciły te same osoby
AFTER = timedelta(minutes=40)  # punkty i przedmioty bywają rozdawane już po ostatniej wypowiedzi
MIN_LINES = 25  # krótsze rozmowy nie są sesjami (powitania, próby, pojedyncze zdania)
NAME_USES = 5  # tyle razy musi paść nazwa miejsca, żeby nie była czyjąś literówką
_PROPER = re.compile(r"(?<=[a-ząćęłńóśźż,] )[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]{2,}")  # z wielkiej litery w środku zdania

MASKED = "zamaskowany"
PLAYER, NPC = "player", "npc"


def key(name: str) -> str:
    """To samo imię w mowie jest sklejone („BaldrikMiedziobrody”), a w akcjach nie, stąd wspólny klucz."""
    return re.sub(r"[\s_]", "", name).casefold()


class Accounts:
    """Konta narratora: te z logów, ich odmiany („nick_v2”, „nick2”) i dopisane w ustawieniach."""

    def __init__(self, nicks: Iterable[str]):
        self.names = sorted({nick.casefold() for nick in nicks if nick})
        self._pattern = re.compile("|".join(rf"{re.escape(name)}(?:_\w*|\d+)?" for name in self.names) or r"(?!)")
        self._known: dict[str, bool] = {}

    def __contains__(self, nick: str) -> bool:
        if nick not in self._known:
            self._known[nick] = bool(self._pattern.fullmatch(nick.casefold()))
        return self._known[nick]


# --------------------------------------------------------------- granice sesji

@dataclass(frozen=True)
class Session:
    id: str  # początek jako „RRRRMMDD-GGMMSS”
    parts: tuple[tuple[datetime, datetime], ...]  # pierwsza i ostatnia linia każdej części
    lines: int  # ile linii fabuły
    events: Sequence[Event] = field(repr=False)  # od pierwszej linii do nagród rozdanych po ostatniej
    mine: bool = False  # prowadził ją właściciel programu

    @property
    def start(self) -> datetime:
        return self.parts[0][0]

    @property
    def end(self) -> datetime:
        return self.parts[-1][1]

    def holds(self, at: datetime) -> bool:
        """Czy ta chwila należy do sesji. Identyfikator nie ma ułamków sekundy, stąd zapas na początku."""
        return any(first.replace(microsecond=0) <= at <= last for first, last in self.parts)


def session_id(start: datetime) -> str:
    return start.strftime("%Y%m%d-%H%M%S")


def anchor(session: str) -> datetime:
    """Początek sesji o tym identyfikatorze. ValueError, gdy to nie identyfikator."""
    if not re.fullmatch(r"\d{8}-\d{6}", session):
        raise ValueError(session)
    return datetime.strptime(session, "%Y%m%d-%H%M%S")


@dataclass
class _Block:
    """Linie, które na pewno są z jednej sesji."""
    first: int  # numery zdarzeń na osi czasu
    last: int
    lines: int = 0
    players: set[str] = field(default_factory=set)
    people: set[str] = field(default_factory=set)

    def add(self, other: "_Block") -> None:
        self.last = other.last
        self.lines += other.lines
        self.players |= other.players
        self.people |= other.people


def _short_break(before: _Block, after: _Block, gap: timedelta) -> bool:
    strangers = before.players and after.players and not before.players & after.players \
        and not before.people & after.people
    return gap <= PAUSE and not (strangers and min(before.lines, after.lines) >= MIN_LINES)


def _everyone_returned(before: _Block, after: _Block, gap: timedelta) -> bool:
    smaller = min(len(before.players), len(after.players))
    return gap <= RETURN and smaller > 0 and min(before.lines, after.lines) >= 10 \
        and len(before.players & after.players) >= 0.6 * smaller


def _blocks(timeline: Sequence[Event], own: Accounts, split: Collection[datetime]) -> list[_Block]:
    blocks: list[_Block] = []
    previous: Event | None = None
    for index, event in enumerate(timeline):
        if event.kind not in STORY:
            continue
        if previous is None or event.at - previous.at > QUIET or (event.at in split and event.at != previous.at):
            blocks.append(_Block(index, index))
        block = blocks[-1]
        block.last = index
        block.lines += 1
        if event.kind == "say" and event.nick not in own:
            block.players.add(event.nick.casefold())
            block.people.add(voice(event))
        previous = event
    return blocks


def _merged(blocks: list[_Block], timeline: Sequence[Event], fixed: Collection[datetime],
            same: Callable[[_Block, _Block, timedelta], bool]) -> list[_Block]:
    result: list[_Block] = []
    for block in blocks:
        start = timeline[block.first].at
        if result and start not in fixed and same(result[-1], block, start - timeline[result[-1].last].at):
            result[-1].add(block)
        else:
            result.append(block)
    return result


def find(timeline: Sequence[Event], own: Accounts, split: Collection[datetime] = (),
         join: Mapping[datetime, datetime] = {}) -> list[Session]:
    """Wszystkie sesje po kolei, także za krótkie na raport.

    split to linie, od których narrator zaczął nową sesję. join to {pierwsza linia: linia z wcześniejszej sesji}:
    część zaczynająca się pierwszą z nich jest dalszym ciągiem sesji, w której jest druga."""
    found = _find(timeline, own, split, join)
    # Punkty są rozdawane na końcu, więc odcięty początek sam nie zdradza, kto prowadził: rozstrzyga cały wieczór.
    whole = _find(timeline, own, (), join) if split else found
    mine = [session for session in whole if _run_by_owner(session, own)]
    return [replace(session, mine=_run_by_owner(session, own) or any(
        other.holds(first) for other in mine for first, _ in session.parts)) for session in found]


def _find(timeline: Sequence[Event], own: Accounts, split: Collection[datetime],
          join: Mapping[datetime, datetime]) -> list[Session]:
    fixed = {*split, *join}
    blocks = _blocks(timeline, own, fixed)
    for same in (_short_break, _everyone_returned):  # osobno, żeby po dłuższej przerwie porównać całe części
        blocks = _merged(blocks, timeline, fixed, same)

    times = [event.at for event in timeline]
    sessions: list[list[tuple[_Block, int]]] = []
    for number, block in enumerate(blocks):
        stop = bisect_right(times, times[block.last] + AFTER)
        if number + 1 < len(blocks):
            stop = min(stop, blocks[number + 1].first)
        target = join.get(times[block.first])
        for parts in sessions if target else ():
            if any(times[part.first] <= target <= times[part.last] for part, _ in parts):
                parts.append((block, stop))
                break
        else:
            sessions.append([(block, stop)])
    return [Session(session_id(times[parts[0][0].first]),
                    tuple((times[block.first], times[block.last]) for block, _ in parts),
                    sum(block.lines for block, _ in parts),
                    [event for block, stop in parts for event in timeline[block.first:stop]])
            for parts in sessions]


def _run_by_owner(session: Session, own: Accounts) -> bool:
    """Właściciel programu prowadził sesję, jeśli rozdawał w niej punkty albo mówił kilkoma postaciami."""
    if any(event.kind == "points" and event.nick not in own for event in session.events):
        return True
    voices = {key(event.who) for event in session.events if event.kind == "say" and event.nick in own}
    renames = sum(event.kind == "renamed" for event in session.events)
    return len(voices) >= 3 or (len(voices) >= 2 and renames >= 2)


# ------------------------------------------------------------------- postacie

def _is_mask(name: str) -> bool:
    """Klucz maski nadanej przez grę, np. „zamaskowany2”. „Zamaskowany jeździec” to już imię, które ktoś wymyślił."""
    return re.fullmatch(rf"{MASKED}\d*", name) is not None


def voice(event: Event) -> str:
    """Klucz osoby, która to mówi. Maska ma w mowie zawsze to samo imię, a numer jest tylko w nicku. Czasem zostaje
    tam zwykły nick: gracz jest wtedy znany, ale to nadal ktoś inny niż jego postać bez maski."""
    name, nick = key(event.who), key(event.nick)
    if name != MASKED:
        return name
    return nick if _is_mask(nick) else f"{MASKED}:{nick}"


def _readable(name: str) -> str:
    """„Baldrik_Miedziobrody” i „BaldrikMiedziobrody” → „Baldrik Miedziobrody”, „Wartownik2” → „Wartownik 2”."""
    name = " ".join(name.replace("_", " ").split())
    if " " in name:
        return name
    letters = [name[:1]]
    for before, letter in zip(name, name[1:]):
        if before.isalpha() and (letter.isdigit() or (letter.isupper() and before.islower())):
            letters.append(" ")
        letters.append(letter)
    return "".join(letters)


def _unnumbered(name: str) -> str:
    """„Wartownik_2” → „Wartownik”."""
    return re.sub(r"(?<=\D)[\s_]*\d+$", "", name).rstrip("_ ") or name


def proper_names(timeline: Iterable[Event]) -> set[str]:
    """Nazwy własne, które często padają w fabule, np. nazwy miejsc."""
    uses = Counter(word for event in timeline if event.kind in STORY for word in _PROPER.findall(event.text))
    return {word for word, times in uses.items() if times >= NAME_USES}


class Names:
    """To, co o imionach wiadomo ze wszystkich logów naraz: pisownia i kto kiedy grał jaką postać."""

    def __init__(self, timeline: Iterable[Event], own: Accounts):
        spelled: dict[str, Counter[str]] = defaultdict(Counter)
        voices: dict[str, Counter[str]] = defaultdict(Counter)  # postać → nicki, z których mówiła
        self._played: dict[str, list[tuple[datetime, str]]] = defaultdict(list)
        self._heard: dict[str, str] = {}  # postać → imię tak, jak napisała je gra
        for event in timeline:
            if event.kind in ("me", "do") and " " in event.who:
                spelled[key(event.who)][event.who.replace("_", " ")] += 1
            elif event.kind == "say" and key(event.who) != MASKED:
                mine = event.nick in own
                self._heard[key(event.who)] = event.who
                voices[key(event.who)]["" if mine else event.nick] += 1
                if not mine:
                    self._played[event.nick.casefold()].append((event.at, event.who))
        self._spelling = {name: found.most_common(1)[0][0] for name, found in spelled.items()}
        self._players = {name: found.most_common(1)[0][0] for name, found in voices.items()}

    def display(self, name: str) -> str:
        return self._spelling.get(key(name)) or _readable(name)

    def everyone(self) -> set[str]:
        """Imiona wszystkich postaci, które się kiedyś odezwały."""
        return {self.display(name) for name in self._heard.values()}

    def player_of(self, name: str) -> str:
        """Nick gracza, który mówi tą postacią. Pusty, gdy to postać narratora albo nigdy się nie odezwała."""
        return self._players.get(key(name), "")

    def character_of(self, nick: str, at: datetime) -> str | None:
        """Postać, którą ten gracz grał najbliżej podanej chwili."""
        played = self._played.get(nick.casefold())
        return min(played, key=lambda item: abs(item[0] - at))[1] if played else None


@dataclass
class Person:
    key: str
    name: str
    side: str  # PLAYER albo NPC
    lines: int = 0
    nick: str = ""  # kto tę postać grał; puste, gdy tego nie wiadomo
    masked: bool = False
    group: bool = False  # przeciwnicy z walki o tej samej nazwie („Wartownik (3)”)


@dataclass
class Cast:
    """Osoby z jednej sesji."""
    people: dict[str, Person] = field(default_factory=dict)
    by_nick: dict[str, str] = field(default_factory=dict)  # nick gracza małymi literami → klucz jego głównej postaci
    unknown: list[str] = field(default_factory=list)  # dostali punkty, a nie wiadomo, kim byli (może to maski)
    fought: dict[str, str] = field(default_factory=dict)  # klucz nazwy z walki („wartownik2”) → klucz osoby

    def side(self, side: str) -> list[Person]:
        return sorted((person for person in self.people.values() if person.side == side),
                      key=lambda person: -person.lines)

    def of_nick(self, nick: str) -> Person | None:
        return self.people.get(self.by_nick.get(nick.casefold(), ""))

    def named(self, name: str) -> Person | None:
        """Osoba z akcji albo z walki; jest tam postać, nick gracza albo nazwa przeciwnika."""
        return self.people.get(self.fought.get(key(name), key(name))) or self.of_nick(name)

    def speaker(self, event: Event) -> Person | None:
        """Kto to mówi albo robi. None to narrator bez postaci."""
        return self.people.get(voice(event)) if event.kind == "say" else self.named(event.who)


def _name_masks(masks: Sequence[Person]) -> None:
    """Jedna maska to po prostu „Zamaskowany”. Kilka musi się różnić, także te, którym gra nie dała numeru."""
    if len(masks) == 1:
        masks[0].name = _unnumbered(masks[0].name)
        return
    taken = {person.name for person in masks}
    free = (name for number in count(1) if (name := f"Zamaskowany {number}") not in taken)
    for person, name in zip([person for person in masks if person.nick], free):
        person.name = name


def fighters(event: Event) -> tuple[str, ...]:
    if event.kind == "attack":
        return event.who, event.nick
    return (event.who,) if event.kind in ("fights", "faints") else ()


def cast(session: Session, own: Accounts, names: Names, fixed: Mapping[str, Mapping[str, str]] = {}) -> Cast:
    """Kto był w sesji. fixed to poprawki narratora: {klucz: {"name": …, "side": …}}."""
    found = Cast()
    people = found.people
    played: dict[str, Counter[str]] = defaultdict(Counter)  # nick → jego postacie
    speakers: dict[str, Counter[str]] = defaultdict(Counter)  # postać → nicki, z których mówiła
    for event in session.events:
        if event.kind != "say":
            continue
        name, masked = voice(event), key(event.who) == MASKED
        numbered = masked and _is_mask(name)  # wiadomo tylko, która to maska, a nie, kto ją nosi
        if name not in people:
            people[name] = Person(name, names.display(event.nick if numbered else event.who), PLAYER, masked=masked)
        people[name].lines += 1
        if not numbered:
            # Maska ze znanym nickiem to główna postać gracza tylko wtedy, gdy nie mówił żadną inną.
            played[event.nick.casefold()][name] += not masked
            speakers[name][event.nick] += 1

    # W prowadzonej sesji własne konto to narrator, a w cudzej zwykły gracz. Drugi narrator to ktoś, kto w jednej
    # sesji mówi wieloma postaciami i nie dostał za nią punktów, bo te rozdaje się graczom.
    given = {event.nick.casefold(): event.nick for event in session.events
             if event.kind == "points" and event.nick not in own}
    narrators = {nick for nick, voices in played.items()
                 if (session.mine and nick in own) or (len(+voices) >= 3 and nick not in given) or "narrat" in nick}
    for name, nicks in speakers.items():
        people[name].nick = nicks.most_common(1)[0][0]
        if people[name].nick.casefold() in narrators:
            people[name].side = NPC
    found.by_nick = {nick: voices.most_common(1)[0][0] for nick, voices in played.items() if nick not in narrators}

    def player(nick: str) -> None:
        """Gracz, który nic nie powiedział, ale był w sesji."""
        character = names.character_of(nick, session.start) or nick
        name = key(character)
        found.by_nick[nick.casefold()] = name
        people.setdefault(name, Person(name, names.display(character) if character != nick else nick, PLAYER,
                                       nick=nick))

    for event in session.events:
        if event.kind not in ("me", "do") or event.who in own or event.who.casefold() in found.by_nick:
            continue
        name = key(event.who)
        if name not in people:
            masked, nick = _is_mask(name), names.player_of(name)
            if nick.casefold() in narrators:
                nick = ""
            people[name] = Person(name, names.display(event.who), PLAYER if masked or nick else NPC, nick=nick,
                                  masked=masked)
            if nick:  # postać gracza znana z innych sesji: tu tylko coś robi i nic nie mówi
                found.by_nick.setdefault(nick.casefold(), name)
        people[name].lines += 1

    groups: dict[str, set[str]] = defaultdict(set)
    for fighter in dict.fromkeys(name for event in session.events for name in fighters(event)):
        if fighter in own or key(fighter) in people or fighter.casefold() in found.by_nick:
            continue
        if fighter.casefold() in given or names.character_of(fighter, session.start):
            player(fighter)
        elif _is_mask(key(fighter)):
            people[key(fighter)] = Person(key(fighter), names.display(fighter), PLAYER, masked=True)
        else:
            groups[key(_unnumbered(fighter))].add(fighter)
    for name, members in groups.items():
        found.fought |= {key(member): name for member in members}
        if name not in people:
            count = f" ({len(members)})" if len(members) > 1 else ""
            people[name] = Person(name, names.display(_unnumbered(min(members))) + count, NPC, group=True)

    _name_masks([person for person in people.values() if person.masked])
    masks = [person for person in people.values() if person.masked and not person.nick]  # nie wiadomo, kto je nosił
    silent = [nick for folded, nick in given.items() if folded not in found.by_nick and folded not in narrators]
    if silent and not masks:
        for nick in silent:
            player(nick)
    elif len(silent) == len(masks) == 1:
        found.by_nick[silent[0].casefold()] = masks[0].key
    elif given and not silent:  # wszyscy nagrodzeni mówili pod swoim imieniem, więc maska to raczej narrator
        for person in masks:
            person.side = NPC
    else:
        found.unknown = silent

    for name, person in people.items():
        person.name = fixed.get(name, {}).get("name") or person.name
        person.side = fixed.get(name, {}).get("side") or person.side
    return found
