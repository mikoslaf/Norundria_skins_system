# /// script
# requires-python = ">=3.12"
# dependencies = ["numba>=0.61", "numpy>=2.1"]
# ///
"""Uczy modele z norundria_skins/grammar i zapisuje pliki w norundria_skins/grammar/files. Potrzebne tylko do zmiany tych
modeli: program korzysta z gotowych plików.

    uv run tools/train_grammar.py KATALOG

W katalogu mają leżeć:
- slownik.dict: słownik Morfologik (polish.dict z paczki org.carrot2:morfologik-polish 2.1.9 z Maven Central);
- zdania.tsv: polskie zdania z Tatoeba (rozpakowane downloads.tatoeba.org/exports/per_language/pol/pol_sentences.tsv.bz2);
- proza/*.txt i dramaty/*.txt: książki z domeny publicznej z wolnelektury.pl.

Co dziesiąty tekst zostaje odłożony. Modele go nie widzą, a na końcu skrypt mierzy na nim, ile błędów znajdują i jak
często mylą się na poprawnym tekście. Całość trwa około 6 minut i zajmuje do 3 GB pamięci.
"""

import lzma
import re
import shutil
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from os.path import commonprefix
from pathlib import Path
from typing import NamedTuple

import numba
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from norundria_skins import grammar  # noqa: E402
from norundria_skins.grammar import lexicon, model  # noqa: E402
from norundria_skins.grammar.lexicon import FILES, Lexicon, part_of_speech  # noqa: E402

SOURCES = {"proza": (1, 2.5), "dramaty": (2.5, 1.6), "zdania": (3, 1.3)}  # waga zdania i ile razy większa w czasie teraz
# Częste formy, przy których sama statystyka zostawia też złe znaczenie („ma” jako „moja”).
MEANT = {"ma": "mieć", "łapie": "łapać", "patrz": "patrzeć", "gra": "grać", "myślą": "myśleć",
         "wart": "wart", "warta": "wart", "warte": "wart", "warci": "wart"}
MIX, SPREAD, SHIFT = np.uint64(model.MIX), np.uint64(model.SPREAD), np.uint64(64 - model.BITS)
EMPTY = np.uint64(lexicon.NOTHING.text)
MOST = 24  # najwięcej form do porównania z jednym słowem
FIELDS = lexicon.Word._fields[:-1]  # known jest potrzebne tylko przy czytaniu


class Task(NamedTuple):
    features: list
    size: int  # tyle cech zostaje w pliku
    rates: tuple  # tempo nauki w kolejnych przejściach
    share: float  # jaka część prozy bierze udział w jednym przejściu
    rare: int  # cecha widziana mniej razy się nie liczy


FORMS = model.FORM + model.SHAPE
TASKS = {"przecinki": Task(model.GAP, 300_000, (.12, .07, .04), 1, 5), "ogonki": Task(FORMS, 200_000, (.12, .07, .04), 1, 3),
         "odmiana": Task(FORMS, 400_000, (.12, .07, .04), .7, 3)}


# ---------------------------------------------------------------- teksty

@lru_cache
def plain(dictionary):
    return Lexicon(dictionary.read_bytes())


def listed(text, dictionary):
    """Słowa tak, jak widzi je model, i znaki za nimi."""
    found, first = [], True
    for _, word, gap in grammar.split(text):
        found.append((plain(dictionary).key(word, first), gap))
        first = gap == model.END
    return found


def read(dictionary, path):
    """Jedna książka, bez przypisów i stopki. Odpadają sztuki pisane wierszem i teksty spoza domeny publicznej."""
    text, *foot = path.read_text("utf-8", "ignore").replace("\r", "").split("\n-----\n")
    if "domenie publicznej" not in " ".join(" ".join(foot).split()):
        return []
    head = text.find("ISBN")
    text = re.sub(r"\[\d+\]", "", text[head + 30:] if 0 <= head < 3000 else text)
    if path.parent.name == "dramaty":
        rows = [row for row in map(str.strip, text.split("\n")) if len(row) > 12 and not row.isupper()]
        if len(rows) < 50 or sum(row[-1] in ".?!…:—)/" for row in rows) < .8 * len(rows):
            return []
    return listed(text, dictionary)


def look(dictionary, words):
    return [plain(dictionary).senses(word) or plain(dictionary).senses(word.capitalize()) for word in words]


def describe(files, words):
    known = Lexicon(*files)
    return [(known.word(word), known.lookalikes(word), known.inflections(word)) for word in words]


def prepare(folder):
    """Zamienia teksty na tablice, wybiera żywe znaczenia słów i formy warte porównania."""
    with ProcessPoolExecutor(5) as pool:
        def spread(job, items, size=4000):
            parts = pool.map(job, [items[at:at + size] for at in range(0, len(items), size)])
            return [found for part in parts for found in part]

        dictionary = folder / "slownik.dict"
        texts = {name: list(pool.map(partial(read, dictionary), sorted((folder / name).glob("*.txt")), chunksize=8))
                 for name in ("proza", "dramaty")}
        lines = (folder / "zdania.tsv").read_text("utf-8").splitlines()
        texts["zdania"] = [listed(line.split("\t")[2], dictionary) for line in lines]
        count = Counter(word for found in texts.values() for text in found for word, _ in text)
        names = [word for word, _ in count.most_common()]
        often = np.array([count[word] for word in names])
        senses = spread(partial(look, dictionary), names)
        alive = living(names, often, senses)
        variants = groups(names, often, Lexicon(dictionary.read_bytes(), alive))
        rows = spread(partial(describe, (dictionary.read_bytes(), alive, variants)), names)

    shutil.copyfile(dictionary, FILES / "slownik.dict")
    (FILES / "znaczenia.xz").write_bytes(pack("".join(f"{word} {order}\n" for word, order in sorted(alive.items())).encode()))
    (FILES / "grupy.xz").write_bytes(pack(variants.encode()))
    at = {word: i for i, word in enumerate(names)}
    arrays = {field: np.array([getattr(word, field) for word, *_ in rows], np.uint64 if i < 4 else np.int8)
              for i, field in enumerate(FIELDS)}
    for name, column in (("ogonki", 1), ("odmiana", 2)):
        found = [[at[form] for form in row[column][:MOST]] for row in rows]
        arrays[f"{name}_from"] = np.cumsum([0, *map(len, found)], dtype=np.int32)
        arrays[f"{name}_others"] = np.array([form for forms in found for form in forms], np.int32)
    present, past = (np.array([any(re.match(tags, tag) for _, tag in found) for found in senses])
                     for tags in (r"verb:(fin|bedzie).*:ter", "verb:praet"))
    for name, found in texts.items():
        for part, kept in (("", [text for i, text in enumerate(found) if i % 10]), ("_nowe", found[::10])):
            arrays[f"{name}{part}_ids"] = np.array([at[word] for text in kept for word, _ in text], np.int32)
            arrays[f"{name}{part}_gaps"] = np.array([gap for text in kept for _, gap in text], np.int8)
    np.savez(folder / "tablice.npz", often=often, present=present, past=past, **arrays)
    print("słów w tekstach:", often.sum(), "różnych form:", len(names), "znaczeń:", len(alive), flush=True)


def living(names, often, senses):
    """Które znaczenia słowa naprawdę się zdarzają. Najpierw liczy, jak częste są całe odmiany i poszczególne formy
    (algorytm EM), a potem odrzuca znaczenia, na które wypada mniej niż 6% użyć."""
    bases, tags, rows = {}, {}, []
    for i, found in enumerate(senses):
        for base, tag in found:
            if tag != "adja" or len(found) == 1:
                form = re.sub(r"^(verb.*?):(?:im)?perf\b.*", r"\1", tag)  # bez aspektu i „się”, bo te ma całe słowo
                rows.append((i, bases.setdefault((base, part_of_speech(tag)), len(bases)), tags.setdefault(form, len(tags))))
    form, base, tag = np.array(rows).T
    likely = proven(names, often, form, base, np.array([part for _, part in bases]))[base]
    likely |= (np.bincount(form, likely, len(names)) == 0)[form]  # każde słowo musi coś znaczyć
    form, base, tag = form[likely], base[likely], tag[likely]
    kinds = np.unique([part_of_speech(name) for name in tags], return_inverse=True)[1]
    of_base, of_tag = np.full(len(bases), 1 / len(bases)), np.ones(len(tags))

    def chances(more=1.):
        joint = of_base[base] * (of_tag * more)[tag]
        return joint / np.maximum(np.bincount(form, joint, len(names)), 1e-300)[form]
    for _ in range(25):
        uses = chances() * often[form]
        of_base = np.bincount(base, uses, len(bases)) + .02
        of_base /= of_base.sum()
        of_tag = np.bincount(tag, uses, len(tags)) + .5
        of_tag /= np.bincount(kinds, of_tag)[kinds]
    # Książki są w czasie przeszłym, a w grze pisze się „ostrzy topór”, więc taki czasownik dostaje też drugą szansę.
    now = np.array([3 if re.match("verb:fin:(sg|pl):ter", name) else 1 for name in tags])
    meanings, which = np.unique(form * len(bases) + base, return_inverse=True)
    share = dict(zip(meanings.tolist(), np.maximum(*(np.bincount(which, chances(more)) for more in (1, now))).tolist()))
    alive = {}
    for i, (name, found) in enumerate(zip(names, senses)):
        if often[i] < 8 or not 2 <= len(found) <= 36:
            continue
        kept = [(-share.get(i * len(bases) + bases.get((word, part_of_speech(label)), -1), 0), j)
                for j, (word, label) in enumerate(found) if MEANT.get(name, word) == word]
        order = "".join(lexicon._DIGITS[j] for less, j in sorted(kept) if less <= -.06 or name in MEANT)
        if order != lexicon._DIGITS[:len(found)]:
            alive[name] = order
    return alive


def proven(names, often, form, base, parts):
    """Czy odmiana w ogóle jest w tekstach. Nie ma tam czasownika „głębić”, tylko „głębi”, które jest też rzeczownikiem,
    ani przymiotnika „królowy”, tylko „królowej”. Czasownik ma formy, których nie da się z niczym pomylić, a przymiotnik
    typowe końcówki."""
    form, base = np.divmod(np.unique(form * len(parts) + base), len(parts))
    single = (np.bincount(form, minlength=len(names)) == 1)[form]
    typical = np.array([name.endswith(("ego", "emu", "ych", "ich", "ymi", "imi")) for name in names])[form]
    sure = np.where(parts[base] == "adj", typical, single)
    needed = np.select([parts == "adj", (parts == "verb") | (parts == "ger")], [.02, .05])
    return np.bincount(base, often[form] * sure, len(parts)) >= needed * np.bincount(base, often[form], len(parts))


def groups(names, often, known):
    """Formy do porównywania, tylko takie, które w tekstach się powtarzają. Opis zapisu jest przy Lexicon."""
    found = defaultdict(list)
    for name, times in zip(names, often):
        senses = known.live(name)
        if times < 3 or not senses or len(name) < 2 or not name.isalpha():
            continue
        found[lexicon.folded(name)].append(name)
        keys = {lexicon.paradigm(*sense) for sense in senses}
        if times >= 5 and None not in keys and not all(":voc" in tag for _, tag in senses):  # wołacz myli się z innymi
            for key in keys:
                found[key].append(name)
    lines = defaultdict(list)
    for key, forms in found.items():
        if len(forms) < 2:
            continue
        base, code = key.split(":", 1)
        same = len(commonprefix([base, *forms]))
        lines[f"{code} {len(base) - same} {','.join(sorted(form[same:] for form in forms))}"].append(base)
    return "\n".join(f"{pattern} {' '.join(sorted(bases))}" for pattern, bases in sorted(lines.items()))


def pack(raw):
    return lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME)


# ---------------------------------------------------------------- otoczenie miejsca, jak w model.py, tylko szybciej

@numba.njit
def gap_context(i, a, b, ids, gaps, words, x):
    text, kind, _, lemma, verb, link, _, _, _ = words
    start, stop = i, i + 1
    while start > a and not gaps[start - 1]:
        start -= 1
    while not gaps[stop]:
        stop += 1
    x[10:13] = EMPTY
    verbs, links, opened, seen, more = 0, 0, 0, 0, 0
    for j in range(i, start - 1, -1):
        k = ids[j]
        if verb[k] and not verbs:
            x[10], x[11] = lemma[k], kind[k]
        verbs = max(verbs, verb[k])
        if not verbs:
            links = max(links, link[k])
        if link[k] == 2:
            opened = 1
    for j in range(i + 1, stop + 1):
        k = ids[j]
        if verb[k] and not seen:
            x[12] = kind[k]
        seen = max(seen, verb[k])
        if not seen and not more:
            more = link[k]
    for at, step in enumerate((0, -1, 1, 2)):
        inside = a <= i + step < b
        x[at] = text[ids[i + step]] if inside else EMPTY
        x[4 + at] = kind[ids[i + step]] if inside else EMPTY
    x[8] = np.uint64(1 + verbs + 3 * links + 9 * opened + 18 * seen + 54 * more)
    x[9] = text[ids[start]]
    x[13], x[14] = np.uint64(min(i + 1 - start, 6)), np.uint64(min(stop - i, 6))
    x[15] = np.uint64((gaps[start - 1] if start > a else 4) * 5 + gaps[stop])
    x[16] = np.uint64(gaps[stop])


@numba.njit
def word_context(i, a, b, ids, gaps, words, x):
    text, kind, shape, lemma, verb, link, noun, prep, subject = words
    x[:] = EMPTY
    for at, step in enumerate((-1, 1)):
        if a <= i + step < b:
            k = ids[i + step]
            x[at], x[2 + at], x[4 + 2 * at], x[8 + 2 * at] = text[k], kind[k], shape[k], lemma[k]
        if a <= i + 2 * step < b:
            k = ids[i + 2 * step]
            x[5 + 2 * at], x[9 + 2 * at] = shape[k], lemma[k]
    before, after = gaps[i - 1] if i > a else 3, gaps[i]
    x[12], x[13], x[14] = np.uint64(before), np.uint64(after), np.uint64(before * 4 + after)
    x[29] = np.uint64(0)
    for at, step in enumerate((-1, 1)):
        barrier, far, open_, j = 0, 0, True, i + step
        while a <= j < b:
            k = ids[j]
            if gaps[min(j, j - step)]:
                barrier, open_ = max(barrier, 1), False
            if link[k]:
                barrier = max(barrier, 1 + link[k])
            if open_ and subject[k]:
                x[27 + at], open_ = shape[k], False
            if verb[k] == 2:
                far = min(abs(i - j), 5)
                x[15 + 3 * at], x[29] = shape[k], np.uint64(1)
                if step < 0:
                    x[16] = lemma[k]
                break
            j += step
        x[17 + 2 * at] = np.uint64(barrier * 8 + far)
    for wanted, step in ((0, -1), (1, 1), (2, -1)):
        far, k = 3, -1
        for between in range(3):
            j = i + step * (between + 1)
            if not a <= j < b or gaps[min(j, j - step)]:
                far = between
                break
            if (prep if wanted == 0 else noun)[ids[j]]:
                far, k = between, ids[j]
                break
            if wanted == 0 and (verb[ids[j]] == 2 or link[ids[j]]):
                far = between
                break
        if wanted == 0:
            x[21] = np.uint64(far)
            if k >= 0:
                x[20] = text[k]
        elif wanted == 1:
            x[24] = np.uint64(far)
            if k >= 0:
                x[22], x[23] = shape[k], lemma[k]
        else:
            x[26] = np.uint64(far)
            if k >= 0:
                x[25] = shape[k]


@numba.njit(inline="always")
def mix(value, field):
    value = (value ^ field) * MIX
    return value ^ (value >> np.uint64(29))


@numba.njit
def candidates(i, a, b, ids, gaps, words, others, start, fields, own, x, keys):
    """Wpisuje numery cech dla każdej możliwości i mówi, ile ich jest. Pierwsza możliwość to ta z tekstu: słowo, które tam
    stoi, a przy przecinkach (gdy others jest puste) jedyna to przecinek, bo jego brak ma zawsze wynik 0."""
    if not len(others[0]):
        gap_context(i, a, b, ids, gaps, words, x)
        total = 1
    else:
        k = ids[i]
        first, total = others[0][k], others[0][k + 1] - others[0][k] + 1
        if total == 1:
            return 0
        word_context(i, a, b, ids, gaps, words, x)
    for q in range(len(start)):
        value = start[q]
        for field in fields[q]:
            if field < 0:
                break
            value = mix(value, x[field])
        for row in range(total):
            if len(others[0]):
                word = ids[i] if row == 0 else others[1][first + row - 1]
                keys[row, q] = (mix(value, words[0][word] if q < own else words[2][word]) * SPREAD) >> SHIFT
            else:
                keys[row, q] = (value * SPREAD) >> SHIFT
    return total


# ---------------------------------------------------------------- nauka

COUNT, LEARN, SCORE = 0, 1, 2


@numba.njit
def run(mode, texts, shown, skip, order, importance, words, others, features, state, rate, rare, out):
    """Przechodzi po zdaniach. COUNT liczy, ile razy trafia się cecha, LEARN poprawia wagi, SCORE zapisuje wynik każdego
    miejsca. shown to znaki, które widzi model: przy nauce części przecinków tam nie ma, bo piszący też je gubi."""
    ids, gaps, bounds = texts
    seen, weight, speed = state
    start, fields, own = features
    commas = not len(others[0])
    keys, x = np.zeros((MOST + 1, len(start)), np.int64), np.zeros(30, np.uint64)
    scores, loss, cases = np.zeros(MOST + 1), 0., 0
    for s in order:
        a, b = bounds[s], bounds[s + 1]
        if not 2 <= b - a <= grammar.LONGEST:
            continue
        for i in range(a, b):
            if commas and (i + 1 == b or gaps[i] > 1 or (mode == LEARN and skip[i])):
                continue
            total = candidates(i, a, b, ids, shown, words, others, start, fields, own, x, keys)
            if not total:
                continue
            for row in range(total):
                scores[row] = 0.
                for key in keys[row]:
                    if mode == COUNT:
                        seen[key] += 1
                    else:
                        scores[row] += weight[key]
            if mode == COUNT:
                continue
            if commas:
                scores[1], right = 0., 0 if gaps[i] == 1 else 1
            else:
                right = 0
            if mode == SCORE:
                best = 1
                for row in range(2, total):
                    if scores[row] > scores[best]:
                        best = row
                out[i, 0] = scores[0] if commas else scores[best] - scores[0]
                out[i, 1] = 0 if commas else others[1][others[0][ids[i]] + best - 1]
                continue
            rows = 2 if commas else total
            chances = np.exp(scores[:rows] - scores[:rows].max())
            chances /= chances.sum()
            loss -= np.log(max(chances[right], 1e-9))
            cases += 1
            for row in range(total):
                slope = (chances[row] - (row == right)) * importance[s]
                if abs(slope) < 3e-5:
                    continue
                for key in keys[row]:
                    if seen[key] >= rare:
                        step = slope + 1e-6 * weight[key]
                        speed[key] += step * step
                        weight[key] -= rate * step / np.sqrt(speed[key] + 1e-3)
    return loss / max(cases, 1)


NONE = np.zeros((1, 2), np.float32)


class Trainer:
    def __init__(self, folder, name):
        self.name, self.task, self.began = name, TASKS[name], time.time()
        self.tables = tables = dict(np.load(folder / "tablice.npz"))
        self.words = tuple(tables[field] for field in FIELDS)
        empty = np.zeros(0, np.int32)
        self.others = (empty, empty) if name == "przecinki" else (tables[f"{name}_from"], tables[f"{name}_others"])
        fields = np.full((len(self.task.features), 5), -1)
        for row, (_, found) in zip(fields, self.task.features):
            row[:len(found)] = found
        self.features = (np.array([start for start, _ in self.task.features], np.uint64), fields, len(model.FORM))
        self.random = np.random.default_rng(1)
        size = 1 << model.BITS
        self.state = np.zeros(size, np.uint32), np.zeros(size, np.float32), np.zeros(size, np.float32)

    def texts(self, name):
        ids, gaps = self.tables[f"{name}_ids"], self.tables[f"{name}_gaps"]
        return ids, gaps, np.concatenate([[0], np.flatnonzero(gaps == model.END) + 1])

    def go(self, mode, texts, order=None, shown=None, skip=None, importance=None, rate=0., out=NONE):
        ids, gaps, bounds = texts
        nothing = np.zeros(len(ids), np.int8)
        return run(mode, texts, gaps if shown is None else shown, nothing if skip is None else skip,
                   np.arange(len(bounds) - 1) if order is None else order, importance if importance is not None else NONE[0],
                   self.words, self.others, self.features, self.state, rate, self.task.rare, out)

    def score(self, texts, shown=None):
        out = np.full((len(texts[0]), 2), -99, np.float32)
        self.go(SCORE, texts, shown=shown, out=out)
        return out

    def passes(self, rates, share, doubtful):
        """doubtful: od jakiego wyniku luka bez przecinka wygląda na błąd w samej książce i odpada z następnych przejść."""
        plan = []
        for name, (importance, now) in SOURCES.items():
            ids, gaps, bounds = texts = self.texts(name)
            present, past = (np.maximum.reduceat(self.tables[which][ids], bounds[:-1]) for which in ("present", "past"))
            plan.append((name, texts, np.where(present & ~past, importance * now, importance).astype(np.float32),
                         np.zeros(len(ids), np.int8)))
        for rate, limit in zip(rates, doubtful):
            for name, texts, importance, skip in plan:
                ids, gaps, bounds = texts
                sentence = np.repeat(np.arange(len(bounds) - 1), np.diff(bounds))
                careless = self.random.random(len(bounds) - 1) < .35
                lost = (gaps == model.COMMA) & careless[sentence] & (self.random.random(len(ids)) < .6)
                shown = np.where(lost, 0, gaps).astype(np.int8)
                order = self.random.permutation(len(bounds) - 1)
                order = order[:int(len(order) * (share if name == "proza" else 1))]
                loss = self.go(LEARN, texts, order, shown if self.name == "przecinki" else gaps, skip, importance, rate)
                if self.name == "przecinki" and limit:
                    skip[:] = (gaps == 0) & (self.score(texts)[:, 0] > limit)
                print(f"{self.name}: {name}, tempo {rate}, strata {loss:.4f}, {time.time() - self.began:.0f} s", flush=True)

    def train(self):
        for name in SOURCES:
            self.go(COUNT, self.texts(name))
        self.passes(self.task.rates, self.task.share, (1.2, .6, 0))
        # Zostają cechy, które najwięcej znaczą, i wagi jeszcze raz dopasowują się do siebie.
        seen, weight, speed = self.state
        gain = np.abs(weight) * np.sqrt(seen)
        kept = gain >= np.partition(gain, -self.task.size)[-self.task.size]
        weight[~kept], seen[:], speed[:] = 0, np.where(kept, 1 << 20, 0), 0
        self.passes((.05, .025), self.task.share * .4, (.8, 0))
        self.save(kept)
        self.measure()

    def save(self, kept):
        """Zapis opisany przy Model. Dalej liczą się już wagi zaokrąglone jak w pliku."""
        _, weight, _ = self.state
        whole = np.clip(np.round(weight * model.SCALE), -127, 127).astype(np.int8)
        weight[:] = whole.astype(np.float32) / model.SCALE
        keys = np.flatnonzero(whole)
        steps = np.diff(keys, prepend=0)
        assert steps.max() < 1 << 16
        raw = bytes((steps & 255).tolist()) + bytes((steps >> 8).tolist()) + whole[keys].tobytes()
        packed = pack(raw)
        (FILES / f"{self.name}.xz").write_bytes(packed)
        print(f"{self.name}: {len(keys)} cech, {len(packed)} B", flush=True)

    def measure(self):
        """Na odłożonych tekstach: ile błędów znajduje i ile razy na 1000 słów czepia się tekstu takiego, jaki był."""
        often = self.tables["often"]
        for name in SOURCES:
            ids, gaps, bounds = texts = self.texts(f"{name}_nowe")
            clean = self.score(texts)[:, 0]
            if self.name == "przecinki":
                asked, right = clean[gaps == model.COMMA], True
                alarms = clean[gaps == 0]
                limits = (0, .5, 1)
            else:  # w każdym zdaniu jedno słowo zamienione na inną formę
                start, others = self.others
                possible = np.flatnonzero(np.diff(start)[ids] > 0)
                sentence = np.searchsorted(bounds, possible, "right")
                order = self.random.permutation(len(possible))
                spots = possible[order[np.unique(sentence[order], return_index=True)[1]]]
                wrong = ids.copy()
                for i in spots:
                    forms = others[start[ids[i]]:start[ids[i] + 1]]
                    chances = np.sqrt(often[forms])
                    wrong[i] = self.random.choice(forms, p=chances / chances.sum())
                found = self.score((wrong, gaps, bounds))[spots]
                asked, right, alarms = found[:, 0], found[:, 1] == ids[spots], clean
                limits = (3, 4, 5) if self.name == "ogonki" else (6, 7, 8)
            print(f"{self.name} na nowych tekstach ({name}): " + ", ".join(
                f"od {limit}: znajduje {100 * ((asked > limit) & right).mean():.1f}%, "
                f"myli się {1000 * (alarms > limit).sum() / len(ids):.2f} razy na 1000 słów" for limit in limits), flush=True)


def train(folder, name):
    Trainer(folder, name).train()


def compare(folder):
    """Czy program liczy dokładnie to samo co ten skrypt."""
    checker = grammar.Grammar()
    checker._load()
    trainers = {name: Trainer(folder, name) for name in TASKS}
    lines = [line.split("\t")[2] for line in (folder / "zdania.tsv").read_text("utf-8").splitlines()[::500]]
    book = next((folder / "dramaty").glob("*.txt")).read_text("utf-8", "ignore")
    lines += [line for line in re.split(r"[.?!…*]|\n\s*\n", book) if len(grammar.split(line)) > 4][100:300]
    differences = []
    for name, trainer in trainers.items():
        stored = getattr(checker, {"przecinki": "_commas", "ogonki": "_lookalikes", "odmiana": "_inflections"}[name])
        trainer.state[1][np.array(stored._keys[:-1])] = np.array(stored._weights) / model.SCALE
    for line in lines:
        tokens = grammar.split(line)[:grammar.LONGEST]
        if len(tokens) < 2:
            continue
        names, words, gaps = checker.read(tokens)
        alike, inflected = checker._lexicon.lookalikes, checker._lexicon.inflections
        table = {form: None for name in names for form in (name, *alike(name), *inflected(name))}
        table = {form: i for i, form in enumerate(table)}
        columns = tuple(np.array(column, np.uint64 if i < 4 else np.int8)
                        for i, column in enumerate(list(zip(*map(checker._lexicon.word, table)))[:len(FIELDS)]))
        texts = np.array([table[name] for name in names], np.int32), np.array(gaps, np.int8), np.array([0, len(names)])
        for name, trainer in trainers.items():
            find = {"ogonki": alike, "odmiana": inflected}.get(name)
            trainer.words = columns
            if find:
                forms = [[table[form] for form in find(word)] for word in names]
                forms = {word: found for word, found in zip(names, forms)}
                rows = [forms.get(word, []) for word in table]
                trainer.others = (np.cumsum([0, *map(len, rows)], dtype=np.int32), np.array(sum(rows, []), np.int32))
            scores = trainer.score(texts)[:, 0]
            for i, word in enumerate(names):
                if name == "przecinki":
                    if gaps[i] < 2:
                        differences.append(abs(scores[i] - checker.comma(words, gaps, i)))
                elif found := find(word):
                    needed = grammar.LOOKALIKE_FROM if name == "ogonki" else grammar.INFLECTION_FROM
                    best = max(gain for gain, form in checker.forms(words, gaps, i, word) if form in found)
                    differences.append(abs(scores[i] - best - needed))
    print(f"porównanych miejsc: {len(differences)}, największa różnica: {max(differences):.6f}")


def main():
    folder = Path(sys.argv[1])
    began = time.time()
    if len(sys.argv) > 2:  # tylko wybrane kroki, np. „przecinki” albo „porównaj”
        for step in sys.argv[2:]:
            {"teksty": prepare, "porównaj": compare}.get(step, partial(train, name=step))(folder)
        return
    prepare(folder)
    with ProcessPoolExecutor(len(TASKS)) as pool:
        list(pool.map(partial(train, folder), TASKS))
    compare(folder)
    print(f"gotowe po {time.time() - began:.0f} s")


if __name__ == "__main__":
    main()
