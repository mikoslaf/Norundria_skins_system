"""Droga obrazka od źródła do linku z GitHuba. Wspólna dla konsoli, migracji i strony."""

import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from . import __version__, history, imaging, metadata, mobs
from .catalog import Catalog, InvalidSkin, Skin
from .config import Settings
from .github_store import FileExists
from .naming import jsdelivr_link, normalize_folder, raw_link, skin_path, slug_from_source, slugify

NO_KEY = "Brak klucza dostępu. Wpisz go na stronie galerii albo w konsoli poleceniem :klucz"
NO_NICK = ("Bez nicku nie można dodawać skinów: zapisuje się przy każdym skinie, a galeria grupuje po nim skiny. "
           "Podaj go na stronie galerii albo w konsoli (program sam o niego zapyta).")
_REFRESH_AGE = 15  # sekundy: tyle ufamy liście plików; kolizję i tak wykryje GitHub
SAME_ID = "Dwa różne obrazki dostały ten sam identyfikator. Zgłoś to administratorowi."
STRETCHED = ("Tekstura moba {width}×{height} zapisana jako {width}×{width} (każdy wiersz dwa razy), bo CustomNPC "
             "psuje prostokątne tekstury na modelach mobów. W grze wygląda tak samo.")


class UploadError(Exception):
    """Komunikat przeznaczony dla użytkownika."""


class UnusualSize(UploadError):
    def __init__(self, width: int, height: int):
        super().__init__(f"To nie wygląda na skin Minecrafta: {width}×{height}.")
        self.width = width
        self.height = height


@dataclass
class Prepared:
    png: bytes
    digest: str
    path: str
    name: str
    folder: str
    model: str
    width: int
    height: int
    source: str
    warnings: list[str] = field(default_factory=list)
    entity: str = ""  # model moba w CustomNPC; pusty: skin gracza
    detected: bool = False  # model moba rozpoznał program (nikt go nie wybrał)

    @property
    def skin_id(self) -> str:
        return self.digest[:12]


@dataclass
class Result:
    skin: Skin
    link: str
    duplicate: bool
    width: int
    height: int
    model: str
    warnings: list[str]
    seconds: float
    entity: str = ""
    detected: bool = False


def clean_name(name: str) -> str:
    return " ".join("".join(char for char in name if char.isprintable()).split())[:60]


def own_entity(data: bytes) -> str | None:
    """Model zapisany w metadanych pliku z tego programu (np. skin pobrany z galerii i dodany ponownie):
    identyfikator moba, pusty napis dla skina gracza, None, gdy plik tego nie mówi (obcy albo starszy)."""
    return metadata.read_metadata(data).get("entity") if data[:8] == b"\x89PNG\r\n\x1a\n" else None


def strip_credentials(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url)
    return urlunsplit(parts._replace(netloc=parts.netloc.rsplit("@", 1)[-1]))


class Uploader:
    def __init__(self, settings: Settings, store, catalog: Catalog):
        self.settings = settings
        self.store = store
        self.catalog = catalog
        self._lock = threading.Lock()

    def pause(self, timeout: float = 60) -> bool:
        """Czeka na koniec trwającej wysyłki i wstrzymuje kolejne (przed ponownym uruchomieniem programu).
        False, gdy wysyłka nie skończyła się w tym czasie."""
        return self._lock.acquire(timeout=timeout)

    def resume(self) -> None:
        self._lock.release()

    # ---------------------------------------------------------------- przygotowanie

    def prepare(self, data: bytes, *, name: str = "", folder: str | None = None, model: str | None = None,
                entity: str | None = None, source_type: str = "file", source_url: str | None = None,
                source_name: str = "", parent: str | None = None, npc_file: str | None = None,
                allow_unusual: bool = False, page_url: str | None = None) -> Prepared:
        """entity: None, gdy program ma sam rozpoznać, czy to skin gracza, czy moba; pusty napis to skin gracza;
        identyfikator modelu z CustomNPC (np. „minecraft:pig”) to skin moba."""
        image, source_format = imaging.decode(data)
        width, height = image.size
        standard = imaging.is_standard_size(width, height)
        if page_url and not standard:
            raise UploadError(f"Ten link prowadzi do strony. Jest na niej obrazek {width}×{height}, ale to nie jest "
                              "plik skina (pewnie podgląd postaci). Skopiuj adres samego pliku skina.")
        if not standard and not allow_unusual:
            raise UnusualSize(width, height)
        try:
            folder = normalize_folder(folder or self.settings.skin_folder)
        except ValueError as error:
            raise UploadError(str(error)) from error

        detected = False
        if entity is None:
            entity = own_entity(data)
        if entity is None:
            entity, detected = mobs.detect(image), True
        elif entity and not mobs.ENTITY_ID.fullmatch(entity):
            raise UploadError("Nieznany model moba.")
        if player := mobs.player_model(entity):  # postać-gracz z CustomNPC (np. Alex): zwykły skin gracza
            entity, model = "", model if model in ("classic", "slim") else player
        warnings = []
        if entity:
            model = "unknown"  # klasyczny i smukły to tylko modele gracza
            if image.width == 2 * image.height:
                warnings.append(STRETCHED.format(width=image.width, height=image.height))
                image = mobs.for_game(image)
        elif model not in ("classic", "slim"):
            model = imaging.detect_model(image)

        digest = imaging.pixel_hash(image)
        name = clean_name(name)
        source_url = strip_credentials(source_url)
        slug = slugify(name) or slug_from_source(source_url or source_name)
        name = name or slug or "skin"

        source = {"type": source_type, "url": source_url, "parent": parent}
        if npc_file:
            source["npc_file"] = npc_file
        meta = {
            "schema": 1,
            "id": digest[:12],
            "sha256": digest,
            "name": name,
            "model": model,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "uploaded_by": self.settings.uploader_name,
            "source": source,
            "tool": f"norundria-skins/{__version__}",
        }
        meta["entity"] = entity  # także pusty: skin gracza wybrany albo rozpoznany przez program w tej wersji
        png = metadata.encode_png(image, meta)
        if len(png) > imaging.MAX_SKIN_BYTES:
            size = f"{-(-len(png) // 10_000) / 100:.2f}".replace(".", ",")  # w górę: 2 000 001 B to „2,01”
            raise UploadError(f"Plik skina ma {size} MB, a CustomNPC na serwerze nie pobierze skina większego "
                              f"niż 2 MB, więc NPC zostałby bez skina. Zmniejsz rozdzielczość albo uprość obrazek "
                              f"(mniej kolorów i szumu).")

        if page_url:
            warnings.append(f"Link prowadził do strony, użyto obrazka z niej: {source_url}")
        if source_format == "jpeg":
            warnings.append("Źródło to JPEG (kompresja stratna), więc jakość może być gorsza.")
        elif source_format != "png":
            warnings.append(f"Źródło to {source_format.upper()}, zamieniono na PNG.")
        return Prepared(png=png, digest=digest, path=skin_path(folder, slug, digest[:12]), name=name,
                        folder=folder, model=model, width=image.width, height=image.height,
                        source=source_url or source_name, warnings=warnings, entity=entity,
                        detected=detected and bool(entity))

    # ---------------------------------------------------------------- linki

    def link(self, skin: Skin, style: str | None = None) -> str:
        style = style or self.settings.link_style
        repo = self.settings.repo
        if style == "raw":
            return raw_link(repo, self.settings.branch, skin.path)
        skin.commit = skin.commit or self.store.commit_of(skin.path)
        builder = jsdelivr_link if style == "jsdelivr" else raw_link
        return builder(repo, skin.commit, skin.path)

    # ---------------------------------------------------------------- wysyłanie

    def _same_pixels(self, skin: Skin, digest: str) -> bool:
        """Czy plik w repozytorium ma dokładnie te piksele. Liczymy je z pliku, bo metadanym nie można ufać:
        każdy z kluczem mógł dodać pod cudzym identyfikatorem inny obrazek z przepisanymi metadanymi."""
        try:
            image, _ = imaging.decode(self.catalog.png(skin))
        except (InvalidSkin, imaging.ImageError):
            return False
        return imaging.pixel_hash(image) == digest

    def _check_same(self, existing: Skin, prepared: Prepared) -> None:
        self.catalog.load_details([existing])
        if not self._same_pixels(existing, prepared.digest):
            raise UploadError(SAME_ID)

    def _result(self, skin: Skin, prepared: Prepared, duplicate: bool, started: float) -> Result:
        link = self.link(skin)
        history.record(self.settings.data_dir, prepared.source, link, skin.folder, prepared.name,
                       "już był w repo" if duplicate else "")
        return Result(skin=skin, link=link, duplicate=duplicate, width=prepared.width, height=prepared.height,
                      model=prepared.model, warnings=prepared.warnings, seconds=time.monotonic() - started,
                      entity=prepared.entity, detected=prepared.detected)

    def upload(self, prepared: Prepared, started: float | None = None) -> Result:
        started = time.monotonic() if started is None else started
        with self._lock:
            self.catalog.refresh(max_age=_REFRESH_AGE)
            existing = self.catalog.find(prepared.skin_id)
            if existing is None:
                if not self.store.can_write:
                    raise UploadError(NO_KEY)
                if not self.settings.uploader_name:
                    raise UploadError(NO_NICK)
                try:
                    commit, sha = self.store.create_file(
                        prepared.path, prepared.png, f"Dodano skin: {prepared.name} ({prepared.folder})")
                except FileExists:
                    self.catalog.refresh()
                    existing = self.catalog.find(prepared.skin_id)
                    if existing is None:
                        raise
                else:
                    skin = self.catalog.add(prepared.path, sha, prepared.png, commit)
                    return self._result(skin, prepared, False, started)
            self._check_same(existing, prepared)
            return self._result(existing, prepared, True, started)

    def add(self, load: Callable[[], bytes | tuple[bytes, dict]], *,
            confirm: Callable[[int, int], bool] | None = None, **options) -> Result:
        """Pobiera dane funkcją load, równolegle odświeża listę skinów i wysyła.

        load może zwrócić też (dane, dodatkowe opcje dla prepare). confirm(szerokość, wysokość)
        pyta użytkownika o zgodę na nietypowe wymiary.
        """
        started = time.monotonic()
        with ThreadPoolExecutor(max_workers=1) as pool:
            refresh = pool.submit(self.catalog.refresh, _REFRESH_AGE)
            data = load()
            if isinstance(data, tuple):
                data, extra = data
                options = {**options, **extra}
            try:
                prepared = self.prepare(data, **options)
            except UnusualSize as unusual:
                if confirm is None or not confirm(unusual.width, unusual.height):
                    raise
                prepared = self.prepare(data, **{**options, "allow_unusual": True})
            refresh.result()
        return self.upload(prepared, started)

    def add_url(self, url: str, **options) -> Result:
        def load():
            data, image_url = imaging.fetch_image(url)
            return data if image_url == url else (data, {"source_url": image_url, "page_url": url})

        return self.add(load, source_type="url", source_url=url, **options)

    def upload_many(self, items: list[Prepared], message: str,
                    progress: Callable[[int, int], None] | None = None) -> dict[str, Skin]:
        """Wiele skinów jednym commitem (migracja). Zwraca {id: skin} dla wszystkich podanych, poza takimi,
        pod których identyfikatorem w repozytorium jest inny obrazek (tych NPC migracja nie zmienia)."""
        with self._lock:
            self.catalog.refresh()
            unique: dict[str, Prepared] = {}
            for item in items:
                unique.setdefault(item.skin_id, item)
            found = {skin_id: skin for skin_id in unique if (skin := self.catalog.find(skin_id))}
            if found:
                self.catalog.load_details(list(found.values()))  # wiele naraz: jedno archiwum zamiast plików
            skins = {skin_id: skin for skin_id, skin in found.items()
                     if self._same_pixels(skin, unique[skin_id].digest)}
            new = {skin_id: item for skin_id, item in unique.items() if skin_id not in found}
            if not new:
                return skins
            if not self.store.can_write:
                raise UploadError(NO_KEY)
            if not self.settings.uploader_name:
                raise UploadError(NO_NICK)
            files = {item.path: item.png for item in new.values()}
            commit, added = self.store.commit_files(files, message, progress)
            for path, sha in added.items():
                skin = self.catalog.add(path, sha, files[path], commit)
                skins[skin.id] = skin
            if len(added) < len(files):  # ktoś zdążył dodać te same pliki
                self.catalog.refresh()
                for skin_id, item in new.items():
                    existing = self.catalog.find(skin_id) if skin_id not in skins else None
                    if existing and self._same_pixels(existing, item.digest):
                        skins[skin_id] = existing
            return skins
