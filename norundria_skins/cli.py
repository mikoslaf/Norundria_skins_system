"""Funkcja główna: konsola „wklej link, dostań link z GitHuba”."""

import os
import re
import traceback
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

import pyperclip

from . import migrate
from .app import App
from .github_store import GitHubError
from .imaging import MAX_DOWNLOAD_BYTES, ImageError
from .naming import normalize_folder
from .uploader import NO_KEY, Result, UnusualSize, UploadError

MODEL_NAMES = {"classic": "klasyczny", "slim": "smukły", "unknown": "nieznany"}
YES = ("t", "tak", "y", "yes")
_EXPIRY_WARNING_DAYS = 14

HELP = """
  Wklej link do skina (Ctrl+V) i naciśnij Enter. Po spacji można dopisać nazwę:
      https://strona.pl/kowal.png Kowal Józek
  Plik z dysku: przeciągnij go do tego okna i naciśnij Enter.

  Polecenia:
    :folder nazwa    zapisuj kolejne skiny w innym folderze
    :migruj folder   zamień stare linki w plikach NPC
    :ustawienia      otwórz plik ustawień (.env)
    :pomoc           ta lista
    :koniec          wyjście"""


def parse_line(line: str) -> tuple[str, str, str]:
    """(rodzaj, wartość, nazwa). Rodzaje: empty, command, url, file, unknown."""
    line = line.strip()
    if not line:
        return "empty", "", ""
    if line.startswith(":"):
        command, _, argument = line[1:].partition(" ")
        return "command", command.lower(), argument.strip()
    if line.lower() in ("exit", "quit"):
        return "command", "koniec", ""
    quoted = re.match(r"""^(["'])(.+?)\1\s*(.*)$""", line)  # przeciągnięty plik ze spacją w nazwie
    if quoted:
        value, name = quoted[2], quoted[3]
    elif os.path.isfile(line):
        value, name = line, ""
    else:
        value, _, name = line.partition(" ")
    value = value.strip("<>")  # Discord lubi otaczać linki
    if value.lower().startswith(("http://", "https://")):
        return "url", value, name.strip()
    if os.path.isfile(value):
        return "file", value, name.strip()
    return "unknown", value, name.strip()


def key_status(app: App, today: date | None = None) -> str:
    if not app.store.can_write:
        return "brak (tylko podgląd)"
    expiration = app.store.token_expiration
    if not expiration:
        return "OK"
    days = (datetime.strptime(expiration, "%Y-%m-%d").date() - (today or date.today())).days
    if days <= _EXPIRY_WARNING_DAYS:
        return f"UWAGA, wygasa za {max(days, 0)} dni ({expiration}) - poproś administratora o nowy"
    return f"OK (ważny do {expiration})"


class Console:
    def __init__(self, app: App, ask: Callable[[str], str] = input, say: Callable[[str], None] = print):
        self.app = app
        self.ask = ask
        self.say = say
        self.folder = app.settings.skin_folder

    # ---------------------------------------------------------------- start

    def greet(self) -> None:
        settings = self.app.settings
        self.say("\nNorundria Skins")
        for warning in settings.warnings:
            self.say(f"  ! {warning}")
        problems = []
        try:
            self.app.catalog.refresh()
            missing = {"deletion", "non_fast_forward"} - self.app.store.rules()
            if missing:
                problems.append("Ochrona repozytorium jest wyłączona! Powiadom administratora.")
        except GitHubError as error:
            problems.append(str(error))
        self.say(f"  Repo: {settings.repo} · folder: {self.folder} · klucz: {key_status(self.app)}")
        for problem in problems:
            self.say(f"  ! {problem}")
        if not self.app.store.can_write:
            self.say(f"  ! {NO_KEY} Klucz wpisz poleceniem :ustawienia.")
        self.say("  Wklej link albo przeciągnij plik PNG do okna. Pomoc: :pomoc")

    def run(self) -> None:
        while True:
            try:
                line = self.ask("\nLink do zamiany: ")
                if not self.handle(line):
                    return
            except (EOFError, KeyboardInterrupt):
                self.say("")
                return

    # ---------------------------------------------------------------- obsługa linii

    def handle(self, line: str) -> bool:
        """False kończy program."""
        kind, value, name = parse_line(line)
        try:
            if kind == "command":
                return self.command(value, name)
            if kind == "url":
                self.send_url(value, name)
            elif kind == "file":
                self.send_file(Path(value), name)
            elif kind == "unknown":
                self.say("  × To nie jest link ani plik. Link zaczyna się od http:// lub https://")
        except (ImageError, UploadError, GitHubError) as error:
            self.say(f"  × {error}")
        except OSError as error:
            self.say(f"  × Nie udało się odczytać lub zapisać pliku: {error.strerror or error}")
        except Exception:
            self.log_error()
            self.say(f"  × Nieoczekiwany błąd. Szczegóły: {self.app.settings.data_dir / 'errors.log'}")
        return True

    def log_error(self) -> None:
        text = traceback.format_exc()
        if self.app.settings.token:
            text = text.replace(self.app.settings.token, "***")
        self.app.settings.data_dir.mkdir(parents=True, exist_ok=True)
        with (self.app.settings.data_dir / "errors.log").open("a", encoding="utf-8") as handle:
            handle.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")

    def confirm(self, question: str) -> bool:
        try:
            return self.ask(f"  {question} [t/N] ").strip().lower() in YES
        except EOFError:
            return False

    def confirm_unusual(self, width: int, height: int) -> bool:
        return self.confirm(f"To nie wygląda na skin Minecrafta ({width}×{height}). Wysłać mimo to?")

    def send_url(self, url: str, name: str) -> None:
        try:
            result = self.app.uploader.add_url(url, name=name, folder=self.folder, confirm=self.confirm_unusual)
        except UnusualSize:
            self.say("  Nie wysłano.")
            return
        self.show(result)

    def send_file(self, path: Path, name: str) -> None:
        if path.stat().st_size > MAX_DOWNLOAD_BYTES:
            raise UploadError("Plik jest za duży (limit 5 MB).")
        try:
            result = self.app.uploader.add(path.read_bytes, name=name, folder=self.folder,
                                           source_name=path.name, confirm=self.confirm_unusual)
        except UnusualSize:
            self.say("  Nie wysłano.")
            return
        self.show(result)

    def copy(self, text: str) -> bool:
        if not self.app.settings.copy_to_clipboard:
            return False
        try:
            pyperclip.copy(text)
        except pyperclip.PyperclipException:
            return False
        return True

    def show(self, result: Result) -> None:
        for warning in result.warnings:
            self.say(f"  ! {warning}")
        if result.duplicate:
            added = result.skin.meta.get("created_at", "")[:10]
            self.say(f"  √ Ten skin już jest w repo („{result.skin.name}”, folder {result.skin.folder}"
                     f"{', ' + added if added else ''}).")
        else:
            seconds = f"{result.seconds:.1f}".replace(".", ",")
            self.say(f"  √ Wysłano w {seconds} s · {result.width}×{result.height}, "
                     f"model {MODEL_NAMES[result.model]}")
        self.say("  Link skopiowany do schowka:" if self.copy(result.link) else "  Link:")
        self.say(f"  {result.link}")

    # ---------------------------------------------------------------- polecenia

    def command(self, name: str, argument: str) -> bool:
        if name in ("koniec", "k", "q"):
            return False
        if name in ("pomoc", "help", "?"):
            self.say(HELP)
        elif name == "folder":
            self.set_folder(argument)
        elif name == "migruj":
            self.migrate_folder(argument)
        elif name == "ustawienia":
            self.open_settings()
        else:
            self.say(f"  × Nie znam polecenia „:{name}”. Lista: :pomoc")
        return True

    def progress(self, label: str) -> Callable[[int, int], None]:
        def report(done: int, total: int) -> None:
            if done == total or done % 10 == 0:
                self.say(f"    {label} {done}/{total}")
        return report

    def migrate_folder(self, argument: str) -> None:
        if not self.app.store.can_write:
            self.say(f"  × {NO_KEY}")
            return
        folder = argument.strip().strip("\"'") or str(self.app.settings.npc_folder or "")
        if not folder:
            folder = self.ask("  Przeciągnij tu folder z klonami NPC i naciśnij Enter: ").strip().strip("\"'")
        if not folder:
            return
        self.say(f"  Folder: {folder}\n  Sprawdzam pliki i linki (nic jeszcze nie zmieniam)...")
        plan = migrate.analyze(self.app.uploader, Path(folder), self.progress("Sprawdzono linków:"))
        self.say(f"  Przeszukano plików: {plan.files}. Różnych linków do skinów: {len(plan.links)}")
        self.say(f"    do przeniesienia: {len(plan.ready)} · już z GitHuba: {len(plan.own)} (pomijam) · "
                 f"nie działa: {len(plan.dead)} (te pliki zostaną bez zmian)")
        if plan.invalid:
            self.say(f"    pominięte, bo to nie linki: {len(plan.invalid)}")
        include_unusual = False
        if plan.unusual:
            sample = next(iter(plan.unusual.values()))
            include_unusual = self.confirm(f"Obrazki o nietypowych wymiarach: {len(plan.unusual)} "
                                           f"(np. {sample.width}×{sample.height}). Przenieść też je?")
        if not plan.selected(include_unusual):
            report = migrate.apply(self.app.uploader, plan, include_unusual)
            self.say("  Nie ma czego przenosić." + (f" Raport: {report.report}" if report.report else ""))
            return
        if not self.confirm("Zrobić kopię folderu i zamienić linki?"):
            self.say("  Nic nie zmieniono.")
            return
        report = migrate.apply(self.app.uploader, plan, include_unusual, self.progress("Wysłano skinów:"))
        self.say(f"  √ Kopia folderu: {report.backup}")
        self.say(f"  √ Zamieniono linków: {report.moved}, zmienionych plików: {report.files_changed}")
        self.say(f"  √ Raport: {report.report}")

    def set_folder(self, argument: str) -> None:
        if argument:
            try:
                self.folder = normalize_folder(argument)
            except ValueError as error:
                self.say(f"  × {error}")
                return
        self.say(f"  Nowe skiny trafiają do folderu: {self.folder}")

    def open_settings(self) -> None:
        env_file = self.app.settings.env_file
        if not env_file.is_file():
            example = self.app.settings.base_dir / ".env.example"
            env_file.write_bytes(example.read_bytes() if example.is_file() else b"GITHUB_TOKEN=\n")
        if hasattr(os, "startfile"):
            os.startfile(env_file)
        self.say(f"  Ustawienia: {env_file}\n  Po zmianach zapisz plik i uruchom program ponownie.")
