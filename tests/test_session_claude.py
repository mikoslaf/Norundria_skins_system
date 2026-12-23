"""Opis od Claude, bez internetu: prawdziwa biblioteka Anthropic, a zamiast serwera przygotowane odpowiedzi."""

import json
import time

import anthropic
import httpx2
import pytest

from norundria_skins.sessions import ai
from norundria_skins.sessions.ai import AIError, Material
from norundria_skins.sessions.claude import URL, Claude

OPUS, SONNET, HAIKU = (model for model in ai.MODELS if model.provider == ai.ANTHROPIC)
MATERIAL = Material("22.12.2026", ["Baldrik", "Mira"], ["Kapitan Borys"], [], "Baldrik: Witajcie.", 1200)
ANSWER = json.dumps({"tytul": "Napad na bramę", "opis": "Pierwszy akapit.\n\nDrugi.", "nagrody": ["Mira zgubiła miecz"]})


def stream(text=ANSWER, stop="end_turn", model=OPUS.id, broken: dict | None = None) -> httpx2.Response:
    """Odpowiedź przychodząca po kawałku: namysł, tekst w dwóch częściach i powód zakończenia."""
    def block(index: int, start: dict, *deltas: dict) -> list[dict]:
        return [{"type": "content_block_start", "index": index, "content_block": start},
                *({"type": "content_block_delta", "index": index, "delta": delta} for delta in deltas),
                {"type": "content_block_stop", "index": index}]

    half = len(text) // 2
    events = [{"type": "message_start", "message": {
                  "id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": [], "stop_reason": None,
                  "stop_sequence": None, "usage": {"input_tokens": 9, "output_tokens": 1}}},
              *block(0, {"type": "thinking", "thinking": "", "signature": ""},
                     {"type": "signature_delta", "signature": "podpis"})]
    if text:
        events += block(1, {"type": "text", "text": ""}, {"type": "text_delta", "text": text[:half]},
                        {"type": "text_delta", "text": text[half:]})
    events += [broken] if broken else [
        {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 9}},
        {"type": "message_stop"}]
    lines = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=lines.encode())


def refused(status: int, kind: str, message="Powód.", **details) -> httpx2.Response:
    error = {"type": kind, "message": message, **({"details": details} if details else {})}
    return httpx2.Response(status, json={"type": "error", "error": error})


def claude(*answers, model=OPUS) -> tuple[Claude, list[httpx2.Request]]:
    """Klient, który dostanie kolejno te odpowiedzi (ostatnią także przy ponawianiu), i lista jego zapytań."""
    left, asked = list(answers), []

    def server(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        answer = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(server))
    return Claude("tajny-klucz", model, http), asked


@pytest.fixture(autouse=True)
def waits(monkeypatch) -> list[float]:
    """Ponawianie bez czekania."""
    found: list[float] = []
    monkeypatch.setattr(time, "sleep", found.append)
    return found


def test_request_and_answer(monkeypatch):
    # Ustawienia innych programów, które korzystają z Claude na tym komputerze, nic tu nie zmieniają.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://example.com")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "cudzy")
    writer, asked = claude(stream())
    writing = []
    found = writer.write(MATERIAL, lambda *who: writing.append(who))
    assert (found.title, found.summary, found.rewards, found.model, found.why) == (
        "Napad na bramę", "Pierwszy akapit.\n\nDrugi.", ("Mira zgubiła miecz",), "Claude Opus 5.6", "")
    assert writing == [("Claude Opus 5.6", "")]
    request, = asked
    assert str(request.url).startswith(f"{URL}/v1/messages") and "tajny" not in str(request.url)
    assert "tajny-klucz" in str(request.headers.raw) and "cudzy" not in str(request.headers.raw)
    body = json.loads(request.content)
    assert body["model"] == "claude-opus-5-6" and body["output_config"]["effort"] == "medium" and body["stream"]
    assert body["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert "kronikarzem" in body["system"] and "Baldrik: Witajcie." in body["messages"][0]["content"]
    assert not {"temperature", "top_p", "top_k", "thinking"} & set(body)


def test_substitute_for_a_refusal_is_named():
    writer, asked = claude(stream(model="claude-opus-4-8"))
    found = writer.write(MATERIAL)
    assert (found.model, found.why) == ("Claude Opus 4.8", "Claude Opus 5.6 odmówił")
    assert json.loads(asked[0].content)["fallbacks"] == "default" and "server-side-fallback" in asked[0].headers["anthropic-beta"]

    writer, asked = claude(stream(model=HAIKU.id), model=HAIKU)  # Haiku zastępcy nie ma
    assert writer.write(MATERIAL).model == "Claude Haiku 5.5"
    assert "fallbacks" not in json.loads(asked[0].content) and "server-side-fallback" not in asked[0].headers.get("anthropic-beta", "")


@pytest.mark.parametrize("answer, message", [
    (refused(401, "authentication_error"), "nie przyjmuje tego klucza"),
    (refused(402, "billing_error"), "skończyły się środki"),
    (refused(400, "invalid_request_error", "Your credit balance is too low."), "skończyły się środki"),
    (refused(403, "permission_error"), "nie ma dostępu do modeli"),
    (refused(404, "not_found_error"), "nie ma dostępu do tego modelu"),
    (refused(400, "invalid_request_error", "Coś  po angielsku."), r"Coś po angielsku\. \(kod 400\)"),
    (httpx2.Response(401, text="<html>"), "nie przyjmuje tego klucza"),
    (httpx2.Response(418, text="<html>"), "bez podania powodu"),
    (stream("", "refusal"), "Claude odmówił"),
    (stream(ANSWER[:40], "max_tokens"), "nie dokończyło"),
    (stream(ANSWER[:40], "schema_enforcement_failed"), "nie dokończyło"),
    (stream(ANSWER[:40]), "nie dokończyło"),
    (stream("", "end_turn"), "nie dokończyło"),
    (stream(broken={"type": "error", "error": {"type": "overloaded_error", "message": "x"}}), "przeciążony"),
])
def test_problems_are_explained_in_plain_words(answer, message):
    writer, asked = claude(answer)
    with pytest.raises(AIError, match=message) as caught:
        writer.write(MATERIAL)
    assert len(asked) == 1 and "tajny" not in str(caught.value)  # płatnego zapytania nie ma po co powtarzać


@pytest.mark.parametrize("answer, message", [
    (refused(529, "overloaded_error"), "przeciążony"),
    (httpx2.Response(502, text="<html>"), "przeciążony"),
    (refused(429, "rate_limit_error"), "za dużo zapytań"),
    (refused(429, "rate_limit_error", error_code="enforced_spend_limit_reached"), "miesięcznego limitu wydatków"),
    (httpx2.ConnectError("brak sieci"), "Sprawdź internet"),
    (httpx2.ReadTimeout("długo"), "nie odpowiada"),
])
def test_passing_trouble_is_waited_out(answer, message, waits):
    writer, asked = claude(answer, stream())
    assert writer.write(MATERIAL).title == "Napad na bramę" and len(asked) == 2 and len(waits) == 1
    writer, asked = claude(answer)
    with pytest.raises(AIError, match=message):
        writer.write(MATERIAL)
    assert len(asked) == 5


def test_key_check():
    model = {"type": "model", "id": SONNET.id, "display_name": "Claude Sonnet 5.6", "created_at": "2026-12-01T00:00:00Z"}
    writer, asked = claude(httpx2.Response(200, json={"data": [model], "has_more": True, "first_id": SONNET.id,
                                                      "last_id": SONNET.id}))
    writer.check()
    assert [(request.method, str(request.url)) for request in asked] == [("GET", f"{URL}/v1/models?limit=1")]
    with pytest.raises(AIError, match="nie przyjmuje"):
        claude(refused(401, "authentication_error"))[0].check()
