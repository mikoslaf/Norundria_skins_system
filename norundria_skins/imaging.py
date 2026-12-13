"""Pobieranie i obróbka obrazów skinów."""

import hashlib
import io
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests
from PIL import Image

MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024
MAX_SKIN_BYTES = 2 * 1024 * 1024
MAX_SIDE = 2048
STANDARD_WIDTHS = (64, 128, 256, 512, 1024)

# Bez User-Agenta część CDN-ów odrzuca zapytanie. Brak image/webp w Accept zniechęca do wysyłania WebP.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "image/png,image/jpeg,image/gif,image/*;q=0.8,*/*;q=0.5",
}

_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"BM", "bmp"),
)


class ImageError(Exception):
    """Problem z obrazkiem lub linkiem; komunikat jest przeznaczony dla użytkownika."""


def detect_format(raw: bytes) -> str:
    """Rozpoznaje format po nagłówku pliku, nie po rozszerzeniu w linku."""
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return next((name for signature, name in _MAGIC if raw.startswith(signature)), "unknown")


def _check_url(url: str, allow_private: bool) -> None:
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ImageError("To nie wygląda na link (musi zaczynać się od http:// albo https://).")
    if allow_private:
        return
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise ImageError(f"Nie znaleziono serwera „{parts.hostname}”. Sprawdź link i internet.") from error
    for info in infos:
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ImageError("Ten link prowadzi do sieci lokalnej, więc ze względów bezpieczeństwa go nie pobieram.")


def fetch_url(url: str, *, allow_private: bool = False, timeout: float = 20) -> bytes:
    """Pobiera plik z publicznego adresu http(s), sprawdzając także każde przekierowanie."""
    current = url
    with requests.Session() as session:
        for _ in range(6):
            _check_url(current, allow_private)
            try:
                with session.get(current, headers=HEADERS, timeout=timeout, stream=True,
                                 allow_redirects=False) as response:
                    if response.status_code in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                        current = urljoin(current, response.headers["Location"])
                        continue
                    if response.status_code != 200:
                        raise ImageError(f"Serwer odpowiedział błędem {response.status_code} "
                                         "(plik usunięty albo niedostępny).")
                    if urlparse(current).path == "/removed.png" and "imgur" in current:
                        raise ImageError("Ten obrazek został usunięty z Imgur.")
                    data = bytearray()
                    for chunk in response.iter_content(65536):
                        data += chunk
                        if len(data) > MAX_DOWNLOAD_BYTES:
                            raise ImageError("Plik jest za duży (limit 5 MB).")
                    return bytes(data)
            except requests.RequestException as error:
                raise ImageError("Nie udało się pobrać pliku. Sprawdź link i internet.") from error
    raise ImageError("Zbyt wiele przekierowań.")


def decode(raw: bytes) -> tuple[Image.Image, str]:
    """Zwraca (obraz RGBA bez metadanych, format źródłowy)."""
    source_format = detect_format(raw)
    if source_format == "unknown":
        if raw[:512].lstrip().startswith(b"<"):
            raise ImageError("Ten link nie prowadzi do obrazka (serwer zwrócił stronę internetową). "
                             "Skopiuj adres samego obrazka.")
        raise ImageError("To nie jest obrazek w obsługiwanym formacie (PNG, WebP, JPEG, GIF, BMP).")
    try:
        with Image.open(io.BytesIO(raw), formats=[source_format.upper()]) as image:
            width, height = image.size
            if width > MAX_SIDE or height > MAX_SIDE:
                raise ImageError(f"Obrazek jest za duży: {width}×{height} (limit {MAX_SIDE} px).")
            if getattr(image, "is_animated", False):
                raise ImageError("Animowane obrazki nie są obsługiwane.")
            rgba = image.convert("RGBA")
    except ImageError:
        raise
    except Exception as error:  # Pillow rzuca różne wyjątki dla uszkodzonych plików
        raise ImageError("Nie udało się odczytać obrazka (plik uszkodzony?).") from error
    return Image.frombytes("RGBA", rgba.size, rgba.tobytes()), source_format


def is_standard_size(width: int, height: int) -> bool:
    """64×64 i 64×32 oraz ich wersje HD."""
    return width in STANDARD_WIDTHS and height in (width, width // 2)


def detect_model(image: Image.Image) -> str:
    """„classic”, „slim” albo „unknown”. Ta sama heurystyka co w skinview3d."""
    width, height = image.size
    if not is_standard_size(width, height):
        return "unknown"
    if height != width:
        return "classic"
    scale = width // 64
    # Obszary rąk, których model smukły nie używa.
    areas = [image.crop((x * scale, y * scale, (x + w) * scale, (y + h) * scale))
             for x, y, w, h in ((50, 16, 2, 4), (54, 20, 2, 12), (42, 48, 2, 4), (46, 52, 2, 12))]
    extrema = [area.getextrema() for area in areas]
    if any(alpha[0] < 255 for *_, alpha in extrema):
        return "slim"
    black = ((0, 0), (0, 0), (0, 0), (255, 255))
    white = ((255, 255),) * 4
    if all(value == black for value in extrema) or all(value == white for value in extrema):
        return "slim"
    return "classic"


def pixel_hash(image: Image.Image) -> str:
    """Skrót pikseli: ten sam obraz zapisany inaczej daje ten sam wynik."""
    header = b"NSK1" + image.width.to_bytes(2, "big") + image.height.to_bytes(2, "big")
    return hashlib.sha256(header + image.tobytes()).hexdigest()
