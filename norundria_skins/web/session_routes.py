"""API zakładki Sesje: jedna sesja, jej raport i ustawienia. Cała logika jest w sessions.service.

Trasy działają tylko tam, gdzie zakładka jest włączona, i jak reszta API wymagają klucza i nicku.
Klucze AI i adres webhooka przychodzą tu tylko przy zapisywaniu ustawień i nigdy nie wracają na stronę.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..app import App, sessions_on
from ..sessions.ai import AIError
from ..sessions.discord import DiscordError
from ..sessions.service import Busy, Missing, SessionError

Side = Literal["player", "npc"]


class ReportChange(BaseModel):
    """Autozapis: pola, których nie ma w zapytaniu, zostają bez zmian."""
    title: str | None = Field(None, max_length=200)
    summary: str | None = Field(None, max_length=20_000)
    notes: str | None = Field(None, max_length=2000)
    rewards: str | None = Field(None, max_length=10_000)
    automatic_rewards: bool = False
    suggested: list[str] | None = Field(None, max_length=50)


class PersonChange(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    name: str | None = Field(None, max_length=100)
    side: Side | None = None
    hidden: bool | None = None


class NewPerson(BaseModel):
    name: str = Field(max_length=100)
    side: Side


class Hide(BaseModel):
    hidden: bool


class Cut(BaseModel):
    at: datetime
    keep: Literal["after", "before"]


class Join(BaseModel):
    other: str = Field(pattern=r"^\d{8}-\d{6}$")


class Answer(BaseModel):
    text: str = Field(max_length=50_000)


class SettingsChange(BaseModel):
    keys: dict[Literal["google", "anthropic"], Annotated[str, Field(max_length=300)]] | None = None
    model: str | None = Field(None, max_length=60)
    webhook: str | None = Field(None, max_length=300)
    notify: bool | None = None
    auto: bool | None = None
    style: str | None = Field(None, max_length=1000)
    nicks: str | None = Field(None, max_length=400)


def add(api: FastAPI, app: App) -> None:
    def failure(status: int):
        return lambda _, exc: JSONResponse({"error": str(exc)}, status_code=status)

    for error, status in ((Missing, 404), (Busy, 409), (SessionError, 400), (AIError, 400), (DiscordError, 400)):
        api.add_exception_handler(error, failure(status))

    def enabled() -> None:
        if not sessions_on(app):
            raise Missing("Zakładka Sesje jest wyłączona.")

    routes = APIRouter(prefix="/api/sessions", dependencies=[Depends(enabled)])
    sessions = app.sessions

    @routes.get("")
    def overview(everything: bool = False, limit: int = 10):
        return sessions.overview(everything, max(1, min(limit, 500)))

    @routes.get("/settings")
    def settings():
        return sessions.settings()

    @routes.post("/settings")
    def settings_save(body: SettingsChange):
        """Nowy klucz i nowy webhook najpierw sprawdzamy, dopiero potem zapisujemy."""
        return sessions.change_settings(**body.model_dump())

    @routes.get("/job")
    def job():
        return {"job": sessions.job()}

    @routes.get("/{session}")
    def detail(session: str):
        return sessions.detail(session)

    @routes.post("/{session}")
    def change(session: str, body: ReportChange):
        return sessions.change(session, **body.model_dump())

    @routes.post("/{session}/person")
    def person(session: str, body: PersonChange):
        return sessions.change_person(session, body.key, body.name, body.side, body.hidden)

    @routes.post("/{session}/person/add")
    def person_add(session: str, body: NewPerson):
        return sessions.add_person(session, body.name, body.side)

    @routes.post("/{session}/hide")
    def hide(session: str, body: Hide):
        sessions.hide(session, body.hidden)
        return {"hidden": body.hidden}

    @routes.post("/{session}/cut")
    def cut(session: str, body: Cut):
        return {"id": sessions.cut(session, body.at.replace(tzinfo=None), body.keep)}

    @routes.post("/{session}/join")
    def join(session: str, body: Join):
        return {"id": sessions.join(session, body.other)}

    @routes.get("/{session}/prompt")
    def prompt(session: str):
        return {"text": sessions.prompt(session)}

    @routes.post("/{session}/answer")
    def answer(session: str, body: Answer):
        return sessions.answer(session, body.text)

    @routes.post("/{session}/write")
    def write(session: str):
        return {"job": sessions.write(session)}

    @routes.post("/{session}/restore")
    def restore(session: str):
        return sessions.restore(session)

    @routes.post("/{session}/copied")
    def copied(session: str):
        return sessions.copied(session)

    @routes.post("/{session}/send")
    def send(session: str):
        return sessions.send(session)

    api.include_router(routes)
