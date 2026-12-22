"""Metadane zapisane w samym pliku PNG (blok iTXt „norundria”).

Metadane z repozytorium traktujemy jak niezaufane dane: każdy z kluczem mógł wpisać tam cokolwiek.
"""

import io
import json

from PIL import Image, PngImagePlugin

from .imaging import MAX_SIDE
from .mobs import clean_entity

KEY = "norundria"
MODELS = ("classic", "slim", "unknown")


def encode_png(image: Image.Image, metadata: dict) -> bytes:
    info = PngImagePlugin.PngInfo()
    info.add_itxt(KEY, json.dumps(metadata, ensure_ascii=False))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True, pnginfo=info)
    return buffer.getvalue()


def png_size(png: bytes) -> tuple[int, int] | None:
    """Wymiary z nagłówka IHDR, bez dekodowania obrazu."""
    if len(png) < 24 or png[:8] != b"\x89PNG\r\n\x1a\n" or png[12:16] != b"IHDR":
        return None
    return int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")


def _text(value, limit: int = 200) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _web_url(value) -> str | None:
    url = _text(value, 2000)
    return url if url.lower().startswith(("http://", "https://")) else None


def read_metadata(png: bytes) -> dict:
    """Zwraca oczyszczone metadane albo pusty słownik."""
    size = png_size(png)
    if size is None or max(size) > MAX_SIDE:
        return {}
    try:
        with Image.open(io.BytesIO(png), formats=["PNG"]) as image:
            data = json.loads(image.text[KEY])
    except Exception:  # brak bloku, uszkodzony plik, zły JSON
        return {}
    if not isinstance(data, dict):
        return {}
    source = data.get("source") if isinstance(data.get("source"), dict) else {}
    clean = {
        "name": _text(data.get("name"), 60),
        "sha256": _text(data.get("sha256"), 64),
        "model": data.get("model") if data.get("model") in MODELS else "unknown",
        "created_at": _text(data.get("created_at"), 30),
        "uploaded_by": _text(data.get("uploaded_by"), 40),
        "source": {
            "type": _text(source.get("type"), 20),
            "url": _web_url(source.get("url")),
            "parent": _text(source.get("parent"), 12) or None,
        },
    }
    if "entity" in data:  # pusty napis: skin gracza. Bez pola (skin sprzed skinów mobów) model zgaduje Catalog.
        clean["entity"] = clean_entity(data.get("entity"))
    return clean
