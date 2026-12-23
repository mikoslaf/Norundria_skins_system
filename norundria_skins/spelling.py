"""Korektor polskiej pisowni dla zakładki „Pisanie”.

Błędy znajduje i poprawki podpowiada korektor wbudowany w Windows (ISpellChecker). Działa bez internetu, więc pisany
tekst nie opuszcza komputera. Program zna poza tym słowa, których Windows nie ma: dodane przez użytkownika
(data/slownik.txt), imiona postaci i częste nazwy z logów gry oraz kilka słów ze świata gry, wszystkie z odmianą.
"""

import difflib
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple, Protocol

from . import account

LANGUAGE = "pl-PL"
FILE_NAME = "slownik.txt"
MAX_WORD = 60
MAX_HINTS = 5
NAMES_AGE = 60  # co tyle sekund warto zajrzeć do logów po nowe imiona i nazwy
_LETTERS = r"[^\W\d_]"
_WORD = re.compile(rf"{_LETTERS}+(?:[-'’]{_LETTERS}+)*")


class SpellingError(Exception):
    """Komunikat dla użytkownika."""


class Unavailable(SpellingError):
    def __init__(self):
        super().__init__("W tym systemie nie ma polskiego korektora pisowni.")


class Mistake(NamedTuple):
    at: int  # od którego znaku sprawdzanego kawałka
    length: int
    hints: list[str]


class Checker(Protocol):
    def mistakes(self, text: str) -> list[tuple[int, int]]:
        """Miejsca z błędami: (początek, długość)."""

    def hints(self, word: str) -> list[str]:
        """Podobne słowa, najlepsze pierwsze."""


# ---------------------------------------------------------------- korektor Windows

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _ole = ctypes.OleDLL("ole32")
    _ole.CoTaskMemFree.argtypes, _ole.CoTaskMemFree.restype = [ctypes.c_void_p], None

    def _guid(text: str):
        guid = (ctypes.c_byte * 16)()
        _ole.CLSIDFromString(ctypes.c_wchar_p(text), guid)
        return guid

    def _method(number: int, *arguments, result=ctypes.HRESULT):
        """Metoda interfejsu COM o tym numerze. Gdy się nie uda, rzuca OSError."""
        return ctypes.WINFUNCTYPE(result, *arguments)(number, f"metoda {number}")

    _POINTER, _TEXT, _NUMBER = ctypes.POINTER(ctypes.c_void_p), wintypes.LPCWSTR, ctypes.POINTER(wintypes.ULONG)
    _release = _method(2, result=wintypes.ULONG)
    _create_checker = _method(5, _TEXT, _POINTER)  # ISpellCheckerFactory
    _check = _method(4, _TEXT, _POINTER)  # ISpellChecker
    _suggest = _method(5, _TEXT, _POINTER)
    _next_error = _method(3, _POINTER)  # IEnumSpellingError
    _error_start, _error_length = _method(3, _NUMBER), _method(4, _NUMBER)  # ISpellingError
    _next_string = _method(3, wintypes.ULONG, _POINTER, _NUMBER)  # IEnumString

    class SystemChecker:
        """Korektor Windows. Program tworzy go raz, bo za każdym razem Windows gubi kilkanaście uchwytów. Można go używać
        z różnych wątków, byle po kolei. CoIncrementMTAUsage podtrzymuje COM do końca programu: gdyby pilnował tego
        wątek, w którym korektor powstał, to koniec tego wątku wywróciłby cały program."""

        def __init__(self):
            factory, self._pointer = ctypes.c_void_p(), ctypes.c_void_p()
            try:
                _ole.CoIncrementMTAUsage(ctypes.byref(ctypes.c_void_p()))
                _ole.CoCreateInstance(_guid("{7AB36653-1796-484B-BDFA-E74F1DB7C1DC}"), None, 1,
                                      _guid("{8E018A9D-2415-4677-BF08-794EA61F94BB}"), ctypes.byref(factory))
                try:
                    _create_checker(factory, LANGUAGE, ctypes.byref(self._pointer))
                finally:
                    _release(factory)
            except OSError as error:
                raise Unavailable from error

        def mistakes(self, text: str) -> list[tuple[int, int]]:
            errors, error, found = ctypes.c_void_p(), ctypes.c_void_p(), []
            _check(self._pointer, text, ctypes.byref(errors))
            try:
                while _next_error(errors, ctypes.byref(error)) == 0 and error:
                    start, length = wintypes.ULONG(), wintypes.ULONG()
                    try:
                        _error_start(error, ctypes.byref(start))
                        _error_length(error, ctypes.byref(length))
                    finally:
                        _release(error)
                    found.append((start.value, length.value))
            finally:
                _release(errors)
            return found

        def hints(self, word: str) -> list[str]:
            strings, text, count, found = ctypes.c_void_p(), ctypes.c_void_p(), wintypes.ULONG(), []
            _suggest(self._pointer, word, ctypes.byref(strings))
            try:
                while _next_string(strings, 1, ctypes.byref(text), ctypes.byref(count)) == 0 and count:
                    found.append(ctypes.wstring_at(text.value))
                    _ole.CoTaskMemFree(text)
            finally:
                _release(strings)
            return found
else:
    class SystemChecker:
        def __init__(self):
            raise Unavailable


# ---------------------------------------------------------------- słowa, które zna program

# Tego Windows nie ma, a w grze pada często. Wykrzykników się nie odmienia.
WORLD = ("Norundria", "krasnoludzki", "elficki", "przeszywanica", "teleport")
SOUNDS = frozenset("hm hmm mhm yhm eh ehh ehm ekhem oh ohh ah ahh ugh uh uhh argh grr psst pff tsk ha haha hehe hihi hoho "
                   "ała auć buu".split())
_DRAWN_OUT = re.compile(rf"({_LETTERS})\1\1", re.IGNORECASE)  # „nieee”, „hmmm”: tak przeciąga się głoski, a nie myli

_ENDINGS = frozenset("""a ą e ę i o u y ia ią ie ię io iu em iem om iom ów iów ami iami ach iach owi iowi owie iowie
    ego iego emu iemu ej iej ym im ych ich ymi imi ze zie""".split()) | {""}
_LONGEST_ENDING = max(map(len, _ENDINGS))
_VOWELS = "aąeęioóuy"
# Przed niektórymi końcówkami zmienia się też koniec tematu: Józek → Józka, kupiec → kupca, Paweł → Pawła …
_SHORTENED = (("iec", "c"), ("ec", "c"), ("iek", "k"), ("ek", "k"), ("eł", "ł"))
# … a po tym jeszcze: Albert → Albercie, Michał → Michale, Elka → Elce, Olga → Oldze, August → Auguście.
_SOFTENED = (("st", "śc"), ("t", "c"), ("ł", "l"), ("k", "c"), ("g", "dz"), ("ch", "sz"))


def _stems(word: str) -> set[str]:
    """Części słowa, do których dochodzą końcówki: „Norundria” → „norundri”, „Józek” → „józek”, „józk”."""
    word = word.casefold()
    stem = word[:-1] if len(word) > 2 and word[-1] in _VOWELS else word
    stems = {word, stem} | {stem[:-len(end)] + new for end, new in _SHORTENED if stem.endswith(end) and len(stem) > 4}
    return stems | {stem[:-len(end)] + new for stem in stems for end, new in _SOFTENED if stem.endswith(end)}


class Words:
    """Zbiór słów, w którym każde jest od razu we wszystkich przypadkach."""

    def __init__(self, words: Iterable[str]):
        self.words = {word.casefold(): word for word in words}
        self._stems = {stem for word in self.words for stem in _stems(word)}

    def __contains__(self, word: str) -> bool:
        word = word.casefold()
        shortest = max(2, len(word) - _LONGEST_ENDING)
        return word in self.words or any(word[:cut] in self._stems and word[cut:] in _ENDINGS
                                         for cut in range(len(word), shortest - 1, -1))

    def similar(self, word: str) -> list[str]:
        """Słowa ze zbioru, w których ktoś mógł zrobić literówkę."""
        return [self.words[found] for found in difflib.get_close_matches(word.casefold(), self.words, 2, 0.8)]


# ---------------------------------------------------------------- lepsze podpowiedzi

# Częste błędy, których Windows nie widzi, bo jest i takie słowo („musze oczy”), albo nie umie ich poprawić.
FIXES = {"musze": "muszę", "wiec": "więc", "tez": "też", "cos": "coś", "miedzy": "między", "mowie": "mówię",
         "stol": "stół", "zona": "żona", "teras": "teraz", "rzycie": "życie", "niema": "nie ma", "niebyło": "nie było",
         "niewolno": "nie wolno", "niemów": "nie mów", "niebój": "nie bój", "zemną": "ze mną", "umią": "umieją",
         "rozumią": "rozumieją", "dlaczemu": "dlaczego", "dziendobry": "dzień dobry", "dzieńdobry": "dzień dobry",
         "spowrotem": "z powrotem", "spowodu": "z powodu", "skolei": "z kolei", "sprzodu": "z przodu",
         "naraze": "na razie", "przedewszystkiem": "przede wszystkim"}
# Tak zaczynają się słowa błędnie pisane razem: „wkońcu”, „niewiem”, „jakto”.
_APART = "w we z ze na za do po o od ode u przy przed przede pod pode nad nade poza bez beze nie co jak".split()
_GLUED = re.compile(rf"([.,;:!?…]+)(?={_LETTERS})")  # „Hej,chodź”: zabrakło spacji
_PLAIN = str.maketrans("ąćęłńóśźż", "acelnuszz")


def _sound(text: str) -> str:
    """Zapis bez tego, co po polsku myli się najczęściej: „rzeka” i „żeka” albo „wziąć” i „wziac” dają to samo."""
    return text.casefold().replace("rz", "z").replace("ch", "h").translate(_PLAIN)


def _like(word: str, text: str) -> str:
    return text[0].upper() + text[1:] if word[0].isupper() else text


class Spelling:
    """Sprawdza słowa i pamięta własny słownik. names daje imiona i nazwy z logów albo None, gdy logi się jeszcze
    czytają."""

    def __init__(self, data_dir: Path, names: Callable[[], Iterable[str] | None] = tuple,
                 checker: Callable[[], Checker] = SystemChecker,
                 clock: Callable[[], float] = time.monotonic):
        self.path = data_dir / FILE_NAME
        self._find_names = names
        self._new_checker = checker
        self._checker: Checker | None = None
        self._clock = clock
        self._lock = threading.RLock()
        self._saved: list[str] = []  # słowa z pliku, z których powstało _own
        self._own = Words(WORLD)
        self._names = Words(())
        self._names_at: float | None = None  # kiedy przyszły imiona

    # ---------------------------------------------------------------- sprawdzanie

    def check(self, chunks: Iterable[str]) -> tuple[list[list[Mistake]], bool]:
        """Błędy w kolejnych kawałkach tekstu (słowach z interpunkcją) i to, czy imiona z logów są już wczytane."""
        with self._lock:
            self._checker = self._checker or self._new_checker()
            self._refresh()
            return [self._mistakes(chunk) for chunk in chunks], self._names_at is not None

    def _refresh(self) -> None:
        words = self.words()
        if words != self._saved:
            self._saved, self._own = words, Words([*WORLD, *words])
        if self._names_at is None or self._clock() - self._names_at > NAMES_AGE:
            names = self._find_names()
            if names is not None:
                self._names_at = self._clock()
                self._names = Words(word for name in names for word in _WORD.findall(name)
                                    if len(word) > 2 and word[0].isupper())

    def _mistakes(self, chunk: str) -> list[Mistake]:
        if any(char > "\uffff" for char in chunk):  # emotka: Windows liczy ją za dwa znaki, a gra jej nie pokaże
            return []
        places = {at: length for at, length in self._checker.mistakes(chunk)}
        places |= {match.start(): len(match[0]) for match in _WORD.finditer(chunk)
                   if match[0].casefold() in FIXES and not match[0].isupper()}
        found = [(at, chunk[at:at + length]) for at, length in sorted(places.items())]
        return [Mistake(at, len(word), self._hints(word)) for at, word in found
                if any(map(str.isalpha, word)) and not self._knows(word)]

    def _knows(self, word: str) -> bool:
        """Imiona pisze się wielką literą, więc „kowal” ani „ktury” nie staną się dobre przez czyjeś imię."""
        return (word in self._own or word.casefold() in SOUNDS or _DRAWN_OUT.search(word) is not None
                or (word[0].isupper() and word in self._names))

    def _hints(self, word: str) -> list[str]:
        if fixed := FIXES.get(word.casefold()):
            return [_like(word, fixed)]
        if _GLUED.search(word):
            return [_GLUED.sub(r"\1 ", word)]
        found = self._checker.hints(word)
        alike = [hint for hint in found if _sound(hint) == _sound(word)]
        apart = [hint for hint in found if " " in hint and hint.split()[0].casefold() in _APART]
        return list(dict.fromkeys([*alike, *self._similar(word), *apart, *self._apart(word), *found]))[:MAX_HINTS]

    def _similar(self, word: str) -> list[str]:
        """Znane programowi słowo z literówką albo imię napisane małą literą."""
        capital = word[0].upper() + word[1:]
        names = self._names.similar(word) if word == capital else [capital] if capital in self._names else []
        return [*(_like(word, known) for known in self._own.similar(word)), *names]

    def _apart(self, word: str) -> list[str]:
        """„wkońcu” → „w końcu”, o ile po rozdzieleniu zostaje prawdziwe słowo."""
        return [f"{word[:len(part)]} {word[len(part):]}" for part in _APART
                if word.casefold().startswith(part) and len(word) > len(part) + 1
                and not self._checker.mistakes(word[len(part):])]

    # ---------------------------------------------------------------- własny słownik

    def words(self) -> list[str]:
        """Słowa z pliku, jedno w wierszu. Plik można też poprawić w Notatniku, więc bywa w kodowaniu Windows."""
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return []
        except OSError as error:
            raise SpellingError(f"Nie udało się odczytać słownika z dysku ({error.strerror or error}).") from error
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1250", errors="replace")
        return list({word.casefold(): word for word in map(str.strip, text.splitlines()) if word}.values())

    def add(self, word: str) -> list[str]:
        word = word.strip()
        if len(word) > MAX_WORD or not _WORD.fullmatch(word):
            raise SpellingError("Do słownika można dodać tylko pojedyncze słowo.")
        with self._lock:
            words = self.words()
            if word.casefold() not in map(str.casefold, words):
                words.append(word)
                self._save(words)
            return words

    def remove(self, word: str) -> list[str]:
        with self._lock:
            words = self.words()
            left = [other for other in words if other.casefold() != word.casefold()]
            if left != words:
                self._save(left)
            return left

    def _save(self, words: Iterable[str]) -> None:
        temporary = self.path.with_name(f"{self.path.name}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text("".join(f"{word}\n" for word in words), encoding="utf-8")
            account.retry(lambda: os.replace(temporary, self.path))
        except OSError as error:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            raise SpellingError(f"Nie udało się zapisać słownika na dysku ({error.strerror or error}).") from error
