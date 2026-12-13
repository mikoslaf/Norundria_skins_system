"""Uruchomienie: python -m norundria_skins [--galeria]"""

import argparse
import sys
import webbrowser
from pathlib import Path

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
    try:
        app = build_app(BASE_DIR)
    except ConfigError as error:
        print(f"\nBłąd w pliku .env: {error}")
        return 1

    port = app.settings.web_port
    url, problem = runner.url_for(port), ""
    if runner.is_running(port):
        if args.galeria:
            print("Program już działa, otwieram stronę.")
            webbrowser.open(url)
            return 0
    else:
        problem = runner.start(create_app(app), port)

    console = Console(app, gallery_url="" if problem else url)
    console.greet()
    if problem:
        print(f"  ! {problem}")
    elif args.galeria:
        webbrowser.open(url)
    console.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
