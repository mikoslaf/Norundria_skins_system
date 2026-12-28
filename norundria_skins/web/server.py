"""Serwer strony: API i pliki statyczne.

Bez klucza dostępu i nicku działa tylko ekran powitalny (wpisanie klucza i nicku) i szkice edytora:
reszta API odpowiada 403 z powodem w polu „locked”. Klucz nigdy nie wraca do przeglądarki.
Skinów w repozytorium nie da się tu usunąć ani podmienić. Usunąć można tylko lokalny szkic edytora.
"""

import base64
import binascii
import dataclasses
import io
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import __version__, account, factions, history, imaging, integrity, mobs, updates, wizard
from ..app import (LOCKS, App, forget_account, key_status, lock_reason, log_error, reload_account, save_account,
                   sessions_on)
from ..catalog import Skin, repo_owner
from ..config import LINK_STYLES
from ..drafts import Draft, DraftError, Drafts
from ..github_store import GitHubError
from ..naming import github_page
from ..uploader import NO_KEY, Result, UnusualSize, UploadError, own_entity
from . import armour_routes, migration, repair, security, session_routes, thumbnails, writing_routes

APP_ID = "norundria-skins"
STATIC = Path(__file__).parent / "static"
_PROTECTION_AGE = 300
# Działają też bez klucza. Zamknąć program można także z ekranu powitalnego.
OPEN_PATHS = ("/api/ping", "/api/status", "/api/account", "/api/drafts", "/api/quit")
MIGRATION_RUNNING = "Trwa migracja NPC. Zaktualizujesz program, gdy się skończy."
REPAIR_RUNNING = "Trwa naprawa klonów. Zaktualizujesz program, gdy się skończy."
UPDATE_RUNNING = "Trwa aktualizacja programu. Poczekaj chwilę, aż się skończy."
CLONES_BUSY = {"migration": "Trwa migracja NPC. Klony naprawisz, gdy się skończy.",
               "repair": "Trwa naprawa klonów. Poczekaj chwilę, aż się skończy."}
QUIT_BUSY = {"migration": "Trwa migracja NPC. Zamkniesz program, gdy się skończy.",
             "repair": "Trwa naprawa klonów. Zamkniesz program, gdy się skończy.",
             "update": "Trwa aktualizacja programu. Program sam uruchomi się ponownie."}
QUITTING = "Program się zamyka."
QUIT_DELAY = 1.0  # sekundy: najpierw odpowiedź dla strony i ostatni zapis szkicu z edytora


def is_gated(path: str) -> bool:
    """Czy zapytanie wymaga klucza i nicku: całe API poza ekranem powitalnym i szkicami edytora
    (autozapis szkicu ma działać zawsze, nawet gdy klucz właśnie przestał działać)."""
    return path.startswith("/api/") and not any(path == open_path or path.startswith(open_path + "/")
                                                for open_path in OPEN_PATHS)


class NotFound(Exception):
    pass


# Model moba: brak pola (None) to „rozpoznaj sam”, „player” (albo pusty napis) to skin gracza,
# a identyfikator z CustomNPC (np. „minecraft:pig”) to skin moba. Pusty napis gubi formularz z plikiem.
ENTITY = Field(None, max_length=130)
PLAYER = "player"


def chosen_entity(value: str | None) -> str | None:
    return "" if value == PLAYER else value


class UrlImport(BaseModel):
    url: str = Field(max_length=2000)
    name: str = Field("", max_length=100)
    folder: str | None = None
    model: str | None = None
    entity: str | None = ENTITY
    allow_unusual: bool = False


class PixelImport(BaseModel):
    width: int = Field(gt=0, le=1024)
    height: int = Field(gt=0, le=1024)
    data: str
    name: str = Field("", max_length=100)
    folder: str | None = None
    model: str | None = None
    entity: str | None = ENTITY
    parent: str | None = Field(None, pattern=r"^[0-9a-f]{12}$")


class Preview(BaseModel):
    url: str = Field(max_length=2000)


class MigrateFolder(BaseModel):
    folder: str = Field("", max_length=2000)


class MigrateApply(BaseModel):
    id: str = Field(max_length=40)
    include_unusual: bool = False


class MigrateOpen(BaseModel):
    what: Literal["backup", "report", "folder"]


class ClonesOpen(BaseModel):
    what: Literal["backup", "folder"]


class UpdateInstall(BaseModel):
    version: str = Field(max_length=40)


class FactionColour(BaseModel):
    name: str = Field(min_length=1, max_length=200)  # serwer i tak skraca do factions.MAX_NAME
    hex: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")


class FactionList(BaseModel):
    colours: list[FactionColour] = Field(max_length=factions.MAX_COLOURS)


class AccountForm(BaseModel):
    token: str = Field("", max_length=500)  # pusty: zostaje zapisany klucz (dopisanie brakującego nicku)
    nick: str = Field("", max_length=200)
    shortcuts: bool = False


def create_app(app: App) -> FastAPI:
    settings, catalog, uploader = app.settings, app.catalog, app.uploader
    owner = repo_owner(settings.repo)  # do niego należą skiny sprzed obowiązkowego nicku
    drafts = Drafts(settings.data_dir)
    faction_colours = factions.FactionColours(settings.data_dir)
    migrations = migration.Migrations(uploader, settings.data_dir, lambda exc: log_error(app.settings, exc))
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    api.state.migrations = migrations  # testy zaglądają do trwającej migracji
    quitting = threading.Event()  # przycisk „Zamknij program”: nic nowego już nie rusza
    repairs = repair.Repairs(migrations.recent, busy=lambda: (QUITTING if quitting.is_set()
                                                              else CLONES_BUSY["migration"] if migrations.running
                                                              else UPDATE_RUNNING if updater.running else ""))
    api.state.repairs = repairs
    updater = updates.Updater(app, busy=lambda: (QUITTING if quitting.is_set()
                                                 else MIGRATION_RUNNING if migrations.running
                                                 else REPAIR_RUNNING if repairs.running else ""),
                              on_error=lambda exc: log_error(app.settings, exc))
    api.state.updater = updater
    protection = {"checked": None, "ok": True}
    thumbs: dict[tuple[str, str, str], bytes] = {}

    def current_lock() -> str:
        reload_account(app)  # klucz albo nick mogły się zmienić w innym oknie programu (konsola)
        return lock_reason(app)

    @api.middleware("http")
    async def guard(request: Request, call_next):
        problem = security.check_request(request.method, request.headers, settings.web_port)
        if problem:
            return JSONResponse({"error": problem[1]}, status_code=problem[0])
        locked = await run_in_threadpool(current_lock) if is_gated(request.url.path) else ""
        if locked:
            response = JSONResponse({"error": LOCKS[locked], "locked": locked}, status_code=403)
        else:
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
    @api.exception_handler(factions.FactionError)
    def bad_input(_, exc):
        return error(400, str(exc))

    @api.exception_handler(migration.Conflict)
    @api.exception_handler(updates.Conflict)
    def conflict(_, exc):
        return error(409, str(exc))

    @api.exception_handler(GitHubError)
    def github_problem(_, exc):
        if exc.status == 401:  # klucz odrzucony (wygasł albo cofnięty): strona od razu poprosi o nowy
            return error(403, LOCKS["rejected"], locked="rejected")
        return error(502, str(exc))

    @api.exception_handler(NotFound)
    def not_found(_, exc):
        return error(404, "Nie ma takiego skina.")

    @api.exception_handler(Exception)
    def unexpected(_, exc):
        log_error(app.settings, exc)  # aktualny klucz: mógł dojść już po starcie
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
            "model": skin.meta.get("model", "unknown"), "entity": skin.entity, "guessed": skin.guessed,
            "created_at": skin.meta.get("created_at", ""),
            "uploaded_by": skin.meta.get("uploaded_by", ""), "uploader": skin.person(owner),
            "group": skin.group(owner), "hidden": skin.hidden,
            "link": uploader.link(skin) if cheap else None,
        }

    def imported(result: Result) -> dict:
        return {
            "id": result.skin.id, "name": result.skin.name, "folder": result.skin.folder, "link": result.link,
            "duplicate": result.duplicate, "warnings": result.warnings, "seconds": round(result.seconds, 1),
            "entity": result.entity, "detected": result.detected,
        }

    def make_shortcuts() -> str:
        """Skróty na pulpicie. Zwraca pusty napis albo opis problemu."""
        if sys.platform != "win32":
            return "Skróty na pulpicie są tylko w Windows."
        try:
            wizard.create_shortcuts(settings.base_dir)
        except (OSError, subprocess.SubprocessError) as exc:
            return f"Nie udało się utworzyć skrótów na pulpicie: {exc}"
        return ""

    # ---------------------------------------------------------------- strona i stan

    @api.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    api.mount("/static", StaticFiles(directory=STATIC), name="static")

    @api.get("/api/ping")
    def ping():
        return {"app": APP_ID, "version": __version__, "locked": current_lock()}

    @api.get("/api/status")
    def status():
        locked = current_lock()
        nick = uploader.settings.uploader_name
        problems = list(settings.warnings)
        update = dataclasses.asdict(app.update) if app.update else None
        shortcuts = wizard.desktop_shortcuts_missing()
        storage = account.storage_note()
        if locked:  # ekran powitalny: bez skinów i bez zapytań do GitHuba
            return {"version": __version__, "repo": settings.repo, "locked": locked, "message": LOCKS[locked],
                    "can_write": False, "nick": nick, "problems": problems, "update": update,
                    "offer_shortcuts": shortcuts, "storage": storage, "can_quit": app.quit is not None}
        if protection["checked"] is None or time.monotonic() - protection["checked"] > _PROTECTION_AGE:
            try:
                protection["ok"] = integrity.is_protected(app.store)
                protection["checked"] = time.monotonic()
            except GitHubError:
                pass
        key = key_status(app)
        if not protection["ok"]:
            problems.append("Ochrona repozytorium jest wyłączona! Powiadom administratora.")
        if key.startswith("UWAGA"):
            problems.append(f"Klucz: {key}")
        app.key_scope.check(app.store.token)  # w tle: wynik pokaże się przy następnym odświeżeniu stanu
        problems += [f"Klucz: {warning}" for warning in app.key_scope.warnings(app.store.token)]
        try:
            refresh()
        except GitHubError as exc:
            problems.append(str(exc))
        registry = catalog.registry
        return {
            "version": __version__, "repo": settings.repo, "locked": "", "can_write": app.store.can_write,
            "key": key, "nick": nick, "folder": settings.skin_folder, "link_style": settings.link_style,
            "problems": problems, "damaged": integrity.damaged(app.store, registry), "update": update,
            "offer_shortcuts": shortcuts, "storage": storage, "can_quit": app.quit is not None,
            "sessions": sessions_on(app),
        }

    @api.post("/api/quit")
    def quit_program():
        """Przycisk „Zamknij program” na pasku: kończy cały program (stronę, ikonkę i skrót klawiszowy).
        Nie w trakcie migracji, naprawy klonów ani aktualizacji, bo przerwane zostawiłyby pliki w połowie."""
        if app.quit is None:
            return error(409, "Tego programu nie da się zamknąć z galerii. Zamknij jego okno.")
        busy = ("migration" if migrations.running else "repair" if repairs.running
                else "update" if updater.running else "")
        if busy:
            return error(409, QUIT_BUSY[busy])
        if quitting.is_set():
            return {"ok": True}
        quitting.set()

        def stop():
            time.sleep(QUIT_DELAY)
            try:
                app.quit()
            except Exception as exc:  # program zostaje włączony; strona pokaże błąd przy następnym pytaniu
                quitting.clear()
                log_error(app.settings, exc)

        threading.Thread(target=stop, daemon=True).start()
        return {"ok": True}

    # ---------------------------------------------------------------- konto (klucz i nick)

    @api.post("/api/account")
    def account_save(body: AccountForm):
        """Ekran powitalny i zmiana klucza. Klucz najpierw sprawdzamy na GitHubie, potem zapisujemy
        w pliku konta (zaszyfrowanym). Nick przyjmujemy tylko wtedy, gdy jeszcze go nie ma: zapisany
        zostaje bez zmian, cokolwiek przyjdzie w formularzu."""
        locked = current_lock()
        current = uploader.settings.uploader_name
        nick = current or wizard.clean_name(body.nick)
        token = wizard.clean_token(body.token)
        if not nick:
            return error(400, "Podaj swój nick.", field="nick")
        warnings = []
        if token:
            if not wizard.TOKEN_PATTERN.fullmatch(token):
                return error(400, wizard.NOT_A_TOKEN, field="token")
            try:
                checked = wizard.check_token(settings.repo, settings.branch, token)
            except GitHubError as exc:  # bez internetu 503: klucz może być dobry, spróbuj później
                return error(503 if exc.status is None else 400, str(exc), field="token")
            save_account(app, token, None if current else nick)
            app.store.token_expiration = checked.token_expiration
            warnings += app.key_scope.check_now(token)  # klucz z szerszym dostępem działa, ale z ostrzeżeniem
        elif locked == "nick":
            save_account(app, nick=nick)
        elif locked == "":
            pass  # nick już jest, a klucza nikt nie zmienia: nie ma czego zapisać
        else:
            return error(400, "Wklej klucz dostępu od administratora.", field="token")
        if body.shortcuts:
            problem = make_shortcuts()
            if problem:
                warnings.append(problem)
        return {"nick": uploader.settings.uploader_name, "key": key_status(app), "locked": lock_reason(app),
                "warnings": warnings}

    @api.post("/api/account/forget")
    def account_forget():
        """Usuwa klucz i nick z tego komputera (np. przed oddaniem komputera albo folderu)."""
        forget_account(app)
        return {"locked": current_lock()}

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

    @api.post("/api/tools/shortcuts")
    def shortcuts_create():
        problem = make_shortcuts()
        if problem:
            raise UploadError(problem)
        return {"created": True}

    @api.get("/api/history")
    def upload_history(page: int = 1):
        return history.history_page(settings.data_dir, page)

    # ---------------------------------------------------------------- aktualizacja programu (Narzędzia)

    @api.get("/api/update")
    def update_state():
        return updater.snapshot()

    @api.post("/api/update/check")
    def update_check():
        return updater.check()

    @api.post("/api/update/install")
    def update_install(body: UpdateInstall):
        return updater.install(body.version)

    @api.post("/api/update/dismiss")
    def update_dismiss():
        return updater.dismiss()

    def migration_allowed() -> None:
        """Migracja nie rusza w trakcie aktualizacji programu ani naprawy klonów (te same pliki)
        ani wtedy, gdy program się zamyka."""
        if quitting.is_set():
            raise migration.Conflict(QUITTING)
        if updater.running:
            raise migration.Conflict(UPDATE_RUNNING)
        if repairs.running:
            raise migration.Conflict(CLONES_BUSY["repair"])

    # ---------------------------------------------------------------- naprawa klonów (Narzędzia)

    @api.get("/api/clones")
    def clones_state():
        return repairs.state(app.settings)

    @api.post("/api/clones/choose")
    def clones_choose(body: MigrateFolder):
        """Okno wyboru folderu, jak w migracji (jedno naraz dla obu narzędzi)."""
        return {"folder": migration.choose_folder(body.folder, repair.PICKER_TITLE)}

    @api.post("/api/clones/check")
    def clones_check(body: MigrateFolder):
        return repairs.check(body.folder)

    @api.post("/api/clones/repair")
    def clones_repair(body: MigrateFolder):
        return repairs.repair(body.folder)

    @api.post("/api/clones/dismiss")
    def clones_dismiss():
        repairs.dismiss()
        return {"result": None}

    @api.post("/api/clones/open")
    def clones_open(body: ClonesOpen):
        """Otwiera folder klonów albo kopię z ostatniej naprawy. Innych ścieżek strona otworzyć nie może."""
        target = repairs.target(body.what)
        if target is None:
            return error(404, "Tego folderu już nie ma.")
        migration.open_path(target)
        return {"opened": str(target)}

    # ---------------------------------------------------------------- migracja NPC (Narzędzia)

    @api.get("/api/migrate")
    def migration_state():
        return {"job": migrations.snapshot(), "places": migration.places(app.settings, migrations.recent)}

    @api.get("/api/migrate/job")
    def migration_job():
        return {"job": migrations.snapshot()}

    @api.post("/api/migrate/choose")
    def migration_choose(body: MigrateFolder):
        """Okno wyboru folderu na tym komputerze; czeka, aż ktoś wybierze folder albo zamknie okno."""
        return {"folder": migration.choose_folder(body.folder)}

    @api.post("/api/migrate/inspect")
    def migration_inspect(body: MigrateFolder):
        return migration.inspect(migration.folder_from(body.folder))

    @api.post("/api/migrate/scan")
    def migration_scan(body: MigrateFolder):
        migration_allowed()
        return {"job": migrations.scan(migration.folder_from(body.folder))}

    @api.post("/api/migrate/apply")
    def migration_apply(body: MigrateApply):
        migration_allowed()
        return {"job": migrations.apply(body.id, body.include_unusual)}

    @api.post("/api/migrate/cancel")
    def migration_cancel():
        return {"job": migrations.cancel()}

    @api.post("/api/migrate/dismiss")
    def migration_dismiss():
        migrations.dismiss()
        return {"job": None}

    @api.post("/api/migrate/open")
    def migration_open(body: MigrateOpen):
        """Otwiera kopię, raport albo folder bieżącej migracji. Innych ścieżek strona otworzyć nie może."""
        target = migrations.target(body.what)
        if target is None:
            return error(404, "Tego pliku albo folderu już nie ma.")
        migration.open_path(target)
        return {"opened": str(target)}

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
    def skin_link(skin_id: str, style: str = ""):
        """Link do skina; bez style taki jak w ustawieniach (LINK_STYLE), jak przy wysyłaniu."""
        if style and style not in LINK_STYLES:
            raise UploadError("Nieznany rodzaj linku.")
        return {"link": uploader.link(require(skin_id), style or None)}

    @api.get("/api/skins/{skin_id}/texture.png")
    def texture(skin_id: str):
        return Response(catalog.png(require(skin_id)), media_type="image/png")

    @api.get("/api/skins/{skin_id}/thumb.png")
    def thumbnail(skin_id: str):
        skin = require(skin_id)
        catalog.load_details([skin])
        model, entity = skin.meta.get("model", "unknown"), skin.entity
        key = (skin.sha, model, entity)
        if key not in thumbs:
            png = catalog.png(skin)
            thumbs[key] = thumbnails.mob_view(png, entity) if entity else thumbnails.front_view(png, model)
        return Response(thumbs[key], media_type="image/png")

    @api.get("/api/skins/{skin_id}/pixels")
    def pixels(skin_id: str):
        """Surowe piksele dla edytora. Canvas przeglądarki zgubiłby kolory przezroczystych pikseli."""
        image, _ = imaging.decode(catalog.png(require(skin_id)))
        return {"width": image.width, "height": image.height, "data": base64.b64encode(image.tobytes()).decode()}

    # ---------------------------------------------------------------- dodawanie

    def previewed(raw: bytes, image_url: str | None = None) -> dict:
        """Obrazek do podglądu przed wysłaniem i to, co program o nim wie (wymiary, model gracza i moba)."""
        image, source_format = imaging.decode(raw)
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        entity = own_entity(raw)
        return {"width": image.width, "height": image.height, "model": imaging.detect_model(image),
                "entity": mobs.detect(image) if entity is None else entity, "format": source_format,
                "image_url": image_url,
                "data": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()}

    @api.post("/api/preview")
    def preview(body: Preview):
        raw, image_url = imaging.fetch_image(body.url)
        if image_url != body.url:
            uploader.prepare(raw, page_url=body.url, source_url=image_url)  # odrzuci podgląd postaci ze strony
        return previewed(raw, image_url if image_url != body.url else None)

    @api.post("/api/preview/file")
    def preview_file(file: UploadFile):
        data = file.file.read(imaging.MAX_DOWNLOAD_BYTES + 1)
        if len(data) > imaging.MAX_DOWNLOAD_BYTES:
            raise UploadError("Plik jest za duży (limit 5 MB).")
        return previewed(data)

    @api.post("/api/import/url")
    def import_url(body: UrlImport):
        return imported(uploader.add_url(body.url, name=body.name, folder=body.folder, model=body.model,
                                         entity=chosen_entity(body.entity), allow_unusual=body.allow_unusual))

    @api.post("/api/import/file")
    def import_file(file: UploadFile, name: str = Form(""), folder: str | None = Form(None),
                    model: str | None = Form(None), entity: str | None = Form(None, max_length=130),
                    allow_unusual: bool = Form(False)):
        data = file.file.read(imaging.MAX_DOWNLOAD_BYTES + 1)
        if len(data) > imaging.MAX_DOWNLOAD_BYTES:
            raise UploadError("Plik jest za duży (limit 5 MB).")
        return imported(uploader.add(lambda: data, name=name, folder=folder, model=model,
                                     entity=chosen_entity(entity), allow_unusual=allow_unusual,
                                     source_name=Path(file.filename or "").name))

    @api.post("/api/import/pixels")
    def import_pixels(body: PixelImport):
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
                                     entity=chosen_entity(body.entity), source_type="editor", parent=body.parent,
                                     allow_unusual=True))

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
                         folder: str = Query("", max_length=100), entity: str = Query("", max_length=130)):
        """Piksele RGBA prosto w treści zapytania (autozapis skina HD ma być szybki), reszta w adresie."""
        pixels = await request.body()
        draft = Draft(draft_id, width, height, pixels, name=name, folder=folder, model=model, at=at, entity=entity)
        return {"saved": await run_in_threadpool(drafts.save, draft)}

    @api.post("/api/drafts/{draft_id}/delete")
    def draft_delete(draft_id: str):
        drafts.delete(draft_id)
        return {"deleted": True}

    # ---------------------------------------------------------------- kolory frakcji (edytor)

    @api.get("/api/colours")
    def colours_list():
        return {"colours": faction_colours.load()}

    @api.post("/api/colours")
    def colours_save(body: FactionList):
        """Cała lista naraz: strona dodaje, zmienia i usuwa kolory u siebie i odsyła wynik."""
        return {"colours": faction_colours.save([colour.model_dump() for colour in body.colours])}

    session_routes.add(api, app)
    writing_routes.add(api, app)
    armour_routes.add(api, app)
    return api
