"""Pytania w konsoli (klucz, nick, skróty) i pomoce do pliku .env. Na stronie galerii to samo robi
ekran powitalny; konsola pyta tylko wtedy, gdy uruchomiono ją pierwszą."""

import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from . import CODE_REPO
from .github_store import GitHubError, GitHubStore

Ask = Callable[[str], str]
Say = Callable[[str], None]
YES = ("t", "tak", "y", "yes")
# (nazwa skrótu, plik w folderze programu, argumenty, okno: 1 zwykłe, 7 zminimalizowane)
Shortcut = tuple[str, str, str, int]
# Galeria startuje w tle (okno zminimalizowane tylko na chwilę), konsola w zwykłym oknie.
SHORTCUTS: tuple[Shortcut, ...] = (("Norundria Skins", "galeria.bat", "", 7),
                                   ("Norundria konsola", "start.bat", "", 1))
SHORTCUT_NAMES = "„Norundria Skins” (galeria) i „Norundria konsola”"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]{20,}")
WELCOME = "\nWitaj w Norundria Skins! Najwygodniej korzysta się z galerii w przeglądarce (wpisz :g)."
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


NOT_A_TOKEN = "To nie wygląda na klucz. Klucz od administratora zaczyna się zwykle od github_pat_"
OFFLINE = "Nie udało się sprawdzić klucza: brak połączenia z GitHubem. Sprawdź internet i spróbuj jeszcze raz."


def check_token(repo: str, branch: str, token: str,
                make_store: Callable[..., GitHubStore] | None = None) -> GitHubStore:
    """Sprawdza na GitHubie, czy klucz pozwala dodawać skiny (niczego nie zmieniając). Zwraca magazyn
    z datą ważności klucza; zły klucz albo brak internetu to GitHubError z wyjaśnieniem."""
    store = (make_store or GitHubStore)(repo, branch, token)
    try:
        store.check_write()
    except GitHubError as error:
        if error.status is None:
            raise GitHubError(OFFLINE) from error
        raise
    return store


# Klucz do skinów to klucz fine-grained tylko do repozytorium skinów (PORADNIK, rozdział o kluczach). Klucz
# z szerszym dostępem program przyjmuje, ale ostrzega: zapis w repo kodu pozwoliłby zmienić program,
# a klucz klasyczny działa we wszystkich repozytoriach administratora.
FINE_GRAINED = "github_pat_"
BROAD_KEY = ("To nie jest klucz z ograniczonym dostępem (taki zaczyna się od github_pat_), więc może działać też "
             "w innych repozytoriach administratora. Program działa, ale poproś administratora o nowy klucz "
             "tylko do repozytorium skinów.")
CODE_KEY = ("Ten klucz pozwala też zmieniać kod programu (repozytorium {repo}). Program działa, ale poproś "
            "administratora o nowy klucz tylko do repozytorium skinów.")


def code_access(token: str, make_store: Callable[..., GitHubStore] | None = None) -> bool | None:
    """Czy klucz pozwala pisać w repozytorium z kodem programu. Sprawdza tak jak check_token, niczego nie
    zmieniając (pusty obiekt git bez gałęzi). None: nie wiadomo (brak internetu albo kłopot po stronie GitHuba)."""
    store = (make_store or GitHubStore)(CODE_REPO, "main", token)
    try:
        store.check_write()
    except GitHubError as error:
        return None if error.status is None or error.status >= 429 else False
    return True


def key_warnings(token: str, code_write: bool | None) -> list[str]:
    """Ostrzeżenia o kluczu z szerszym dostępem, niż program potrzebuje (z takim program działa dalej)."""
    warnings = [] if not token or token.startswith(FINE_GRAINED) else [BROAD_KEY]
    if token and code_write:
        warnings.append(CODE_KEY.format(repo=CODE_REPO))
    return warnings


def ask_token(repo: str, branch: str, ask: Ask, say: Say,
              make_store: Callable[..., GitHubStore] | None = None) -> str | None:
    """Pyta o klucz aż do skutku. Zwraca sprawdzony klucz albo None, gdy ktoś zostawił to na później.
    Klucz musi przejść sprawdzenie na GitHubie: bez internetu nie zapisujemy go na ślepo."""
    while True:
        token = clean_token(ask("Wklej klucz i naciśnij Enter (sam Enter = później): "))
        if not token:
            return None
        if not TOKEN_PATTERN.fullmatch(token):
            say(f"  × {NOT_A_TOKEN}")
            continue
        say("  Sprawdzam klucz...")
        try:
            store = check_token(repo, branch, token, make_store)
        except GitHubError as error:
            say(f"  × {error}")
            continue
        valid = f" (ważny do {store.token_expiration})" if store.token_expiration else ""
        say(f"  √ Klucz działa i pozwala dodawać skiny{valid}.")
        return token


def clean_name(raw: str) -> str:
    return " ".join("".join(char for char in raw if char.isprintable() and char not in "\"'#").split())[:40]


NICK_INFO = ("Nick zapisuje się przy każdym dodanym skinie i jest widoczny publicznie. "
             "W galerii skiny są pogrupowane po nickach. Wpisujesz go raz, więc sprawdź, czy jest dobrze napisany.")


def ask_nick(ask: Ask, say: Say, current: str = "") -> str:
    """Pyta o nick, aż ktoś go poda (bez nicku nie da się dodawać skinów). Sam Enter zostawia obecny."""
    while True:
        prompt = f"Nick (Enter = zostaw „{current}”): " if current else "Nick (np. ten z Minecrafta): "
        nick = clean_name(ask(prompt)) or current
        if nick.startswith(":"):  # polecenie wpisane zamiast nicku: rezygnacja, a nie nick „:koniec”
            raise EOFError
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


def desktop_shortcuts_missing() -> bool:
    """Czy na pulpicie brakuje któregoś skrótu programu (tylko Windows)."""
    if sys.platform != "win32":
        return False
    from .tray import CSIDL_DESKTOPDIRECTORY, special_folder

    try:
        desktop = special_folder(CSIDL_DESKTOPDIRECTORY)
    except OSError:
        return False
    return not all((desktop / f"{name}.lnk").is_file() for name, *_ in SHORTCUTS)


def confirm(ask: Ask, question: str, default: bool) -> bool:
    answer = ask(f"{question} [{'T/n' if default else 't/N'}] ").strip().lower()
    return answer in YES if answer else default


def create_env(base_dir: Path) -> bool:
    """Tworzy .env ze wzoru, jeśli go nie ma. Klucz i nick są osobno, w pliku konta (account.py).
    Zwraca True, gdy plik powstał (pierwsze uruchomienie)."""
    env_file = base_dir / ".env"
    if env_file.is_file():
        return False
    example = base_dir / ".env.example"
    env_file.write_bytes(example.read_bytes() if example.is_file() else b"SKIN_FOLDER=npc\n")
    return True


def offer_shortcuts(base_dir: Path, ask: Ask, say: Say) -> None:
    """Pytanie o skróty na pulpicie (tylko Windows)."""
    if sys.platform != "win32":
        return
    if confirm(ask, f"Utworzyć na pulpicie skróty {SHORTCUT_NAMES}?", True):
        try:
            create_shortcuts(base_dir)
            say("  √ Skróty są na pulpicie.")
        except (OSError, subprocess.SubprocessError) as error:
            say(f"  × Nie udało się utworzyć skrótów: {error}")
