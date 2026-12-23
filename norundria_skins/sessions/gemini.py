"""Opis od Gemini, czyli AI od Google. Pyta tylko modele z darmowym limitem, bo tylko takie są na liście w module ai.

Darmowe serwery bywają przeciążone, a każdy model ma osobny dzienny limit. Dlatego gdy wybrany model nie może pisać,
program pyta następny darmowy, a przy opisie zostaje informacja, który go napisał i dlaczego.
"""

import json
import re
import time
from collections.abc import Callable
from dataclasses import replace

import requests

from .ai import GOOGLE, MODELS, SCHEMA, SYSTEM, AIError, Description, Material, Model, read_json

URL = "https://generativelanguage.googleapis.com/v1beta"
_REVISION = "2026-05-20"  # wersja układu zapytań i odpowiedzi, dla której napisano ten moduł
_TIMEOUT = (10, 100)
_PAUSES = (0, 5, 20)  # sekundy przed każdą rundą: w następnych pytamy modele, które były przeciążone
_PATIENCE = 200  # po tylu sekundach nie zaczyna się już nowa próba

_REFUSED = frozenset(("safety", "prohibited_content", "spii", "blocklist", "content_blocked", "recitation",
                      "language"))
_REFUSAL = ("AI odmówiło opisania tej sesji: filtr treści Google. Użyj „Kopiuj polecenie” i wklej je w innym czacie "
            "z AI albo napisz opis samodzielnie.")
_BAD_KEY = ("Google nie przyjmuje tego klucza. Sprawdź, czy jest skopiowany w całości. Zupełnie nowy klucz może "
            "zacząć działać dopiero po minucie.")
_NO_ACCESS = "Ten klucz nie ma dostępu do Gemini. Utwórz nowy klucz w Google AI Studio."
_NO_MONEY = "Na koncie Google skończyły się środki na Gemini. Doładuj je albo użyj „Kopiuj polecenie”."
_BUSY = "Darmowe modele Google są teraz przeciążone. Spróbuj za kilka minut albo użyj „Kopiuj polecenie”."
_DAILY = ("Dzisiejszy limit darmowych modeli Google jest wykorzystany. Odnowi się rano, około 9:00. Do tego czasu "
          "możesz użyć „Kopiuj polecenie”.")
_NONE_LEFT = ("Google nie udostępnia już darmowych modeli, które zna ta wersja programu. Sprawdź, czy jest nowsza, "
              "albo użyj „Kopiuj polecenie”.")

# Dlaczego model nie napisał opisu. Tylko przeciążony warto zapytać jeszcze raz, zamiast pozostałych pytamy inne.
_WHY = {"busy": "był przeciążony", "slow": "nie odpowiedział", "cut": "nie dokończył odpowiedzi",
        "daily": "miał wykorzystany dzienny limit", "paid": "nie jest już darmowy", "gone": "nie jest już dostępny"}


class _Failure(Exception):
    """Model nie napisał opisu: kind to klucz _WHY. Bez kind inny model nic nie da, a message mówi dlaczego."""

    def __init__(self, kind: str = "", message: str = ""):
        super().__init__(kind or message)
        self.kind, self.message = kind, message


def _failure(response: requests.Response) -> _Failure:
    """Błąd przychodzi jako obiekt albo lista z jednym obiektem, a jego nazwa w polu code albo status."""
    status = response.status_code
    try:
        body = response.json()
    except ValueError:
        body = {}
    error = body[0] if isinstance(body, list) and body else body
    error = error.get("error", {}) if isinstance(error, dict) else {}
    error = error if isinstance(error, dict) else {"message": str(error)}
    code = str((error.get("code") if isinstance(error.get("code"), str) else error.get("status")) or "").lower()
    text = json.dumps(body)
    if code in _REFUSED:
        return _Failure(message=_REFUSAL)
    if status == 401 or "API_KEY_INVALID" in text:
        return _Failure(message=_BAD_KEY)
    if status == 402:
        return _Failure(message=_NO_MONEY)
    if status == 403:
        return _Failure(message=_NO_ACCESS)
    if status == 404:
        return _Failure("gone")
    if status == 429:
        if re.search(r"\blimit: 0\b", text):  # darmowy limit równy zero: model jest tylko dla płacących
            return _Failure("paid")
        return _Failure("daily" if code == "quota_exceeded" or "PerDay" in text else "busy")
    if status == 408 or status >= 500:
        return _Failure("busy")
    reason = " ".join(str(error.get("message") or code or "bez podania powodu").split())[:300]
    return _Failure(message=f"Google odrzuciło zapytanie: {reason} (kod {status}).")


class Gemini:
    def __init__(self, key: str, model: Model, http: requests.Session | None = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic):
        self._headers = {"x-goog-api-key": key, "Api-Revision": _REVISION}
        self._model = model
        self._http = http or requests.Session()
        self._sleep = sleep
        self._clock = clock

    def _call(self, method: str, path: str, **options) -> dict:
        try:
            response = self._http.request(method, f"{URL}/{path}", headers=self._headers, timeout=_TIMEOUT, **options)
        except requests.ReadTimeout:
            raise _Failure("slow") from None
        except requests.RequestException:
            raise AIError("Nie udało się połączyć z Google. Sprawdź internet i spróbuj jeszcze raz.") from None
        if not response.ok:
            raise _failure(response)
        try:
            return response.json()
        except ValueError:
            raise _Failure("cut") from None

    def check(self) -> None:
        """Czy Google przyjmuje klucz. Nie zużywa limitu."""
        try:
            self._call("GET", "models", params={"pageSize": 1})
        except _Failure as failure:
            raise AIError(failure.message or _BUSY) from None

    def write(self, data: Material, now: Callable[[str, str], None] = lambda model, why: None) -> Description:
        """Opis od wybranego modelu, a gdy ten nie może pisać, od następnego darmowego. now(model, dlaczego nie ten
        wybrany) mówi, kto właśnie pisze."""
        models = [self._model, *(one for one in MODELS if one.provider == GOOGLE and one != self._model)]
        trouble: dict[Model, str] = {}
        deadline = self._clock() + _PATIENCE
        for pause in _PAUSES:
            waiting = [model for model in models if trouble.get(model, "busy") == "busy"]
            if not waiting or self._clock() > deadline:
                break
            if pause:
                self._sleep(pause)
            for model in waiting:
                if self._clock() > deadline:
                    break
                why = "" if model == self._model else f"{self._model.name} {_WHY[trouble[self._model]]}"
                now(model.name, why)
                try:
                    return replace(self._ask(model, data), model=model.name, why=why)
                except _Failure as failure:
                    if not failure.kind:
                        raise AIError(failure.message) from None
                    trouble[model] = failure.kind
        kinds = set(trouble.values()) - {"paid", "gone"}
        raise AIError(_NONE_LEFT if not kinds else _DAILY if kinds == {"daily"} else _BUSY)

    def _ask(self, model: Model, data: Material) -> Description:
        answer = self._call("POST", "interactions", json={
            "model": model.id,
            "system_instruction": SYSTEM,
            "input": data.text(),
            "response_format": {"type": "text", "mime_type": "application/json", "schema": SCHEMA},
            "generation_config": {"thinking_level": "medium"},
            "store": False,  # nic nie zostaje w historii konta Google
        })
        if {str(error.get("code", "")).lower() for error in answer.get("errors") or ()} & _REFUSED:
            raise _Failure(message=_REFUSAL)
        text = "".join(part.get("text", "") for step in answer.get("steps") or () if step.get("type") == "model_output"
                       for part in step.get("content") or () if part.get("type") == "text")
        try:
            if answer.get("status") != "completed":
                raise ValueError(answer.get("status"))
            return read_json(text)
        except ValueError:
            raise _Failure("cut") from None
