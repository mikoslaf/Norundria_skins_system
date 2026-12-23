"""Opis od Claude, czyli AI od Anthropic, przez oficjalną bibliotekę tej firmy.

Każdy opis kosztuje, więc pisze tylko ten model, który ktoś wybrał. Jest jeden wyjątek: gdy wybrany model odmówi (filtr
bezpieczeństwa potrafi się pomylić przy scenach walki), Anthropic samo daje to zapytanie zalecanemu przez siebie
zastępcy, a przy opisie zostaje informacja, który model go napisał.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace

from .ai import SCHEMA, SYSTEM, AIError, Description, Material, Model, read_json

URL = "https://api.anthropic.com"
_TOKENS = 16_000  # najdłuższa odpowiedź razem z namysłem; sam opis ma ok. 1500
_SILENCE = 120  # sekund bez żadnego znaku od serwera; w trakcie namysłu znaki przychodzą co chwilę
_RETRIES = 4  # biblioteka sama ponawia, gdy serwer jest przeciążony
_SUBSTITUTE = "server-side-fallback-2026-07-01"

_BUSY = "Serwer Anthropic jest teraz przeciążony. Spróbuj za kilka minut albo wybierz inny model w ustawieniach."
_UNFINISHED = "AI nie dokończyło odpowiedzi. Spróbuj jeszcze raz."
_REFUSAL = ("Claude odmówił opisania tej sesji: filtr treści Anthropic. Wybierz inny model w ustawieniach albo napisz "
            "opis samodzielnie.")
_SPENT = "Konto Anthropic doszło do miesięcznego limitu wydatków. Zmienisz go w Claude Console."
_EXPLAINED = {
    "authentication_error": "Anthropic nie przyjmuje tego klucza. Sprawdź, czy jest skopiowany w całości i czy nie "
                            "wygasł.",
    "billing_error": "Na koncie Anthropic skończyły się środki. Doładuj je w Claude Console albo wybierz "
                     "w ustawieniach darmowy model Google.",
    "permission_error": "Ten klucz nie ma dostępu do modeli Claude. Utwórz nowy w Claude Console.",
    "not_found_error": "To konto Anthropic nie ma dostępu do tego modelu. Wybierz inny w ustawieniach.",
    "request_too_large": "Zapis tej sesji jest za długi dla tego modelu. Podziel sesję albo wybierz inny model.",
    "rate_limit_error": "Konto Anthropic wysłało za dużo zapytań naraz. Spróbuj za kilka minut.",
    "overloaded_error": _BUSY, "api_error": _BUSY, "timeout_error": _BUSY,
}
_BY_STATUS = {401: "authentication_error", 402: "billing_error", 403: "permission_error", 404: "not_found_error",
              413: "request_too_large", 429: "rate_limit_error"}


def _name(model: str) -> str:
    """Nazwa zastępcy, którego nie ma na liście: „claude-opus-4-8” → „Claude Opus 4.8”."""
    family, *version = model.removeprefix("claude-").split("-")
    return " ".join(("Claude", family.title(), ".".join(part for part in version if len(part) < 3)))


class Claude:
    def __init__(self, key: str, model: Model, http=None):
        import anthropic  # ładuje się kilka sekund, więc dopiero wtedy, gdy ktoś naprawdę używa Claude

        self._api = anthropic
        self._model = model
        self._client = anthropic.Anthropic(api_key=key, base_url=URL, max_retries=_RETRIES, http_client=http,
                                           timeout=anthropic.Timeout(_SILENCE, connect=10))

    @contextmanager
    def _explained(self) -> Iterator[None]:
        """Błędy biblioteki jako komunikaty dla użytkownika. Błąd w trakcie odpowiedzi ma kod 200, więc najpierw
        liczy się jego rodzaj."""
        api = self._api
        try:
            yield
        except api.APITimeoutError:
            raise AIError("Claude nie odpowiada. Spróbuj za kilka minut.") from None
        except api.APIConnectionError:
            raise AIError("Nie udało się połączyć z Anthropic. Sprawdź internet i spróbuj jeszcze raz.") from None
        except api.APIStatusError as error:
            if error.error_code == "enforced_spend_limit_reached":
                raise AIError(_SPENT) from None
            kind = error.type or _BY_STATUS.get(error.status_code) or ("api_error" if error.status_code >= 500 else "")
            reason = " ".join(str(error.api_message or "bez podania powodu").split())[:300]
            if "credit balance" in reason:  # puste konto bywa też zwykłym błędem zapytania
                kind = "billing_error"
            raise AIError(_EXPLAINED.get(kind) or f"Anthropic odrzuciło zapytanie: {reason} "
                                                  f"(kod {error.status_code}).") from None

    def check(self) -> None:
        """Czy Anthropic przyjmuje klucz. Nic nie kosztuje."""
        with self._explained():
            self._client.models.list(limit=1)

    def write(self, data: Material, now: Callable[[str, str], None] = lambda model, why: None) -> Description:
        """now(model, dlaczego nie ten wybrany) mówi, kto właśnie pisze."""
        now(self._model.name, "")
        # Haiku nie ma zastępcy.
        substitute = {} if "haiku" in self._model.id else {"betas": [_SUBSTITUTE], "fallbacks": "default"}
        with self._explained(), self._client.beta.messages.stream(
                model=self._model.id, max_tokens=_TOKENS, system=SYSTEM,
                messages=[{"role": "user", "content": data.text()}],
                output_config={"effort": "medium",
                               "format": {"type": "json_schema", "schema": {**SCHEMA, "additionalProperties": False}}},
                **substitute) as stream:
            message = stream.get_final_message()
        if message.stop_reason == "refusal":
            raise AIError(_REFUSAL)
        text = next((block.text for block in reversed(message.content) if block.type == "text"), "")
        try:
            if message.stop_reason != "end_turn":
                raise ValueError(message.stop_reason)
            found = read_json(text)
        except ValueError:
            raise AIError(_UNFINISHED) from None
        if message.model.startswith(self._model.id):
            return replace(found, model=self._model.name)
        return replace(found, model=_name(message.model), why=f"{self._model.name} odmówił")
