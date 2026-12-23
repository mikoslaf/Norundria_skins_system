"""Opis od AI i wysyłka na Discorda, bez internetu: polecenie, czytanie odpowiedzi, błędy i ponawianie."""

import json

import pytest
import requests

from norundria_skins.sessions import ai, discord
from norundria_skins.sessions.ai import AIError, Material, read_answer
from norundria_skins.sessions.discord import DiscordError
from norundria_skins.sessions.gemini import URL, Gemini

MATERIAL = Material("22.12.2026", ["Baldrik", "Mira"], ["Kapitan Borys"], ["3 punkty dla każdego"],
                    "Baldrik: Witajcie.\nNarracja: Zapada zmrok.", 1200, style="Krótkie zdania.", notes="Podkreśl list.")
ANSWER = {"tytul": "Napad na bramę.", "opis": "Pierwszy akapit.\n\nDrugi.", "nagrody": ["- Mira zgubiła miecz", "brak"]}
WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/" + "tajny-Token_" * 5
FREE = [model for model in ai.MODELS if model.provider == ai.GOOGLE]
HELIUM, FLASH, OLDER, LITE = FREE


class Web:
    """Udawany serwer: oddaje kolejne przygotowane odpowiedzi i zapamiętuje zapytania."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def request(self, method, address, **options):
        self.calls.append((method, address, options))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, body = answer
        response = requests.Response()
        response.status_code = status
        response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
        return response


def reply(data=None, status="completed", **extra) -> tuple[int, dict]:
    text = data if isinstance(data, str) else json.dumps(data or ANSWER)
    return 200, {"status": status, "steps": [{"type": "user_input", "content": [{"type": "text", "text": "pytanie"}]},
                                             {"type": "thought", "content": [{"type": "text", "text": "myśli"}]},
                                             {"type": "model_output", "content": [{"type": "text", "text": text}]}], **extra}


def failure(status, code, message="Powód.") -> tuple[int, dict]:
    return status, {"error": {"code": code, "message": message}}


# ---------------------------------------------------------------- polecenie

def test_command_for_any_chat_with_ai():
    text = ai.for_clipboard(MATERIAL)
    for part in ("Baldrik, Mira", "Kapitan Borys", "3 punkty dla każdego", "Krótkie zdania.", "Podkreśl list.",
                 "około 1200 znaków", "Baldrik: Witajcie.", "Tytuł: ", "Opis:", "Nagrody:", "22.12.2026"):
        assert part in text
    assert text.index("ZAPIS SESJI") < text.index("Baldrik: Witajcie.") < text.index("KONIEC ZAPISU")


@pytest.mark.parametrize("story, room, wanted", [
    (1000, 1800, 300), (2800, 1800, 700), (5000, 1800, 900), (18_000, 1950, 1500),
    (30_000, 1800, 1500), (30_000, 1000, 2500), (90_000, 1500, 3000)])
def test_length_follows_the_session_and_the_room_in_one_message(story, room, wanted):
    assert ai.wanted_length("x" * story, room) == wanted


@pytest.mark.parametrize("text", [
    json.dumps(ANSWER), f"```json\n{json.dumps(ANSWER)}\n```",
    "Tytuł: Napad na bramę\nOpis:\nPierwszy akapit.\n\nDrugi.\nNagrody:\n- Mira zgubiła miecz",
    "**Tytuł:** „Napad na bramę”\r\n\r\n**Opis:** Pierwszy akapit.\r\n\r\nDrugi.\r\n\r\n**Nagrody:**\r\n* Mira zgubiła miecz",
    "## Tytuł: Napad na bramę\n\n## Opis akcji:\nPierwszy akapit.\n\nDrugi.\n\n## Nagrody i straty:\n• Mira zgubiła miecz\n",
])
def test_pasted_answer_in_many_shapes(text):
    found = read_answer(text)
    assert (found.title, found.summary, found.rewards) == ("Napad na bramę", "Pierwszy akapit.\n\nDrugi.",
                                                           ("Mira zgubiła miecz",))


def test_answer_without_headings_is_the_description():
    assert read_answer("Drużyna ruszyła o świcie: w stronę gór.").summary == "Drużyna ruszyła o świcie: w stronę gór."
    assert read_answer("Opis: Sam opis.\nNagrody: brak").rewards == ()
    for empty in ("", "   ", "Tytuł: Sam tytuł"):
        with pytest.raises(AIError, match="nie ma opisu"):
            read_answer(empty)


# ---------------------------------------------------------------- modele i Gemini

def test_model_needs_its_key():
    assert [model.name for model in (HELIUM, FLASH, OLDER, LITE)] == [
        "Gemini Helium", "Gemini 3.8 Flash", "Gemini 3.6 Flash", "Gemini 3.5 Flash-Lite"]
    assert ai.chosen("", []) is None and ai.chosen(HELIUM.id, ["anthropic"]).name == "Claude Opus 5.6"
    assert ai.chosen(LITE.id, ["google", "anthropic"]) == LITE
    assert ai.chosen("model, którego już nie ma", ["google"]) == HELIUM


def asked(web: Web) -> list[str]:
    return [options["json"]["model"] for _, _, options in web.calls]


def test_request_and_answer():
    web, writing = Web(reply()), []
    found = Gemini("klucz", LITE, web).write(MATERIAL, lambda *who: writing.append(who))
    assert (found.title, found.summary, found.rewards, found.model, found.why) == (
        "Napad na bramę", "Pierwszy akapit.\n\nDrugi.", ("Mira zgubiła miecz",), "Gemini 3.5 Flash-Lite", "")
    assert writing == [("Gemini 3.5 Flash-Lite", "")] and asked(web) == ["gemini-3.5-flash-lite"]
    method, address, options = web.calls[0]
    assert (method, address) == ("POST", f"{URL}/interactions") and "klucz" not in address
    assert options["headers"]["x-goog-api-key"] == "klucz" and options["json"]["store"] is False
    assert "Baldrik: Witajcie." in options["json"]["input"] and "kronikarzem" in options["json"]["system_instruction"]
    assert options["json"]["response_format"]["schema"]["required"] == ["tytul", "opis", "nagrody"]


NOT_FREE = failure(429, "too_many_requests", "Quota exceeded, limit: 0 input tokens per minute on Free Tier")
DAILY = (429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Quota.",
                         "details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}})


@pytest.mark.parametrize("answer, why", [
    (failure(503, "service_unavailable"), "był przeciążony"),
    (failure(429, "rate_limit_exceeded"), "był przeciążony"),
    ((500, b"<html>"), "był przeciążony"),
    (requests.ReadTimeout("długo"), "nie odpowiedział"),
    (reply(status="incomplete"), "nie dokończył odpowiedzi"),
    (reply({**ANSWER, "opis": " "}), "nie dokończył odpowiedzi"),
    (reply('{"tytul": "Napad'), "nie dokończył odpowiedzi"),
    ((200, b"<html>"), "nie dokończył odpowiedzi"),
    (DAILY, "miał wykorzystany dzienny limit"),
    (failure(429, "quota_exceeded"), "miał wykorzystany dzienny limit"),
    (NOT_FREE, "nie jest już darmowy"),
    (failure(404, "model_not_found"), "nie jest już dostępny"),
])
def test_next_free_model_writes_instead(answer, why):
    web, writing = Web(answer, reply()), []
    found = Gemini("klucz", FLASH, web, lambda seconds: None).write(MATERIAL, lambda *who: writing.append(who))
    assert (found.title, found.model, found.why) == ("Napad na bramę", "Gemini Helium", f"Gemini 3.8 Flash {why}")
    assert writing == [("Gemini 3.8 Flash", ""), ("Gemini Helium", f"Gemini 3.8 Flash {why}")]


def test_busy_models_are_asked_again_after_a_while():
    busy, waits = failure(503, "service_unavailable"), []
    web = Web(busy, DAILY, busy, NOT_FREE, busy, reply())
    found = Gemini("klucz", HELIUM, web, waits.append).write(MATERIAL)
    assert waits == [5] and (found.model, found.why) == ("Gemini 3.6 Flash", "Gemini Helium był przeciążony")
    assert asked(web) == [model.id for model in (*FREE, HELIUM, OLDER)]  # tylko te, które były przeciążone

    web = Web(busy, busy, busy, busy, reply())
    found = Gemini("klucz", HELIUM, web, waits.append).write(MATERIAL)
    assert (found.model, found.why) == ("Gemini Helium", "")


@pytest.mark.parametrize("answers, message, waited", [
    ([failure(503, "service_unavailable")] * 12, "przeciążone", [5, 20]),
    ([DAILY, failure(503, "x"), DAILY, DAILY, failure(503, "x"), failure(503, "x")], "przeciążone", [5, 20]),
    ([DAILY, NOT_FREE, DAILY, failure(404, "model_not_found")], "Dzisiejszy limit", []),
    ([NOT_FREE] * 4, "nie udostępnia już darmowych modeli", []),
])
def test_no_free_model_can_write(answers, message, waited):
    web, waits = Web(*answers), []
    with pytest.raises(AIError, match=message):
        Gemini("klucz", HELIUM, web, waits.append).write(MATERIAL)
    assert web.answers == [] and waits == waited


def test_silent_models_do_not_take_forever():
    now = [0.0]

    class Slow(Web):
        def request(self, *args, **options):
            now[0] += 100
            return super().request(*args, **options)

    web = Slow(*[requests.ReadTimeout("długo")] * 4)
    with pytest.raises(AIError, match="przeciążone"):
        Gemini("klucz", HELIUM, web, clock=lambda: now[0]).write(MATERIAL)
    assert len(web.calls) == 3


@pytest.mark.parametrize("answer, message", [
    ((400, [{"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "API key not valid.",
                       "details": [{"reason": "API_KEY_INVALID"}]}}]), "nie przyjmuje tego klucza"),
    (failure(401, "authentication"), "nie przyjmuje tego klucza"),
    (failure(402, "payment_required"), "skończyły się środki"),
    (failure(403, "permission_denied"), "nie ma dostępu"),
    (failure(400, "prohibited_content"), "filtr treści"),
    (failure(400, "failed_precondition", "User location is not supported."), "User location is not supported"),
    ((400, b"<html>"), "bez podania powodu"),
    (reply(status="failed", errors=[{"code": "safety", "message": "x"}]), "filtr treści"),
    (requests.ConnectionError("brak sieci"), "Sprawdź internet"),
])
def test_problems_are_explained_in_plain_words(answer, message):
    web = Web(answer)
    with pytest.raises(AIError, match=message):
        Gemini("tajny-klucz", HELIUM, web).write(MATERIAL)
    assert len(web.calls) == 1  # inny model nic tu nie pomoże


def test_key_check():
    web = Web((200, {"models": [{"name": "models/gemini-helium"}]}))
    Gemini("klucz", HELIUM, web).check()
    assert web.calls[0][:2] == ("GET", f"{URL}/models")
    for answer, message in ((failure(401, "authentication"), "nie przyjmuje"), (failure(503, "x"), "przeciążone")):
        with pytest.raises(AIError, match=message):
            Gemini("zły", HELIUM, Web(answer)).check()


# ---------------------------------------------------------------- Discord

def test_only_discord_addresses_are_accepted():
    token = WEBHOOK.rsplit("/", 1)[1]
    for address in (WEBHOOK, f"  {WEBHOOK}/ ", WEBHOOK.replace("discord.com", "discordapp.com"),
                    WEBHOOK.replace("discord.com", "canary.discord.com"), WEBHOOK.replace("/api/", "/api/v10/")):
        assert discord.normalize(address) == WEBHOOK
    for address in ("", "https://example.com/api/webhooks/123456789012345678/" + token, WEBHOOK.replace("https", "http"),
                    "https://discord.com.example.com/api/webhooks/123456789012345678/" + token,
                    "https://discord.com/channels/123456789012345678/123456789012345678"):
        with pytest.raises(DiscordError, match="To nie jest adres webhooka"):
            discord.normalize(address)


def test_sending_keeps_the_order_and_pings_nobody():
    web = Web((200, {"id": "1"}), (429, {"retry_after": 1.5}), (200, {"id": "2"}))
    waits = []
    discord.send(WEBHOOK, ["pierwsza @everyone", "druga"], http=web, sleep=waits.append)
    assert [options["json"]["content"] for _, _, options in web.calls] == ["pierwsza @everyone", "druga", "druga"]
    assert waits == [1.5] and all(options["json"]["allowed_mentions"] == {"parse": []} for _, _, options in web.calls)


def test_broken_sending_says_how_much_went_out_and_hides_the_address():
    web = Web((200, {}), requests.ConnectionError(f"HTTPSConnectionPool: {WEBHOOK}"))
    with pytest.raises(DiscordError, match="1 z 2") as caught:
        discord.send(WEBHOOK, ["a", "b"], http=web)
    assert caught.value.sent == 1 and "tajny" not in str(caught.value) and caught.value.__cause__ is None
    web = Web((200, {}))
    discord.send(WEBHOOK, ["a", "b"], done=1, http=web)
    assert [options["json"]["content"] for _, _, options in web.calls] == ["b"]


@pytest.mark.parametrize("status, message", [(404, "nie zna tego webhooka"), (500, "przeciążony"), (400, "kod 400")])
def test_discord_problems(status, message):
    with pytest.raises(DiscordError, match=message):
        discord.check(WEBHOOK, http=Web((status, {"message": "x"})), sleep=lambda seconds: None)


def test_webhook_check_sends_nothing():
    web = Web((200, {"name": "Raporty  z sesji"}))
    assert discord.check(WEBHOOK, http=web) == "Raporty z sesji" and web.calls[0][0] == "GET"
