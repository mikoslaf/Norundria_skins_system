"""Kolory frakcji: nazwane kolory (np. „Granat straży”) do edytora skinów.

Dzięki nim różne NPC jednej frakcji dostają dokładnie ten sam odcień. Zapisane na tym komputerze
w data/kolory_frakcji.json, więc przetrwają aktualizację programu i zmianę przeglądarki.
"""

import json
import os
import re
import threading
from pathlib import Path

FILE_NAME = "kolory_frakcji.json"
MAX_COLOURS = 60
MAX_NAME = 40
_HEX = re.compile(r"#[0-9a-f]{6}")


class FactionError(Exception):
    """Komunikat przeznaczony dla użytkownika."""


def clean_name(value: str) -> str:
    """Nazwa bez znaków sterujących i podwójnych spacji, najwyżej MAX_NAME znaków."""
    printable = "".join(char for char in str(value) if char.isprintable())
    return " ".join(printable.split())[:MAX_NAME]


def clean(items) -> list[dict]:
    """Poprawne wpisy {name, hex} w tej samej kolejności; powtórzona nazwa (bez względu na wielkość liter) zostaje
    tylko raz, pierwsza."""
    result: list[dict] = []
    seen: set[str] = set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        name = clean_name(item.get("name", ""))
        colour = str(item.get("hex", "")).lower()
        if not name or not _HEX.fullmatch(colour) or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        result.append({"name": name, "hex": colour})
    return result[:MAX_COLOURS]


class FactionColours:
    def __init__(self, data_dir: Path):
        self.path = data_dir / FILE_NAME
        self._lock = threading.Lock()

    def load(self) -> list[dict]:
        """Zapisane kolory; brak pliku albo plik uszkodzony to pusta lista (nic się nie psuje)."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return clean(data.get("colours") if isinstance(data, dict) else None)

    def save(self, items: list[dict]) -> list[dict]:
        """Zastępuje całą listę. Zapis przez plik tymczasowy, więc awaria w trakcie nie zostawi połowy pliku."""
        colours = clean(items)
        text = json.dumps({"colours": colours}, ensure_ascii=False, indent=2)
        temporary = self.path.with_name(self.path.name + ".tmp")
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with temporary.open("w", encoding="utf-8") as handle:
                    handle.write(text)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, self.path)
            except OSError as error:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
                raise FactionError(
                    f"Nie udało się zapisać kolorów frakcji na dysku ({error.strerror or error}).") from error
        return colours
