"""Pilnowanie zasady „nic nie znika”: rejestr widzianych skinów, przywracanie, kopia i ukrywanie.

Program umie tylko dodawać pliki, więc brakujący skin może wgrać z powrotem,
ale zmienionego nie nadpisze — to robi strażnik w repozytorium.
"""

import io
import json
import threading
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .catalog import Catalog, Skin, git_blob_sha
from .github_store import FileExists, GitHubError
from .naming import HIDDEN_PREFIX, hidden_path

REQUIRED_RULES = {"deletion", "non_fast_forward"}


class Registry:
    """Plik data/known_skins.json: ścieżka i suma git każdego skina, jaki ten komputer widział."""

    def __init__(self, data_dir: Path, repo: str, branch: str):
        self.path = data_dir / "known_skins.json"
        self.key = f"{repo}@{branch}"
        self.missing: dict[str, str] = {}
        self.changed: dict[str, str] = {}
        self._lock = threading.Lock()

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
            self.missing = {path: sha for path, sha in known.items() if path not in files}
            self.changed = {path: sha for path, sha in known.items() if files.get(path, sha) != sha}

    def record(self, path: str, sha: str) -> None:
        with self._lock:
            self._remember({path: sha})
            self.missing.pop(path, None)


@dataclass
class Report:
    total: int
    missing: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    protected: bool = True


def is_protected(store) -> bool:
    return not REQUIRED_RULES - store.rules()


def check(store, catalog: Catalog) -> Report:
    catalog.refresh()
    registry = catalog.registry
    return Report(total=len(catalog.skins(include_hidden=True)), missing=sorted(registry.missing),
                  changed=sorted(registry.changed), protected=is_protected(store))


def restore(store, catalog: Catalog) -> tuple[list[str], list[str]]:
    """Wgrywa z powrotem brakujące skiny. Zwraca (przywrócone, nieudane)."""
    restored, failed = [], []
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
    """Pobiera całe repozytorium skinów do data/backup. Zwraca (plik, liczba skinów)."""
    data = store.download_zipball()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if archive.testzip():
                raise zipfile.BadZipFile
            count = sum("/skins/" in name and name.lower().endswith(".png") for name in archive.namelist())
    except zipfile.BadZipFile as error:
        raise GitHubError("Pobrane archiwum jest uszkodzone. Spróbuj ponownie.") from error
    folder = data_dir / "backup"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"skiny_{datetime.now():%Y-%m-%d_%H%M%S}.zip"
    target.write_bytes(data)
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
