"""Opis od AI i wysyłka na Discorda, bez internetu: polecenie, czytanie odpowiedzi, błędy i ponawianie."""

import json

import pytest
import requests

from norundria_skins.sessions import ai, discord
from norundria_skins.sessions.ai import AIError, Gemini, Material, read_answer
from norundria_skins.sessions.discord import DiscordError

MATERIAL = Material("22.12.2026", ["Baldrik", "Mira"], ["Kapitan Borys"], ["3 punkty dla każdego"],
                    "Baldrik: Witajcie.\nNarracja: Zapada zmrok.", 1200, style="Krótkie zdania.", notes="Podkreśl list.")
ANSWER = {"tytul": "Napad na bramę.", "opis": "Pierwszy akapit.\n\nDrugi.", "nagrody": ["- Mira zgubiła miecz", "brak"]}
WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/" + "tajny-Token_" * 5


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
    (1000, 1800, 700), (18_000, 1950, 1500), (30_000, 1800, 1500), (30_000, 1000, 2500), (90_000, 1500, 3000)])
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


# ---------------------------------------------------------------- Gemini

def test_request_and_answer():
    web = Web(reply())
    found = Gemini("klucz", web).write(MATERIAL)
    assert (found.title, found.summary, found.rewards, found.model) == (
        "Napad na bramę", "Pierwszy akapit.\n\nDrugi.", ("Mira zgubiła miecz",), ai.MODEL)
    method, address, options = web.calls[0]
    assert (method, address) == ("POST", f"{ai.URL}/interactions") and "klucz" not in address
    assert options["headers"]["x-goog-api-key"] == "klucz" and options["json"]["store"] is False
    assert "Baldrik: Witajcie." in options["json"]["input"] and "kronikarzem" in options["json"]["system_instruction"]
    assert options["json"]["response_format"]["schema"]["required"] == ["tytul", "opis", "nagrody"]


def test_busy_server_and_minute_limit_are_waited_out():
    waits = []
    web = Web(failure(503, "service_unavailable"), failure(429, "rate_limit_exceeded"), reply())
    assert Gemini("klucz", web, waits.append).write(MATERIAL).title and waits == [3, 10]

    web = Web(*[failure(503, "service_unavailable")] * 4)
    with pytest.raises(AIError, match="przeciążony"):
        Gemini("klucz", web, waits.append).write(MATERIAL)
    assert len(web.calls) == 4


@pytest.mark.parametrize("answer, message", [
    ((400, [{"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "API key not valid.",
                       "details": [{"reason": "API_KEY_INVALID"}]}}]), "nie przyjmuje tego klucza"),
    (failure(401, "authentication"), "nie przyjmuje tego klucza"),
    (failure(429, "quota_exceeded"), "Dzisiejszy limit"),
    ((429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Quota.",
                      "details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}}), "Dzisiejszy limit"),
    (failure(402, "payment_required"), "skończyły się środki"),
    (failure(403, "permission_denied"), "nie ma dostępu"),
    (failure(400, "prohibited_content"), "filtr treści"),
    (failure(400, "failed_precondition", "User location is not supported."), "User location is not supported"),
    ((400, b"<html>"), "bez podania powodu"),
    ((200, b"<html>"), "nie rozumie"),
    (reply(status="incomplete"), "nie dokończyło"),
    (reply(status="failed", errors=[{"code": "safety", "message": "x"}]), "filtr treści"),
    ((200, {"status": "completed", "steps": []}), "nie dokończyło"),
    (requests.ConnectionError("brak sieci"), "Sprawdź internet"),
    (requests.ReadTimeout("długo"), "nie odpowiedziało"),
])
def test_problems_are_explained_in_plain_words(answer, message):
    web = Web(answer)
    with pytest.raises(AIError, match=message):
        Gemini("tajny-klucz", web, lambda seconds: None).write(MATERIAL)
    assert len(web.calls) == 1  # te błędy nie miną same, więc nie ma czego ponawiać


def test_model_that_google_withdrew_is_replaced():
    web = Web(failure(404, "model_not_found"), reply())
    assert Gemini("klucz", web).write(MATERIAL).model == ai.FALLBACK
    assert [options["json"]["model"] for _, _, options in web.calls] == [ai.MODEL, ai.FALLBACK]


def test_key_check():
    web = Web((200, {"displayName": "Gemini 3.8 Flash"}))
    assert Gemini("klucz", web).check() == "Gemini 3.8 Flash"
    assert web.calls[0][:2] == ("GET", f"{ai.URL}/models/{ai.MODEL}")
    with pytest.raises(AIError, match="nie przyjmuje"):
        Gemini("zły", Web(failure(401, "authentication"))).check()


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
