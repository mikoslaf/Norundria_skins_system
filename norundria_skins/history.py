"""Pliki CSV czytelne w polskim Excelu (średnik, UTF-8 z BOM)."""

import csv
from datetime import datetime
from pathlib import Path

HISTORY_FIELDS = ("data", "zrodlo", "link", "folder", "nazwa", "uwagi")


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


def read_history(data_dir: Path, limit: int = 200) -> list[dict]:
    """Najnowsze wpisy na początku."""
    path = data_dir / "history.csv"
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    return rows[::-1][:limit]
