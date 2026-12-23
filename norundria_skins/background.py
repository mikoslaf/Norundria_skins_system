"""Ikonka przy zegarze z menu i skrótem oraz tryb „w tle” (bez czarnego okna).

  --galeria uruchamiane ze skrótu „Norundria Skins” (galeria.bat): proces w tle i od razu galeria
  --w-tle   uruchamiane z w_tle.bat: sprawdza ustawienia i startuje proces w tle
  --tlo     sam proces w tle (bez okna); kończy się z menu ikonki „Zakończ”
  --cicho   bez powiadomienia na start (autostart z Windows)

Nic tu nie pyta w czarnym oknie: klucz i nick wpisuje się na stronie galerii, która sama się otworzy,
jeśli ich brakuje.
"""

import os
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pyperclip

from . import __version__, selfupdate, tray, updates, wizard
from .app import LOCKS, App, build_app, lock_reason, log_error, sessions_on
from .config import ConfigError, Settings, load_settings
from .quick import Outcome, QuickSender
from .sessions.service import Notice

AUTOSTART: wizard.Shortcut = ("Norundria Skins w tle", "w_tle.bat", "--cicho", 7)
SESSION_CHECK = 60  # co tyle sekund program sprawdza, czy skończyła się sesja
CREATE_NEW_PROCESS_GROUP, CREATE_BREAKAWAY_FROM_JOB, CREATE_NO_WINDOW = 0x200, 0x01000000, 0x08000000


# ---------------------------------------------------------------- autostart

def autostart_file() -> Path:
    return tray.special_folder(tray.CSIDL_STARTUP) / f"{AUTOSTART[0]}.lnk"


def autostart_enabled() -> bool:
    try:
        return autostart_file().is_file()
    except OSError:
        return False


def set_autostart(base_dir: Path, enabled: bool) -> None:
    if enabled:
        wizard.create_shortcuts(base_dir, autostart_file().parent, (AUTOSTART,))
    else:
        autostart_file().unlink(missing_ok=True)


# ---------------------------------------------------------------- ikonka z menu

class TrayApp:
    def __init__(self, app: App, *, folder: Callable[[], str], gallery_url: str,
                 on_outcome: Callable[[Outcome], None] | None = None, on_quit: Callable[[], None] | None = None,
                 sender: QuickSender | None = None):
        self.app = app
        self.sender = sender or QuickSender(app, folder)
        self.gallery_url = gallery_url
        self.on_outcome = on_outcome
        self.on_quit = on_quit
        self.last_skin = ""
        self.notice_page = ""  # co otwiera kliknięcie powiadomienia: Narzędzia (nowa wersja) albo raport z sesji
        hotkey = app.settings.hotkey
        self.label = hotkey.label if hotkey else ""
        tooltip = (f"Norundria Skins · {self.label}: wyślij skin ze schowka" if hotkey
                   else "Norundria Skins · kliknij, żeby wysłać skin ze schowka")
        self.tray = tray.Tray(tooltip=tooltip, menu=self.menu, hotkey=hotkey, on_hotkey=self.send,
                              on_notification_click=self.open_last)

    def start(self) -> str:
        return self.tray.start()

    def stop(self) -> None:
        self.tray.stop()

    def wait(self) -> None:
        self.tray.wait()

    def notify(self, title: str, text: str, error: bool = False) -> None:
        self.tray.notify(title, text, error)

    def send(self) -> None:
        self.notice_page = ""
        outcome = self.sender.send()
        if outcome.skin_id:
            self.last_skin = outcome.skin_id
        self.notify(outcome.title, outcome.text, error=not outcome.ok)
        if self.on_outcome:
            self.on_outcome(outcome)

    def update_page(self, update: updates.Update) -> str:
        """Aktualizacja jest w galerii (Narzędzia); bez działającej strony zostaje strona wydania."""
        return f"{self.gallery_url}/#/tools" if self.gallery_url else update.url

    def notify_update(self, update: updates.Update) -> None:
        self.notice_page = self.update_page(update)
        self.notify(f"Jest nowa wersja programu ({update.version})",
                    "Kliknij, żeby otworzyć galerię i zaktualizować program jednym przyciskiem." if self.gallery_url
                    else "Kliknij, żeby otworzyć stronę wydania i pobrać nową wersję.")

    def notify_session(self, notice: Notice) -> None:
        self.notice_page = f"{self.gallery_url}/#/sessions/{notice.session}"
        self.notify(notice.title, notice.text)

    def open_last(self) -> None:
        page, self.notice_page = self.notice_page, ""
        if page:
            webbrowser.open(page)
            return
        if self.gallery_url:
            webbrowser.open(f"{self.gallery_url}/#/skin/{self.last_skin}" if self.last_skin else self.gallery_url)

    def copy_last(self) -> None:
        try:
            pyperclip.copy(self.sender.last_link)
        except pyperclip.PyperclipException:
            self.notify("Nie skopiowano", "Schowek jest zajęty. Spróbuj jeszcze raz.", error=True)

    def toggle_autostart(self) -> None:
        enable = not autostart_enabled()
        try:
            set_autostart(self.app.settings.base_dir, enable)
        except (OSError, subprocess.SubprocessError) as error:
            self.notify("Nie udało się", f"Autostart: {error}", error=True)
            return
        if enable:
            self.notify("Autostart włączony", "Po włączeniu komputera program sam uruchomi się w tle.")
        else:
            self.notify("Autostart wyłączony", "Program nie będzie już startował razem z Windows.")

    def menu(self) -> list[tray.Item]:
        send = "Wyślij skin ze schowka" + (f"\t{self.label}" if self.label else "")
        items = [
            tray.Item(send, self.send, default=True),
            tray.Item("Skopiuj ostatni link", self.copy_last, enabled=bool(self.sender.last_link)),
            tray.Item("Otwórz galerię", lambda: webbrowser.open(self.gallery_url), enabled=bool(self.gallery_url)),
        ]
        if self.gallery_url and sessions_on(self.app):
            items.append(tray.Item("Raporty z sesji", lambda: webbrowser.open(f"{self.gallery_url}/#/sessions")))
        items += [
            tray.Item(),
            tray.Item("Uruchamiaj w tle razem z Windows", self.toggle_autostart, checked=autostart_enabled()),
        ]
        if self.app.update:
            update = self.app.update
            items.append(tray.Item(f"Zaktualizuj do wersji {update.version}…",
                                   lambda: webbrowser.open(self.update_page(update))))
        if self.on_quit:
            items += [tray.Item(), tray.Item("Zakończ", self.on_quit)]
        return items


def watch_sessions(app: App, controller: TrayApp) -> None:
    """Pilnuje w tle końca prowadzonych sesji i pokazuje powiadomienie, które otwiera raport."""
    def watch() -> None:
        last = ""
        while True:
            time.sleep(SESSION_CHECK)
            try:
                if controller.gallery_url and sessions_on(app) and (notice := app.sessions.finished()):
                    controller.notify_session(notice)
                last = ""
            except Exception as error:  # następna próba za minutę; ten sam błąd zapisujemy raz
                if repr(error) != last:
                    last = repr(error)
                    log_error(app.settings, error)

    threading.Thread(target=watch, daemon=True, name="sesje-koniec").start()


# ---------------------------------------------------------------- uruchamianie w tle

def launch(base_dir: Path, quiet: bool, say, open_gallery: bool = False) -> int:
    """Z (zminimalizowanego) czarnego okna: startuje proces w tle i otwiera galerię, gdy o nią chodzi
    albo gdy trzeba w niej wpisać klucz lub nick. Okno od razu się zamyka."""
    from .web import runner

    if sys.platform != "win32":
        say("  × Tryb w tle działa tylko w Windows. Uruchom start.sh.")
        return 1
    wizard.create_env(base_dir)
    try:
        settings = load_settings(base_dir)
    except ConfigError as error:
        tray.message_box(f"Błąd w pliku .env: {error}\n\nPopraw go (np. w Notatniku) i uruchom program ponownie.",
                         error=True)
        return 0
    url = runner.url_for(settings.web_port)
    if tray.is_running():
        if open_gallery:
            webbrowser.open(url)
        elif not quiet:
            tray.message_box("Norundria Skins już działa. Ikonka jest przy zegarze (czasem pod strzałką ^).")
        return 0
    # Nie pythonw ani DETACHED_PROCESS: pośrednik z .venv uruchamia zwykły python.exe, który wtedy dostaje
    # nowe, widoczne czarne okno. CREATE_NO_WINDOW daje konsolę bez okna, także procesom potomnym.
    command = [sys.executable, "-m", "norundria_skins", "--tlo"]
    if quiet:
        command.append("--cicho")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    options = dict(cwd=base_dir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   close_fds=True)
    try:
        process = subprocess.Popen(command, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:  # zadanie (job) nie pozwala się odłączyć: zwykły start też zwykle przeżyje okno
        process = subprocess.Popen(command, creationflags=flags, **options)
    say("  Uruchamiam Norundria Skins w tle...")
    if not wait_for(tray.is_running, process):  # czekamy na ikonkę, żeby błąd nie przeszedł bez słowa
        log = settings.data_dir / "errors.log"
        tray.message_box(f"Nie udało się uruchomić programu w tle.\nSzczegóły: {log}\n\n"
                         "Spróbuj uruchomić konsolę (start.bat).", error=True)
        return 0
    if open_gallery or not quiet:
        state: dict = {}
        # Ikonka powstaje dopiero po starcie strony, więc strona już odpowiada (albo nie ruszyła).
        wait_for(lambda: state.update(runner.page_state(settings.web_port) or {}) or bool(state), process, 3)
        if state and (open_gallery or state.get("locked")):  # bez klucza albo nicku: wpisuje się je na stronie
            webbrowser.open(url)
    return 0


def wait_for(ready: Callable[[], bool], process: subprocess.Popen, seconds: float = 10) -> bool:
    """Czeka, aż proces w tle będzie gotowy. Gdy sam się zakończy (np. inny proces w tle właśnie startuje),
    czeka już tylko chwilę."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if ready():
            return True
        if process.poll() is not None:
            deadline = min(deadline, time.monotonic() + 2)
        time.sleep(0.1)
    return False


def crashed(base_dir: Path, error: BaseException) -> None:
    """Nieoczekiwany błąd procesu w tle: zapis do errors.log i okienko, bo czarnego okna nie ma."""
    try:
        settings = load_settings(base_dir)
    except ConfigError:
        settings = Settings(base_dir=base_dir, data_dir=base_dir / "data")
    log_error(settings, error)
    tray.message_box(f"Norundria Skins w tle zakończył się błędem.\nSzczegóły: {settings.data_dir / 'errors.log'}",
                     error=True)


def restart_in_background(app: App, controller: TrayApp) -> None:
    """Po aktualizacji z galerii: osobny proces uruchomi program od nowa, gdy ten się zakończy.
    Najpierw kończy się trwająca wysyłka."""
    paused = app.uploader.pause()
    try:
        selfupdate.relaunch(app.settings.base_dir, app.settings.data_dir / "aktualizacja" / "restart.log")
    except OSError:
        if paused:
            app.uploader.resume()
        raise
    controller.stop()


def quit_background(app: App, controller: TrayApp) -> None:
    """Przycisk „Zamknij program” w galerii: jak „Zakończ” w menu ikonki, ale najpierw kończy się trwająca
    wysyłka skina. Po zniknięciu ikonki run() się kończy, a razem z procesem strona."""
    app.uploader.pause()
    controller.stop()


def run(base_dir: Path, quiet: bool) -> int:
    """Proces w tle: strona w przeglądarce, ikonka i skrót. Bez czarnego okna."""
    from .web import runner
    from .web.server import create_app

    for name in ("stdout", "stderr"):  # bez okna może nie być też wyjścia
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    try:
        app = build_app(base_dir)
    except ConfigError as error:
        tray.message_box(f"Błąd w pliku .env: {error}\n\nPopraw go i uruchom program ponownie.", error=True)
        return 1
    threading.excepthook = lambda hook: log_error(app.settings, hook.exc_value)
    if not tray.claim_instance():
        return 0  # inne okno albo proces w tle już ma ikonkę

    port = app.settings.web_port
    gallery_url, problem = runner.url_for(port), ""
    if not runner.is_running(port):
        problem = runner.start(create_app(app), port)
        if problem:
            gallery_url = ""
    controller = TrayApp(app, folder=lambda: app.settings.skin_folder, gallery_url=gallery_url,
                         on_quit=lambda: controller.stop())
    try:
        hotkey_problem = controller.start()
    except OSError as error:
        tray.message_box(str(error), error=True)
        return 1
    app.restart = lambda note: restart_in_background(app, controller)
    app.quit = lambda: quit_background(app, controller)

    if hotkey_problem:
        controller.notify("Skrót nie działa", hotkey_problem, error=True)
    elif problem:
        controller.notify("Strona w przeglądarce nie działa", problem, error=True)
    elif locked := lock_reason(app):  # także przy autostarcie: bez klucza albo nicku program nic nie zrobi
        what = "nick" if locked == "nick" else "klucz"
        controller.notify(f"Norundria Skins czeka na {what}",
                          f"{LOCKS[locked]} Kliknij to powiadomienie, żeby otworzyć galerię.")
    elif previous := updates.just_updated(app.settings.data_dir):  # po aktualizacji z galerii
        controller.notify("Program zaktualizowany", f"Działa wersja {__version__} (wcześniej {previous}).")
    elif not quiet:
        how = f"Skopiuj adres obrazka i naciśnij {controller.label}." if controller.label else ""
        controller.notify("Norundria Skins działa w tle", f"{how} Menu: ikonka przy zegarze.".strip())
    app.key_scope.check(app.store.token)  # w tle: ostrzeżenie o zbyt szerokim kluczu czeka już w galerii
    if app.settings.check_updates:
        def check_updates():
            app.update = updates.check()
            if app.update:
                controller.notify_update(app.update)

        threading.Thread(target=check_updates, daemon=True).start()
    watch_sessions(app, controller)
    controller.wait()
    return 0
