"""Pierwsze uruchomienie i zmiana klucza: zamiast edytować plik .env, odpowiada się na pytania w konsoli."""

import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from .config import ConfigError, load_settings
from .github_store import GitHubError, GitHubStore

Ask = Callable[[str], str]
Say = Callable[[str], None]
YES = ("t", "tak", "y", "yes")
# (nazwa skrótu, plik w folderze programu, argumenty, okno: 1 zwykłe, 7 zminimalizowane)
Shortcut = tuple[str, str, str, int]
SHORTCUTS: tuple[Shortcut, ...] = (("Norundria Skins", "start.bat", "", 1),
                                   ("Norundria Galeria", "galeria.bat", "", 1),
                                   ("Norundria w tle", "w_tle.bat", "", 7))
SHORTCUT_NAMES = "„Norundria Skins”, „Norundria Galeria” i „Norundria w tle”"
ICON = Path(__file__).parent / "web" / "static" / "ikona.ico"


def read_text(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1250", errors="replace")


def set_env_value(env_file: Path, key: str, value: str) -> None:
    """Wpisuje KEY=wartość w pliku .env, nie ruszając komentarzy i innych ustawień."""
    if re.search(r"[\s#\"']", value):
        value = '"' + value.replace('"', "") + '"'
    text = read_text(env_file) if env_file.is_file() else ""
    newline = "\r\n" if "\r\n" in text else "\n"
    line = f"{key}={value}"
    pattern = re.compile(rf"^[ \t]*(?:export[ \t]+)?{re.escape(key)}[ \t]*=[^\r\n]*", re.MULTILINE)
    if pattern.search(text):
        text = pattern.sub(lambda _: line, text, count=1)
    else:
        text = text.rstrip("\r\n") + (newline if text else "") + line + newline
    temporary = env_file.with_name(env_file.name + ".tmp")
    temporary.write_bytes(text.encode("utf-8"))
    temporary.replace(env_file)


def clean_token(raw: str) -> str:
    """Klucz z tego, co ktoś wkleił: bez spacji, cudzysłowów i ewentualnego „GITHUB_TOKEN=”."""
    token = raw.strip().strip("\"'<>").strip()
    for prefix in ("GITHUB_TOKEN=", "API_KEY=", "Bearer "):
        if token.upper().startswith(prefix.upper()):
            token = token[len(prefix):].strip().strip("\"'")
    return token


def ask_token(repo: str, branch: str, ask: Ask, say: Say,
              make_store: Callable[..., GitHubStore] | None = None) -> str | None:
    """Pyta o klucz aż do skutku. Zwraca sprawdzony klucz albo None, gdy ktoś zrezygnował."""
    make_store = make_store or GitHubStore
    while True:
        token = clean_token(ask("Wklej klucz i naciśnij Enter (sam Enter = bez klucza): "))
        if not token:
            return None
        if not re.fullmatch(r"[A-Za-z0-9_]{20,}", token):
            say("  × To nie wygląda na klucz. Klucz od administratora zaczyna się zwykle od github_pat_")
            continue
        say("  Sprawdzam klucz...")
        store = make_store(repo, branch, token)
        try:
            store.check_write()
        except GitHubError as error:
            if error.status is None:  # brak internetu: zapisujemy, sprawdzi się przy wysyłaniu
                say("  ! Nie udało się sprawdzić klucza (brak połączenia?). Zapisuję go mimo to.")
                return token
            say(f"  × {error}")
            continue
        valid = f" (ważny do {store.token_expiration})" if store.token_expiration else ""
        say(f"  √ Klucz działa i pozwala dodawać skiny{valid}.")
        return token


def clean_name(raw: str) -> str:
    return " ".join("".join(char for char in raw if char.isprintable() and char not in "\"'#").split())[:40]


NICK_INFO = ("Nick zapisuje się przy każdym dodanym skinie i jest widoczny publicznie. "
             "W galerii skiny są pogrupowane po nickach.")


def ask_nick(ask: Ask, say: Say, current: str = "") -> str:
    """Pyta o nick, aż ktoś go poda (bez nicku nie da się dodawać skinów). Sam Enter zostawia obecny."""
    while True:
        prompt = f"Nick (Enter = zostaw „{current}”): " if current else "Nick (np. ten z Minecrafta): "
        nick = clean_name(ask(prompt)) or current
        if nick:
            return nick
        say("  × Bez nicku nie da się dodawać skinów.")


def create_shortcuts(base_dir: Path, folder: Path | None = None,
                     items: tuple[Shortcut, ...] = SHORTCUTS) -> list[Path]:
    """Skróty do plików programu (domyślnie na pulpicie). Tylko Windows."""
    script = (
        "$shell = New-Object -ComObject WScript.Shell; "
        "$folder = if ($env:NS_FOLDER) { $env:NS_FOLDER } else { [Environment]::GetFolderPath('Desktop') }; "
        "foreach ($item in ($env:NS_ITEMS -split '\\|')) { "
        "  $name, $target, $arguments, $style = $item -split '>'; "
        "  $link = $shell.CreateShortcut((Join-Path $folder ($name + '.lnk'))); "
        "  $link.TargetPath = (Join-Path $env:NS_BASE $target); $link.WorkingDirectory = $env:NS_BASE; "
        "  $link.Arguments = $arguments; $link.WindowStyle = [int]$style; "
        "  if (Test-Path $env:NS_ICON) { $link.IconLocation = $env:NS_ICON }; "
        "  $link.Save(); Write-Output $link.FullName }"
    )
    environment = {**os.environ, "NS_BASE": str(base_dir), "NS_ICON": str(ICON), "NS_FOLDER": str(folder or ""),
                   "NS_ITEMS": "|".join(">".join(map(str, item)) for item in items)}
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                             "-Command", "[Console]::OutputEncoding = [Text.Encoding]::UTF8; " + script],
                            env=environment, capture_output=True, timeout=60)
    if result.returncode != 0:
        raise OSError(result.stderr.decode("utf-8", "replace").strip()[:300] or "PowerShell zwrócił błąd")
    return [Path(line) for line in result.stdout.decode("utf-8", "replace").splitlines() if line.strip()]


def confirm(ask: Ask, question: str, default: bool) -> bool:
    answer = ask(f"{question} [{'T/n' if default else 't/N'}] ").strip().lower()
    return answer in YES if answer else default


def first_run(base_dir: Path, ask: Ask, say: Say) -> None:
    """Tworzy .env ze wzoru i pyta o klucz, nick i skróty."""
    env_file = base_dir / ".env"
    example = base_dir / ".env.example"
    env_file.write_bytes(example.read_bytes() if example.is_file() else b"GITHUB_TOKEN=\n")
    say("\nWitaj w Norundria Skins! Trzy pytania na start (tylko za pierwszym razem).")
    try:
        settings = load_settings(base_dir)
    except ConfigError:
        return  # błąd w ustawieniach pokaże zwykły start
    try:
        say("\n1. Klucz dostępu od administratora pozwala dodawać skiny. Bez niego można tylko oglądać.")
        token = ask_token(settings.repo, settings.branch, ask, say)
        if token:
            set_env_value(env_file, "GITHUB_TOKEN", token)
        else:
            say("  Bez klucza. Dodasz go później poleceniem :klucz")
        say(f"\n2. Twój nick. {NICK_INFO}")
        if token:
            set_env_value(env_file, "UPLOADER_NAME", ask_nick(ask, say))
        else:
            say("  Bez klucza nick nie jest potrzebny. Podasz go razem z kluczem.")
        if sys.platform == "win32":
            say("")
            if confirm(ask, f"3. Utworzyć na pulpicie skróty {SHORTCUT_NAMES}?", True):
                try:
                    create_shortcuts(base_dir)
                    say("  √ Skróty są na pulpicie.")
                except (OSError, subprocess.SubprocessError) as error:
                    say(f"  × Nie udało się utworzyć skrótów: {error}")
    except (EOFError, KeyboardInterrupt):
        say("\n  Przerwano. Brakujące ustawienia uzupełnisz poleceniami :klucz i :nick")
        return
    say("\nGotowe. Pozostałe ustawienia: polecenie :ustawienia")
