"""Logi gry Minecraft: szybki odczyt tego, co potrzebne do raportów z sesji.

Gra pisze do logs/latest.log, a przy każdym starcie i o północy odkłada go jako RRRR-MM-DD-N.log.gz.
Jedna sesja bywa więc w kilku plikach (rozłączenie, awaria gry, północ), a numery plików z jednego dnia nie
idą po kolei. Dlatego wszystkie pliki składają się tu w jedną oś czasu, według daty zapisanej w każdej linii.

Zostają wypowiedzi, akcje, narracje i fakty (punkty, przedmioty, walka). Wiadomości prywatne, rozmowy poza
fabułą (OOC) i komunikaty serwera odpadają już przy odczycie, więc nie trafią ani na stronę, ani do AI. Z rozmów
OOC zostaje tylko tytuł sesji, jeśli ktoś go tam podał.
Program tylko czyta logi. Otwiera je tak, żeby gra mogła w tym czasie dalej pisać i odkładać pliki.
"""

import gzip
import os
import re
import sys
import threading
import time
import zlib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import BinaryIO, NamedTuple

LATEST = "latest.log"
_ARCHIVED = re.compile(r"\d{4}-\d\d-\d\d-\d+\.log(\.gz)?")  # bez debug*.log: powtarzają ten sam czat
_BLOCK = 4 * 1024 * 1024  # czytamy kawałkami: zdarzają się logi, które po rozpakowaniu mają setki MB
_HEAD = 64  # po tylu pierwszych bajtach poznajemy, że latest.log to już nowy plik
_TWIN_WINDOW = timedelta(seconds=3)

_CHAT, _USER, _STOPPING = b"[CHAT] ", b"Setting user: ", b"Stopping!"
_TIME = re.compile(r"\[(\d\d)([^\W\d_]{3,4})\.?(\d{4}) (\d\d):(\d\d):(\d\d)[.,](\d{3})\]")
_MONTHS = {name: number for number, names in enumerate((
    "sty jan", "lut feb", "mar", "kwi apr", "maj may", "cze jun", "lip jul", "sie aug", "wrz sep sept",
    "paź oct", "lis nov", "gru dec"), 1) for name in names.split()}

_COLOUR = re.compile(r"[&§][0-9a-fk-orA-FK-OR]")
_SAY = re.compile(r"\[([LKS])\]\[([^\]]*)\]\[([^\]]*)\](?:\(([^)]*)\))?: ?(.*)")
_NARRATION = re.compile(r"\[(Local|Global|Priv)Nar\]\[(.*?)\]?")
_FACT = re.compile(r"\*\*\[([^\]]+)\] (.*?)\*{0,2}")
_ACTION = re.compile(r"\*\[([^\]]+)\] (.*?)\*?")
_POINTS = re.compile(r"Dodałeś (-?\d+) punkt\w* graczowi (\S+?)!(.*)")  # ujemne to poprawka
# Tytuł sesji narrator wpisuje zwykle w komendzie „/punkty dodaj nick ilość opis”. Gra nie zapisuje wpisanych komend,
# więc widać go tylko wtedy, gdy serwer powtórzy opis po „Dodałeś…!” albo gdy tytuł padnie na czacie: jako ta sama
# komenda bez ukośnika albo „Tytuł: …” w rozmowie poza fabułą.
_OOC = re.compile(r"\[OOC\]\[([^\]]*)\]: ?\(?(.*)")
_AWARD = re.compile(r"[/\-– ]*punkty (?:dodaj|daj|add) \S+ \d+ (.+)", re.IGNORECASE)
_TITLED = re.compile(r"tytu[łl](?: sesji)? ?[:–-] ?(.+)", re.IGNORECASE)
_GAVE = re.compile(r"Przekazałeś do (\S+): *(.+)")
_GOT = re.compile(r"Otrzymałeś od (\S+): *(.+)")
_PAID = re.compile(r"(\S+) przekazuje do (\S+): *(.+)")
# Dziennik walki zmieniał się z wersjami serwera i wygląda inaczej u narratora (widzi liczby) niż u gracza, np.
# „Atak udany - 4 [x2]Obrażeń od Miecz(4) + Siła(3)”, „… od Miecz(1 do 12) + Siła”, „Atak udany - 1|3 [1/2]Obrażeń”.
# Dlatego czytamy tylko to, co jest wspólne: nazwy, strzałkę, słowo wyniku i pierwszą liczbę.
_FIGHTS = re.compile(r"(\S.*?) dołącza do walki\.?")
_ATTACK = re.compile(r"(\S.*?) -> (\S.*?) \([^()]+\)")
_HIT = re.compile(r"(Atak|Kontratak) (?:\w+ )?udany - (\d+)(?:\|\d+)? ?(?:\[[^\]]*\] ?)*Obrażeń\b.*")
_FAINTS = re.compile(r"(\S.*?) - padł nieprzytomny.*")
_FIGHT_OVER = re.compile(r"Walka skończona.*")
_RENAMED = re.compile(r"Pomyślnie zmieniono nazwę.*")

STORY = frozenset(("say", "me", "do", "nar"))  # z tych linii składa się sesja
FIGHT = frozenset(("fights", "attack", "hit", "faints", "over"))


class Event(NamedTuple):
    """Jedna linia czatu. Rodzaje (kind):

    say wypowiedź, me akcja, do fakt o otoczeniu, nar narracja;
    title tytuł sesji podany na czacie (nick: przez kogo);
    points punkty dla gracza (text: ile, how: opis, jeśli serwer go pokazuje), gave i got przedmiot dany graczowi
    i dostany od niego (nick), paid przedmiot od gracza (nick) dla gracza (who), renamed zmiana nazwy postaci;
    fights ktoś staje do walki, attack atak (who na nick; w walce to nick gracza albo nazwa przeciwnika), hit
    ostatni atak zranił (text: obrażenia; how „back”: to atakowany zranił), faints ktoś pada, over koniec walki;
    start (nick: konto) i stop to włączenie i zamknięcie gry.
    """
    at: datetime
    kind: str
    who: str = ""  # postać; imiona bywają sklejone („BaldrikMiedziobrody”), rozkleja je moduł detect
    nick: str = ""
    text: str = ""
    how: str = ""  # wypowiedź: L zwykła, K krzyk, S szept; narracja: Local, Global albo Priv
    speech: str = ""  # skrót języka, np. „elf”


def clean(text: str) -> str:
    """Bez kodów kolorów (&a) i podwójnych spacji."""
    return " ".join(_COLOUR.sub("", text).split())


def parse(message: str) -> dict | None:
    """Pola zdarzenia z treści linii czatu albo None, gdy linia nie jest potrzebna."""
    first = message[:1]
    if first == "[":
        if match := _SAY.fullmatch(message):
            how, who, nick, speech, text = match.groups()
            text = clean(text)
            if award := _AWARD.fullmatch(text):  # komenda, której zabrakło ukośnika, a nie słowa postaci
                return {"kind": "title", "nick": nick.strip(), "text": award[1]}
            return {"kind": "say", "who": clean(who), "nick": nick.strip(), "text": text, "how": how,
                    "speech": speech or ""} if text else None
        if match := _NARRATION.fullmatch(message):
            text = clean(match[2])
            return {"kind": "nar", "text": text, "how": match[1]} if text else None
        if match := _OOC.fullmatch(message):
            text = clean(match[2])
            if text.count(")") > text.count("("):  # nawias, w którym pisze się poza fabułą
                text = text.removesuffix(")").rstrip()
            found = _AWARD.fullmatch(text) or _TITLED.fullmatch(text)
            return {"kind": "title", "nick": match[1].strip(), "text": found[1]} if found else None
        return None
    if first == "*":
        for kind, pattern in (("do", _FACT), ("me", _ACTION)):  # „**[” pasuje też do akcji, więc najpierw fakt
            if match := pattern.fullmatch(message):
                text = clean(match[2])
                return {"kind": kind, "who": clean(match[1]), "text": text} if text else None
        return None
    if match := _POINTS.fullmatch(message):
        return {"kind": "points", "nick": match[2], "text": match[1], "how": clean(match[3])}
    if match := _GAVE.fullmatch(message):
        return {"kind": "gave", "nick": match[1], "text": clean(match[2])}
    if match := _GOT.fullmatch(message):
        return {"kind": "got", "nick": match[1], "text": clean(match[2])}
    if match := _PAID.fullmatch(message):
        return {"kind": "paid", "nick": match[1], "who": match[2], "text": clean(match[3])}
    if match := _ATTACK.fullmatch(message):
        return {"kind": "attack", "who": clean(match[1]), "nick": clean(match[2])}
    if match := _HIT.fullmatch(message):
        return {"kind": "hit", "text": match[2], "how": "back" if match[1] == "Kontratak" else ""}
    if match := _FIGHTS.fullmatch(message):
        return {"kind": "fights", "who": clean(match[1])}
    if match := _FAINTS.fullmatch(message):
        return {"kind": "faints", "who": clean(match[1])}
    if _FIGHT_OVER.fullmatch(message):
        return {"kind": "over"}
    if _RENAMED.fullmatch(message):
        return {"kind": "renamed"}
    return None


# ---------------------------------------------------------------- odczyt pliku

if sys.platform == "win32":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _create_file = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
    _create_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                             wintypes.DWORD, wintypes.HANDLE]
    _create_file.restype = wintypes.HANDLE
    _READ, _SHARE_ALL, _OPEN_EXISTING, _SEQUENTIAL = 0x80000000, 0x7, 3, 0x08000000
    _INVALID = wintypes.HANDLE(-1).value

    def open_shared(path: Path) -> BinaryIO:
        """Zwykłe open() nie pozwala Windows zmienić nazwy otwartego pliku, więc gra nie mogłaby w tej chwili
        odłożyć latest.log (o północy albo przy starcie). To otwarcie jej nie przeszkadza."""
        handle = _create_file(str(path), _READ, _SHARE_ALL, None, _OPEN_EXISTING, _SEQUENTIAL, None)
        if handle is None or handle == _INVALID:
            raise ctypes.WinError(ctypes.get_last_error())
        return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY), "rb")

else:
    def open_shared(path: Path) -> BinaryIO:
        return open(path, "rb")


def _lines(block: bytes, marker: bytes) -> Iterator[bytes]:
    """Linie bloku zawierające znacznik. Szukanie samego znacznika jest wielokrotnie szybsze niż czytanie
    linia po linii, a w logu z błędami moda na jedną linię czatu przypadają tysiące innych."""
    position = 0
    while (hit := block.find(marker, position)) >= 0:
        start = block.rfind(b"\n", 0, hit) + 1
        end = block.find(b"\n", hit)
        end = len(block) if end < 0 else end
        yield block[start:end]
        position = end + 1


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:  # Java w polskim Windows pisze w cp1250
        return raw.decode("cp1250", errors="replace")


def _time(line: str) -> datetime | None:
    match = _TIME.match(line)
    month = _MONTHS.get(match[2].lower()) if match else None
    if not month:
        return None
    try:
        return datetime(int(match[3]), month, int(match[1]), int(match[4]), int(match[5]), int(match[6]),
                        int(match[7]) * 1000)
    except ValueError:
        return None


def _scan(block: bytes, events: list[Event]) -> None:
    for raw in _lines(block, _CHAT):
        line = _decode(raw).rstrip("\r")
        fields = parse(line.split("[CHAT] ", 1)[1])
        if fields and (at := _time(line)):
            for name in ("who", "nick"):  # te same imiona powtarzają się w tysiącach linii
                if name in fields:
                    fields[name] = sys.intern(fields[name])
            events.append(Event(at, **fields))
    for raw in _lines(block, _USER):
        line = _decode(raw).strip()
        account = line.split("Setting user: ", 1)[1].strip()
        if "[CHAT] " not in line and re.fullmatch(r"\w{2,16}", account) and (at := _time(line)):
            events.append(Event(at, "start", nick=account))
    for raw in _lines(block, _STOPPING):
        line = _decode(raw).strip()
        if line.endswith("]: Stopping!") and (at := _time(line)):
            events.append(Event(at, "stop"))


def _read(handle: BinaryIO, events: list[Event], whole: bool) -> int:
    """Czyta do końca pliku. Zwraca, ile bajtów zajęły pełne linie: nieskończoną ostatnią linię pliku, do
    którego gra wciąż pisze (whole=False), przeczyta następnym razem."""
    done, rest = 0, b""
    while block := handle.read(_BLOCK):
        block = rest + block
        cut = block.rfind(b"\n") + 1
        rest = block[cut:]
        _scan(block[:cut], events)
        done += cut
    if whole and rest:
        _scan(rest, events)
    return done


@dataclass
class _File:
    folder: Path
    stamp: tuple[int, int] | None = None  # rozmiar i czas zapisu przeczytanej wersji
    head: bytes = b""
    offset: int = 0
    events: list[Event] = field(default_factory=list)


class Logs:
    """Zdarzenia ze wszystkich logów. Pierwsze refresh() czyta całość (kilka sekund), następne tylko nowe
    pliki i to, co gra dopisała do latest.log."""

    def __init__(self, folders: Callable[[], Iterable[Path]], newer_than: timedelta | None = None):
        """newer_than: tylko pliki zmienione w tym czasie. Do pilnowania końca sesji nie trzeba czytać wszystkich."""
        self._folders = folders
        self._newer_than = newer_than
        self._files: dict[Path, _File] = {}
        self._timeline: list[Event] | None = None
        self._lock = threading.Lock()
        self.version = 0  # zmienia się razem z zawartością
        self.ready = False  # czy pierwszy odczyt już się skończył

    def _found(self) -> Iterator[tuple[Path, Path, tuple[int, int]]]:
        oldest = time.time() - self._newer_than.total_seconds() if self._newer_than else 0
        for folder in self._folders():
            try:
                names = os.listdir(folder)
            except OSError:
                continue
            for name in names:
                if name == LATEST or _ARCHIVED.fullmatch(name):
                    path = folder / name
                    try:
                        stat = path.stat()  # nie z listy folderu: tam rozmiar otwartego pliku bywa nieaktualny
                    except OSError:
                        continue
                    if stat.st_mtime >= oldest:
                        yield folder, path, (stat.st_size, stat.st_mtime_ns)

    def refresh(self, progress: Callable[[int, int], None] = lambda done, total: None) -> None:
        """Doczytuje zmiany. progress dostaje przeczytane i wszystkie bajty (skompresowane)."""
        with self._lock:
            found = {path: (folder, stamp) for folder, path, stamp in self._found()}
            gone = self._files.keys() - found.keys()
            changed = [(path, folder, stamp) for path, (folder, stamp) in found.items()
                       if path not in self._files or self._files[path].stamp != stamp]
            total, done = sum(stamp[0] for _, _, stamp in changed) or 1, 0
            # latest.log na końcu: jeśli gra właśnie go odłożyła, jego kopia .gz jest już przeczytana
            for path, folder, stamp in sorted(changed, key=lambda item: (item[0].name == LATEST, item[0])):
                progress(done, total)
                self._update(path, folder, stamp)
                done += stamp[0]
            for path in gone:
                del self._files[path]
            if changed or gone:
                self._timeline = None
                self.version += 1
            self.ready = True

    def _update(self, path: Path, folder: Path, stamp: tuple[int, int]) -> None:
        state = self._files.get(path) or _File(folder)
        fresh: list[Event] = []  # osobno, żeby błąd w połowie nie zostawił linii, które potem wczytają się drugi raz
        try:
            with open_shared(path) as raw:
                if path.suffix == ".gz":
                    state.events = []
                    with gzip.GzipFile(fileobj=raw) as handle:
                        _read(handle, fresh, whole=True)
                else:
                    head = raw.read(_HEAD)
                    if head[:len(state.head)] != state.head or stamp[0] < state.offset:
                        state.events, state.offset = [], 0  # nowy plik pod starą nazwą
                    raw.seek(state.offset)
                    state.head = head
                    state.offset += _read(raw, fresh, whole=path.name != LATEST)
        except (EOFError, zlib.error, gzip.BadGzipFile):
            pass  # archiwum ucięte albo gra jeszcze je zapisuje: zostaje to, co się dało; po zmianie czytamy znów
        except OSError:
            return  # chwilowo niedostępny: następne refresh() spróbuje jeszcze raz
        state.events += fresh
        state.stamp = stamp
        self._files[path] = state

    def timeline(self) -> list[Event]:
        """Wszystkie zdarzenia po kolei, niezależnie od tego, w których plikach leżą."""
        with self._lock:
            if self._timeline is None:
                files = [file for file in self._files.values() if file.events]
                files.sort(key=lambda file: file.events[0].at)
                merged = [(event, file.folder) for file in files for event in file.events]
                merged.sort(key=lambda item: item[0].at)
                if len({file.folder for file in files}) > 1:
                    merged = _without_twins(merged)
                self._timeline = [event for event, _ in merged]
            return self._timeline

    def accounts(self) -> set[str]:
        """Konta, na które uruchamiano grę na tym komputerze."""
        return {event.nick for event in self.timeline() if event.kind == "start"}


def _without_twins(items: list[tuple[Event, Path]]) -> list[tuple[Event, Path]]:
    """Dwie gry włączone naraz (np. drugie konto narratora) zapisują ten sam czat w swoich folderach:
    z takiej pary zostaje jedna linia."""
    seen: dict[tuple, tuple[datetime, Path]] = {}
    result = []
    for event, folder in items:
        content = event[1:]
        last = seen.get(content)
        if last and last[1] != folder and event.at - last[0] <= _TWIN_WINDOW:
            continue
        seen[content] = (event.at, folder)
        result.append((event, folder))
    return result
