"""Sesje dla strony i dla pracy w tle.

Raport powstaje zawsze dla jednej sesji: lista służy tylko do tego, żeby ją znaleźć. Szkic składa się z logów
za każdym razem od nowa, a na wierzch idzie to, co narrator zmienił i co napisało AI (moduł store). Nic nie
wychodzi z komputera samo: do AI trafia sesja, dla której narrator o to poprosił (albo włączył pisanie szkiców
po sesji), a na Discorda tylko raport wysłany przyciskiem.
"""

import hashlib
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from .. import games
from . import ai, detect, discord, report
from .claude import Claude
from .detect import MIN_LINES, NPC, PAUSE, PLAYER, Accounts, Cast, Names, Person, Session, anchor
from .gemini import Gemini
from .logs import STORY, Logs
from .store import Preferences, Report, Store

RECENT = timedelta(days=3)  # o starszych sesjach program już nie powiadamia
CLOSED = timedelta(minutes=5)  # tyle po zamknięciu gry sesję można uznać za skończoną (a nie za awarię gry)
FRESH_LINES = 10  # tyle nowych linii po napisaniu opisu warto zauważyć
NEAR = timedelta(hours=3)  # tak blisko siebie do połączenia nadaje się nawet krótka rozmowa
FAR = timedelta(days=14)
WRITERS = {ai.GOOGLE: Gemini, ai.ANTHROPIC: Claude}  # firma → klasa, która pyta jej modele: (klucz, model)
NO_KEY = "Najpierw włącz pisanie z AI w ustawieniach albo użyj „Kopiuj polecenie”."
WRITING = "AI pisze już opis innej sesji. Poczekaj chwilę, aż skończy."
UNEXPECTED = "Nieoczekiwany błąd. Szczegóły w pliku data/errors.log."
UNREADABLE = "Nie udało się przeczytać logów gry. Szczegóły w pliku data/errors.log."


class SessionError(Exception):
    """Komunikat dla użytkownika."""


class Missing(SessionError):
    """Nie ma takiej sesji."""


class Busy(SessionError):
    """Trwa coś, co trzeba przeczekać."""


@dataclass(frozen=True)
class Notice:
    """Powiadomienie o skończonej sesji."""
    session: str
    title: str
    text: str


@dataclass
class Job:
    """Pisanie opisu w tle. Naraz powstaje jeden."""
    session: str
    started: datetime
    state: str = "working"  # working, done, failed
    error: str = ""
    model: str = ""  # nazwa modelu, który właśnie pisze
    why: str = ""  # dlaczego nie ten wybrany


@dataclass(frozen=True)
class _Index:
    """Sesje znalezione w logach."""
    own: Accounts
    names: Names
    sessions: list[Session]

    def find(self, session: str) -> Session | None:
        at = anchor(session)
        return next((found for found in self.sessions if found.id == session), None) \
            or next((found for found in self.sessions if found.holds(at)), None)


@dataclass(frozen=True)
class _Draft:
    """Raport złożony z logów i poprawek."""
    session: Session
    report: Report
    source: str  # pod jakim identyfikatorem raport leży na dysku; inny, gdy zmieniły się granice sesji
    told: str  # tytuł, który narrator podał w grze
    cast: Cast
    players: list[Person]
    npcs: list[Person]
    rewards: list[str]
    date: str

    def text(self) -> str:
        return report.compose(self.date, _title(self.report, self.told), [person.name for person in self.players],
                              [person.name for person in self.npcs], self.rewards, self.report.summary)


def _title(saved: Report, told: str) -> str:
    """Tytuł wpisany na stronie, a gdy pole jest puste: podany w grze albo ten, który AI dało razem z opisem."""
    return saved.title or told or (saved.idea if saved.summary else "")


def log_folders() -> list[Path]:
    return [root / "logs" for _, root in games.game_folders()]


def _iso(at: datetime) -> str:
    return at.isoformat(timespec="milliseconds")


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _rows(text: str) -> list[str]:
    """Pole tekstowe z nagrodami: jedna w wierszu, z myślnikiem na początku albo bez."""
    rows = (" ".join(line.split()).removeprefix("- ") for line in text.splitlines())
    return [row for row in rows if row not in ("", "-")]


ADDED = "+"  # tak zaczynają się klucze osób dopisanych ręcznie


class Sessions:
    def __init__(self, data_dir: Path, folders: Callable[[], Iterable[Path]] = log_folders, store: Store | None = None,
                 on_error: Callable[[BaseException], None] = lambda error: None,
                 writers: Mapping[str, Callable] = WRITERS, clock: Callable[[], datetime] = datetime.now):
        self.store = store or Store(data_dir)
        self.logs = Logs(folders)
        self._recent = Logs(folders, newer_than=RECENT + timedelta(days=1))
        self._on_error = on_error
        self._writers = writers
        self._clock = clock
        self._lock = threading.RLock()  # zmiany raportów i granic; długie czekanie na AI jest poza nim
        self._reader: threading.Thread | None = None
        self._progress = (0, 1)
        self._unreadable = False
        self._indexes: dict[int, tuple[tuple, _Index]] = {}
        self._job: Job | None = None
        self._sending = False

    # ---------------------------------------------------------------- logi

    def reading(self) -> dict | None:
        """Postęp pierwszego czytania logów (kilka sekund) albo None, gdy są gotowe. Samo je zaczyna."""
        with self._lock:
            if self.logs.ready:
                return None
            if self._unreadable:
                self._unreadable = False
                raise SessionError(UNREADABLE)
            if self._reader is None or not self._reader.is_alive():
                self._reader = threading.Thread(target=self._read, daemon=True, name="sesje-logi")
                self._reader.start()
            done, total = self._progress
            return {"done": done, "total": total}

    def _read(self) -> None:
        def progress(done: int, total: int) -> None:
            self._progress = (done, total)

        try:
            self.logs.refresh(progress)
        except Exception as error:
            self._unreadable = True
            self._on_error(error)

    def _index(self, logs: Logs | None = None) -> _Index:
        """Sesje z logów, które już są w pamięci, i z tego, co gra właśnie dopisała."""
        logs = logs or self.logs
        logs.refresh()
        borders, nicks = self.store.borders(), self.store.preferences().nicks
        mark = (logs.version, frozenset(borders.split), frozenset(borders.join.items()), nicks)
        with self._lock:
            known = self._indexes.get(id(logs))
            if known and known[0] == mark:
                return known[1]
            timeline = logs.timeline()
            own = Accounts([*logs.accounts(), *nicks])
            sessions = detect.find(timeline, own, borders.split, borders.join)
            index = _Index(own, Names(timeline, own), sessions)
            self._indexes[id(logs)] = (mark, index)
            return index

    def known_names(self) -> set[str] | None:
        """Imiona postaci i częste nazwy z logów, dla korektora pisowni. None, gdy logi dopiero się czytają."""
        try:
            return None if self.reading() else (self._index().names.everyone()
                                                | detect.proper_names(self.logs.timeline()))
        except SessionError:
            return set()

    # ---------------------------------------------------------------- szkic

    @staticmethod
    def _report_of(session: Session, reports: Mapping[str, Report]) -> tuple[Report, str]:
        """Raport tej sesji. Gdy zmieniły się jej granice, zapisany raport może mieć inny początek."""
        exact = reports.get(session.id)
        if exact is None or not (exact.started or exact.hidden):
            for found in reports.values():
                if (found.started or found.hidden) and session.holds(anchor(found.id)):
                    return replace(found, id=session.id), found.id
        return exact or Report(session.id), session.id

    def _draft(self, index: _Index, session: Session, reports: Mapping[str, Report] | None = None) -> _Draft:
        saved, source = self._report_of(session, self.store.reports() if reports is None else reports)
        fixed: dict[str, dict[str, str]] = {name: dict(fixes) for name, fixes in self.store.people().items()}
        for name, fixes in saved.people.items():
            fixed.setdefault(name, {}).update({what: str(fixes[what]) for what in ("name", "side") if fixes.get(what)})
        cast = detect.cast(session, index.own, index.names, fixed)

        def listed(side: str) -> list[Person]:
            found = [person for person in cast.side(side) if not saved.people.get(person.key, {}).get("hidden")]
            return found + [Person(ADDED + item["name"], item["name"], side) for item in saved.added
                            if item["side"] == side]

        rewards = report.rewards(session, cast, index.names, index.own) if saved.rewards is None else saved.rewards
        return _Draft(session, saved, source, report.title(session, index.own), cast, listed(PLAYER), listed(NPC),
                      rewards, report.date_label(session))

    def _open(self, session: str) -> tuple[_Index, _Draft]:
        index = self._index()
        found = self._known(index, session)
        return index, self._draft(index, found)

    @staticmethod
    def _known(index: _Index, session: str) -> Session:
        try:
            found = index.find(session)
        except ValueError:
            found = None
        if found is None:
            raise Missing("Nie ma już takiej sesji w logach gry.")
        return found

    def _save(self, draft: _Draft, saved: Report) -> None:
        """Zapisuje raport razem z tym, jak teraz wygląda (gdyby logi kiedyś zniknęły)."""
        view = {"date": draft.date, "start": _iso(draft.session.start), "end": _iso(draft.session.end),
                "title": draft.told, "players": [person.name for person in draft.players],
                "npcs": [person.name for person in draft.npcs], "rewards": draft.rewards}
        self.store.save(replace(saved, saved=view))
        if draft.source != saved.id:
            self.store.remove(draft.source)

    # ---------------------------------------------------------------- lista i strona raportu

    def overview(self, everything: bool = False, limit: int = 10) -> dict:
        """Lista do wyboru sesji. everything: także te, których narrator nie prowadził, i ukryte."""
        if progress := self.reading():
            return {"reading": progress}
        index, reports, now = self._index(), self.store.reports(), self._clock()
        chosen: list[Session] = []
        for session in reversed(index.sessions):
            saved, _ = self._report_of(session, reports)
            if saved.started and not saved.hidden or session.lines >= MIN_LINES and (
                    everything or session.mine and not saved.hidden):
                chosen.append(session)
        rows = [{**self._row(draft, now), "mine": draft.session.mine,
                 "players": [person.name for person in draft.players]}
                for draft in (self._draft(index, session, reports) for session in chosen[:limit])]
        lost = [saved for name, saved in reports.items() if saved.started and saved.saved
                and (everything or not saved.hidden) and index.find(name) is None]
        return {"reading": None, "sessions": rows, "total": len(chosen), "found": bool(index.sessions),
                "lost": [self._lost_row(saved) for saved in reversed(lost)], "accounts": sorted(self.logs.accounts())}

    def _row(self, draft: _Draft, now: datetime) -> dict:
        session, saved = draft.session, draft.report
        return {"id": session.id, "start": _iso(session.start), "end": _iso(session.end), "lines": session.lines,
                "title": _title(saved, draft.told), "hidden": saved.hidden, "live": self._live(session, now),
                "state": "done" if saved.done else "draft" if saved.summary or saved.title else "new"}

    @staticmethod
    def _lost_row(saved: Report) -> dict:
        view = saved.saved
        return {"id": saved.id, "start": view.get("start", ""), "end": view.get("end", ""), "lines": 0,
                "title": _title(saved, view.get("title", "")), "hidden": saved.hidden, "live": False, "mine": True,
                "players": view.get("players", []), "state": "done" if saved.done else "draft"}

    def _live(self, session: Session, now: datetime) -> bool:
        return now - session.end < PAUSE and not self._closed(session, self.logs, now, timedelta(0))

    @staticmethod
    def _closed(session: Session, logs: Logs, now: datetime, after: timedelta) -> bool:
        """Czy po ostatniej linii sesji gra została zamknięta i nikt jej już nie włączył."""
        last = next((event for event in reversed(logs.timeline()) if event.kind in ("start", "stop")), None)
        return last is not None and last.kind == "stop" and last.at >= session.end and now - last.at >= after

    def detail(self, session: str) -> dict:
        """Cała strona raportu: szkic i zapis rozmowy."""
        if progress := self.reading():
            return {"reading": progress}
        try:
            index, draft = self._open(session)
        except Missing:
            return self._lost(session)
        lines = report.story(draft.session, draft.cast, index.names, index.own)
        return {**self._view(index, draft), "reading": None, "lost": False,
                "neighbours": self._neighbours(index, draft),
                "story": [{"at": _iso(line.at), "kind": line.kind, "text": line.text, "how": line.how,
                           "who": line.person.name if line.person else "",
                           "side": line.person.side if line.person else "", "unclear": line.unclear}
                          for line in lines]}

    def _view(self, index: _Index, draft: _Draft) -> dict:
        saved, session = draft.report, draft.session
        text = draft.text()

        def person(found: Person) -> dict:
            return {"key": found.key, "name": found.name, "nick": found.nick, "lines": found.lines,
                    "masked": found.masked}

        removed = [person(found) for found in draft.cast.people.values()
                   if saved.people.get(found.key, {}).get("hidden")]
        present = {detect.key(found.name) for found in (*draft.players, *draft.npcs)}
        guesses = [self._guess(index, nick, session) for nick in draft.cast.unknown]
        fresh = session.lines - int(saved.written.get("lines", session.lines))
        return {**self._row(draft, self._clock()), "date": draft.date, "mine": session.mine,
                "summary": saved.summary, "notes": saved.notes, "suggested": saved.suggested,
                "players": [person(found) for found in draft.players], "npcs": [person(found) for found in draft.npcs],
                "removed": removed, "rewards": draft.rewards, "rewards_edited": saved.rewards is not None,
                "unknown": [guess for guess in guesses if detect.key(guess["name"]) not in present],
                "title_told": bool(draft.told) and not saved.title, "title_ideas": self._title_ideas(saved, draft.told),
                "author": {what: str(saved.written.get(what, "")) for what in ("model", "why")},
                "can_restore": bool(saved.previous),
                "fresh_lines": fresh if fresh >= FRESH_LINES and saved.summary else 0,
                "parts": report.split(text), "length": report.length(text),
                "done": {"at": saved.done.get("at", ""), "how": saved.done.get("how", ""),
                         "changed": saved.done.get("text") != _digest(text)} if saved.done else None}

    @staticmethod
    def _title_ideas(saved: Report, told: str) -> list[dict]:
        """Inne tytuły do wyboru: podany w grze i od AI."""
        ideas = {detect.key(title): {"from": source, "title": title}
                 for source, title in (("ai", saved.idea), ("game", told)) if title}
        ideas.pop(detect.key(_title(saved, told)), None)
        return list(ideas.values())

    @staticmethod
    def _guess(index: _Index, nick: str, session: Session) -> dict:
        character = index.names.character_of(nick, session.start)
        return {"nick": nick, "name": index.names.display(character) if character else nick}

    @staticmethod
    def _lost_text(saved: Report) -> str:
        view = saved.saved
        return report.compose(str(view.get("date", "")), _title(saved, view.get("title", "")), view.get("players", []),
                              view.get("npcs", []), view.get("rewards", []), saved.summary)

    def _lost(self, session: str) -> dict:
        """Raport, którego logów już nie ma. Można go przeczytać, poprawić opis i skopiować."""
        saved = self.store.reports().get(session)
        if saved is None or not saved.saved:
            raise Missing("Nie ma takiej sesji.")
        view, text = saved.saved, self._lost_text(saved)

        def people(names: Iterable[str]) -> list[dict]:
            return [{"key": "", "name": name, "nick": "", "lines": 0, "masked": False} for name in names]

        return {**self._lost_row(saved), "reading": None, "lost": True, "date": view.get("date", ""),
                "summary": saved.summary, "notes": saved.notes, "suggested": [],
                "players": people(view.get("players", [])), "npcs": people(view.get("npcs", [])), "removed": [],
                "rewards": view.get("rewards", []), "rewards_edited": False, "unknown": [], "title_told": False,
                "title_ideas": [], "author": {"model": "", "why": ""}, "can_restore": False, "fresh_lines": 0,
                "parts": report.split(text), "length": report.length(text), "neighbours": [], "story": [],
                "done": {"at": saved.done.get("at", ""), "how": saved.done.get("how", ""),
                         "changed": saved.done.get("text") != _digest(text)} if saved.done else None}

    def _neighbours(self, index: _Index, draft: _Draft) -> list[dict]:
        """Sesje obok, z którymi tę można połączyć: po trzy najbliższe z każdej strony."""
        session, reports = draft.session, self.store.reports()
        before = [(session.start - other.end, other) for other in reversed(index.sessions) if other.end < session.start]
        after = [(other.start - session.end, other) for other in index.sessions if other.start > session.end]
        found = []
        for side in (before, after):
            near = [other for gap, other in side if gap <= NEAR or (gap <= FAR and other.lines >= MIN_LINES)][:3]
            found += [{"id": other.id, "start": _iso(other.start), "end": _iso(other.end), "lines": other.lines,
                       "before": side is before,
                       "players": [person.name for person in self._draft(index, other, reports).players][:4]}
                      for other in near]
        return found

    # ---------------------------------------------------------------- zmiany w raporcie

    def change(self, session: str, title: str | None = None, summary: str | None = None, notes: str | None = None,
               rewards: str | None = None, automatic_rewards: bool = False, suggested: list[str] | None = None) -> dict:
        """Autozapis pól raportu. None zostawia pole bez zmian."""
        with self._lock:
            try:
                index, draft = self._open(session)
            except Missing:
                return self._change_lost(session, title, summary)
            saved = replace(draft.report)
            if title is not None:
                saved.title = " ".join(title.split())
            if summary is not None:
                saved.summary = summary.replace("\r\n", "\n").strip()
            if notes is not None:
                saved.notes = notes.strip()
            if suggested is not None:
                saved.suggested = [row for row in saved.suggested if row in suggested]
            if automatic_rewards:
                saved.rewards = None
            elif rewards is not None:
                saved.rewards = _rows(rewards)
            return self._changed(index, draft, saved)

    def _changed(self, index: _Index, draft: _Draft, saved: Report) -> dict:
        fresh = self._draft(index, draft.session, {saved.id: saved})
        self._save(replace(fresh, source=draft.source), saved)
        return self._view(index, fresh)

    def _change_lost(self, session: str, title: str | None, summary: str | None) -> dict:
        saved = self.store.reports().get(session)
        if saved is None:
            raise Missing("Nie ma takiej sesji.")
        self.store.save(replace(saved, title=saved.title if title is None else " ".join(title.split()),
                                summary=saved.summary if summary is None else summary.strip()))
        return self._lost(session)

    def change_person(self, session: str, name_key: str, name: str | None = None, side: str | None = None,
                      hidden: bool | None = None) -> dict:
        """Poprawka jednej osoby. Imię postaci gracza i strona działają też w innych sesjach; imiona NPC,
        masek i przeciwników z walki się powtarzają, więc dotyczą tylko tej."""
        with self._lock:
            index, draft = self._open(session)
            saved = replace(draft.report, people={**draft.report.people}, added=list(draft.report.added))
            name = None if name is None else " ".join(name.split())
            if name_key.startswith(ADDED):
                self._change_added(saved, name_key.removeprefix(ADDED), name, side, hidden)
                return self.detail_after(index, draft, saved)
            person = draft.cast.people.get(name_key)
            if person is None:
                raise Missing("Nie ma już takiej osoby w tej sesji.")
            fixes = dict(saved.people.get(name_key, {}))
            unique = not person.masked and not person.group
            if name is not None:
                if unique and (side or person.side) == PLAYER:
                    self.store.fix_person(name_key, name=name)
                    fixes.pop("name", None)
                else:
                    fixes["name"] = name
            if side in (PLAYER, NPC):
                if unique:
                    self.store.fix_person(name_key, side=side)
                    fixes.pop("side", None)
                else:
                    fixes["side"] = side
            if hidden is not None:
                fixes["hidden"] = hidden
            fixes = {what: value for what, value in fixes.items() if value}
            saved.people.pop(name_key, None)
            if fixes:
                saved.people[name_key] = fixes
            return self.detail_after(index, draft, saved)

    @staticmethod
    def _change_added(saved: Report, current: str, name: str | None, side: str | None, hidden: bool | None) -> None:
        item = next((item for item in saved.added if item["name"] == current), None)
        if item is None:
            raise Missing("Nie ma już takiej osoby w tej sesji.")
        place = saved.added.index(item)
        if hidden or name == "":
            saved.added.pop(place)
        else:
            saved.added[place] = {"name": name or item["name"], "side": side if side in (PLAYER, NPC) else item["side"]}

    def add_person(self, session: str, name: str, side: str) -> dict:
        with self._lock:
            index, draft = self._open(session)
            name = " ".join(name.split())
            if not name:
                raise SessionError("Wpisz imię.")
            same = next((person for person in draft.cast.people.values()
                         if detect.key(person.name) == detect.key(name)), None)
            if same:  # ta osoba już tu jest: wystarczy ją pokazać po właściwej stronie
                return self.change_person(session, same.key, side=side if side != same.side else None, hidden=False)
            saved = replace(draft.report, added=[item for item in draft.report.added if item["name"] != name])
            saved.added.append({"name": name, "side": side})
            return self.detail_after(index, draft, saved)

    def detail_after(self, index: _Index, draft: _Draft, saved: Report) -> dict:
        """Po zmianie osoby zmienia się też zapis rozmowy, więc strona dostaje wszystko od nowa."""
        self._changed(index, draft, saved)
        return self.detail(draft.session.id)

    def hide(self, session: str, hidden: bool) -> None:
        with self._lock:
            _, draft = self._open(session)
            self._save(draft, replace(draft.report, hidden=hidden))

    # ---------------------------------------------------------------- granice sesji

    def cut(self, session: str, at: datetime, keep: str) -> str:
        """Dzieli sesję. keep „after”: raport zostaje przy części od tej linii, „before”: przy części do niej
        włącznie. Zwraca identyfikator sesji, przy której został."""
        with self._lock:
            index, draft = self._open(session)
            found = draft.session
            story = [event.at for event in found.events if event.kind in STORY]
            border = next((moment for moment in story if (moment >= at if keep == "after" else moment > at)), None)
            if border is None or border <= found.start:
                raise SessionError("W tym miejscu nie ma czego podzielić.")
            borders = self.store.borders()
            borders.split.add(border)
            borders.join.pop(border, None)
            self.store.save_borders(borders)
            kept = detect.session_id(border) if keep == "after" else found.id
            fresh = self._index()
            if draft.report.started or draft.report.notes:
                moved = self._draft(fresh, self._known(fresh, kept), {kept: replace(draft.report, id=kept)})
                self._save(replace(moved, source=draft.source), replace(moved.report, id=kept))
            return kept

    def join(self, session: str, other: str) -> str:
        """Łączy dwie sesje w jedną, nawet z różnych dni. Zwraca jej identyfikator."""
        with self._lock:
            index = self._index()
            first, second = sorted((self._known(index, session), self._known(index, other)), key=lambda one: one.start)
            if first.id == second.id:
                raise SessionError("To już jest jedna sesja.")
            borders, reports = self.store.borders(), self.store.reports()
            borders.split.discard(second.start)
            borders.join[second.start] = max(last for _, last in first.parts if last < second.start)
            left, right = self._draft(index, first, reports), self._draft(index, second, reports)
            self.store.save_borders(borders)
            fresh = self._index()
            whole = self._known(fresh, first.id)
            if any(one.report.started or one.report.notes for one in (left, right)):
                merged = _merged(left, right)
                for source in {left.source, right.source} - {whole.id}:
                    self.store.remove(source)
                self._save(replace(self._draft(fresh, whole, {whole.id: merged}), source=whole.id), merged)
            return whole.id

    # ---------------------------------------------------------------- opis od AI

    def _material(self, index: _Index, draft: _Draft, preferences: Preferences) -> ai.Material:
        transcript = report.transcript(report.story(draft.session, draft.cast, index.names, index.own))
        rest = replace(draft, report=replace(draft.report, summary="-")).text()
        words = ai.wanted_length(transcript, report.LIMIT - report.length(rest))
        plain = report.without_nicks(draft.session, draft.cast, index.names, index.own)
        return ai.Material(draft.date, [plain(person.name) for person in draft.players],
                           [plain(person.name) for person in draft.npcs], [plain(row) for row in draft.rewards],
                           plain(transcript), words, preferences.style, draft.report.notes,
                           plain(draft.report.title or draft.told))

    def prompt(self, session: str) -> str:
        """Polecenie do wklejenia w dowolnym czacie z AI."""
        index, draft = self._open(session)
        return ai.for_clipboard(self._material(index, draft, self.store.preferences()))

    def write(self, session: str) -> dict:
        """Zaczyna pisanie opisu tej jednej sesji w tle. Jeśli już trwa (np. szkic po sesji), nie zaczyna drugiego."""
        job = self.job()
        if job is None or (job["session"], job["state"]) != (session, "working"):
            self._start_writing(session)
        return self.job()

    def _start_writing(self, session: str) -> threading.Thread:
        with self._lock:
            preferences = self.store.preferences()
            model = ai.chosen(preferences.model, preferences.keys)
            if model is None:
                raise SessionError(NO_KEY)
            if self._job and self._job.state == "working":
                raise Busy(WRITING)
            index, draft = self._open(session)
            material = self._material(index, draft, preferences)
            job = self._job = Job(draft.session.id, self._clock(), model=model.name)
            key = preferences.keys[model.provider]
            thread = threading.Thread(target=self._write, args=(job, model, key, material, draft.session.lines),
                                      daemon=True, name="sesje-opis")
            thread.start()
            return thread

    def _write(self, job: Job, model: ai.Model, key: str, material: ai.Material, lines: int) -> None:
        def now(name: str, why: str) -> None:
            job.model, job.why = name, why

        try:
            self._apply(job.session, self._writers[model.provider](key, model).write(material, now), lines)
            job.state = "done"
        except (ai.AIError, SessionError) as error:
            job.error, job.state = str(error), "failed"
        except Exception as error:
            self._on_error(error)
            job.error, job.state = UNEXPECTED, "failed"

    def job(self) -> dict | None:
        job = self._job
        return job and {"session": job.session, "state": job.state, "error": job.error,
                        "author": {"model": job.model, "why": job.why},
                        "seconds": max(0, round((self._clock() - job.started).total_seconds()))}

    def answer(self, session: str, text: str) -> dict:
        """Odpowiedź AI wklejona ręcznie."""
        _, draft = self._open(session)
        self._apply(session, ai.read_answer(text), draft.session.lines)
        return self.detail(session)

    def _apply(self, session: str, description: ai.Description, lines: int) -> None:
        with self._lock:
            index, draft = self._open(session)
            old = draft.report
            known = {detect.key(row) for row in draft.rewards}
            self._changed(index, draft, replace(
                old, summary=description.summary,
                suggested=[row for row in description.rewards if detect.key(row) not in known],
                written={"at": _iso(self._clock()), "lines": lines, "title": description.title or old.idea,
                         "model": description.model, "why": description.why},
                previous=_written(old) if old.summary else old.previous))

    def restore(self, session: str) -> dict:
        """Zamienia opis od AI, razem z jego tytułem i autorem, z poprzednim. Druga zamiana wraca do nowego."""
        with self._lock:
            index, draft = self._open(session)
            old = draft.report
            if not old.previous:
                raise SessionError("Nie ma poprzedniego opisu.")
            back = {what: str(old.previous.get(what, "")) for what in _written(old)}
            self._changed(index, draft, replace(old, summary=back.pop("summary"), written={**old.written, **back},
                                                previous=_written(old)))
        return self.detail(session)

    # ---------------------------------------------------------------- gotowy raport

    def copied(self, session: str) -> dict:
        """Narrator skopiował raport, żeby wkleić go na Discorda: raport jest gotowy."""
        return self._finished(session, "copy")

    def _finished(self, session: str, how: str, sent: str = "") -> dict:
        """sent: skrót wysłanego tekstu. W trakcie wysyłania ktoś mógł poprawić raport w drugiej karcie."""
        with self._lock:
            try:
                index, draft = self._open(session)
            except Missing:
                self._lost(session)  # sprawdza, czy jest taki raport
                saved = self.store.reports()[session]
                done = {"at": _iso(self._clock()), "how": how, "text": sent or _digest(self._lost_text(saved))}
                self.store.save(replace(saved, done=done))
                return self._lost(session)
            done = {"at": _iso(self._clock()), "how": how, "text": sent or _digest(draft.text())}
            return self._changed(index, draft, replace(draft.report, done=done, sending={}))

    def send(self, session: str) -> dict:
        """Wysyła raport na kanał Discorda. Po przerwanej wysyłce tego samego tekstu wysyła tylko resztę."""
        with self._lock:
            preferences = self.store.preferences()
            if not preferences.webhook:
                raise SessionError("Najpierw dodaj webhook Discorda w ustawieniach.")
            _, draft = self._open(session)
            if not draft.report.summary:
                raise SessionError("Raport nie ma jeszcze opisu akcji.")
            if self._sending:  # dwa kliknięcia nie wyślą raportu dwa razy
                raise Busy("Raport właśnie się wysyła.")
            self._sending = True
        text, sending = draft.text(), draft.report.sending
        start = int(sending.get("sent", 0)) if sending.get("text") == _digest(text) else 0
        try:
            discord.send(preferences.webhook, report.split(text), start)
        except discord.DiscordError as error:
            with self._lock:
                _, draft = self._open(session)
                self._save(draft, replace(draft.report, sending={"text": _digest(text), "sent": error.sent}))
            raise
        finally:
            self._sending = False
        return self._finished(session, "discord", _digest(text))

    # ---------------------------------------------------------------- ustawienia

    def settings(self) -> dict:
        """Ustawienia dla strony. Klucze AI i adres webhooka nigdy tam nie wracają."""
        preferences = self.store.preferences()
        model = ai.chosen(preferences.model, preferences.keys)
        return {"ai": model is not None, "model": model.id if model else "",
                "models": [asdict(one) for one in ai.MODELS], "keys": sorted(preferences.keys),
                "webhook": bool(preferences.webhook),
                "webhook_name": preferences.webhook_name, "notify": preferences.notify, "auto": preferences.auto,
                "style": preferences.style, "nicks": ", ".join(preferences.nicks)}

    def change_settings(self, keys: Mapping[str, str] | None = None, model: str | None = None,
                        webhook: str | None = None, notify: bool | None = None, auto: bool | None = None,
                        style: str | None = None, nicks: str | None = None) -> dict:
        """None zostawia ustawienie bez zmian, pusty klucz albo webhook je usuwa. Nowe najpierw sprawdzamy."""
        changes: dict = {}
        fresh = {firm: "".join(key.split()) for firm, key in (keys or {}).items()}
        for firm, key in fresh.items():
            if key:
                self._writers[firm](key, ai.chosen("", [firm])).check()
        if model is not None:
            changes["model"] = model
        if webhook is not None:
            address = discord.normalize(webhook) if webhook.strip() else ""
            changes |= {"webhook": address, "webhook_name": discord.check(address) if address else ""}
        if notify is not None:
            changes["notify"] = notify
        if auto is not None:
            changes["auto"] = auto
        if style is not None:
            changes["style"] = style.strip()[:1000]
        if nicks is not None:
            changes["nicks"] = tuple(dict.fromkeys(nicks.replace(",", " ").split()))[:20]
        with self._lock:
            old = self.store.preferences()
            changes["keys"] = {firm: key for firm, key in {**old.keys, **fresh}.items() if key}
            if model is not None and not any(one.id == model and one.provider in changes["keys"] for one in ai.MODELS):
                raise SessionError("Najpierw dodaj klucz do tego modelu.")
            if added := set(changes["keys"]) - set(old.keys):
                changes["model"] = ai.chosen("", added).id  # kto dodaje klucz, chce z niego korzystać
            if not changes["keys"]:
                changes["auto"] = False
            self.store.save_preferences(replace(old, **changes))
        return self.settings()

    # ---------------------------------------------------------------- koniec sesji (praca w tle)

    def finished(self) -> Notice | None:
        """Powiadomienie o sesji, która właśnie się skończyła i czeka na raport. O każdej tylko raz, chyba że
        potem jeszcze długo trwała."""
        preferences, now = self.store.preferences(), self._clock()
        if not preferences.notify:
            return None
        logs = self.logs if self.logs.ready else self._recent  # do tego wystarczą ostatnie dni
        index, reports = self._index(logs), self.store.reports()
        announced = self.store.announced()
        waiting = []
        for session in index.sessions:
            saved, _ = self._report_of(session, reports)
            if session.mine and session.lines >= MIN_LINES and now - session.end <= RECENT \
                    and not saved.hidden and not saved.done \
                    and session.lines >= announced.get(session.id, -MIN_LINES) + MIN_LINES \
                    and (now - session.end >= PAUSE or self._closed(session, logs, now, CLOSED)):
                waiting.append((session, saved))
        if not waiting:
            return None
        recent = {name: count for name, count in announced.items() if now - anchor(name) <= RECENT * 2}
        self.store.save_announced(recent | {session.id: session.lines for session, _ in waiting})
        session, saved = waiting[-1]  # powiadomienie jest jedno, o najnowszej; pozostałe widać na liście
        when = f"{session.start:%H:%M}–{session.end:%H:%M}"
        if saved.summary:  # raport już powstaje
            if session.lines - int(saved.written.get("lines", session.lines)) < MIN_LINES:
                return None
            return Notice(session.id, "Sesja trwała dalej",
                          f"Trwała {when}, a opis powstał wcześniej. Kliknij, żeby go uzupełnić.")
        if preferences.auto and preferences.keys and self._written(session.id):
            return Notice(session.id, "Szkic raportu z sesji jest gotowy",
                          f"Sesja {when}. Kliknij, żeby go przeczytać, poprawić i skopiować.")
        return Notice(session.id, "Sesja skończona", f"Trwała {when}. Kliknij, żeby zrobić z niej raport.")

    def _written(self, session: str) -> bool:
        """Pisze szkic od razu i czeka na wynik. Imiona i postacie sprawdzamy już we wszystkich logach."""
        try:
            self.logs.refresh()
            self._start_writing(session).join()
        except SessionError:
            return False
        job = self._job
        return job is not None and job.session == session and job.state == "done"


def _written(saved: Report) -> dict:
    """Opis razem z tytułem od AI i autorem: tyle trzeba, żeby potem do niego wrócić."""
    return {"summary": saved.summary} | {what: str(saved.written.get(what, "")) for what in ("title", "model", "why")}


def _merged(left: _Draft, right: _Draft) -> Report:
    """Jeden raport z dwóch: nic, co narrator napisał w którymkolwiek z nich, nie ginie."""
    one, two = left.report, right.report
    names = {item["name"] for item in one.added}
    return replace(
        one, title=one.title or two.title, summary="\n\n".join(filter(None, (one.summary, two.summary))),
        notes="\n".join(filter(None, (one.notes, two.notes))), people={**two.people, **one.people},
        added=one.added + [item for item in two.added if item["name"] not in names],
        rewards=None if one.rewards is None and two.rewards is None else left.rewards + right.rewards,
        suggested=one.suggested + two.suggested, written={"title": one.idea or two.idea}, previous={}, done={},
        sending={}, hidden=False)
