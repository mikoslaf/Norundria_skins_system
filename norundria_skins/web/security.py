"""Ochrona lokalnego serwera przed innymi stronami otwartymi w tej samej przeglądarce.

Serwer słucha tylko na 127.0.0.1, ale dowolna strona w internecie może próbować wysłać do niego
zapytanie (CSRF) albo podszyć się nazwą domeny (DNS rebinding). Stąd kontrola Host i Origin.
"""

from collections.abc import Mapping

MAX_BODY = 8 * 1024 * 1024
CLIENT_HEADER = "x-requested-with"
CLIENT_VALUE = "norundria"

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    ),
}


def check_request(method: str, headers: Mapping[str, str], port: int) -> tuple[int, str] | None:
    """None, gdy zapytanie jest w porządku, inaczej (kod, komunikat)."""
    hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
    if headers.get("host", "").lower() not in hosts:
        return 403, "Niedozwolony adres."
    if method not in ("GET", "HEAD", "POST"):
        return 405, "Niedozwolona operacja."
    if method == "POST":
        origin = headers.get("origin")
        if origin and origin.lower() not in {f"http://{host}" for host in hosts}:
            return 403, "Zapytanie z innej strony zostało zablokowane."
        if headers.get(CLIENT_HEADER) != CLIENT_VALUE:
            return 403, "Zapytanie spoza strony programu zostało zablokowane."
        length = headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return 413, "Za duże dane (limit 8 MB)."
    return None
