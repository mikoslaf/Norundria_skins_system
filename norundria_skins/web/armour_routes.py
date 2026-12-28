"""API zakładki Pancerze: wspólne zestawy pancerzy NPC. Liczby do gry liczy strona (static/js/armour-set.js)."""

from typing import Annotated

from fastapi import APIRouter, FastAPI, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..app import App
from ..armour import ID, MAX_SLOTS, WORD, ArmourError, Builds, Conflict, Missing

Word = Annotated[str, Field(pattern=f"^{WORD}$")]
Label = Annotated[str, Field(max_length=200)]  # serwer i tak skraca
Version = Annotated[int, Field(ge=1, lt=99_999)]


class Piece(BaseModel):
    item: Word
    quality: Word


class Build(BaseModel):
    """id i version mówią, który zestaw i którą jego wersję ktoś zmieniał. Bez id powstaje nowy zestaw."""
    name: str = Field(max_length=200)  # serwer i tak skraca
    labels: list[Label] = Field([], max_length=50)
    slots: dict[Word, Piece] = Field(min_length=1, max_length=MAX_SLOTS)
    id: str = Field("", pattern=f"^({ID})?$")
    version: Version = 1


class Chosen(BaseModel):
    id: str = Field(pattern=f"^{ID}$")
    version: Version


def add(api: FastAPI, app: App) -> None:
    @api.exception_handler(ArmourError)
    def failure(_, exc):
        status = 404 if isinstance(exc, Missing) else 409 if isinstance(exc, Conflict) else 400
        return JSONResponse({"error": str(exc)}, status_code=status)

    routes = APIRouter(prefix="/api/armour")
    builds = Builds(app.uploader)

    @routes.get("")
    def build_list():
        found, warning = builds.all()
        return {"builds": found, "warning": warning}

    @routes.get("/{build_id}")
    def build_versions(build_id: Annotated[str, Path(pattern=f"^{ID}$")]):
        return {"versions": builds.versions(build_id)}

    @routes.post("/save")
    def build_save(body: Build):
        slots = {slot: piece.model_dump() for slot, piece in body.slots.items()}
        return {"build": builds.save(body.name, slots, body.labels, body.id, body.version)}

    @routes.post("/remove")
    def build_remove(body: Chosen):
        builds.remove(body.id, body.version)
        return {"removed": True}

    api.include_router(routes)
