"""Uruchomienie: python -m norundria_skins [--galeria]"""

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from . import terminal, updates, wizard
from .app import build_app
from .cli import Console
from .config import ConfigError
from .web import runner
from .web.server import create_app

BASE_DIR = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="norundria_skins")
    parser.add_argument("--galeria", action="store_true", help="od razu otwórz stronę w przeglądarce")
    args = parser.parse_args(argv)
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    colors = terminal.enable()

    def say(text: str) -> None:
        print(terminal.colorize(text) if colors else text)

    def ask(question: str) -> str:
        return input(terminal.prompt(question) if colors else question)

    if not (BASE_DIR / ".env").is_file():
        if sys.stdin.isatty():
            wizard.first_run(BASE_DIR, ask, say)
        else:
            (BASE_DIR / ".env").write_bytes((BASE_DIR / ".env.example").read_bytes())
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
    if checking:
        checking.join(timeout=3)
    console.greet()
    if problem:
        say(f"  ! {problem}")
    elif args.galeria:
        webbrowser.open(url)
    console.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
