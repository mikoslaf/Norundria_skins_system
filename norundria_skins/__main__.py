"""Uruchomienie: python -m norundria_skins"""

import sys
from pathlib import Path

from .app import build_app
from .cli import Console
from .config import ConfigError

BASE_DIR = Path(__file__).resolve().parents[1]


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        app = build_app(BASE_DIR)
    except ConfigError as error:
        print(f"\nBłąd w pliku .env: {error}")
        return 1
    console = Console(app)
    console.greet()
    console.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
