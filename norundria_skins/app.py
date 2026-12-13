"""Złożenie części programu, wspólne dla konsoli i strony."""

import re
import traceback
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .catalog import Catalog
from .config import Settings, load_settings
from .github_store import GitHubStore
from .integrity import Registry
from .updates import Update
from .uploader import Uploader

_EXPIRY_WARNING_DAYS = 14


@dataclass
class App:
    settings: Settings
    store: GitHubStore
    catalog: Catalog
    uploader: Uploader
    update: Update | None = None  # nowsza wersja programu, jeśli jest


def build_app(base_dir: Path) -> App:
    settings = load_settings(base_dir)
    store = GitHubStore(settings.repo, settings.branch, settings.token)
    catalog = Catalog(store, settings.data_dir, Registry(settings.data_dir, settings.repo, settings.branch))
    return App(settings, store, catalog, Uploader(settings, store, catalog))


def key_status(app: App, today: date | None = None) -> str:
    """Opis klucza dla użytkownika; zaczyna się od „UWAGA”, gdy klucz niedługo wygasa."""
    if not app.store.can_write:
        return "brak (tylko podgląd)"
    expiration = app.store.token_expiration
    if not expiration:
        return "OK"
    days = (datetime.strptime(expiration, "%Y-%m-%d").date() - (today or date.today())).days
    if days <= _EXPIRY_WARNING_DAYS:
        return f"UWAGA, wygasa za {max(days, 0)} dni ({expiration}) - poproś administratora o nowy"
    return f"OK (ważny do {expiration})"


def log_error(settings: Settings, error: BaseException) -> None:
    """Zapisuje szczegóły błędu do data/errors.log, bez klucza."""
    text = "".join(traceback.format_exception(error))
    if settings.token:
        text = text.replace(settings.token, "***")
    text = re.sub(r"\b(github_pat_|ghp_|gho_)[A-Za-z0-9_]+", r"\1***", text)  # także klucz zmieniony w trakcie
    try:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        with (settings.data_dir / "errors.log").open("a", encoding="utf-8") as handle:
            handle.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
    except OSError:
        pass
