"""Uruchomienie: python -m norundria_skins [--galeria | --w-tle [--cicho]]

Bez argumentów: konsola (start.bat). --galeria w Windows: program w tle i od razu strona w przeglądarce,
bez czarnego okna (galeria.bat, skrót „Norundria Skins”). Klucz i nick wpisuje się wtedy na stronie.
--petla dodaje start.bat (i start.sh): po aktualizacji z galerii konsola kończy się kodem
selfupdate.RESTART_CODE, a start.bat uruchamia ją od nowa w tym samym oknie.
"""

import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

from . import background, selfupdate, terminal, tray, updates, wizard
from .app import App, build_app
from .cli import PROMPT, Console
from .config import ConfigError
from .web import runner
from .web.server import create_app

BASE_DIR = Path(__file__).resolve().parents[1]
_restarting = threading.Lock()


def start_tray(app: App, console: Console) -> background.TrayApp | None:
    """Ikonka i skrót w trybie z oknem. Opis albo problem trafia do powitania."""
    hotkey = app.settings.hotkey
    if sys.platform != "win32" or hotkey is None:
        return None
    if not tray.claim_instance():
        console.hotkey_note = f"Skrót {hotkey.label} obsługuje program uruchomiony wcześniej (ikonka przy zegarze)."
        return None
    controller = background.TrayApp(app, folder=lambda: console.folder, gallery_url=console.gallery_url,
                                    on_outcome=console.report_quick)
    try:
        problem = controller.start()
    except OSError as error:
        console.hotkey_note = f"! {error}"
        return None
    console.hotkey_note = (f"! {problem}" if problem else
                           f"Skrót: skopiuj adres obrazka w dowolnym programie i naciśnij {hotkey.label}")
    background.watch_sessions(app, controller)
    return controller


def restart_console(app: App, console: Console, controller: background.TrayApp | None, say,
                    note) -> None:
    """Po aktualizacji z galerii: konsola kończy się kodem RESTART_CODE, a start.bat uruchamia nową wersję
    w tym samym oknie. Najpierw kończy się bieżące polecenie (np. migracja) i trwająca wysyłka."""
    if not _restarting.acquire(blocking=False):  # drugi wątek już to robi, a proces zaraz się zakończy
        threading.Event().wait()
    if console.busy:
        note("Program uruchomi się ponownie, gdy skończy się polecenie w czarnym oknie konsoli.")
    console.close_for_restart()
    try:
        app.uploader.pause()
        if controller:
            controller.stop()
        say("\n\n  √ Program zaktualizowany. Uruchamiam go ponownie...")
        sys.stdout.flush()
    finally:
        os._exit(selfupdate.RESTART_CODE)


def quit_console(app: App, console: Console, controller: background.TrayApp | None, say) -> None:
    """Przycisk „Zamknij program” w galerii: konsola kończy się po bieżącym poleceniu i trwającej wysyłce,
    a jej okno się zamyka (start.bat kończy się przy kodzie 0)."""
    if not _restarting.acquire(blocking=False):  # ponowne uruchomienie albo zamykanie już trwa
        threading.Event().wait()
    console.close_for_restart()
    try:
        app.uploader.pause()
        if controller:
            controller.stop()
        say("\n\n  √ Program zamknięty przyciskiem w galerii.")
        sys.stdout.flush()
    finally:
        os._exit(0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="norundria_skins")
    parser.add_argument("--galeria", action="store_true", help="od razu otwórz stronę w przeglądarce")
    parser.add_argument("--w-tle", action="store_true", help="uruchom program w tle (ikonka przy zegarze)")
    parser.add_argument("--cicho", action="store_true", help="w tle bez powiadomienia na start")
    parser.add_argument("--tlo", action="store_true", help=argparse.SUPPRESS)  # sam proces w tle
    parser.add_argument("--petla", action="store_true", help=argparse.SUPPRESS)  # start.bat uruchomi ponownie
    args = parser.parse_args(argv)
    if args.tlo:
        try:
            return background.run(BASE_DIR, args.cicho)
        except Exception as error:  # bez okna nikt by tego nie zobaczył
            background.crashed(BASE_DIR, error)
            return 1

    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    colors = terminal.enable()

    def say(text: str) -> None:
        print(terminal.colorize(text) if colors else text)

    def ask(question: str) -> str:
        return input(terminal.prompt(question) if colors else question)

    if args.w_tle:
        return background.launch(BASE_DIR, args.cicho, say)
    if args.galeria and sys.platform == "win32":
        return background.launch(BASE_DIR, False, say, open_gallery=True)

    first = wizard.create_env(BASE_DIR)
    try:
        app = build_app(BASE_DIR)
    except ConfigError as error:
        say(f"\n  × Błąd w pliku .env: {error}\n  Popraw go (np. w Notatniku) i uruchom program ponownie.")
        return 1

    checking = None
    if app.settings.check_updates:
        def check_updates():
            app.update = updates.check()

        checking = threading.Thread(target=check_updates, daemon=True)
        checking.start()

    port = app.settings.web_port
    url, problem = runner.url_for(port), ""
    if runner.is_running(port):
        if args.galeria:
            print("Program już działa, otwieram stronę.")
            webbrowser.open(url)
            return 0
    else:
        problem = runner.start(create_app(app), port)

    console = Console(app, ask=ask, say=say, gallery_url="" if problem else url)
    console.reprompt = lambda: print(terminal.prompt(PROMPT) if colors else PROMPT, end="", flush=True)
    controller = start_tray(app, console)
    if args.petla:
        app.restart = lambda note: restart_console(app, console, controller, say, note)
    app.quit = lambda: quit_console(app, console, controller, say)
    if checking:
        checking.join(timeout=3)
    interactive = sys.stdin.isatty()
    if first and interactive:
        say(wizard.WELCOME)
    console.ensure_key()  # konsola uruchomiona przed galerią: klucz i nick wpisuje się tutaj
    console.ensure_nick()
    if first and interactive:
        say("")
        try:
            wizard.offer_shortcuts(BASE_DIR, ask, say)
        except (EOFError, KeyboardInterrupt):
            say("")
    console.greet()
    if problem:
        say(f"  ! {problem}")
    elif args.galeria:
        webbrowser.open(url)
    try:
        console.run()
    finally:
        if controller:
            controller.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
