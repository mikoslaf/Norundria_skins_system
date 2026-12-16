"""Czy jest nowsza wersja programu (najnowsze wydanie w repozytorium z kodem) i aktualizacja z galerii.

Sprawdzanie: przy starcie (CHECK_UPDATES) i w Narzędziach. Aktualizacja (Updater) działa w osobnym wątku,
tak jak migracja: pobranie paczki, sprawdzenie, podmiana plików (selfupdate) i ponowne uruchomienie
programu sposobem, który ustawia konsola albo proces w tle (App.restart). Strona co chwilę pyta o stan.
"""

import json
import re
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

import requests

from . import CODE_REPO, __version__, selfupdate
from .selfupdate import UpdateError

API = f"https://api.github.com/repos/{CODE_REPO}/releases/latest"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": selfupdate.USER_AGENT}
STALE_AFTER = 30 * 60  # sekundy: tyle ufamy ostatniemu sprawdzeniu w Narzędziach
RUNNING = ("download", "verify", "install", "restart")
RESTART_DELAY = 1.5  # strona zdąży zobaczyć, że program uruchamia się ponownie
OFFLINE = "Nie udało się sprawdzić: brak połączenia z GitHubem. Spróbuj ponownie za chwilę."
LIMITED = "GitHub chwilowo nie odpowiada na takie pytania (limit zapytań). Spróbuj ponownie za godzinę."
NO_PACKAGE = "To wydanie nie ma paczki Norundria_Skins.zip, więc pobierzesz je tylko ręcznie ze strony wydania."
GONE = "Ta wersja nie jest już dostępna. Sprawdź ponownie, czy jest nowa wersja."
BUSY = "Aktualizacja już trwa."
UNEXPECTED = "Nieoczekiwany błąd. Szczegóły w pliku data/errors.log."
NOT_RESTARTED = ("Program jest zaktualizowany, ale nie udało się go uruchomić ponownie. Zamknij go (ikonka przy "
                 "zegarze → Zakończ albo krzyżyk czarnego okna) i uruchom ponownie.")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
# Wydania publikuje workflow release.yml kluczem GITHUB_TOKEN, więc autorem wydania i paczki jest to konto
# (nazw z nawiasami nie mają zwykłe konta). Publikacja czeka tam na zgodę właściciela, więc wydanie utworzone
# inaczej (ręcznie albo kluczem z dostępem do repo kodu) program pomija, jakby go nie było.
RELEASE_BOT = "github-actions[bot]"


def _login(account) -> str:
    return str(account.get("login") or "") if isinstance(account, dict) else ""


@dataclass(frozen=True)
class Update:
    version: str
    url: str  # strona wydania na GitHubie
    download: str = ""  # adres paczki Norundria_Skins.zip; pusty: tylko ręcznie
    size: int = 0
    digest: str = ""  # „sha256:…” podane przez GitHub, jeśli jest
    published: str = ""


class Conflict(Exception):
    """Tego teraz nie da się zrobić (serwer odpowiada 409)."""


def _numbers(version: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", version.strip())
    return tuple(int(part or 0) for part in match.groups()) if match else None


def newer(candidate: str, current: str | None = None) -> bool:
    """Czy candidate to wyższa wersja niż current (domyślnie: ta, która teraz działa)."""
    new, old = _numbers(candidate), _numbers(__version__ if current is None else current)
    return bool(new and old and new > old)


def fetch_latest(timeout: float = 5) -> Update | None:
    """Najnowsze wydanie na GitHubie (także gdy nie jest nowsze od tej wersji) albo None, gdy nie ma
    jeszcze żadnego albo nie opublikował go workflow wydań (RELEASE_BOT). UpdateError, gdy GitHub nie odpowiada."""
    try:
        response = requests.get(API, timeout=timeout, headers=HEADERS)
    except requests.RequestException as error:
        raise UpdateError(OFFLINE) from error
    if response.status_code == 404:
        return None
    if response.status_code in (403, 429):
        raise UpdateError(LIMITED)
    if response.status_code != 200:
        raise UpdateError(f"Nie udało się sprawdzić: GitHub odpowiedział błędem {response.status_code}.")
    try:
        data = response.json()
        tag, url = str(data.get("tag_name") or ""), str(data.get("html_url") or "")
        assets = [asset for asset in data.get("assets") or [] if isinstance(asset, dict)]
        published = str(data.get("published_at") or "")
        author = _login(data.get("author"))
    except (ValueError, AttributeError) as error:
        raise UpdateError("Nie udało się sprawdzić: GitHub odpowiedział czymś niezrozumiałym.") from error
    if not _numbers(tag) or not url.startswith(f"https://github.com/{CODE_REPO}/") or author != RELEASE_BOT:
        return None
    package = next((asset for asset in assets if asset.get("name") == selfupdate.PACKAGE
                    and asset.get("state", "uploaded") == "uploaded" and _login(asset.get("uploader")) == RELEASE_BOT),
                   {})
    download = str(package.get("browser_download_url") or "")
    if not download.startswith(f"https://github.com/{CODE_REPO}/releases/download/"):
        download = ""
    size = package.get("size") if isinstance(package.get("size"), int) else 0
    digest = str(package.get("digest") or "").lower()
    return Update(tag.strip().lstrip("v"), url, download, size if download else 0,
                  digest if download and _DIGEST.fullmatch(digest) else "", published)


def check(timeout: float = 3) -> Update | None:
    """Nowsze wydanie albo None (także przy braku internetu: to nie jest błąd)."""
    try:
        latest = fetch_latest(timeout)
    except UpdateError:
        return None
    return latest if latest and newer(latest.version) else None


# ---------------------------------------------------------------- ślad po aktualizacji

def _marker(data_dir: Path) -> Path:
    return data_dir / "aktualizacja" / "ostatnia.json"


def last_update(data_dir: Path) -> dict | None:
    """Ostatnia aktualizacja do tej wersji: {"from", "to", "at"} albo None."""
    try:
        data = json.loads(_marker(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("to") != __version__:
        return None
    return {key: str(data.get(key) or "") for key in ("from", "to", "at")}


def updated_since(data_dir: Path, since: float) -> str:
    """Wersja, do której program zaktualizował się po chwili since (time.time()), gdy tu działa inna, albo
    pusty napis. Tak konsola widzi aktualizację zrobioną przez program w tle: sama ma w pamięci stary kod."""
    marker = _marker(data_dir)
    try:
        if marker.stat().st_mtime < since:  # ślad sprzed startu tej konsoli (np. potem cofnięta wersja)
            return ""
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    version = str(data.get("to") or "") if isinstance(data, dict) else ""
    return version if version and version != __version__ else ""


def just_updated(data_dir: Path, minutes: int = 10) -> str:
    """Wersja, z której program właśnie się zaktualizował (przed chwilą), albo pusty napis."""
    last = last_update(data_dir)
    try:
        when = datetime.fromisoformat(last["at"]) if last else None
    except ValueError:
        return ""
    return last["from"] if when and timedelta(0) <= datetime.now() - when < timedelta(minutes=minutes) else ""


# ---------------------------------------------------------------- aktualizacja z galerii

@dataclass
class Job:
    version: str
    stage: str = "download"  # RUNNING, potem: installed (uruchom ponownie samemu) albo failed
    done: int = 0
    total: int = 0
    error: str = ""
    note: str = ""  # na co czeka ponowne uruchomienie
    restored: bool = True  # po błędzie: wszystkie pliki wróciły na miejsce


def _protected(action: Callable[[], object]) -> object:
    """Podmiana plików w wątku, na który Python czeka przy zamykaniu: wyjście z programu w tej chwili
    (np. :koniec w konsoli) nie zostawi połowy plików nowych, a połowy starych."""
    outcome: dict = {}

    def work() -> None:
        try:
            outcome["value"] = action()
        except BaseException as error:  # noqa: BLE001 - przekazujemy dalej, do wątku aktualizacji
            outcome["error"] = error

    worker = threading.Thread(target=work, name="aktualizacja-podmiana", daemon=False)
    worker.start()
    worker.join()
    if "error" in outcome:
        raise outcome["error"]
    return outcome.get("value")


class Updater:
    """Stan sprawdzania i jedna aktualizacja naraz. App.update to nowsza wersja, jeśli jest."""

    def __init__(self, app, busy: Callable[[], str] = lambda: "",
                 on_error: Callable[[BaseException], None] = lambda error: None):
        self.app = app
        self.busy = busy  # np. trwająca migracja: wtedy aktualizacja nie rusza
        self.on_error = on_error
        self.base_dir: Path = app.settings.base_dir
        self.folder: Path = app.settings.data_dir / "aktualizacja"
        self.job: Job | None = None
        self.latest = ""  # najnowsza wersja na GitHubie (pusta: nie ma wydań albo nie sprawdzono)
        self.checked_at = 0.0  # time.time() ostatniego udanego sprawdzenia
        self.error = ""
        self._lock = threading.Lock()
        self._checking = threading.Lock()

    @property
    def running(self) -> bool:
        with self._lock:
            return bool(self.job and self.job.stage in RUNNING)

    def snapshot(self) -> dict:
        update = self.app.update
        blocker = selfupdate.blocker(self.base_dir)
        with self._lock:
            job = asdict(self.job) if self.job else None
        if job:
            job["running"] = job["stage"] in RUNNING
        checked = datetime.fromtimestamp(self.checked_at).isoformat(timespec="minutes") if self.checked_at else ""
        return {
            "current": __version__, "update": asdict(update) if update else None, "latest": self.latest,
            "checked_at": checked, "stale": time.time() - self.checked_at > STALE_AFTER, "error": self.error,
            "auto": self.app.settings.check_updates, "blocker": blocker,
            "can_install": bool(update and update.download and not blocker), "job": job,
            "last": last_update(self.app.settings.data_dir),
        }

    def check(self) -> dict:
        """Pyta GitHuba o najnowsze wydanie (do kilku sekund) i zapamiętuje wynik."""
        with self._checking:
            try:
                latest = fetch_latest()
            except UpdateError as error:
                self.error = str(error)
            else:
                self.error = ""
                self.latest = latest.version if latest else ""
                self.checked_at = time.time()
                if not self.running:  # w trakcie aktualizacji zostaje wersja, którą właśnie instaluje
                    self.app.update = latest if latest and newer(latest.version) else None
        return self.snapshot()

    def install(self, version: str) -> dict:
        """Zaczyna aktualizację do wersji, którą widział użytkownik."""
        with self._lock:
            if self.job and self.job.stage in RUNNING:
                raise Conflict(BUSY)
            update = self.app.update
            if update is None or update.version != version:
                raise Conflict(GONE)
            reason = selfupdate.blocker(self.base_dir) or ("" if update.download else NO_PACKAGE) or self.busy()
            if reason:
                raise Conflict(reason)
            self.job = job = Job(version)
        threading.Thread(target=self._run, args=(job, update), daemon=True, name="aktualizacja").start()
        return self.snapshot()

    def dismiss(self) -> dict:
        with self._lock:
            if self.job and self.job.stage not in RUNNING:
                self.job = None
        return self.snapshot()

    # ------------------------------------------------------------ wątek

    def _set(self, job: Job, **changes) -> None:
        with self._lock:
            for name, value in changes.items():
                setattr(job, name, value)

    def _tidy(self, *, keep_backup: bool) -> None:
        """Pozostałości po pobieraniu i rozpakowaniu; przed nową aktualizacją także stare kopie."""
        try:
            items = list(self.folder.iterdir())
        except OSError:
            return
        for item in items:
            if item.name in ("nowa", "restart.log") or item.suffix in (".zip", ".part") or (
                    not keep_backup and item.name.startswith("poprzednia-")):
                try:
                    if item.is_dir():
                        shutil.rmtree(item)
                    else:
                        item.unlink()
                except OSError:
                    pass  # zostanie do następnej aktualizacji

    def _remember(self, version: str) -> None:
        """Ślad dla napisu „Zaktualizowano z wersji…” i powiadomienia. Pliki są już podmienione, więc błąd
        zapisu tego śladu nie może zamienić udanej aktualizacji w nieudaną."""
        marker = _marker(self.app.settings.data_dir)
        data = {"from": __version__, "to": version, "at": datetime.now().isoformat(timespec="seconds")}
        temporary = marker.with_name(marker.name + ".tmp")
        try:
            temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            temporary.replace(marker)
        except OSError:
            pass

    def _run(self, job: Job, update: Update) -> None:
        staging = self.folder / "nowa"
        try:
            self._tidy(keep_backup=False)
            archive = selfupdate.download(update.download, self.folder / f"Norundria_Skins-{update.version}.zip",
                                          size=update.size, digest=update.digest,
                                          progress=lambda done, total: self._set(job, done=done, total=total))
            self._set(job, stage="verify", done=0, total=0)
            problem = selfupdate.writable(self.base_dir)
            if problem:
                raise UpdateError(problem)
            files = selfupdate.unpack(archive, staging, update.version)
            self._set(job, stage="install")
            _protected(lambda: selfupdate.install(self.base_dir, staging, files,
                                                  self.folder / f"poprzednia-{__version__}"))
            self._remember(update.version)
        except UpdateError as error:
            self._set(job, stage="failed", error=str(error), restored=getattr(error, "restored", True))
            return
        except OSError as error:
            self._set(job, stage="failed", error=f"Błąd pliku: {selfupdate.file_problem(error)}.")
            return
        except Exception as error:  # noqa: BLE001 - każdy błąd ma trafić na stronę, a nie zabić wątek po cichu
            self.on_error(error)
            self._set(job, stage="failed", error=UNEXPECTED)
            return
        finally:
            if job.stage != "failed" or job.restored:
                self._tidy(keep_backup=True)
        self.app.update = None
        restart = getattr(self.app, "restart", None)
        if restart is None:
            self._set(job, stage="installed")
            return
        self._set(job, stage="restart")
        time.sleep(RESTART_DELAY)
        try:
            restart(lambda note: self._set(job, note=note))
        except Exception as error:  # noqa: BLE001
            self.on_error(error)
            self._set(job, stage="installed", error=NOT_RESTARTED, note="")
