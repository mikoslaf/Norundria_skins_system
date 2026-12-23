"""API zakładki Pisanie: sprawdzanie pisowni i własny słownik. Tekst przychodzi tu tylko do sprawdzenia, po kawałku,
i nigdzie nie zostaje."""

from typing import Annotated

from fastapi import APIRouter, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..app import App
from ..spelling import SpellingError, Unavailable


class Chunks(BaseModel):
    chunks: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(max_length=2000)


class Word(BaseModel):
    word: str = Field(max_length=300)


def add(api: FastAPI, app: App) -> None:
    @api.exception_handler(SpellingError)
    def failure(_, exc):
        return JSONResponse({"error": str(exc)}, status_code=400)

    routes = APIRouter(prefix="/api/writing")
    spelling = app.spelling

    @routes.get("")
    def start():
        """Puste sprawdzenie przygotowuje korektor i zaczyna czytać nazwy z logów, zanim padnie pierwsze słowo."""
        try:
            spelling.check(())
        except Unavailable:
            return {"spelling": False, "words": []}
        return {"spelling": True, "words": spelling.words()}

    @routes.post("/check")
    def check(body: Chunks):
        mistakes, complete = spelling.check(body.chunks)
        return {"mistakes": [[mistake._asdict() for mistake in found] for found in mistakes], "complete": complete}

    @routes.post("/words")
    def word_add(body: Word):
        return {"words": spelling.add(body.word)}

    @routes.post("/words/remove")
    def word_remove(body: Word):
        return {"words": spelling.remove(body.word)}

    api.include_router(routes)
