"""Wysyłanie skina ze schowka jednym skrótem klawiszowym. Wynik zawsze wraca jako Outcome, nigdy jako wyjątek."""

import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pyperclip

from . import clipboard, mobs
from .app import LOCKS, App, lock_reason, log_error, reload_account
from .github_store import GitHubError
from .imaging import MAX_DOWNLOAD_BYTES, ImageError
from .uploader import Result, UnusualSize, UploadError

HOW_TO = "Kliknij obrazek prawym przyciskiem i wybierz „Kopiuj adres obrazu”, potem naciśnij skrót."


@dataclass(frozen=True)
class Outcome:
    ok: bool
    title: str
    text: str
    link: str = ""
    skin_id: str = ""
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _failure(text: str) -> Outcome:
    return Outcome(False, "Nie wysłano", text)


def _seconds(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


class QuickSender:
    def __init__(self, app: App, folder: Callable[[], str],
                 read_clipboard: Callable[[], clipboard.Clip] = clipboard.snapshot,
                 copy: Callable[[str], None] = pyperclip.copy):
        self.app = app
        self.folder = folder
        self.read_clipboard = read_clipboard
        self.copy = copy
        self.last_link = ""
        self._busy = threading.Lock()

    def send(self) -> Outcome:
        if not self._busy.acquire(blocking=False):
            return Outcome(False, "Chwileczkę", "Poprzedni skin jeszcze się wysyła.")
        try:
            return self._send()
        except (ImageError, UploadError, GitHubError) as error:
            return _failure(str(error))
        except OSError as error:
            return _failure(f"Nie udało się odczytać pliku: {error.strerror or error}")
        except Exception:
            log_error(self.app.settings, sys.exception())
            return _failure(f"Nieoczekiwany błąd. Szczegóły: {self.app.settings.data_dir / 'errors.log'}")
        finally:
            self._busy.release()

    def _send(self) -> Outcome:
        try:
            clip = self.read_clipboard()
        except OSError as error:
            return _failure(f"Nie udało się odczytać schowka: {error}")
        source = clipboard.classify(clip, self.app.settings.repo)
        if source.kind == "own":
            return Outcome(True, "To już jest link z GitHuba", "Możesz go od razu wkleić do gry.", link=source.value)
        if source.kind == "empty":
            return _failure(f"Schowek jest pusty. {HOW_TO}")
        if source.kind == "text":
            return _failure(f"W schowku jest tekst, a nie link do obrazka. {HOW_TO}")
        if source.kind == "many":
            return _failure("W schowku jest kilka plików. Skopiuj jeden plik skina.")
        if source.kind == "bitmap":
            return _failure("W schowku jest obrazek bez przezroczystości (np. zrzut ekranu), a skin by na tym "
                            f"stracił. {HOW_TO}")
        reload_account(self.app)  # klucz albo nick mogły się zmienić w innym oknie programu
        locked = lock_reason(self.app)
        if locked:
            return _failure(f"{LOCKS[locked]} Kliknij to powiadomienie, żeby otworzyć galerię.")
        try:
            return self._success(self._upload(source))
        except UnusualSize as unusual:
            return _failure(f"Obrazek {unusual.width}×{unusual.height} nie wygląda na skin Minecrafta. Jeśli to na "
                            "pewno skin, wyślij go przez konsolę albo stronę.")

    def _upload(self, source: clipboard.Source) -> Result:
        uploader, folder = self.app.uploader, self.folder()
        if source.kind == "file":
            path = Path(source.value)
            if path.stat().st_size > MAX_DOWNLOAD_BYTES:
                raise UploadError("Plik jest za duży (limit 5 MB).")
            return uploader.add(path.read_bytes, folder=folder, source_name=path.name)
        if source.kind == "url":
            try:
                return uploader.add_url(source.value, folder=folder)
            except ImageError:
                if not source.png:  # link nie działa, ale przeglądarka skopiowała też sam obrazek
                    raise
        return uploader.add(lambda: source.png, folder=folder, source_type="clipboard",
                            source_url=source.value or None, source_name="schowek")

    def _success(self, result: Result) -> Outcome:
        self.last_link = result.link
        try:
            self.copy(result.link)
            where = "Link jest w schowku, wklej go do gry (Ctrl+V)."
        except pyperclip.PyperclipException:
            where = "Nie udało się skopiować linku. Znajdziesz go w historii (:historia)."
        skin = result.skin
        title = "Ten skin już był w repo" if result.duplicate else f"Skin wysłany ({_seconds(result.seconds)} s)"
        mob = f", model moba: {mobs.entity_name(result.entity)}" if result.entity else ""
        return Outcome(True, title, f"„{skin.name}”, folder {skin.folder}{mob}. {where}", link=result.link,
                       skin_id=skin.id, warnings=tuple(result.warnings))
