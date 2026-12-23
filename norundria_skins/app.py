"""Złożenie części programu, wspólne dla konsoli i strony."""

import re
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path

from . import account, wizard
from .account import Account, Vault
from .catalog import Catalog, repo_owner
from .config import Settings, load_settings, read_env_file
from .github_store import GitHubStore
from .integrity import Registry
from .sessions.service import Sessions
from .spelling import Spelling
from .updates import Update
from .uploader import Uploader
from .wizard import set_env_value

_EXPIRY_WARNING_DAYS = 14


class KeyScope:
    """Ostrzeżenia o kluczu z szerszym dostępem, niż program potrzebuje (wizard.key_warnings). Czy klucz może
    pisać w repo kodu, sprawdza się w tle, raz na klucz; gdy GitHub nie odpowie, najwyżej co RETRY sekund
    od nowa. Bez probe (np. w testach) niczego nie sprawdza i nie ostrzega."""

    RETRY = 600

    def __init__(self, probe: Callable[[str], bool | None] | None = None):
        self._probe = probe
        self._known: dict[str, bool] = {}
        self._tried: dict[str, float] = {}
        self._lock = threading.Lock()

    def warnings(self, token: str) -> list[str]:
        if self._probe is None:
            return []
        with self._lock:
            code_write = self._known.get(token)
        return wizard.key_warnings(token, code_write)

    def check(self, token: str) -> threading.Thread | None:
        """Zaczyna sprawdzenie w tle, jeśli dla tego klucza nie ma jeszcze wyniku. Zwraca wątek albo None."""
        with self._lock:
            last = self._tried.get(token)
            if self._probe is None or not token or token in self._known or (
                    last is not None and time.monotonic() - last < self.RETRY):
                return None
            self._tried[token] = time.monotonic()
        thread = threading.Thread(target=self.check_now, args=(token,), daemon=True, name="zakres-klucza")
        thread.start()
        return thread

    def check_now(self, token: str) -> list[str]:
        """Sprawdza od razu (przy wpisywaniu klucza) i zwraca ostrzeżenia."""
        if self._probe is not None and token:
            result = self._probe(token)
            if result is not None:
                with self._lock:
                    self._known[token] = result
        return self.warnings(token)


@dataclass
class App:
    settings: Settings
    store: GitHubStore
    catalog: Catalog
    uploader: Uploader
    update: Update | None = None  # nowsza wersja programu, jeśli jest
    vault: Vault | None = None  # plik konta (klucz i nick); bez niego, np. w testach, tylko ustawienia
    pinned: Account = field(default_factory=Account)  # ze zmiennych środowiskowych: wygrywa z plikiem
    # Ponowne uruchomienie po aktualizacji z galerii (ustawia konsola albo proces w tle). Dostaje funkcję,
    # którą opisuje, na co jeszcze czeka. None: użytkownik uruchamia program ponownie sam.
    restart: Callable[[Callable[[str], None]], None] | None = None
    # Zamknięcie całego programu przyciskiem „Zamknij program” w galerii (ustawia konsola albo proces w tle).
    # Wywoływane w osobnym wątku, już po odpowiedzi dla strony. None: z galerii programu nie da się zamknąć.
    quit: Callable[[], None] | None = None
    # Czy klucz nie ma szerszego dostępu, niż trzeba. Prawdziwe sprawdzanie włącza build_app.
    key_scope: KeyScope = field(default_factory=KeyScope)
    renamed: bool = False  # bez pliku konta (np. testy) pamiętane tylko tutaj
    sessions: Sessions | None = None  # raporty z sesji (zakładka Sesje); czy ją widać, mówi sessions_on
    spelling: Spelling | None = None  # korektor pisowni (zakładka Pisanie); czy ją widać, mówi writing_on


def build_app(base_dir: Path) -> App:
    settings = load_settings(base_dir)
    vault = Vault(account.default_path(settings.data_dir))
    try:
        adopted = adopt_env_account(settings, vault)
    except OSError as error:  # np. folder tylko do odczytu: program i tak ruszy, klucz wpisze się na stronie
        log_error(settings, error)
        adopted = False
    if adopted:
        settings = load_settings(base_dir)  # bez ostrzeżeń o wpisach, których już nie ma
    pinned = account.from_environment()
    saved = vault.load()
    settings = replace(settings, token=pinned.token or saved.token, uploader_name=pinned.nick or saved.nick)
    store = GitHubStore(settings.repo, settings.branch, settings.token)
    catalog = Catalog(store, settings.data_dir, Registry(settings.data_dir, settings.repo, settings.branch))
    sessions = Sessions(settings.data_dir, on_error=lambda error: log_error(settings, error))
    return App(settings, store, catalog, Uploader(settings, store, catalog), vault=vault, pinned=pinned,
               key_scope=KeyScope(wizard.code_access), sessions=sessions,
               spelling=Spelling(settings.data_dir, sessions.character_names))


def adopt_env_account(settings: Settings, vault: Vault) -> bool:
    """Klucz i nick wpisane w .env (starsze wersje programu albo ręcznie) przenosi do pliku konta,
    a w .env je czyści: wysłany komuś folder nie zdradzi już klucza. Klucz z .env jest świeższy niż plik
    konta (ktoś go właśnie dopisał), więc wygrywa. Nick z .env trafia do pliku konta tylko wtedy, gdy nie
    ma w nim jeszcze nicku. Zwraca True, gdy coś przeniosła albo wyczyściła."""
    values = read_env_file(settings.env_file)
    token = values.get("GITHUB_TOKEN", "")
    legacy = values.get("API_KEY", "")
    if not token and legacy.startswith(("github_pat_", "ghp_", "gho_")):
        token = legacy
    nick = " ".join(values.get("UPLOADER_NAME", "").split())[:40]
    if not token and not nick:
        return False
    saved = vault.load()
    vault.save(Account(token or saved.token, saved.nick or nick, saved.renamed))
    for key in ("GITHUB_TOKEN", "UPLOADER_NAME") + (("API_KEY",) if token == legacy else ()):
        if values.get(key):
            set_env_value(settings.env_file, key, "")
    return True


def use_account(app: App, token: str, nick: str) -> None:
    """Klucz i nick działają od razu: w konsoli, na stronie i przy skrócie klawiszowym."""
    if token != app.store.token:
        app.store.token = token
        app.store.token_expiration = ""
    if (token, nick) != (app.settings.token, app.settings.uploader_name):
        app.settings = replace(app.settings, token=token, uploader_name=nick)
    if (token, nick) != (app.uploader.settings.token, app.uploader.settings.uploader_name):
        app.uploader.settings = replace(app.uploader.settings, token=token, uploader_name=nick)


def reload_account(app: App) -> None:
    """Klucz i nick mogły się zmienić w innym oknie programu (strona albo konsola) albo zniknąć
    (usunięte na stronie). Plik konta jest tu jedynym źródłem; odczyt jest tani."""
    if app.vault is None:
        return
    stamp = app.vault.stamp
    saved = app.vault.load()
    if app.vault.stamp != stamp:
        app.store.rejected_token = ""  # nowy zapis: klucz sprawdzono przy wpisywaniu, nawet gdy to ten sam
    use_account(app, app.pinned.token or saved.token, app.pinned.nick or saved.nick)


def save_account(app: App, token: str | None = None, nick: str | None = None, renamed: bool = False) -> None:
    """Zapisuje klucz i nick w pliku konta (zaszyfrowane) i od razu ich używa. None zostawia to, co było.
    Klucz trafia tu zawsze po sprawdzeniu na GitHubie, więc wcześniejsze odrzucenie przestaje obowiązywać."""
    if token is not None:
        app.store.rejected_token = ""
    if app.vault is None:  # np. testy: tylko w pamięci
        app.renamed = app.renamed or renamed
        use_account(app, app.store.token if token is None else token,
                    app.uploader.settings.uploader_name if nick is None else nick)
        return
    saved = app.vault.load()
    fresh = Account(saved.token if token is None else token, saved.nick if nick is None else nick,
                    saved.renamed or renamed)
    app.vault.save(fresh)
    use_account(app, app.pinned.token or fresh.token, app.pinned.nick or fresh.nick)


def forget_account(app: App) -> None:
    """Usuwa klucz i nick z tego komputera, a z nimi klucz AI i adres webhooka z ustawień sesji."""
    if app.vault is not None:
        app.vault.clear()
    if app.sessions is not None:
        app.sessions.store.forget_secrets()
    app.renamed = False
    use_account(app, app.pinned.token, app.pinned.nick)


def is_owner(app: App) -> bool:
    """Czy tego programu używa właściciel repozytorium ze skinami."""
    return app.uploader.settings.uploader_name.casefold() == repo_owner(app.settings.repo).casefold()


def sessions_on(app: App) -> bool:
    """Czy pokazywać zakładkę Sesje. Na razie sama pojawia się tylko u właściciela, a każdy może ją włączyć albo
    wyłączyć w .env (SESSION_REPORTS)."""
    if app.sessions is None:
        return False
    return is_owner(app) if app.settings.session_reports is None else app.settings.session_reports


def writing_on(app: App) -> bool:
    """Czy pokazywać zakładkę Pisanie. Jest tylko dla właściciela."""
    return app.spelling is not None and is_owner(app)


def nick_renamed(app: App) -> bool:
    return app.vault.load().renamed if app.vault is not None else app.renamed


LOCKS = {
    "missing": "Żeby korzystać z programu, wpisz klucz dostępu od administratora.",
    "foreign": ("Zapisany klucz pochodził z innego komputera albo konta Windows (albo plik był uszkodzony), "
                "więc program go usunął. Wpisz swój klucz."),
    "rejected": "Klucz przestał działać: wygasł albo administrator go cofnął. Wpisz nowy klucz od administratora.",
    "nick": "Podaj jeszcze swój nick. Zapisuje się przy każdym dodanym skinie.",
}


def lock_reason(app: App) -> str:
    """Dlaczego program nie działa (klucz w LOCKS), albo pusty napis, gdy wszystko jest gotowe."""
    if not app.store.can_write:
        if app.store.token and app.store.token == getattr(app.store, "rejected_token", ""):
            return "rejected"
        return "foreign" if app.vault is not None and app.vault.removed else "missing"
    return "" if app.uploader.settings.uploader_name else "nick"


def key_status(app: App, today: date | None = None) -> str:
    """Opis klucza dla użytkownika; zaczyna się od „UWAGA”, gdy klucz niedługo wygasa."""
    if not app.store.can_write:
        return "brak"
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
    text = re.sub(r"(/webhooks/\d+/)[\w-]+", r"\1***", text)  # adres webhooka Discorda działa jak hasło
    text = re.sub(r"\b(AIza|AQ\.|sk-ant-)[\w.-]+", r"\1***", text)  # klucze AI: Google i Anthropic
    try:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        with (settings.data_dir / "errors.log").open("a", encoding="utf-8") as handle:
            handle.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
    except OSError:
        pass
