"""Serwer strony: API i pliki statyczne.

Skinów w repozytorium nie da się tu usunąć ani podmienić. Usunąć można tylko lokalny szkic edytora.
"""

import base64
import binascii
import dataclasses
import io
import time
from pathlib import Path

from fastapi import FastAPI, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import __version__, history, imaging, integrity
from ..app import App, key_status, log_error, reload_from_env
from ..catalog import Skin, repo_owner
from ..config import LINK_STYLES
from ..drafts import Draft, DraftError, Drafts
from ..github_store import GitHubError
from ..naming import github_page
from ..uploader import NO_KEY, NO_NICK, Result, UnusualSize, UploadError
from . import security, thumbnails

APP_ID = "norundria-skins"
STATIC = Path(__file__).parent / "static"
_PROTECTION_AGE = 300


class NotFound(Exception):
    pass


class UrlImport(BaseModel):
    url: str = Field(max_length=2000)
    name: str = Field("", max_length=100)
    folder: str | None = None
    model: str | None = None
    allow_unusual: bool = False


class PixelImport(BaseModel):
    width: int = Field(gt=0, le=1024)
    height: int = Field(gt=0, le=1024)
    data: str
    name: str = Field("", max_length=100)
    folder: str | None = None
    model: str | None = None
    parent: str | None = Field(None, pattern=r"^[0-9a-f]{12}$")


class Preview(BaseModel):
    url: str = Field(max_length=2000)


def create_app(app: App) -> FastAPI:
    settings, catalog, uploader = app.settings, app.catalog, app.uploader
    owner = repo_owner(settings.repo)  # do niego należą skiny sprzed obowiązkowego nicku
    drafts = Drafts(settings.data_dir)
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    protection = {"checked": None, "ok": True}
    thumbs: dict[tuple[str, str], bytes] = {}

    @api.middleware("http")
    async def guard(request: Request, call_next):
        problem = security.check_request(request.method, request.headers, settings.web_port)
        if problem:
            return JSONResponse({"error": problem[1]}, status_code=problem[0])
        response = await call_next(request)
        response.headers.update(security.HEADERS)
        response.headers.setdefault("Cache-Control", "no-cache")
        return response

    def error(status: int, message: str, **extra) -> JSONResponse:
        return JSONResponse({"error": message, **extra}, status_code=status)

    @api.exception_handler(UnusualSize)
    def unusual_size(_, exc):
        return error(409, str(exc), unusual=[exc.width, exc.height])

    @api.exception_handler(UploadError)
    @api.exception_handler(imaging.ImageError)
    @api.exception_handler(DraftError)
    def bad_input(_, exc):
        return error(400, str(exc))

    @api.exception_handler(GitHubError)
    def github_problem(_, exc):
        return error(502, str(exc))

    @api.exception_handler(NotFound)
    def not_found(_, exc):
        return error(404, "Nie ma takiego skina.")

    @api.exception_handler(Exception)
    def unexpected(_, exc):
        log_error(settings, exc)
        return error(500, "Nieoczekiwany błąd. Szczegóły w pliku data/errors.log.")

    # ---------------------------------------------------------------- pomocnicze

    def refresh() -> str:
        """Odświeża listę; przy kłopotach z GitHubem pokazuje to, co już mamy."""
        try:
            catalog.refresh(max_age=60)
        except GitHubError as exc:
            if not catalog.skins(include_hidden=True):
                raise
            return str(exc)
        return ""

    def require(skin_id: str) -> Skin:
        refresh()
        skin = catalog.find(skin_id)
        if skin is None:
            raise NotFound
        return skin

    def payload(skin: Skin) -> dict:
        cheap = settings.link_style == "raw" or skin.commit
        return {
            "id": skin.id, "name": skin.name, "folder": skin.folder, "width": skin.width, "height": skin.height,
            "model": skin.meta.get("model", "unknown"), "created_at": skin.meta.get("created_at", ""),
            "uploaded_by": skin.meta.get("uploaded_by", ""), "uploader": skin.person(owner),
            "group": skin.group(owner), "hidden": skin.hidden,
            "link": uploader.link(skin) if cheap else None,
        }

    def imported(result: Result) -> dict:
        return {
            "id": result.skin.id, "name": result.skin.name, "folder": result.skin.folder, "link": result.link,
            "duplicate": result.duplicate, "warnings": result.warnings, "seconds": round(result.seconds, 1),
        }

    # ---------------------------------------------------------------- strona i stan

    @api.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    api.mount("/static", StaticFiles(directory=STATIC), name="static")

    @api.get("/api/ping")
    def ping():
        return {"app": APP_ID}

    @api.get("/api/status")
    def status():
        if protection["checked"] is None or time.monotonic() - protection["checked"] > _PROTECTION_AGE:
            try:
                protection["ok"] = integrity.is_protected(app.store)
                protection["checked"] = time.monotonic()
            except GitHubError:
                pass
        reload_from_env(app)  # klucz albo nick mogły dojść w czarnym oknie (:klucz, :nick)
        key = key_status(app)
        nick = uploader.settings.uploader_name
        problems = list(settings.warnings)
        if not app.store.can_write:
            problems.append(f"{NO_KEY} Aby dodawać skiny, wpisz :klucz w czarnym oknie programu.")
        elif not nick:
            problems.append(NO_NICK)
        if not protection["ok"]:
            problems.append("Ochrona repozytorium jest wyłączona! Powiadom administratora.")
        if key.startswith("UWAGA"):
            problems.append(f"Klucz: {key}")
        try:
            refresh()
        except GitHubError as exc:
            problems.append(str(exc))
        registry = catalog.registry
        return {
            "version": __version__, "repo": settings.repo, "can_write": app.store.can_write, "key": key, "nick": nick,
            "folder": settings.skin_folder, "link_style": settings.link_style, "problems": problems,
            "damaged": integrity.damaged(app.store, registry),
            "update": dataclasses.asdict(app.update) if app.update else None,
        }

    # ---------------------------------------------------------------- narzędzia

    @api.post("/api/tools/check")
    def check_repository():
        report = integrity.check(app.store, catalog)
        protection.update(ok=report.protected, checked=time.monotonic())
        return dataclasses.asdict(report)

    @api.post("/api/tools/restore")
    def restore_missing():
        if not app.store.can_write:
            raise UploadError(NO_KEY)
        restored, failed = integrity.restore(app.store, catalog)
        return {"restored": restored, "failed": failed}

    @api.post("/api/tools/backup")
    def make_backup():
        target, count = integrity.backup(app.store, settings.data_dir)
        return {"file": str(target), "skins": count}

    @api.post("/api/skins/{skin_id}/hide")
    def hide_skin(skin_id: str):
        if not app.store.can_write:
            raise UploadError(NO_KEY)
        skin = require(skin_id)
        catalog.load_details([skin])
        integrity.hide(app.store, catalog, skin, uploader.settings.uploader_name)
        return {"hidden": True}

    @api.get("/api/history")
    def upload_history():
        return {"rows": history.read_history(settings.data_dir)}

    # ---------------------------------------------------------------- odczyt skinów

    @api.get("/api/folders")
    def folders():
        refresh()
        return {"default": settings.skin_folder, "folders": sorted({settings.skin_folder, *catalog.folders()})}

    @api.get("/api/skins")
    def skin_list(hidden: bool = False):
        warning = refresh()
        found = catalog.skins(include_hidden=hidden)
        catalog.load_details(found)
        found.sort(key=lambda skin: (skin.meta.get("created_at", ""), skin.name), reverse=True)
        return {"skins": [payload(skin) for skin in found], "warning": warning}

    @api.get("/api/skins/{skin_id}")
    def skin_details(skin_id: str):
        skin = require(skin_id)
        catalog.load_details([skin])
        return {**payload(skin), "link": uploader.link(skin), "source": skin.meta.get("source", {}),
                "page": github_page(settings.repo, settings.branch, skin.path)}

    @api.get("/api/skins/{skin_id}/link")
    def skin_link(skin_id: str, style: str = "raw"):
        if style not in LINK_STYLES:
            raise UploadError("Nieznany rodzaj linku.")
        return {"link": uploader.link(require(skin_id), style)}

    @api.get("/api/skins/{skin_id}/texture.png")
    def texture(skin_id: str):
        return Response(catalog.png(require(skin_id)), media_type="image/png")

    @api.get("/api/skins/{skin_id}/thumb.png")
    def thumbnail(skin_id: str):
        skin = require(skin_id)
        catalog.load_details([skin])
        model = skin.meta.get("model", "unknown")
        key = (skin.sha, model)
        if key not in thumbs:
            thumbs[key] = thumbnails.front_view(catalog.png(skin), model)
        return Response(thumbs[key], media_type="image/png")

    @api.get("/api/skins/{skin_id}/pixels")
    def pixels(skin_id: str):
        """Surowe piksele dla edytora. Canvas przeglądarki zgubiłby kolory przezroczystych pikseli."""
        image, _ = imaging.decode(catalog.png(require(skin_id)))
        return {"width": image.width, "height": image.height, "data": base64.b64encode(image.tobytes()).decode()}

    # ---------------------------------------------------------------- dodawanie

    @api.post("/api/preview")
    def preview(body: Preview):
        raw, image_url = imaging.fetch_image(body.url)
        image, source_format = imaging.decode(raw)
        if image_url != body.url:
            uploader.prepare(raw, page_url=body.url, source_url=image_url)  # odrzuci podgląd postaci ze strony
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        return {"width": image.width, "height": image.height, "model": imaging.detect_model(image),
                "format": source_format, "image_url": image_url if image_url != body.url else None,
                "data": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()}

    @api.post("/api/import/url")
    def import_url(body: UrlImport):
        reload_from_env(app)
        return imported(uploader.add_url(body.url, name=body.name, folder=body.folder, model=body.model,
                                         allow_unusual=body.allow_unusual))

    @api.post("/api/import/file")
    def import_file(file: UploadFile, name: str = Form(""), folder: str | None = Form(None),
                    model: str | None = Form(None), allow_unusual: bool = Form(False)):
        reload_from_env(app)
        data = file.file.read(imaging.MAX_DOWNLOAD_BYTES + 1)
        if len(data) > imaging.MAX_DOWNLOAD_BYTES:
            raise UploadError("Plik jest za duży (limit 5 MB).")
        return imported(uploader.add(lambda: data, name=name, folder=folder, model=model,
                                     allow_unusual=allow_unusual, source_name=Path(file.filename or "").name))

    @api.post("/api/import/pixels")
    def import_pixels(body: PixelImport):
        reload_from_env(app)
        if not body.name.strip():
            raise UploadError("Podaj nazwę nowego skina.")
        try:
            raw = base64.b64decode(body.data, validate=True)
        except binascii.Error as exc:
            raise UploadError("Uszkodzone dane obrazka.") from exc
        if len(raw) != body.width * body.height * 4:
            raise UploadError("Niepełne dane obrazka.")
        buffer = io.BytesIO()
        Image.frombytes("RGBA", (body.width, body.height), raw).save(buffer, "PNG")
        return imported(uploader.add(buffer.getvalue, name=body.name, folder=body.folder, model=body.model,
                                     source_type="editor", parent=body.parent, allow_unusual=True))

    # ---------------------------------------------------------------- szkice edytora (tylko na tym komputerze)

    @api.get("/api/drafts")
    def draft_list():
        return {"drafts": [draft.info() for draft in drafts.list()]}

    @api.get("/api/drafts/{draft_id}")
    def draft_get(draft_id: str):
        draft = drafts.load(draft_id)
        if draft is None:
            return error(404, "Brak szkicu.")
        return {**draft.info(), "data": base64.b64encode(draft.pixels).decode()}

    @api.post("/api/drafts/{draft_id}")
    async def draft_save(draft_id: str, request: Request, width: int, height: int, at: int = Query(ge=0),
                         model: str = "classic", name: str = Query("", max_length=100),
                         folder: str = Query("", max_length=100)):
        """Piksele RGBA prosto w treści zapytania (autozapis skina HD ma być szybki), reszta w adresie."""
        pixels = await request.body()
        draft = Draft(draft_id, width, height, pixels, name=name, folder=folder, model=model, at=at)
        return {"saved": await run_in_threadpool(drafts.save, draft)}

    @api.post("/api/drafts/{draft_id}/delete")
    def draft_delete(draft_id: str):
        drafts.delete(draft_id)
        return {"deleted": True}

    return api
