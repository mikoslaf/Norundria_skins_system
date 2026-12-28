"""Lista skinów z repozytorium i lokalny cache plików.

Cache trzyma pliki pod sumą git ich treści, więc nigdy nie trzeba go unieważniać. Obok leżą zgadnięte
modele skinów sprzed skinów mobów (moby.json), bo ich metadanych nie da się już uzupełnić.
Pliki w repozytorium mógł dodać każdy z kluczem, więc program nie pobiera i nie pokazuje takich,
które nie mogą być skinem: za dużych albo o wymiarach ponad MAX_SIDE (obrona przed „bombą” w pamięci).
"""

import hashlib
import json
import tempfile
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import imaging, mobs
from .github_store import GitHubError
from .imaging import MAX_SIDE, MAX_SKIN_BYTES
from .metadata import png_size, read_metadata
from .mobs import clean_entity
from .naming import HIDDEN_PREFIX, parse_skin_path

_PENDING_SECONDS = 600  # tyle pamiętamy świeżo dodany plik, którego drzewo GitHuba jeszcze nie pokazuje
_ZIPBALL_THRESHOLD = 20
_ZIPBALL_LIMIT = 200_000_000  # bajtów: wielokrotność całego repo skinów; większe pobieramy plik po pliku
INVALID_SKIN = "Ten plik nie może być skinem (za duży albo ma za duże wymiary), więc program go nie pokazuje."
DIFFERENT = "Pobrany plik różni się od tego w repozytorium. Spróbuj za kilka minut."
WORLD = "world"  # source.type skinów z NPC postawionych w świecie (:migruj z folderem świata)
WORLD_SUFFIX = "(ze świata)"
GUESSES = "moby.json"


def repo_owner(repo: str) -> str:
    return repo.split("/", 1)[0]


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class InvalidSkin(GitHubError):
    """Plik w skins/, którego nie dodał program: za duży albo o wymiarach, jakich skin mieć nie może."""


def is_skin_png(data: bytes) -> bool:
    """Czy plik może być skinem. Wymiary z nagłówka, bez dekodowania obrazu."""
    size = png_size(data)
    return len(data) <= MAX_SKIN_BYTES and size is not None and 0 < min(size) and max(size) <= MAX_SIDE


@dataclass
class Skin:
    path: str
    sha: str
    folder: str
    slug: str
    id: str
    hidden: bool = False
    commit: str | None = None
    meta: dict = field(default_factory=dict)
    width: int = 0
    height: int = 0
    loaded: bool = False
    guess: str = ""  # model moba rozpoznany z pikseli, gdy metadane go nie mówią

    @property
    def entity(self) -> str:
        """Model moba w CustomNPC albo pusty napis dla skina gracza."""
        return self.meta["entity"] if "entity" in self.meta else self.guess

    @property
    def guessed(self) -> bool:
        """Czy model moba zgadł program (skin dodany, zanim program znał moby)."""
        return "entity" not in self.meta and bool(self.guess)

    @property
    def name(self) -> str:
        return self.meta.get("name") or self.slug or self.id

    def person(self, owner: str) -> str:
        """Nick osoby, która dodała skin. Puste pole mają tylko skiny sprzed obowiązkowego nicku,
        a dodał je właściciel repozytorium. Bez wczytanych metadanych: pusty napis (nie wiadomo)."""
        if not self.loaded:
            return ""
        return self.meta.get("uploaded_by") or owner

    def group(self, owner: str) -> str:
        """Grupa w galerii: nick, a dla skinów z migracji świata osobno „nick (ze świata)”."""
        person = self.person(owner)
        if person and self.meta.get("source", {}).get("type") == WORLD:
            return f"{person} {WORLD_SUFFIX}"
        return person


class Catalog:
    def __init__(self, store, data_dir: Path, registry=None):
        self.store = store
        self.cache_dir = data_dir / "cache"
        self.registry = registry
        self._lock = threading.RLock()
        self._files: dict[str, str] = {}  # wszystko w skins/ z ostatniego drzewa GitHuba: ścieżka → suma git
        self._pending_files: dict[str, tuple[float, str]] = {}  # świeżo dodane pliki, które nie są skinami
        self._skins: dict[str, Skin] = {}
        self._pending: dict[str, tuple[float, Skin]] = {}
        self._pending_hidden: set[str] = set()
        self._last_refresh: float | None = None
        self._invalid: set[str] = set()  # sumy plików, które nie mogą być skinem: drugi raz ich nie pobieramy
        self._repo_bytes = 0  # rozmiar wszystkich plików na gałęzi, z drzewa GitHuba
        self._guess_lock = threading.Lock()
        self._guesses: dict[str, str] | None = None  # suma git → model moba albo "" (wczytane przy potrzebie)
        self._guesses_changed = False

    # ---------------------------------------------------------------- lista

    def refresh(self, max_age: float = 0) -> None:
        with self._lock:
            if self._last_refresh is not None and time.monotonic() - self._last_refresh < max_age:
                return
            tree, changed = self.store.get_tree()
            self._last_refresh = time.monotonic()
            if changed:
                self._repo_bytes = sum(entry.size for entry in tree)
                too_big = {entry.path for entry in tree if entry.size > MAX_SKIN_BYTES}  # takich nie pobieramy
                self._files = {entry.path: entry.sha for entry in tree if entry.path.startswith("skins/")}
                self._rebuild(self._files, too_big)

    def _rebuild(self, files: dict[str, str], too_big: set[str] = frozenset()) -> None:
        hidden = {path.removeprefix(HIDDEN_PREFIX).removesuffix(".json")
                  for path in files if path.startswith(HIDDEN_PREFIX)}
        self._pending_hidden -= hidden
        hidden |= self._pending_hidden
        skins = {}
        for path, sha in files.items():
            if not path.lower().endswith(".png") or path.startswith(HIDDEN_PREFIX) or path in too_big:
                continue
            skin = self._skins.get(path)
            if skin is None or skin.sha != sha:
                folder, slug, skin_id = parse_skin_path(path, sha)
                skin = Skin(path, sha, folder, slug, skin_id)
            skin.hidden = skin.id in hidden
            skins[path] = skin
        now = time.monotonic()
        for path, (added, skin) in list(self._pending.items()):
            if path in skins or now - added > _PENDING_SECONDS:
                del self._pending[path]
            else:
                skins[path] = skin
        self._skins = skins
        if self.registry:  # świeżo wysłane liczą się jako obecne, zanim pokaże je drzewo GitHuba
            self.registry.observe({**{skin.path: skin.sha for _, skin in self._pending.values()}, **files})

    def skins(self, include_hidden: bool = False) -> list[Skin]:
        with self._lock:
            return [skin for skin in self._skins.values() if include_hidden or not skin.hidden]

    def find(self, skin_id: str) -> Skin | None:
        with self._lock:
            return next((skin for skin in self._skins.values() if skin.id == skin_id), None)

    def folders(self) -> list[str]:
        return sorted({skin.folder for skin in self.skins() if skin.folder})

    def add(self, path: str, sha: str, png: bytes, commit: str | None = None) -> Skin:
        folder, slug, skin_id = parse_skin_path(path, sha)
        skin = Skin(path, sha, folder, slug, skin_id, commit=commit)
        self._write_cache(sha, png)
        self._fill(skin, png)
        with self._lock:
            self._skins[path] = skin
            self._pending[path] = (time.monotonic(), skin)
        if self.registry:
            self.registry.record(path, sha)
        return skin

    def mark_hidden(self, skin_id: str) -> None:
        with self._lock:
            self._pending_hidden.add(skin_id)
            for skin in self._skins.values():
                if skin.id == skin_id:
                    skin.hidden = True

    # ---------------------------------------------------------------- pliki, które nie są skinami

    def files(self, prefix: str) -> dict[str, str]:
        """Pliki o ścieżce zaczynającej się od prefix (np. zestawy pancerzy): ścieżka → suma git."""
        with self._lock:
            now = time.monotonic()
            self._pending_files = {path: (added, sha) for path, (added, sha) in self._pending_files.items()
                                   if path not in self._files and now - added < _PENDING_SECONDS}
            fresh = {path: sha for path, (_, sha) in self._pending_files.items()}
            return {path: sha for path, sha in (self._files | fresh).items() if path.startswith(prefix)}

    def add_file(self, path: str, sha: str, data: bytes) -> None:
        """Plik właśnie dodany do repozytorium: widać go w files() od razu."""
        self._write_cache(sha, data, ".json")
        with self._lock:
            self._pending_files[path] = (time.monotonic(), sha)

    def file(self, path: str, sha: str, limit: int) -> bytes:
        """Treść takiego pliku: z cache albo z repozytorium (najwyżej limit bajtów)."""
        cached = self.cache_file(sha, ".json")
        if cached.is_file():
            return cached.read_bytes()
        data = self.store.download_raw(path, limit=limit)
        if git_blob_sha(data) != sha:
            raise GitHubError(DIFFERENT)
        self._write_cache(sha, data, ".json")
        return data

    # ---------------------------------------------------------------- pliki skinów

    def cache_file(self, sha: str, suffix: str = ".png") -> Path:
        return self.cache_dir / f"{sha}{suffix}"

    def _write_cache(self, sha: str, data: bytes, suffix: str = ".png") -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.cache_dir / f"{sha}.{threading.get_ident()}.tmp"
        temporary.write_bytes(data)
        temporary.replace(self.cache_file(sha, suffix))

    def png(self, skin: Skin) -> bytes:
        if skin.sha in self._invalid:
            raise InvalidSkin(INVALID_SKIN)
        cached = self.cache_file(skin.sha)
        fresh = not cached.is_file()
        data = self.store.download_raw(skin.path, limit=MAX_SKIN_BYTES) if fresh else cached.read_bytes()
        if fresh and git_blob_sha(data) != skin.sha:
            raise GitHubError(DIFFERENT)
        if not is_skin_png(data):
            self._invalid.add(skin.sha)  # treść zgadza się z sumą git, więc to na pewno ten plik
            raise InvalidSkin(INVALID_SKIN)
        if fresh:
            self._write_cache(skin.sha, data)
        return data

    def _fill(self, skin: Skin, data: bytes) -> None:
        skin.meta = read_metadata(data)
        skin.width, skin.height = png_size(data) or (0, 0)
        if "entity" not in skin.meta:
            skin.guess = self._guess(skin.sha, data)
        skin.loaded = True

    # ---------------------------------------------------------------- zgadnięte modele mobów

    def _guess(self, sha: str, data: bytes) -> str:
        """Model moba z pikseli, liczony raz na plik i wersję wykrywania (ok. 5–10 ms na skin)."""
        with self._guess_lock:
            if self._guesses is None:
                self._guesses = self._read_guesses()
            if sha in self._guesses:
                return self._guesses[sha]
        try:
            image, _ = imaging.decode(data)
            guess = mobs.detect(image)
        except (imaging.ImageError, OSError, ValueError):
            guess = ""
        with self._guess_lock:
            self._guesses[sha] = guess
            self._guesses_changed = True
        return guess

    def _read_guesses(self) -> dict[str, str]:
        try:
            saved = json.loads((self.cache_dir / GUESSES).read_text(encoding="utf-8"))
            if saved["version"] == mobs.detection_version():
                return {sha: clean_entity(entity) for sha, entity in saved["guesses"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):  # brak pliku, zły JSON, inna wersja
            pass
        return {}

    def _save_guesses(self) -> None:
        with self._guess_lock:
            if not self._guesses_changed:
                return
            text = json.dumps({"version": mobs.detection_version(), "guesses": self._guesses}, sort_keys=True)
            self._guesses_changed = False
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            temporary = self.cache_dir / f"{GUESSES}.{threading.get_ident()}.tmp"
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(self.cache_dir / GUESSES)
        except OSError:
            pass  # policzymy jeszcze raz po następnym uruchomieniu

    def load_details(self, skins: list[Skin]) -> None:
        """Dociąga pliki i metadane dla skinów, których jeszcze nie znamy."""
        missing = [skin for skin in skins if not skin.loaded and skin.sha not in self._invalid]
        uncached = {skin.sha for skin in missing if not self.cache_file(skin.sha).is_file()}
        if len(uncached) > _ZIPBALL_THRESHOLD and self._repo_bytes <= _ZIPBALL_LIMIT:
            self._fill_cache_from_zipball(uncached)

        def load(skin: Skin) -> None:
            try:
                self._fill(skin, self.png(skin))
            except (GitHubError, OSError):
                pass  # spróbujemy przy następnym odświeżeniu

        if missing:
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(load, missing))
            self._save_guesses()

    def _fill_cache_from_zipball(self, wanted: set[str]) -> None:
        """Jedno pobranie całego repo zamiast setek małych. Nazw z archiwum nie używamy jako ścieżek."""
        try:
            with tempfile.SpooledTemporaryFile(max_size=32_000_000) as buffer:  # większe archiwum: na dysk
                self.store.download_zipball(buffer, _ZIPBALL_LIMIT)
                buffer.seek(0)
                with zipfile.ZipFile(buffer) as archive:
                    for info in archive.infolist():
                        if info.filename.lower().endswith(".png") and info.file_size <= MAX_SKIN_BYTES:
                            data = archive.read(info)
                            sha = git_blob_sha(data)
                            if sha in wanted:
                                self._write_cache(sha, data)
        except (GitHubError, zipfile.BadZipFile, OSError):  # OSError: np. brak miejsca na archiwum
            pass  # pobierzemy pojedynczo
