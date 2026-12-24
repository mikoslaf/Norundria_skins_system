"""Ocena miejsc w zdaniu: czy brakuje tu przecinka i czy inna forma słowa nie pasuje lepiej.

Model to suma wag cech. Cecha opisuje kawałek otoczenia, np. „słowo przed to »wiem«, a słowo po to »że«”, a jej waga mówi,
jak bardzo przemawia to za przecinkiem. W pliku nie ma żadnych tekstów, tylko numery cech (skróty ich treści) i wagi.
Policzył je tools/train_grammar.py na książkach z domeny publicznej i zdaniach z Tatoeba, i on też korzysta z opisu cech.
"""

import lzma
from array import array
from bisect import bisect_left
from collections.abc import Callable, Iterable, Iterator, Sequence
from itertools import accumulate, takewhile

from .lexicon import FILES, NOTHING, Word

COMMA, OTHER, END = 1, 2, 3  # znak po słowie: przecinek, inny znak w zdaniu, koniec zdania; 0 to brak znaku
BITS = 24  # tyle bitów ma numer cechy
SCALE = 24  # wagi w pliku są całkowite: 24 to 1
MIX, SPREAD, _MASK = 0xBF58476D1CE4E5B9, 0x9E3779B97F4A7C15, 0xFFFFFFFFFFFFFFFF

# Otoczenie luki między słowami. l0 i r0 to słowa tuż przy niej, l1 i r1 następne, a lk0 … rk1 ich klasy. Reszta dotyczy
# odcinków do najbliższych znaków: czy są tam czasowniki i spójniki (state), pierwsze słowo, czasowniki, długość, znaki.
GAP_FIELDS = "l0 l1 r0 r1 lk0 lk1 rk0 rk1 state first lemma verb next left right marks end".split()
GAP_FEATURES = """; r0; l0; l0 r0; r0 r1; l1 l0; l1 l0 r0; l0 r0 r1; lk0 rk0; lk1 lk0 rk0; lk0 rk0 rk1; state rk0; state lk0;
    state lk0 rk0; state r0; state l0; first state left; first state rk0; left right state; verb next state;
    lemma state rk0; r0 r1 state; left l0 r0; right r0 end; marks state; l0 rk0; lk0 r0; right l0 rk0; right rk0 end;
    left lk0 rk0; left lk0 marks"""

# Otoczenie słowa: sąsiednie słowa i ich formy podstawowe (…m), klasy zgrubne (…k) i dokładne (…s), znaki (lg, rg, marks),
# najbliższe czasowniki, przyimek i rzeczowniki, a z „d” na końcu ich odległość.
WORD_FIELDS = """l0 r0 lk0 rk0 ls0 ls1 rs0 rs1 lm0 lm1 rm0 rm1 lg rg marks verb verbm verbd next nextd prep prepd noun nounm
    nound back backd before after has""".split()
FORM_FEATURES = """; lm0; lm1; rm0; rm1; verbm; nounm; ls0 lg; rs0 rg; verb verbd; next nextd; marks; prep"""
SHAPE_FEATURES = """; l0; r0; ls0 lg; rs0 rg; ls1 ls0; rs0 rs1; verb verbd; next nextd; verb next verbd; verbm verbd;
    prep prepd; prep noun; noun nound; back backd; back verb; marks; lm0; rm0; before has; after has; before after has;
    l0 verb; verb rs0; prep ls0; lk0 rk0 marks; before verb verbd"""


def templates(features: str, fields: list[str], first: int = 0) -> list[tuple[int, tuple[int, ...]]]:
    """Każda cecha jako liczba, od której zaczyna się jej skrót, i numery pól, z których powstaje."""
    return [((first + i + 1) * SPREAD & _MASK, tuple(map(fields.index, names.split())))
            for i, names in enumerate(features.split(";"))]


GAP = templates(GAP_FEATURES, GAP_FIELDS)
FORM = templates(FORM_FEATURES, WORD_FIELDS)
SHAPE = templates(SHAPE_FEATURES, WORD_FIELDS, len(FORM))


def around_gap(words: Sequence[Word], gaps: Sequence[int], i: int) -> list[int]:
    """Otoczenie luki za słowem i, w kolejności GAP_FIELDS. Ostatni znak w gaps to zawsze koniec zdania."""
    start, stop = i, i + 1
    while start and not gaps[start - 1]:
        start -= 1
    while not gaps[stop]:
        stop += 1
    left, right = words[start:i + 1][::-1], words[i + 1:stop + 1]
    verb, following = (next((word for word in side if word.verb), NOTHING) for side in (left, right))
    links, more = ([word.link for word in takewhile(lambda word: not word.verb, side) if word.link] for side in (left, right))
    state = (1 + max(word.verb for word in left) + 3 * max(links, default=0) + 9 * any(word.link == 2 for word in left)
             + 18 * max(word.verb for word in right) + 54 * (more[0] if more else 0))
    l0, l1, r0, r1 = words[i], _at(words, i - 1), words[i + 1], _at(words, i + 2)
    return [l0.text, l1.text, r0.text, r1.text, l0.kind, l1.kind, r0.kind, r1.kind, state, words[start].text, verb.lemma,
            verb.kind, following.kind, min(len(left), 6), min(len(right), 6),
            (gaps[start - 1] if start else 4) * 5 + gaps[stop], gaps[stop]]


def around_word(words: Sequence[Word], gaps: Sequence[int], i: int) -> list[int]:
    """Otoczenie słowa i, w kolejności WORD_FIELDS. O samym słowie nic nie mówi."""
    l0, l1, r0, r1 = (_at(words, i + step) for step in (-1, -2, 1, 2))
    verb, verb_far, before = _toward_verb(words, gaps, i, -1)
    following, next_far, after = _toward_verb(words, gaps, i, 1)
    prep, prep_far = _nearest(words, gaps, i, -1, lambda word: word.prep, lambda word: word.verb == 2 or word.link > 0)
    noun, noun_far = _nearest(words, gaps, i, 1, lambda word: word.noun)
    back, back_far = _nearest(words, gaps, i, -1, lambda word: word.noun)
    left_gap, right_gap = (gaps[i - 1] if i else END), gaps[i]
    return [l0.text, r0.text, l0.kind, r0.kind, l0.shape, l1.shape, r0.shape, r1.shape, l0.lemma, l1.lemma, r0.lemma,
            r1.lemma, left_gap, right_gap, left_gap * 4 + right_gap, verb.shape, verb.lemma, verb_far, following.shape,
            next_far, prep.text, prep_far, noun.shape, noun.lemma, noun_far, back.shape, back_far, before.shape, after.shape,
            verb is not NOTHING or following is not NOTHING]


def _at(words: Sequence[Word], i: int) -> Word:
    return words[i] if 0 <= i < len(words) else NOTHING


def _toward_verb(words: Sequence[Word], gaps: Sequence[int], i: int, step: int) -> tuple[Word, int, Word]:
    """Najbliższy czasownik po jednej stronie słowa, jego odległość razem z tym, przez jaki znak albo spójnik się do niego
    idzie, i pierwszy możliwy podmiot po drodze, o ile nie ma przed nim znaku."""
    subject, barrier, j = NOTHING, 0, i + step
    while 0 <= j < len(words):
        word = words[j]
        if gaps[min(j, j - step)]:
            barrier = max(barrier, 1)
            subject = subject if subject is not NOTHING else None
        if word.link:
            barrier = max(barrier, 1 + word.link)
        if subject is NOTHING and word.subject:
            subject = word
        if word.verb == 2:
            return word, barrier * 8 + min(abs(i - j), 5), subject or NOTHING
        j += step
    return NOTHING, barrier * 8, subject or NOTHING


def _nearest(words: Sequence[Word], gaps: Sequence[int], i: int, step: int, wanted: Callable[[Word], bool],
             stop: Callable[[Word], bool] = lambda word: False) -> tuple[Word, int]:
    """Najbliższe takie słowo, najwyżej trzy miejsca dalej i bez znaku po drodze, i liczba słów przed nim."""
    for between in range(3):
        j = i + step * (between + 1)
        if not 0 <= j < len(words) or gaps[min(j, j - step)]:
            return NOTHING, between
        if wanted(words[j]):
            return words[j], between
        if stop(words[j]):
            return NOTHING, between
    return NOTHING, 3


def gap_features(words: Sequence[Word], gaps: Sequence[int], i: int) -> list[int]:
    """Skróty cech luki za słowem i."""
    return list(_hashes(GAP, around_gap(words, gaps, i)))


def word_features(words: Sequence[Word], gaps: Sequence[int], i: int) -> tuple[list[int], list[int]]:
    """Skróty cech miejsca i, do których trzeba jeszcze dodać samo słowo: jego tekst albo klasę."""
    context = around_word(words, gaps, i)
    return list(_hashes(FORM, context)), list(_hashes(SHAPE, context))


def _hashes(features: Iterable[tuple[int, tuple[int, ...]]], context: Sequence[int]) -> Iterator[int]:
    for value, fields in features:
        for field in fields:
            value = (value ^ context[field]) * MIX & _MASK
            value ^= value >> 29
        yield value


class Model:
    """Wagi cech ułożone według numerów. W pliku zamiast numerów są odstępy między nimi: młodsze bajty, starsze, wagi."""

    def __init__(self, packed: bytes):
        raw = lzma.decompress(packed)
        size = len(raw) // 3
        steps = (low + 256 * high for low, high in zip(raw[:size], raw[size:2 * size]))
        self._keys = array("I", accumulate(steps))
        self._keys.append(1 << BITS)
        self._weights = array("b", raw[2 * size:])

    @classmethod
    def load(cls, name: str) -> "Model":
        return cls((FILES / f"{name}.xz").read_bytes())

    def score(self, values: Iterable[int]) -> float:
        keys, total = self._keys, 0
        for value in values:
            key = (value * SPREAD & _MASK) >> 64 - BITS
            at = bisect_left(keys, key)
            if keys[at] == key:
                total += self._weights[at]
        return total / SCALE

    def fit(self, features: tuple[list[int], list[int]], word: Word) -> float:
        """Jak dobrze słowo pasuje w miejsce o tych cechach."""
        def mixed():
            for values, own in zip(features, (word.text, word.shape)):
                for value in values:
                    value = (value ^ own) * MIX & _MASK
                    yield value ^ value >> 29
        return self.score(mixed())
