"""Szkice edytora zapisywane na dysku (data/szkice).

Praca w edytorze przetrwa dzięki nim zamknięcie przeglądarki albo programu i nagłe wyłączenie
komputera. Szkic to zwykły plik PNG z dokładnymi pikselami RGBA (także kolorami przezroczystych)
i blokiem „norundria-szkic” (nazwa, folder, model, model moba, czas). W razie potrzeby otworzy go każdy
program graficzny.
"""

import io
import json
import os
import re
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, PngImagePlugin

from .mobs import clean_entity

KEY = "norundria-szkic"
MAX_SIDE = 1024
MODELS = ("classic", "slim")
_ID = re.compile(r"[0-9a-f]{12}")


class DraftError(Exception):
    """Komunikat przeznaczony dla użytkownika."""


@dataclass
class Draft:
    id: str  # id oryginału, z którego powstaje kopia
    width: int
    height: int
    pixels: bytes  # RGBA, wiersz po wierszu
    name: str = ""
    folder: str = ""
    model: str = "classic"
    at: int = 0  # czas zmiany w ms (zegar przeglądarki); z dwóch kopii wygrywa nowsza
    entity: str = ""  # model moba w CustomNPC; pusty: skin gracza

    def info(self) -> dict:
        return {key: value for key, value in asdict(self).items() if key != "pixels"}


def _clean(value: str, limit: int = 100) -> str:
    return "".join(char for char in str(value) if char.isprintable())[:limit]


class Drafts:
    def __init__(self, data_dir: Path):
        self.folder = data_dir / "szkice"
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def _path(self, draft_id: str) -> Path:
        if not _ID.fullmatch(draft_id):
            raise DraftError("Nieprawidłowy identyfikator szkicu.")
        return self.folder / f"{draft_id}.png"

    def _lock(self, draft_id: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(draft_id, threading.Lock())

    @staticmethod
    def _read(path: Path, pixels: bool = False) -> Draft | None:
        try:
            with Image.open(path, formats=["PNG"]) as image:
                meta = json.loads(image.info[KEY])  # blok przed danymi obrazu: bez dekodowania pikseli
                width, height = image.size
                data = image.convert("RGBA").tobytes() if pixels else b""
            model = meta.get("model")
            return Draft(path.stem, width, height, data, name=_clean(meta.get("name", "")),
                         folder=_clean(meta.get("folder", "")), model=model if model in MODELS else "classic",
                         at=int(meta.get("at", 0)), entity=clean_entity(meta.get("entity")))
        except (OSError, KeyError, ValueError, TypeError, AttributeError, Image.DecompressionBombError):
            return None  # brak pliku albo plik uszkodzony

    def save(self, draft: Draft) -> bool:
        """Zapisuje szkic na dysk. False, gdy na dysku jest już nowsza wersja (spóźnione zapytanie)."""
        path = self._path(draft.id)
        if not (0 < draft.width <= MAX_SIDE and 0 < draft.height <= MAX_SIDE):
            raise DraftError(f"Szkic może mieć najwyżej {MAX_SIDE}×{MAX_SIDE} pikseli.")
        if len(draft.pixels) != draft.width * draft.height * 4:
            raise DraftError("Niepełne dane szkicu.")
        meta = {"name": _clean(draft.name), "folder": _clean(draft.folder),
                "model": draft.model if draft.model in MODELS else "classic", "at": int(draft.at),
                "entity": clean_entity(draft.entity)}
        info = PngImagePlugin.PngInfo()
        info.add_itxt(KEY, json.dumps(meta, ensure_ascii=False))
        buffer = io.BytesIO()
        Image.frombytes("RGBA", (draft.width, draft.height), draft.pixels).save(
            buffer, "PNG", compress_level=1, pnginfo=info)  # szybko; to nie jest plik do repo
        with self._lock(draft.id):
            current = self._read(path)
            if current and current.at > draft.at:
                return False
            temporary = path.with_name(path.name + ".tmp")
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                with temporary.open("wb") as handle:
                    handle.write(buffer.getvalue())
                    handle.flush()
                    os.fsync(handle.fileno())  # na dysku, zanim zastąpi poprzednią wersję
                os.replace(temporary, path)
            except OSError as error:
                raise DraftError(f"Nie udało się zapisać szkicu na dysku ({error.strerror or error}).") from error
        return True

    def load(self, draft_id: str) -> Draft | None:
        return self._read(self._path(draft_id), pixels=True)

    def list(self) -> list[Draft]:
        """Szkice bez pikseli, najnowszy pierwszy."""
        if not self.folder.is_dir():
            return []
        found = [self._read(path) for path in self.folder.glob("*.png") if _ID.fullmatch(path.stem)]
        return sorted(filter(None, found), key=lambda draft: draft.at, reverse=True)

    def delete(self, draft_id: str) -> None:
        path = self._path(draft_id)
        with self._lock(draft_id):
            for target in (path, path.with_name(path.name + ".tmp")):
                target.unlink(missing_ok=True)
