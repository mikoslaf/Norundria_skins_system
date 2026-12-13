"""Złożenie części programu, wspólne dla konsoli i strony."""

from dataclasses import dataclass
from pathlib import Path

from .catalog import Catalog
from .config import Settings, load_settings
from .github_store import GitHubStore
from .uploader import Uploader


@dataclass
class App:
    settings: Settings
    store: GitHubStore
    catalog: Catalog
    uploader: Uploader


def build_app(base_dir: Path) -> App:
    settings = load_settings(base_dir)
    store = GitHubStore(settings.repo, settings.branch, settings.token)
    catalog = Catalog(store, settings.data_dir)
    return App(settings, store, catalog, Uploader(settings, store, catalog))
