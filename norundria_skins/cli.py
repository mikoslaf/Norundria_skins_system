"""Funkcja główna: konsola „wklej link, dostań link z GitHuba”."""

import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pyperclip

from . import __version__, account, history, integrity, migrate, mobs, updates, wizard, world
from .app import LOCKS, App, key_status, lock_reason, log_error, nick_renamed, reload_account, save_account
from .drafts import Drafts
from .github_store import GitHubError
from .imaging import MAX_DOWNLOAD_BYTES, ImageError
from .naming import normalize_folder
from .uploader import NO_KEY, NO_NICK, Result, UnusualSize, UploadError

MODEL_NAMES = {"classic": "klasyczny", "slim": "smukły", "unknown": "nieznany"}
YES = ("t", "tak", "y", "yes")


def model_text(result: Result) -> str:
    """„model klasyczny” albo dla moba „model moba Świnia (minecraft:pig), rozpoznany sam”."""
    if not result.entity:
        return f"model {MODEL_NAMES[result.model]}"
    found = ", rozpoznany sam" if result.detected else ""
    return f"model moba {mobs.entity_name(result.entity)} ({result.entity}){found}"
PROMPT = "\nLink do zamiany: "
# Bez klucza i nicku działa tylko to, co pozwala je wpisać (albo wyjść).
UNLOCKED_COMMANDS = {"klucz", "g", "galeria", "pomoc", "help", "?", "koniec", "k", "q", "ustawienia",
                     "skroty", "skróty"}

HELP = """
  Wklej link do skina (Ctrl+V) i naciśnij Enter. Po spacji można dopisać nazwę:
      https://strona.pl/kowal.png Kowal Józek
  Plik z dysku: przeciągnij go do tego okna i naciśnij Enter.
  W innym programie: skopiuj adres obrazka i naciśnij skrót (zwykle Ctrl+Alt+V).

  Polecenia:
    :folder nazwa    zapisuj kolejne skiny w innym folderze
    :migruj folder   zamień stare linki w klonach NPC albo w całym świecie
    :sprawdz         czy coś zniknęło z repo i czy ochrona działa
    :kopia           pobierz kopię zapasową wszystkich skinów
    :g               otwórz stronę z galerią w przeglądarce
    :historia        ostatnie wysłane skiny i ich linki
    :klucz           wpisz albo zmień klucz dostępu (zapisuje się zaszyfrowany)
    :skroty          utwórz skróty do programu na pulpicie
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


class Console:
    def __init__(self, app: App, ask: Callable[[str], str] = input, say: Callable[[str], None] = print,
                 gallery_url: str = ""):
        self.app = app
        self.ask = ask
        self.say = say
        self.folder = app.settings.skin_folder
        self.gallery_url = gallery_url
        self.hotkey_note = ""  # opis skrótu klawiszowego do powitania
        self.reprompt: Callable[[], None] = lambda: None  # ponownie pokazuje „Link do zamiany:”
        self._activity = threading.Condition()  # polecenie w toku i zamykanie przed ponownym uruchomieniem
        self._busy = False
        self._closing = False
        self._started = time.time()  # późniejsza aktualizacja (np. z galerii programu w tle): stary kod w pamięci
        self._outdated = ""  # wersja, o której konsola już napisała

    # ---------------------------------------------------------------- start

    def greet(self) -> None:
        settings = self.app.settings
        self.say(f"\nNorundria Skins {__version__}")
        for warning in settings.warnings:
            self.say(f"  ! {warning}")
        locked = lock_reason(self.app)
        token = self.app.store.token
        scope = None if locked else self.app.key_scope.check(token)  # w tle, razem ze sprawdzeniem repo
        problems = [] if locked else self.repository_problems()
        if scope:
            scope.join(timeout=3)
        if not locked:
            problems += [f"Klucz: {warning}" for warning in self.app.key_scope.warnings(token)]
        nick = self.app.uploader.settings.uploader_name
        self.say(f"  Repo: {settings.repo} · folder: {self.folder} · klucz: {key_status(self.app)}"
                 + f" · nick: {nick or 'brak'}")
        for problem in problems:
            self.say(f"  ! {problem}")
        if locked:
            self.say(f"  ! {LOCKS[locked]} {self.unlock_hint(locked)}")
        if self.app.update:
            update = self.app.update
            where = ("Zaktualizujesz ją w galerii: Narzędzia → Aktualizacja programu (wpisz :g)" if self.gallery_url
                     else f"Pobierz ją stąd:\n    {update.url}")
            self.say(f"  ! Jest nowa wersja programu ({update.version}). {where}")
        if self.gallery_url:
            self.say(f"  Galeria w przeglądarce: {self.gallery_url} (wpisz :g, żeby otworzyć)")
        drafts = [] if locked else Drafts(settings.data_dir).list()
        if drafts:
            name = drafts[0].name or drafts[0].id
            waiting = (f"czeka niezapisany szkic „{name}”" if len(drafts) == 1 else
                       f"czekają niezapisane szkice ({len(drafts)}, ostatni: „{name}”)")
            self.say(f"  ! W edytorze {waiting}. Dokończysz w galerii (:g).")
        if self.hotkey_note:
            self.say(f"  {self.hotkey_note}")
        self.say("  Wklej link albo przeciągnij plik PNG do okna. Pomoc: :pomoc")

    def repository_problems(self) -> list[str]:
        problems = []
        try:
            report = integrity.check(self.app.store, self.app.catalog)
            if not report.protected:
                problems.append("Ochrona repozytorium jest wyłączona! Powiadom administratora.")
            if report.missing or report.changed:
                problems.append(f"Z repo zniknęły lub zmieniły się skiny ({len(report.missing) + len(report.changed)}). "
                                "Wpisz :sprawdz")
        except GitHubError as error:
            problems.append(str(error))
        return problems

    def unlock_hint(self, locked: str) -> str:
        if locked == "nick":
            where = ", albo podaj go w galerii (:g)" if self.gallery_url else ""
            return f"Naciśnij Enter, a program o niego zapyta{where}."
        where = " albo zrób to w galerii (:g)" if self.gallery_url else ""
        return f"Użyj polecenia :klucz{where}."

    def run(self) -> None:
        while True:
            try:
                line = self.ask(PROMPT)
                self.follow_update(line)
                if not self._begin():
                    self.say("  Program uruchamia się ponownie po aktualizacji, chwileczkę...")
                    threading.Event().wait()  # proces zaraz się zakończy
                try:
                    if not self.handle(line):
                        return
                finally:
                    self._end()
            except (EOFError, KeyboardInterrupt):
                self.say("")
                return

    # ---------------------------------------------------------------- ponowne uruchomienie po aktualizacji

    @property
    def busy(self) -> bool:
        """Czy konsola wykonuje polecenie (np. migrację albo czeka na odpowiedź w jego trakcie)."""
        return self._busy

    def _begin(self) -> bool:
        with self._activity:
            if self._closing:
                return False
            self._busy = True
            return True

    def _end(self) -> None:
        with self._activity:
            self._busy = False
            self._activity.notify_all()

    def follow_update(self, line: str) -> None:
        """Program zaktualizował się w trakcie pracy tej konsoli, np. z galerii programu w tle. Konsola ma
        w pamięci stary kod, więc uruchamia się ponownie (start.bat), a gdy nie może, pisze o tym raz."""
        if self._closing:  # ponowne uruchomienie już trwa
            return
        version = updates.updated_since(self.app.settings.data_dir, self._started)
        if not version or version == self._outdated:
            return
        self._outdated = version
        if self.app.restart is None:
            self.say(f"  ! Program zaktualizował się do wersji {version}. Zamknij to okno i uruchom konsolę "
                     "ponownie, żeby korzystać z nowej wersji.")
            return
        again = " Potem wpisz to jeszcze raz." if line.strip() else ""
        self.say(f"  ! Program zaktualizował się do wersji {version}. Uruchamiam konsolę ponownie.{again}")
        self.app.restart(lambda note: None)

    def close_for_restart(self) -> None:
        """Czeka, aż skończy się bieżące polecenie, i nie pozwala zacząć następnego."""
        with self._activity:
            self._closing = True
            self._activity.wait_for(lambda: not self._busy)

    # ---------------------------------------------------------------- obsługa linii

    def handle(self, line: str) -> bool:
        """False kończy program."""
        kind, value, name = parse_line(line)
        reload_account(self.app)  # klucz albo nick mogły się zmienić w galerii albo w innym oknie
        locked = lock_reason(self.app)
        allowed = kind == "command" and (value in UNLOCKED_COMMANDS or (value == "nick" and locked == "nick"))
        if locked == "nick" and kind != "command":  # klucz jest, nicku brak: pytamy od razu, potem robimy swoje
            self.ensure_nick()
            locked = lock_reason(self.app)
            if kind == "empty" or locked == "nick":
                return True
        if locked and kind != "empty" and not allowed:
            self.say(f"  × {LOCKS[locked]} {self.unlock_hint(locked)}")
            return True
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
            log_error(self.app.settings, sys.exception())
            self.say(f"  × Nieoczekiwany błąd. Szczegóły: {self.app.settings.data_dir / 'errors.log'}")
        return True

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

    def report_quick(self, outcome) -> None:
        """Wynik skrótu klawiszowego. Przychodzi z innego wątku, gdy konsola czeka na link."""
        self.say(f"\n  {'√' if outcome.ok else '×'} {outcome.title}. {outcome.text}")
        for warning in outcome.warnings:
            self.say(f"  ! {warning}")
        if outcome.link:
            self.say(f"  {outcome.link}")
        self.reprompt()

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
            self.say(f"  √ Wysłano w {seconds} s · „{result.skin.name}”, folder {result.skin.folder} · "
                     f"{result.width}×{result.height}, {model_text(result)}")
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
        elif name in ("g", "galeria"):
            self.open_gallery()
        elif name == "migruj":
            self.migrate_folder(argument)
        elif name in ("sprawdz", "sprawdź"):
            self.check_repository()
        elif name == "kopia":
            self.make_backup()
        elif name == "ustawienia":
            self.open_settings()
        elif name == "klucz":
            self.change_key()
        elif name == "nick":
            self.change_nick(argument)
        elif name == "historia":
            self.show_history()
        elif name in ("skroty", "skróty"):
            self.make_shortcuts()
        else:
            self.say(f"  × Nie znam polecenia „:{name}”. Lista: :pomoc")
        return True

    def progress(self, label: str) -> Callable[[int, int], None]:
        def report(done: int, total: int) -> None:
            if done and (done == total or done % 10 == 0):
                self.say(f"    {label} {done}/{total}")
        return report

    def scan_progress(self) -> Callable[[int, int], None]:
        """Postęp przeglądania świata: przy dużym świecie co 10%, przy małym nic."""
        def report(done: int, total: int) -> None:
            if total >= 100 and (done == total or done % (total // 10) == 0):
                self.say(f"    Przejrzano plików świata: {done}/{total}")
        return report

    def migrate_folder(self, argument: str) -> None:
        if not self.app.store.can_write:
            self.say(f"  × {NO_KEY}")
            return
        if not self.app.uploader.settings.uploader_name:
            self.say(f"  × {NO_NICK}")
            return
        folder = argument.strip().strip("\"'") or str(self.app.settings.npc_folder or "")
        if not folder:
            folder = self.ask("  Przeciągnij tu folder z klonami NPC albo folder świata i naciśnij Enter: ")
            folder = folder.strip().strip("\"'")
        if not folder:
            return
        path = Path(folder)
        in_world = world.is_world(path)
        self.say(f"  {'Świat' if in_world else 'Folder'}: {folder}\n  Sprawdzam pliki i linki "
                 "(nic jeszcze nie zmieniam)...")
        plan = migrate.analyze(self.app.uploader, path, self.progress("Sprawdzono linków:"), self.scan_progress())
        what = "NPC" if plan.world else "pliki"
        if plan.world:
            self.say(f"  Przeszukano plików świata: {plan.files}. NPC z linkiem do skina: {plan.places}. "
                     f"Różnych linków: {len(plan.links)}")
        else:
            self.say(f"  Przeszukano plików: {plan.files}. Różnych linków do skinów: {len(plan.links)}")
            worlds = world.worlds_inside(path)
            if worlds:
                self.say(f"  ! W tym folderze są zapisy świata. Żeby zmienić NPC postawione w świecie, podaj "
                         f"folder jednego świata, np.:\n    :migruj \"{worlds[0]}\"")
        self.say(f"    do przeniesienia: {len(plan.ready)} · już z GitHuba: {len(plan.own)} (pomijam) · "
                 f"nie działa: {len(plan.dead)} (te {what} zostaną bez zmian)")
        if plan.invalid:
            self.say(f"    pominięte, bo to nie linki: {len(plan.invalid)}")
        if plan.busy:
            self.say(f"    serwer nie odpowiadał: {len(plan.busy)} (te {what} też zostaną bez zmian; "
                     "uruchom :migruj później jeszcze raz, przeniesie resztę)")
        if plan.unreadable:
            self.say(f"  ! Nie udało się odczytać fragmentów świata: {len(plan.unreadable)}. Jeśli są tam NPC, "
                     "zostaną bez zmian. Lista będzie w raporcie.")
        include_unusual = False
        if plan.unusual:
            sample = next(iter(plan.unusual.values()))
            include_unusual = self.confirm(f"Obrazki o nietypowych wymiarach: {len(plan.unusual)} "
                                           f"(np. {sample.width}×{sample.height}). Przenieść też je?")
        if not plan.selected(include_unusual):
            report = migrate.apply(self.app.uploader, plan, include_unusual)
            self.say("  Nie ma czego przenosić." + (f" Raport: {report.report}" if report.report else ""))
            return
        question = ("Zrobić kopię zmienianych plików świata i zamienić linki?" if plan.world
                    else "Zrobić kopię folderu i zamienić linki?")
        if not self.confirm(question):
            self.say("  Nic nie zmieniono.")
            return
        report = migrate.apply(self.app.uploader, plan, include_unusual, self.progress("Wysłano skinów:"))
        self.say(f"  √ Kopia {'zmienianych plików' if plan.world else 'folderu'}: {report.backup}")
        npcs = f"NPC ze zmienionym skinem: {report.entries}, " if plan.world else ""
        self.say(f"  √ Zamieniono linków: {report.moved}, {npcs}zmienionych plików: {report.files_changed}")
        if report.failed:
            self.say(f"  × Nie udało się zmienić plików: {len(report.failed)} (zostały bez zmian, powód w raporcie)")
        self.say(f"  √ Raport: {report.report}")

    def check_repository(self) -> None:
        self.say("  Sprawdzam repozytorium...")
        report = integrity.check(self.app.store, self.app.catalog)
        if not report.protected:
            self.say("  × Ochrona repozytorium jest wyłączona! Powiadom administratora.")
        if report.changed:
            self.say(f"  × Zmienione pliki ({len(report.changed)}). Program ich nie nadpisze; "
                     "przywróci je strażnik w repo albo administrator:")
            for path in report.changed:
                self.say(f"      {path}")
        if not report.missing:
            if not report.changed:
                self.say(f"  √ Skinów w repo: {report.total}. Nic nie zniknęło"
                         + (", ochrona włączona." if report.protected else "."))
            return
        self.say(f"  × Brakuje skinów ({len(report.missing)}):")
        for path in report.missing:
            self.say(f"      {path}")
        if not self.app.store.can_write:
            self.say(f"  × {NO_KEY}")
        elif self.confirm("Wgrać je z powrotem?"):
            restored, failed = integrity.restore(self.app.store, self.app.catalog)
            self.say(f"  √ Przywrócono: {len(restored)}")
            if failed:
                self.say(f"  × Nie udało się: {len(failed)}. Powiadom administratora.")

    def make_backup(self) -> None:
        self.say("  Pobieram kopię repozytorium...")
        target, count = integrity.backup(self.app.store, self.app.settings.data_dir)
        self.say(f"  √ Kopia zapasowa (skinów: {count}): {target}")

    def ensure_key(self) -> None:
        """Konsola uruchomiona przed galerią: bez działającego klucza pyta o niego od razu."""
        locked = lock_reason(self.app)
        if locked not in ("missing", "foreign", "rejected"):
            return
        self.say(f"\n  {LOCKS[locked]}")
        try:
            if not self.change_key(later=True):
                self.say(f"  Bez klucza program nie działa. {self.unlock_hint(locked)}")
        except (EOFError, KeyboardInterrupt):
            self.say(f"\n  Bez klucza program nie działa. {self.unlock_hint(locked)}")
        except OSError as error:
            self.say(f"  × Nie udało się zapisać klucza: {error.strerror or error}")

    def change_key(self, later: bool = False) -> bool:
        """Pyta o klucz, sprawdza go na GitHubie i zapisuje. False, gdy klucz został bez zmian."""
        settings = self.app.settings
        self.say("  Klucz dostępu dostajesz od administratora (zaczyna się zwykle od github_pat_).")
        token = wizard.ask_token(settings.repo, settings.branch, self.ask, self.say)
        if not token:
            if not later:
                self.say("  Klucz bez zmian.")
            return False
        save_account(self.app, token=token)  # działa od razu, także na stronie i przy skrócie
        self.say(f"  √ Klucz zapisany na tym komputerze ({account.saved_note()}).")
        for warning in self.app.key_scope.check_now(token):  # klucz z szerszym dostępem działa, ale ostrzegamy
            self.say(f"  ! {warning}")
        self.ensure_nick()
        return True

    def ensure_nick(self) -> None:
        """Kto ma klucz, a nie ma nicku (np. ustawienia sprzed obowiązkowego nicku), podaje go od razu."""
        if lock_reason(self.app) != "nick":
            return
        self.say(f"\n  Podaj swój nick. {wizard.NICK_INFO}")
        try:
            self.save_nick(wizard.ask_nick(self.ask, self.say))
        except (EOFError, KeyboardInterrupt):
            self.say(f"\n  Bez nicku nie dodasz skinów. {self.unlock_hint('nick')}")
        except OSError as error:
            self.say(f"  × Nie udało się zapisać nicku: {error.strerror or error}")

    def change_nick(self, argument: str) -> None:
        current = self.app.uploader.settings.uploader_name
        nick = wizard.clean_name(argument.strip().strip("\"'"))
        nick = "" if nick.startswith(":") else nick
        if not current:
            if nick:
                self.save_nick(nick)
            else:
                self.ensure_nick()
            return
        if self.app.pinned.nick:
            self.say(f"  × Nick „{current}” pochodzi ze zmiennej NORUNDRIA_UPLOADER_NAME.")
            return
        if nick_renamed(self.app):
            self.say(f"  × Nick można zmienić tylko raz. Twój nick: {current}")
            return
        try:  # Ctrl+C tylko porzuca zmianę, nie zamyka programu
            if not nick:
                self.say(f"  Teraz: {current}. Skiny dodane wcześniej zostaną pod tym nickiem.")
                answer = wizard.clean_name(self.ask("  Nowy nick (Enter = bez zmian): ").strip().strip("\"'"))
                nick = "" if answer.startswith(":") else answer
            if not nick or nick == current:
                self.say(f"  Nick bez zmian: {current}")
                return
            if not self.confirm(f"Zmienić nick „{current}” na „{nick}”? Drugi raz się nie da."):
                self.say(f"  Nick bez zmian: {current}")
                return
        except (EOFError, KeyboardInterrupt):
            self.say("\n  Nick bez zmian.")
            return
        save_account(self.app, nick=nick, renamed=True)  # działa od razu, także na stronie i przy skrócie
        self.say(f"  √ Twój nick: {nick}. Nowe skiny trafią w galerii do grupy „{nick}”.")

    def save_nick(self, nick: str) -> None:
        save_account(self.app, nick=nick)  # działa od razu, także na stronie i przy skrócie
        self.say(f"  √ Twój nick: {nick}. Nowe skiny trafią w galerii do grupy „{nick}”.")

    def show_history(self) -> None:
        rows = history.read_history(self.app.settings.data_dir, limit=10)
        if not rows:
            self.say("  Na tym komputerze nie wysłano jeszcze żadnego skina.")
            return
        self.say("  Ostatnie skiny (najnowszy na górze):")
        for row in rows:
            self.say(f"  {row['data'][:16]}  {row['nazwa']} ({row['folder']})\n  {row['link']}")

    def make_shortcuts(self) -> None:
        if sys.platform != "win32":
            self.say("  × Skróty umiem tworzyć tylko w Windows.")
            return
        try:
            wizard.create_shortcuts(self.app.settings.base_dir)
        except (OSError, subprocess.SubprocessError) as error:
            self.say(f"  × Nie udało się utworzyć skrótów: {error}")
            return
        self.say(f"  √ Skróty {wizard.SHORTCUT_NAMES} są na pulpicie.")

    def open_gallery(self) -> None:
        if not self.gallery_url:
            self.say("  × Strona nie działa (patrz komunikat przy starcie).")
            return
        webbrowser.open(self.gallery_url)
        self.say(f"  Otwieram {self.gallery_url}")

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
        wizard.create_env(self.app.settings.base_dir)
        if hasattr(os, "startfile"):
            os.startfile(env_file)
        self.say(f"  Ustawienia: {env_file}\n  Po zmianach zapisz plik i uruchom program ponownie.")
