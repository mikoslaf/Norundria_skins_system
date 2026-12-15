"""Serwer strony uruchamiany w tle, obok konsoli."""

import socket
import threading
import time

import requests
import uvicorn

from .server import APP_ID


def url_for(port: int) -> str:
    return f"http://localhost:{port}"


def page_state(port: int) -> dict | None:
    """Odpowiedź tego programu na tym porcie (np. otwartego w innym oknie) albo None, gdy go tam nie ma.
    Pole „locked” mówi, czy strona czeka na klucz albo nick."""
    try:
        state = requests.get(f"http://127.0.0.1:{port}/api/ping", timeout=1).json()
    except (requests.RequestException, ValueError):
        return None
    return state if isinstance(state, dict) and state.get("app") == APP_ID else None


def is_running(port: int) -> bool:
    """Czy na tym porcie działa już ten program (np. otwarty w innym oknie)."""
    return page_state(port) is not None


def start(api, port: int) -> str:
    """Uruchamia serwer na 127.0.0.1. Zwraca pusty napis albo opis problemu."""
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return f"Port {port} jest zajęty przez inny program. Zmień WEB_PORT w pliku .env."
    server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=port, log_level="critical",
                                           access_log=False))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return ""
        time.sleep(0.05)
    return "Nie udało się uruchomić strony w przeglądarce."
