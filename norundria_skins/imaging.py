"""Pobieranie i obróbka obrazów skinów."""

import hashlib
import html
import io
import ipaddress
import re
import socket
import time
from urllib.parse import urljoin, urlparse, urlunparse

import requests
from PIL import Image

MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024
# CustomNPC na serwerze (poza grą jednoosobową) nie pobiera skina, którego plik ma ponad 2 000 000 bajtów
# (ImageDownloadAlt w CustomNPCs 1.16.5). Dotyczy to praktycznie tylko dużych skinów HD.
MAX_SKIN_BYTES = 2_000_000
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
    """Problem z obrazkiem lub linkiem; komunikat jest przeznaczony dla użytkownika.

    temporary: serwer chwilowo nie odpowiada (warto spróbować później), a nie „pliku nie ma”.
    """

    def __init__(self, message: str = "", temporary: bool = False):
        super().__init__(message)
        self.temporary = temporary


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


def fetch_url(url: str, *, allow_private: bool = False, timeout: float = 15, attempts: int = 2) -> bytes:
    """Pobiera plik z publicznego adresu http(s), sprawdzając także każde przekierowanie.

    Gdy serwer chwilowo nie odpowiada (np. imgbb potrafi milczeć kilkanaście sekund), próbuje ponownie;
    attempts to liczba wszystkich prób.
    """
    for attempt in range(1, attempts + 1):
        try:
            return _fetch_once(url, allow_private, timeout)
        except ImageError as error:
            if not error.temporary or attempt == attempts:
                raise
            time.sleep(min(2 * attempt, 6))
    raise AssertionError("nieosiągalne")


def _fetch_once(url: str, allow_private: bool, timeout: float) -> bytes:
    current = url
    with requests.Session() as session:
        for _ in range(6):
            _check_url(current, allow_private)
            try:
                with session.get(current, headers=HEADERS, timeout=(min(timeout, 6), timeout), stream=True,
                                 allow_redirects=False) as response:
                    if response.status_code in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                        current = urljoin(current, response.headers["Location"])
                        continue
                    if response.status_code == 429 or response.status_code >= 500:
                        raise ImageError(f"Serwer odpowiedział błędem {response.status_code} (chwilowo nie działa). "
                                         "Spróbuj ponownie za chwilę.", temporary=True)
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
                    if not data:  # imgbb potrafi odpowiedzieć „OK” i nic nie przysłać
                        raise ImageError("Serwer z obrazkiem przysłał pusty plik. Spróbuj ponownie za chwilę.",
                                         temporary=True)
                    return bytes(data)
            except requests.RequestException as error:
                raise ImageError("Serwer z obrazkiem nie odpowiada (albo nie ma internetu). Spróbuj ponownie za chwilę.",
                                 temporary=True) from error
    raise ImageError("Zbyt wiele przekierowań.")


_META = re.compile(rb"<meta\b[^>]*>|<link\b[^>]*>", re.IGNORECASE)
_ATTR = re.compile(rb"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_PAGE_IMAGE_KEYS = (b"og:image:secure_url", b"og:image:url", b"og:image", b"twitter:image", b"twitter:image:src")


def looks_like_page(raw: bytes) -> bool:
    return detect_format(raw) == "unknown" and raw[:512].lstrip().startswith(b"<")


def find_page_image(page: bytes, page_url: str) -> str | None:
    """Adres głównego obrazka strony (og:image itp.), np. gdy ktoś skopiował link do strony imgur."""
    found = {}
    for tag in _META.finditer(page[:500_000]):
        attributes = {name.lower(): b"".join(values)  # dopasowuje się tylko jedna z trzech grup
                      for name, *values in _ATTR.findall(tag[0])}
        key = (attributes.get(b"property") or attributes.get(b"name") or b"").lower()
        if attributes.get(b"rel", b"").lower() == b"image_src":
            key = b"image_src"
        if attributes.get(b"content" if key != b"image_src" else b"href") and key not in found:
            found[key] = attributes[b"content" if key != b"image_src" else b"href"]
    for key in (*_PAGE_IMAGE_KEYS, b"image_src"):
        if key in found:
            url = urljoin(page_url, html.unescape(found[key].decode("utf-8", "replace")).strip())
            parts = urlparse(url)
            if parts.scheme not in ("http", "https"):
                continue
            if parts.hostname == "i.imgur.com":  # bez „?fb”, które daje pomniejszoną kopię
                url = urlunparse(parts._replace(query=""))
            return url
    return None


def fetch_image(url: str, **options) -> tuple[bytes, str]:
    """(dane, adres obrazka). Link do strony z obrazkiem zamienia na sam obrazek z tej strony."""
    raw = fetch_url(url, **options)
    if looks_like_page(raw):
        image_url = find_page_image(raw, url)
        if image_url and image_url != url:
            image = fetch_url(image_url, **options)
            if not looks_like_page(image):
                return image, image_url
    return raw, url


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
