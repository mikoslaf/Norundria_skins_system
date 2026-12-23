"""To, co narrator zrobił z sesjami: raporty, poprawki postaci, ręczne granice i ustawienia. Folder data/sesje.

Zapisują się tylko raporty i zmiany względem tego, co program sam czyta z logów. Kopii czatu tu nie ma.
Klucze AI i adres webhooka leżą w osobnym pliku, zaszyfrowanym kontem Windows tak samo jak klucz do repozytorium.
"""

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path

from .. import account
from .detect import NPC, PLAYER, anchor

FOLDER = "sesje"


def secrets_path(data_dir: Path) -> Path:
    """Obok pliku konta. Poza Windows, gdzie nie ma szyfrowania, leży poza folderem programu."""
    return account.default_path(data_dir).with_name("sesje.bin" if sys.platform == "win32" else "sesje.json")


def is_id(session: str) -> bool:
    try:
        anchor(session)
    except ValueError:
        return False
    return True


def _read(path: Path) -> dict:
    """Brak pliku albo plik uszkodzony to puste dane: raport i tak złoży się z logów."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path: Path, data: Mapping) -> None:
    """Przez plik tymczasowy, więc awaria w trakcie nie zostawi połowy pliku."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=1)
            handle.flush()
            os.fsync(handle.fileno())
        account.retry(lambda: os.replace(temporary, path))
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


@dataclass
class Report:
    """Raport z jednej sesji. Uczestnicy i nagrody są tu tylko wtedy, gdy narrator je zmienił."""
    id: str
    title: str = ""  # wpisany przez narratora; pusty: tytuł podany w grze albo ten od AI
    summary: str = ""
    notes: str = ""  # uwagi dla AI do tego opisu
    people: dict[str, dict] = field(default_factory=dict)  # klucz osoby → {"name", "side", "hidden"}
    added: list[dict] = field(default_factory=list)  # osoby dopisane ręcznie: {"name", "side"}
    rewards: list[str] | None = None  # None: prosto z logów
    suggested: list[str] = field(default_factory=list)  # nagrody zauważone przez AI, jeszcze niedopisane
    written: dict = field(default_factory=dict)  # ostatni opis od AI: {"at", "lines", "title", "model", "why"}
    previous: dict = field(default_factory=dict)  # poprzedni opis od AI: {"summary", "title", "model", "why"}
    done: dict = field(default_factory=dict)  # {"at", "how": "copy" albo "discord", "text": skrót treści}
    sending: dict = field(default_factory=dict)  # przerwana wysyłka: {"text": skrót treści, "sent": ile wiadomości}
    hidden: bool = False  # narrator uznał, że to nie sesja
    saved: dict = field(default_factory=dict)  # ostatni wygląd raportu: zostaje, gdyby logi zniknęły

    @property
    def started(self) -> bool:
        """Czy narrator już coś z tym raportem zrobił."""
        return bool(self.title or self.summary or self.done or self.people or self.added or self.rewards is not None)

    @property
    def idea(self) -> str:
        """Tytuł od AI."""
        return str(self.written.get("title", ""))


def _report(session: str, data: Mapping) -> Report:
    """Pola o niespodziewanym typie (np. plik poprawiany ręcznie) wracają do wartości domyślnych."""
    blank = Report(session)
    known = {}
    for name, default in asdict(blank).items():
        value = data.get(name, default)
        if name != "id" and (isinstance(value, type(default)) or (name == "rewards" and isinstance(value, list))):
            known[name] = value
    report = replace(blank, **known)
    report.people = {name: fixes for name, fixes in report.people.items() if isinstance(fixes, dict)}
    report.added = [{"name": str(item["name"]), "side": item["side"]} for item in report.added
                    if isinstance(item, dict) and item.get("name") and item.get("side") in (PLAYER, NPC)]
    report.rewards = None if report.rewards is None else [str(row) for row in report.rewards]
    report.suggested = [str(row) for row in report.suggested]
    return report


@dataclass
class Borders:
    """Granice sesji poprawione ręcznie (opis w module detect)."""
    split: set[datetime] = field(default_factory=set)
    join: dict[datetime, datetime] = field(default_factory=dict)


@dataclass(frozen=True)
class Preferences:
    keys: Mapping[str, str] = field(default_factory=dict)  # klucze AI: firma (jak w module ai) → klucz
    model: str = ""  # wybrany model AI; pusty: domyślny
    webhook: str = ""
    webhook_name: str = ""
    notify: bool = True  # powiadomienie po skończonej sesji
    auto: bool = False  # po sesji od razu pisz szkic
    style: str = ""  # stałe życzenia co do opisów
    nicks: tuple[str, ...] = ()  # inne konta narratora, używane na innym komputerze


class Store:
    def __init__(self, data_dir: Path, secrets: account.SealedFile | None = None):
        self.folder = data_dir / FOLDER
        self.secrets = secrets or account.SealedFile(secrets_path(data_dir))

    # raporty

    def _path(self, session: str) -> Path:
        anchor(session)  # ValueError, gdy to nie identyfikator: nazwa pliku nigdy nie pochodzi wprost z adresu
        return self.folder / "raporty" / f"{session}.json"

    def reports(self) -> dict[str, Report]:
        return {path.stem: _report(path.stem, _read(path))
                for path in sorted((self.folder / "raporty").glob("*.json")) if is_id(path.stem)}

    def save(self, report: Report) -> None:
        _write(self._path(report.id), asdict(report))

    def remove(self, session: str) -> None:
        self._path(session).unlink(missing_ok=True)

    # postacie

    def people(self) -> dict[str, dict]:
        """Poprawki, które działają we wszystkich sesjach: {klucz: {"name": …, "side": …}}."""
        return {name: {what: value for what, value in fixes.items() if isinstance(value, str)}
                for name, fixes in _read(self.folder / "postacie.json").items() if isinstance(fixes, dict)}

    def fix_person(self, person: str, /, **changes: str) -> None:
        """Zapamiętuje poprawkę imienia albo strony. Pusta wartość wraca do tego, co wynika z logów."""
        people = self.people()
        fixes = {what: value for what, value in {**people.pop(person, {}), **changes}.items() if value}
        _write(self.folder / "postacie.json", {**people, **({person: fixes} if fixes else {})})

    # granice sesji

    def borders(self) -> Borders:
        data = _read(self.folder / "granice.json")
        found = Borders()
        try:
            found.split = {datetime.fromisoformat(at) for at in data.get("split", ())}
            found.join = {datetime.fromisoformat(at): datetime.fromisoformat(target)
                          for at, target in data.get("join", {}).items()}
        except (TypeError, ValueError, AttributeError):
            pass
        return found

    def save_borders(self, borders: Borders) -> None:
        _write(self.folder / "granice.json", {
            "split": sorted(at.isoformat() for at in borders.split),
            "join": {at.isoformat(): target.isoformat() for at, target in sorted(borders.join.items())}})

    # powiadomienia: ile linii miała sesja, gdy program o niej powiadomił

    def announced(self) -> dict[str, int]:
        return {name: count for name, count in _read(self.folder / "powiadomienia.json").items()
                if isinstance(count, int) and is_id(name)}

    def save_announced(self, counts: Mapping[str, int]) -> None:
        _write(self.folder / "powiadomienia.json", counts)

    # ustawienia

    def preferences(self) -> Preferences:
        data = self.secrets.load()
        blank = Preferences()
        nicks = data.get("nicks")
        keys = data.get("keys", {"google": data.get("key")})  # „key”: tak było, zanim doszły klucze innych firm
        keys = keys if isinstance(keys, dict) else {}
        return Preferences(
            **{name: data[name] if isinstance(data.get(name), type(getattr(blank, name))) else getattr(blank, name)
               for name in ("model", "webhook", "webhook_name", "notify", "auto", "style")},
            keys={firm: key for firm, key in keys.items() if key and isinstance(key, str)},
            nicks=tuple(nick for nick in nicks if isinstance(nick, str)) if isinstance(nicks, list) else ())

    def save_preferences(self, preferences: Preferences) -> None:
        self.secrets.save({**asdict(preferences), "nicks": list(preferences.nicks)})

    def forget_secrets(self) -> None:
        """Usuwa klucze AI i adres webhooka. Reszta ustawień nie jest tajna i zostaje."""
        current = self.preferences()
        if current.keys or current.webhook:
            self.save_preferences(replace(current, keys={}, webhook="", webhook_name="", auto=False))
