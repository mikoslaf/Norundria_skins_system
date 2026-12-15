"""Pliki CSV czytelne w polskim Excelu (średnik, UTF-8 z BOM)."""

import csv
from datetime import datetime
from pathlib import Path

HISTORY_FIELDS = ("data", "zrodlo", "link", "folder", "nazwa", "uwagi")
PER_PAGE = 50  # wpisów na stronie historii w galerii: kilkaset wierszy naraz to długie czekanie


def _safe(value) -> str:
    """Chroni przed formułami Excela wstrzykniętymi w nazwie lub linku."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def write_csv(path: Path, header: tuple[str, ...], rows: list[tuple], *, append: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not (append and path.is_file())
    with path.open("w" if new_file else "a", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter=";")
        if new_file:
            writer.writerow(header)
        writer.writerows([[_safe(value) for value in row] for row in rows])


def record(data_dir: Path, source: str, link: str, folder: str, name: str, note: str = "") -> None:
    row = (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), source, link, folder, name, note)
    try:
        write_csv(data_dir / "history.csv", HISTORY_FIELDS, [row], append=True)
    except OSError:
        pass  # np. plik otwarty w Excelu: historia nie może zatrzymać wysyłania


def _newest_first(data_dir: Path) -> list[dict]:
    path = data_dir / "history.csv"
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    return rows[::-1]


def read_history(data_dir: Path, limit: int = 200) -> list[dict]:
    """Najnowsze wpisy na początku."""
    return _newest_first(data_dir)[:limit]


def history_page(data_dir: Path, page: int, per_page: int = PER_PAGE) -> dict:
    """Jedna strona historii, liczona od 1; na pierwszej są najnowsze wpisy. Numer spoza zakresu daje
    najbliższą istniejącą stronę (np. zapamiętany numer, gdy wpisów jest mniej)."""
    rows = _newest_first(data_dir)
    pages = max(1, -(-len(rows) // per_page))
    page = min(max(page, 1), pages)
    start = (page - 1) * per_page
    return {"rows": rows[start:start + per_page], "page": page, "pages": pages, "total": len(rows),
            "per_page": per_page}
