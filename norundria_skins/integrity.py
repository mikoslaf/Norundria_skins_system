"""Pilnowanie zasady „nic nie znika”: rejestr widzianych skinów, szturchanie strażnika, przywracanie, kopia
i ukrywanie.

Program umie tylko dodawać pliki, więc brakujący skin może wgrać z powrotem,
ale zmienionego nie nadpisze — to robi strażnik w repozytorium.
"""

import json
import re
import threading
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .catalog import Catalog, Skin, git_blob_sha
from .github_store import FileExists, GitHubError
from .naming import HIDDEN_PREFIX, hidden_path

# Bez required_linear_history commit typu merge mógłby podsunąć strażnikowi podmieniony skin jako oryginał.
REQUIRED_RULES = {"deletion", "non_fast_forward", "required_linear_history"}
GUARD_FILE = ".github/workflows/append-only-guard.yml"
GUARD_LIMIT = 1_000_000  # bajtów; plik strażnika ma kilka KB
BACKUP_LIMIT = 1_000_000_000  # 1 GB: tyle nie uzbiera się z samych skinów (każdy ma najwyżej 2 MB)
# Szturchnięcie strażnika (nudge_guard): z jednego programu najwyżej raz na tyle sekund i raz na każdą szkodę.
NUDGE_EVERY = 15 * 60
NUDGE_MESSAGE = "Sprawdzenie strażnika: program zauważył brakujące albo zmienione skiny"


def parse_exceptions(workflow: str) -> set[str]:
    """Ścieżki z listy WYJATKI w pliku strażnika: skiny usunięte celowo przez właściciela."""
    lines = workflow.splitlines()
    for number, line in enumerate(lines):
        match = re.match(r"^(\s*)WYJATKI:\s*(.*?)\s*$", line)
        if not match:
            continue
        indent, value = len(match[1]), match[2]
        if value.startswith(("|", ">")):
            block = []
            for following in lines[number + 1:]:
                if following.strip() and len(following) - len(following.lstrip()) <= indent:
                    break
                block.append(following.strip())
            entries = block
        else:
            entries = value.strip("\"'").replace("\\n", "\n").splitlines()
        return {entry.strip() for entry in entries if entry.strip().startswith("skins/")}
    return set()


class Registry:
    """Plik data/known_skins.json: ścieżka i suma git każdego skina, jaki ten komputer widział."""

    def __init__(self, data_dir: Path, repo: str, branch: str):
        self.path = data_dir / "known_skins.json"
        self.key = f"{repo}@{branch}"
        self.ignored: set[str] | None = None  # WYJATKI ze strażnika; None = jeszcze nie sprawdzone
        self._missing: dict[str, str] = {}
        self._changed: dict[str, str] = {}
        self._nudged_at: float | None = None
        self._nudged_for: frozenset = frozenset()  # szkoda, przy której ostatnio szturchnęliśmy strażnika
        self._lock = threading.Lock()

    @property
    def missing(self) -> dict[str, str]:
        return {path: sha for path, sha in self._missing.items() if path not in (self.ignored or ())}

    @property
    def changed(self) -> dict[str, str]:
        return {path: sha for path, sha in self._changed.items() if path not in (self.ignored or ())}

    @property
    def suspicious(self) -> bool:
        """Czy coś zniknęło lub się zmieniło, zanim uwzględnimy wyjątki."""
        return bool(self._missing or self._changed)

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            try:  # nie kasujemy uszkodzonego rejestru, tylko odkładamy go na bok
                self.path.replace(self.path.with_suffix(".uszkodzony"))
            except OSError:
                pass
            return {}

    def _remember(self, files: dict[str, str]) -> dict[str, str]:
        """Dopisuje nieznane skiny i zwraca wszystkie znane dla tego repo. Znanych sum nie zmienia."""
        data = self._load()
        known = data.get(self.key, {})
        new = {path: sha for path, sha in files.items()
               if path not in known and path.lower().endswith(".png") and not path.startswith(HIDDEN_PREFIX)}
        if new:
            known.update(new)
            data[self.key] = known
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                temporary = self.path.with_suffix(".tmp")
                temporary.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
                temporary.replace(self.path)
            except OSError:
                pass  # brak zapisu nie może zatrzymać wysyłania
        return known

    def observe(self, files: dict[str, str]) -> None:
        """Porównuje aktualne pliki repozytorium z tym, co widzieliśmy wcześniej."""
        with self._lock:
            known = self._remember(files)
            self._missing = {path: sha for path, sha in known.items() if path not in files}
            self._changed = {path: sha for path, sha in known.items() if files.get(path, sha) != sha}
            if not self._missing and not self._changed:
                self._nudged_for = frozenset()  # naprawione: nowa szkoda tych samych plików znów szturchnie

    def record(self, path: str, sha: str) -> None:
        with self._lock:
            self._remember({path: sha})
            self._missing.pop(path, None)

    def may_nudge(self, now: float | None = None) -> bool:
        """Czy szturchnąć strażnika teraz (nudge_guard). Tak: jest szkoda inna niż przy ostatnim razie i minęło
        NUDGE_EVERY. Wtedy zapamiętuje tę szkodę i chwilę."""
        damage = frozenset([*(("brak", path) for path in self.missing), *(("zmiana", path) for path in self.changed)])
        now = time.monotonic() if now is None else now
        with self._lock:
            if not damage or damage == self._nudged_for or (
                    self._nudged_at is not None and now - self._nudged_at < NUDGE_EVERY):
                return False
            self._nudged_for, self._nudged_at = damage, now
            return True


@dataclass
class Report:
    total: int
    missing: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    protected: bool = True


def is_protected(store) -> bool:
    return not REQUIRED_RULES - store.rules()


def load_exceptions(store, registry: Registry) -> None:
    """Czyta listę WYJATKI z pliku strażnika (zmienić ją może tylko właściciel repozytorium)."""
    try:
        workflow = store.download_raw(GUARD_FILE, limit=GUARD_LIMIT)
        registry.ignored = parse_exceptions(workflow.decode("utf-8", "replace"))
    except GitHubError:
        registry.ignored = registry.ignored or set()  # bez listy ostrzegamy o wszystkim


def damaged(store, registry: Registry) -> int:
    """Ile skinów zniknęło lub się zmieniło (bez celowo usuniętych przez właściciela). Przy szkodzie
    szturcha strażnika (nudge_guard)."""
    if registry.suspicious and registry.ignored is None:
        load_exceptions(store, registry)
    count = len(registry.missing) + len(registry.changed)
    if count:
        nudge_guard(store, registry)
    return count


def check(store, catalog: Catalog) -> Report:
    """Pełne sprawdzenie repozytorium (Narzędzia, :sprawdz, start konsoli). Przy szkodzie szturcha strażnika."""
    catalog.refresh()
    registry = catalog.registry
    if registry.suspicious:
        load_exceptions(store, registry)
    report = Report(total=len(catalog.skins(include_hidden=True)), missing=sorted(registry.missing),
                    changed=sorted(registry.changed), protected=is_protected(store))
    if report.missing or report.changed:
        nudge_guard(store, registry)
    return report


def nudge_guard(store, registry: Registry) -> threading.Thread | None:
    """Pusty commit na main, żeby strażnik ruszył od razu (uruchamia go każdy push), a nie dopiero przy kontroli
    co 15 minut. Tak szybciej wracają skiny usunięte albo podmienione pushem z „[skip ci]”, który strażnika
    nie uruchomił. W osobnym wątku i najwyżej raz na szkodę (Registry.may_nudge). Zwraca wątek albo None."""
    if not store.can_write or not registry.may_nudge():
        return None
    thread = threading.Thread(target=_nudge, args=(store,), daemon=True, name="szturchniecie-straznika")
    thread.start()
    return thread


def _nudge(store) -> None:
    try:
        store.empty_commit(NUDGE_MESSAGE)
    except GitHubError:
        pass  # bez internetu albo bez zapisu: strażnik i tak sprawdzi repozytorium w ciągu 15 minut


def restore(store, catalog: Catalog) -> tuple[list[str], list[str]]:
    """Wgrywa z powrotem brakujące skiny. Zwraca (przywrócone, nieudane)."""
    restored, failed = [], []
    if catalog.registry.suspicious and catalog.registry.ignored is None:
        load_exceptions(store, catalog.registry)  # nigdy nie przywracamy plików usuniętych celowo
    for path, sha in sorted(catalog.registry.missing.items()):
        try:
            cached = catalog.cache_file(sha)
            data = cached.read_bytes() if cached.is_file() else b""
            if git_blob_sha(data) != sha:
                data = store.get_blob(sha)  # historii repo nie da się skasować, więc plik tam jest
            if git_blob_sha(data) != sha:
                raise GitHubError("Kopia pliku jest uszkodzona.")
            try:
                store.create_file(path, data, f"Przywrócono skin z kopii: {path}")
            except FileExists:
                pass  # strażnik był szybszy
            catalog.add(path, sha, data)
            restored.append(path)
        except (GitHubError, OSError):
            failed.append(path)
    return restored, failed


def backup(store, data_dir: Path) -> tuple[Path, int]:
    """Pobiera całe repozytorium skinów do data/backup. Zwraca (plik, liczba skinów).

    Archiwum idzie prosto na dysk, a nie do pamięci, i ma limit rozmiaru: repozytorium mógł zaśmiecić
    każdy z kluczem. Do data/backup trafia dopiero sprawdzone archiwum.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    partial = data_dir / f"backup.{threading.get_ident()}.part"
    try:
        with partial.open("wb") as out:
            store.download_zipball(out, BACKUP_LIMIT)
        with zipfile.ZipFile(partial) as archive:
            if archive.testzip():
                raise zipfile.BadZipFile
            count = sum("/skins/" in name and name.lower().endswith(".png") for name in archive.namelist())
        folder = data_dir / "backup"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"skiny_{datetime.now():%Y-%m-%d_%H%M%S}.zip"
        partial.replace(target)
    except zipfile.BadZipFile as error:
        raise GitHubError("Pobrane archiwum jest uszkodzone. Spróbuj ponownie.") from error
    finally:
        partial.unlink(missing_ok=True)
    return target, count


def hide(store, catalog: Catalog, skin: Skin, who: str) -> None:
    """Chowa skin w galerii przez DODANIE znacznika. Plik i link zostają na zawsze."""
    marker = {"schema": 1, "id": skin.id, "hidden_by": who,
              "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        store.create_file(hidden_path(skin.id), json.dumps(marker, ensure_ascii=False).encode(),
                          f"Ukryto w galerii: {skin.name}")
    except FileExists:
        pass
    catalog.mark_hidden(skin.id)
