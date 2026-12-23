"""Ustawienia programu z pliku .env.

Plik czytamy sami (bez python-dotenv), żeby ukośniki w ścieżkach Windows zostały dosłownie.
Zmienne środowiskowe NORUNDRIA_<NAZWA> mają pierwszeństwo (przydatne w testach).
"""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from .hotkey import DEFAULT as DEFAULT_HOTKEY
from .hotkey import Hotkey, parse_hotkey
from .naming import normalize_folder

LINK_STYLES = ("raw", "commit", "jsdelivr")
_TOKEN_PREFIXES = ("github_pat_", "ghp_", "gho_")


class ConfigError(Exception):
    """Błąd w pliku .env; komunikat jest przeznaczony dla użytkownika."""


@dataclass(frozen=True)
class Settings:
    base_dir: Path
    token: str = ""
    skin_folder: str = "npc"
    uploader_name: str = ""
    npc_folder: Path | None = None
    web_port: int = 8765
    repo: str = "mikoslaf/Norundria_skins"
    branch: str = "main"
    link_style: str = "commit"  # przypięty do commita: podmiana pliku w repo nie zmieni skina NPC
    copy_to_clipboard: bool = True
    check_updates: bool = True
    session_reports: bool | None = None  # zakładka Sesje; None: tylko u właściciela repozytorium ze skinami
    hotkey: Hotkey | None = parse_hotkey(DEFAULT_HOTKEY)
    data_dir: Path = Path("data")
    warnings: tuple[str, ...] = ()

    @property
    def env_file(self) -> Path:
        return self.base_dir / ".env"

    def with_folder(self, folder: str) -> "Settings":
        return replace(self, skin_folder=normalize_folder(folder))


def parse_env(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif value.startswith("#"):
            value = ""
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        values[key.strip().removeprefix("export ").strip()] = value
    return values


def _read(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:  # Notatnik zapisujący w ANSI
        return data.decode("cp1250", errors="replace")


def read_env_file(path: Path) -> dict[str, str]:
    """Same wartości z pliku, bez zmiennych środowiskowych."""
    return parse_env(_read(path)) if path.is_file() else {}


def _flag(values: dict, key: str, default: bool | None) -> bool | None:
    raw = values.get(key, "").lower()
    if not raw:
        return default
    if raw in ("true", "1", "tak", "yes"):
        return True
    if raw in ("false", "0", "nie", "no"):
        return False
    raise ConfigError(f"{key}: wpisz true albo false (jest „{raw}”).")


def load_settings(base_dir: Path, environ: Mapping[str, str] | None = None) -> Settings:
    environ = os.environ if environ is None else environ
    env_file = base_dir / ".env"
    values = parse_env(_read(env_file)) if env_file.is_file() else {}
    values.update({key.removeprefix("NORUNDRIA_"): value for key, value in environ.items()
                   if key.startswith("NORUNDRIA_")})
    warnings = []

    token = values.get("GITHUB_TOKEN", "")
    legacy = values.get("API_KEY", "")
    if legacy:
        if not token and legacy.startswith(_TOKEN_PREFIXES):
            token = legacy
            warnings.append("W pliku .env klucz GitHuba jest wpisany jako API_KEY. Zmień nazwę na GITHUB_TOKEN.")
        else:
            warnings.append("Linia API_KEY w pliku .env (stary klucz imgbb) nie jest już używana. Możesz ją usunąć.")
    if token and not re.fullmatch(r"[A-Za-z0-9_]+", token):
        raise ConfigError("GITHUB_TOKEN zawiera niedozwolone znaki. Wklej sam klucz, bez spacji i cudzysłowów.")

    try:
        folder = normalize_folder(values.get("SKIN_FOLDER") or "npc")
    except ValueError as error:
        raise ConfigError(f"SKIN_FOLDER: {error}") from error

    port = values.get("WEB_PORT") or "8765"
    if not port.isdigit() or not 1024 <= int(port) <= 65535:
        raise ConfigError(f"WEB_PORT: podaj liczbę od 1024 do 65535 (jest „{port}”).")

    repo = values.get("GITHUB_REPO") or Settings.repo
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ConfigError(f"GITHUB_REPO: oczekiwano „właściciel/nazwa” (jest „{repo}”).")
    branch = values.get("GITHUB_BRANCH") or Settings.branch
    if not re.fullmatch(r"[\w./-]+", branch):
        raise ConfigError(f"GITHUB_BRANCH: nieprawidłowa nazwa gałęzi „{branch}”.")

    link_style = (values.get("LINK_STYLE") or Settings.link_style).lower()
    if link_style not in LINK_STYLES:
        raise ConfigError(f"LINK_STYLE: wpisz raw, commit albo jsdelivr (jest „{link_style}”).")

    try:
        hotkey = parse_hotkey(values.get("HOTKEY", DEFAULT_HOTKEY))
    except ValueError as error:
        raise ConfigError(f"HOTKEY: {error}") from error

    npc_folder = values.get("NPC_FOLDER", "")
    data_dir = Path(values.get("DATA_DIR") or "data")

    return Settings(
        base_dir=base_dir,
        token=token,
        skin_folder=folder,
        uploader_name=" ".join(values.get("UPLOADER_NAME", "").split())[:40],
        npc_folder=Path(npc_folder) if npc_folder else None,
        web_port=int(port),
        repo=repo,
        branch=branch,
        link_style=link_style,
        copy_to_clipboard=_flag(values, "COPY_TO_CLIPBOARD", True),
        check_updates=_flag(values, "CHECK_UPDATES", True),
        session_reports=_flag(values, "SESSION_REPORTS", None),
        hotkey=hotkey,
        data_dir=data_dir if data_dir.is_absolute() else base_dir / data_dir,
        warnings=tuple(warnings),
    )
