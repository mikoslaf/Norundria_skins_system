"""Wysyłanie gotowego raportu na kanał Discorda przez webhook. Webhook jest opcjonalny: bez niego raport się kopiuje.

Adres webhooka działa jak hasło do pisania na kanale, więc leży w zaszyfrowanym pliku, nie wraca na stronę
i nigdy nie pojawia się w komunikatach ani w dzienniku błędów.
"""

import re
import time
from collections.abc import Callable, Sequence

import requests

_WEBHOOK = re.compile(r"https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api/(?:v\d{1,2}/)?"
                      r"webhooks/(\d{15,25})/([\w-]{40,120})/?")
_TIMEOUT = (10, 30)
_TRIES = 4


class DiscordError(Exception):
    """Raport nie poszedł na kanał; komunikat jest przeznaczony dla użytkownika. sent: ile wiadomości już poszło."""

    def __init__(self, message: str, sent: int = 0):
        super().__init__(message)
        self.sent = sent


def normalize(address: str) -> str:
    """Adres w jednej postaci. Przyjmuje tylko adresy Discorda, więc program nie wyśle raportu gdzie indziej."""
    match = _WEBHOOK.fullmatch(address.strip())
    if not match:
        raise DiscordError("To nie jest adres webhooka Discorda. Powinien zaczynać się od "
                           "https://discord.com/api/webhooks/")
    return f"https://discord.com/api/webhooks/{match[1]}/{match[2]}"


def _explain(status: int) -> str:
    if status in (401, 403, 404):
        return "Discord nie zna tego webhooka. Może został usunięty: utwórz nowy i wklej jego adres w ustawieniach."
    if status == 429 or status >= 500:
        return "Discord jest teraz przeciążony. Spróbuj za chwilę."
    return f"Discord odrzucił wiadomość (kod {status})."


def _request(http: requests.Session, sleep: Callable[[float], None], method: str, address: str, **options) -> dict:
    for attempt in range(_TRIES):
        try:
            response = http.request(method, address, timeout=_TIMEOUT, **options)
        except requests.RequestException:  # treść wyjątku zawiera adres webhooka, więc jej nie pokazujemy
            raise DiscordError("Nie udało się połączyć z Discordem. Sprawdź internet i spróbuj jeszcze raz.") from None
        if response.ok:
            try:
                return response.json()
            except ValueError:
                return {}
        if response.status_code != 429 or attempt == _TRIES - 1:
            break
        try:
            wait = float(response.json().get("retry_after", 1))
        except (ValueError, TypeError, AttributeError):
            wait = 1.0
        if wait > 60:
            break
        sleep(max(wait, 0.5))
    raise DiscordError(_explain(response.status_code))


def check(address: str, http: requests.Session | None = None, sleep: Callable[[float], None] = time.sleep) -> str:
    """Nazwa webhooka. Niczego nie wysyła na kanał."""
    found = _request(http or requests.Session(), sleep, "GET", normalize(address))
    return " ".join(str(found.get("name") or "webhook").split())[:80]


def send(address: str, parts: Sequence[str], done: int = 0, http: requests.Session | None = None,
         sleep: Callable[[float], None] = time.sleep) -> None:
    """Wysyła wiadomości po kolei. done: ile z nich poszło poprzednim razem."""
    http, target = http or requests.Session(), normalize(address)
    for number in range(done, len(parts)):
        try:
            _request(http, sleep, "POST", target, params={"wait": "true"},
                     json={"content": parts[number], "allowed_mentions": {"parse": []}})
        except DiscordError as error:
            note = f" Wysłane wiadomości: {number} z {len(parts)}. Następna próba wyśle tylko resztę." if number else ""
            raise DiscordError(f"{error}{note}", number) from None
