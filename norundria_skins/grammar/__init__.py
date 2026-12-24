"""Podpowiedzi do całych zdań dla zakładki „Pisanie”: brakujące przecinki i słowa, które istnieją, ale tu nie pasują
(„ruszą” zamiast „rusza”). Pojedyncze słowa sprawdza spelling.py.

Zdanie oceniają małe modele statystyczne z katalogu files. Działają bez internetu, więc tekst nie opuszcza komputera.
"""

import re
import threading
from typing import NamedTuple

from .lexicon import Lexicon, Word
from .model import COMMA, END, OTHER, Model, gap_features, word_features

# Od jakiej pewności pokazywać podpowiedź. Niżej program widzi więcej błędów, ale częściej czepia się dobrego tekstu.
COMMA_FROM, LOOKALIKE_FROM, INFLECTION_FROM = 0.3, 3.5, 7
MAX_HINTS = 3
LONGEST = 90  # dłuższe „zdanie” (np. wklejona lista) idzie po kawałku
_TOKEN = re.compile(r"([^\W\d_]+(?:['’-][^\W\d_]+)*|\d+)|([^\w\s]+)|(\n\s*\n)")
_FINISHES = re.compile(r"[.?!…*]")


class Hint(NamedTuple):
    at: int  # od którego znaku zdania zaczyna się słowo
    length: int
    comma: bool  # za tym słowem brakuje przecinka; inaczej: lepiej pasuje inna forma
    hints: list[str]


class Token(NamedTuple):
    at: int
    word: str
    gap: int  # znak za słowem


def split(text: str) -> list[Token]:
    """Słowa i znaki, które po nich stoją."""
    found = []
    for match in _TOKEN.finditer(text):
        if match[1]:
            found.append([match.start(), match[1], 0])
        elif found:
            mark = END if match[3] or _FINISHES.search(match[2]) else COMMA if match[2] == "," else OTHER
            found[-1][2] = max(found[-1][2], mark)
    if found:
        found[-1][2] = END
    return [Token(*token) for token in found]


def _like(word: str, text: str) -> str:
    if len(word) > 1 and word.isupper():
        return text.upper()
    return text[0].upper() + text[1:] if word[0].isupper() else text


class Grammar:
    """Wczytuje dane dopiero przy pierwszym zdaniu, żeby nie spowalniać startu programu."""

    def __init__(self):
        self._lock = threading.Lock()
        self._lexicon: Lexicon | None = None

    def _load(self) -> None:
        with self._lock:
            if self._lexicon is None:
                self._commas, self._lookalikes, self._inflections = map(Model.load, ("przecinki", "ogonki", "odmiana"))
                self._lexicon = Lexicon.load()

    def check(self, sentence: str) -> list[Hint]:
        self._load()
        tokens = split(sentence)
        return [hint for start in range(0, len(tokens), LONGEST) for hint in self._check(tokens[start:start + LONGEST])]

    def _check(self, tokens: list[Token]) -> list[Hint]:
        if len(tokens) < 2:
            return []
        keys, words, gaps = self.read(tokens)
        found = []
        for i, (at, word, _) in enumerate(tokens):
            better = sorted((form for form in self.forms(words, gaps, i, keys[i]) if form[0] > 0), reverse=True)
            if better:
                found.append(Hint(at, len(word), False, [_like(word, form) for _, form in better[:MAX_HINTS]]))
            elif not gaps[i] and self.comma(words, gaps, i) > COMMA_FROM:
                found.append(Hint(at, len(word), True, [f"{word}, {tokens[i + 1].word}"]))
        return found

    def read(self, tokens: list[Token]) -> tuple[list[str], list[Word], list[int]]:
        """Zdanie tak, jak widzi je model: słowa, ich opisy i znaki za nimi."""
        keys = [self._lexicon.key(token.word, not i) for i, token in enumerate(tokens)]
        return keys, [self._lexicon.word(key) for key in keys], [token.gap for token in tokens[:-1]] + [END]

    def comma(self, words: list[Word], gaps: list[int], i: int) -> float:
        return self._commas.score(gap_features(words, gaps, i))

    def forms(self, words: list[Word], gaps: list[int], i: int, word: str) -> list[tuple[float, str]]:
        """Formy podobne do słowa i to, o ile lepiej od niego pasują ponad wymaganą pewność."""
        found, features = [], None
        for model, others, needed in ((self._lookalikes, self._lexicon.lookalikes(word), LOOKALIKE_FROM),
                                      (self._inflections, self._lexicon.inflections(word), INFLECTION_FROM)):
            if others:
                features = features or word_features(words, gaps, i)
                own = model.fit(features, words[i])
                found += [(model.fit(features, self._lexicon.word(other)) - own - needed, other) for other in others]
        return found
