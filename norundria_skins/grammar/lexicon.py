"""Słownik form: mówi, czym jest dane słowo (część mowy, przypadek, liczba, osoba) i jakie formy można z nim pomylić.

files/slownik.dict to słownik Morfologik (ponad 4 mln form) jako automat CFSA2, czyli graf liter: słowo znajduje się, idąc
po nim litera po literze. Plik leży w pamięci taki, jaki jest, więc nie trzeba go rozpakowywać ani wczytywać po kolei.
"""

import lzma
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple
from zlib import crc32

FILES = Path(__file__).parent / "files"
_DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
_FOLD = str.maketrans("ąćęłńóśźż", "acelnoszz")

_NEXT, _LAST, _FINAL, _LABEL = 0x80, 0x40, 0x20, 0x1F  # bity na początku każdej krawędzi grafu

_JOINING = frozenset("i oraz lub albo bądź ani a ale lecz tudzież zaś czyli".split())
_OPENING = frozenset("""że żeby aby ażeby by bo gdy gdyż gdyby kiedy jeśli jeżeli jeśliby skoro zanim nim aż dopóki póki
    czy ponieważ jakby choć chociaż choćby ile skąd dokąd dlaczego czemu niż niby jak co kto kogo komu kim czego czym gdzie
    odkąd którędy więc iż jakoby""".split()) | {stem + end for stem in ("że", "a", "aże", "", "gdy", "jak", "choć", "jeśli")
                                                 for end in ("bym", "byś", "byśmy", "byście")}
_ITSELF = frozenset("conj comp prep qub interj ppron12 ppron3 siebie pred num brev burk".split())  # każde z nich inne
_GENDERS = {"m1": "o", "m2": "z", "m3": "r", "f": "f", "n1": "n", "n2": "n", "p1": "o", "p2": "p", "p3": "p"}


class Word(NamedTuple):
    """To, co o słowie widzi model. Teksty są zamienione na numery."""

    text: int
    kind: int  # klasa zgrubna: część mowy, liczba, przypadki albo osoba
    shape: int  # klasa dokładna: jeszcze rodzaj i aspekt
    lemma: int
    verb: int = 0  # czasownik w formie osobowej: 0 nie, 1 bywa, 2 tak
    link: int = 0  # 1 spójnik jak „i”, 2 spójnik jak „że” albo zaimek jak „który”
    noun: bool = False
    prep: bool = False
    subject: bool = False  # może być podmiotem
    known: bool = False


NOTHING = Word(7, 7, 7, 7)  # miejsce poza zdaniem


def number(text: str) -> int:
    return crc32(text.encode())


def _genders(field: str) -> str:
    return "".join(sorted({_GENDERS[gender] for gender in field.split(".")}))


def _describe(tag: str) -> tuple[list[str], list[str]]:
    """Klasy zgrubne i dokładne jednego znaczenia: „subst:sg:gen:f” → Nsg i Nsgf."""
    part, *rest = tag.split(":")
    if part == "verb":
        mood = rest[0]
        if mood in ("fin", "bedzie"):
            who = f"V{rest[1][0]}{rest[2][0]}"
            return [who], [f"{who}{'!' if 'perf' in rest else ''}"]
        if mood in ("praet", "pot", "winien"):
            person = next((field[0] for field in rest if field in ("pri", "sec", "ter")), "t")
            who = f"V{rest[1][0]}{person}"
            return [who], [f"{who}-{_genders(rest[2])}{'?' if mood == 'pot' else ''}"]
        return [mood], [mood]
    if part in ("subst", "depr", "ger") and len(rest) > 1:
        cases = [f"N{rest[0][0]}{case}" for case in rest[1].split(".")]
        return cases, [case + (_genders(rest[2]) if len(rest) > 2 else "") for case in cases]
    if part in ("adj", "ppas", "pact") and len(rest) > 2:
        cases = [f"A{rest[0][0]}{case}" for case in rest[1].split(".")]
        return cases, [f"{case}{'' if part == 'adj' else '+'}{_genders(rest[2])}" for case in cases]
    return [part], [part]


def part_of_speech(tag: str) -> str:
    part = tag.split(":")[0]
    return {"ppas": "adj", "pact": "adj", "depr": "subst"}.get(part, part)


def _name(word: str) -> str:
    """Klasa imienia albo nazwy. O przypadku mówi końcówka, więc imiona, których słownik nie zna, mają te same klasy."""
    return f"^{'em' if word.endswith('em') else word[-1] if word[-1] in 'aąeęioóuy' else ''}"


def paradigm(base: str, tag: str) -> str | None:
    """Formy z tym samym kluczem różnią się tylko tym, o czym decyduje reszta zdania: czasownik liczbą i rodzajem,
    rzeczownik przypadkiem, przymiotnik wszystkimi trzema. None: tego słowa nie porównuje się odmianą."""
    part, *rest = tag.split(":")
    if part == "verb" and rest[0] in ("fin", "bedzie", "praet", "pot") and "ter" in rest:
        return f"{base}:{rest[0]}{'!' if 'perf' in rest else ''}"
    if part in ("subst", "depr") and len(rest) > 2:  # depr to „krasnoludy” obok „krasnoludowie”
        return f"{base}:{rest[0]}"
    if part in ("adj", "ppas", "pact") and len(rest) > 3:
        return f"{base}:{part}:{rest[3]}{':neg' if 'neg' in rest else ''}"
    return f"{base}:num" if part == "num" and len(rest) > 2 else None


def folded(word: str) -> str:
    """Klucz form, które różnią się tylko polskimi znakami: „ruszą” i „rusza”."""
    return f"{word.translate(_FOLD)}:="


class Lexicon:
    def __init__(self, dictionary: bytes, senses: dict[str, str] | None = None, variants: str = ""):
        """senses to numery znaczeń, których naprawdę się używa („ma” to prawie zawsze „mieć”, a nie „mój”), a variants
        grupy form, które warto ze sobą porównywać: w wierszu kod, ile liter uciąć, końcówki i słowa z tą odmianą."""
        size = dictionary[7]
        self._labels = dictionary[8:8 + size]
        self._arcs = dictionary[8 + size:]
        self._root = self._target(0)
        self._senses = senses or {}
        self._groups = {f"{base}:{code}": (int(cut), endings)
                        for code, cut, endings, *bases in map(str.split, variants.splitlines()) for base in bases}
        self.word = lru_cache(maxsize=50_000)(self._word)
        self.key = lru_cache(maxsize=50_000)(self._key)

    @classmethod
    def load(cls) -> "Lexicon":
        def read(name: str) -> str:
            return lzma.decompress((FILES / name).read_bytes()).decode()
        return cls((FILES / "slownik.dict").read_bytes(), dict(map(str.split, read("znaczenia.xz").splitlines())),
                   read("grupy.xz"))

    # ---------------------------------------------------------------- automat

    def _skip(self, arc: int) -> int:
        """Miejsce zaraz za krawędzią."""
        arcs, flags = self._arcs, self._arcs[arc]
        arc += 1 if flags & _LABEL else 2
        if not flags & _NEXT:
            while arcs[arc] & 0x80:
                arc += 1
            arc += 1
        return arc

    def _target(self, arc: int) -> int:
        """Stan, do którego prowadzi krawędź. 0 to koniec."""
        arcs = self._arcs
        if arcs[arc] & _NEXT:
            while not arcs[arc] & _LAST:
                arc = self._skip(arc)
            return self._skip(arc)
        arc += 1 if arcs[arc] & _LABEL else 2
        value = shift = 0
        while True:
            byte = arcs[arc]
            value |= (byte & 0x7F) << shift
            if byte < 0x80:
                return value
            arc, shift = arc + 1, shift + 7

    def _edges(self, state: int) -> Iterator[tuple[int, int]]:
        arcs = self._arcs
        while True:
            flags = arcs[state]
            yield (self._labels[flags & _LABEL] if flags & _LABEL else arcs[state + 1]), state
            if flags & _LAST:
                return
            state = self._skip(state)

    def _endings(self, state: int) -> Iterator[bytes]:
        """Wszystkie dokończenia od tego stanu. Bez rekurencji, bo opis słowa „ladaco” ma ponad 1000 znaków."""
        waiting = [(state, b"")]
        while waiting:
            state, text = waiting.pop()
            for byte, arc in self._edges(state):
                longer = text + bytes((byte,))
                if self._arcs[arc] & _FINAL:
                    yield longer
                if target := self._target(arc):
                    waiting.append((target, longer))

    def senses(self, word: str) -> list[tuple[str, str]]:
        """Wszystkie znaczenia słowa jako (forma podstawowa, znacznik), po kolei."""
        source = word.encode()
        state = self._root
        for wanted in source + b";":
            state = next((self._target(arc) for byte, arc in self._edges(state) if byte == wanted), 0)
            if not state:
                return []
        found = set()
        for ending in self._endings(state):
            code, tags = ending.split(b";", 1)
            base = source[code[0] - 65:len(source) - (code[1] - 65)] + code[2:]
            found.update((base.decode(), tag) for tag in tags.decode().split("+"))
        return sorted(found)

    # ---------------------------------------------------------------- słowa

    def live(self, word: str) -> list[tuple[str, str]]:
        """Znaczenia, których naprawdę się używa, najczęstsze pierwsze."""
        senses = self.senses(word) or self.senses(word.capitalize())
        return [senses[_DIGITS.index(sense)] for sense in self._senses[word]] if word in self._senses else senses

    def _key(self, word: str, first: bool) -> str:
        """Pod jaką postacią model widzi słowo. Wielka litera zostaje tylko w imionach i nazwach, czyli w słowach, których
        słownik nie zna, i w tych, które zna jako nazwy własne, o ile nie zaczynają zdania."""
        lower = word.lower()
        if word[0] == lower[0]:
            return lower
        name = lower.capitalize()
        return name if not self.word(lower).known or not first and self.senses(name) else lower

    def _word(self, word: str) -> Word:
        senses = self.live(word)
        parts = {tag.split(":")[0] for _, tag in senses}
        link = (1 if word in _JOINING else 2 if word in _OPENING or (word.startswith(("któr", "jaki", "jaka", "jaką"))
                                                                    and not word.endswith(("ś", "kolwiek"))) else 0)
        verbs = [tag.startswith("verb:") and ":inf" not in tag or tag == "pred" for _, tag in senses]
        if word.isdigit():
            kind = shape = "0"
        elif not senses:
            kind, shape = (_name(word), f"^{word[-2:]}") if word[0].isupper() else (f"?{word[-2:]}",) * 2
        elif link or parts & _ITSELF:
            kind = shape = f"={word}"
        else:
            kinds, shapes = zip(*(_describe(tag) for _, tag in senses))
            kind, shape = ("/".join(sorted({name for names in group for name in names})) for group in (kinds, shapes))
            if all(base[0].isupper() for base, _ in senses):
                kind = _name(word)
        return Word(
            number(word), number(kind), number(shape), number(f"L{senses[0][0] if senses else word}"),
            verb=2 if verbs and all(verbs) else 1 if any(verbs) else 0, link=link,
            noun=bool(parts & {"subst", "ger", "depr"}), prep="prep" in parts,
            subject=any(":nom" in tag and tag.startswith(("subst", "depr", "ppron")) for _, tag in senses), known=bool(senses),
        )

    def _group(self, key: str) -> list[str]:
        if key not in self._groups:
            return []
        cut, endings = self._groups[key]
        base = key.split(":")[0]
        return [base[:len(base) - cut] + end for end in endings.split(",")]

    def lookalikes(self, word: str) -> list[str]:
        """Inne słowa, które różnią się tylko polskimi znakami, najwyżej dwoma."""
        return [other for other in self._group(folded(word))
                if other != word and sum(a != b for a, b in zip(other, word)) <= 2]

    def inflections(self, word: str) -> list[str]:
        """To samo słowo w innej liczbie, rodzaju albo przypadku. Puste, gdy słowo ma też całkiem inne znaczenie, tak jak
        „ostrzy”, które jest czasownikiem („ostrzy nóż”) i przymiotnikiem („ostrzy zawodnicy”)."""
        senses = self.live(word)
        keys = dict.fromkeys(paradigm(*sense) for sense in senses)
        if None in keys or len({part_of_speech(tag) for _, tag in senses}) > 1:
            return []
        alike = {word, *self.lookalikes(word)}
        return [other for other in dict.fromkeys(form for key in keys for form in self._group(key)) if other not in alike]
