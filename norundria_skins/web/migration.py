"""Migracja NPC z galerii (Narzędzia): wybór folderu, sprawdzanie w tle z postępem, potwierdzenie i wynik.

Pliki zmieniają się na miejscu, tak jak po :migruj w konsoli (moduł migrate), razem z kopią przed
zmianami. Naraz działa jedna migracja. Jej stan jest w pamięci programu, więc po zamknięciu karty
albo przejściu do galerii można wrócić do Narzędzi i zobaczyć postęp albo wynik.

Folder wybiera się oknem Windows (tkinter w osobnym procesie, więc okno nie blokuje serwera),
z listy światów i klonów znalezionych na tym komputerze albo wklejając ścieżkę.
"""

import json
import os
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .. import migrate, world
from ..config import Settings
from ..github_store import GitHubError
from ..imaging import ImageError
from ..migrate import MigrationPlan, MigrationReport
from ..uploader import Prepared, Uploader, UploadError

LIST_LIMIT = 200  # tyle pozycji każdej listy w podsumowaniu i wyniku; wszystko jest w raporcie
RECENT_LIMIT = 5
WORLDS_LIMIT = 30
RUNNING = ("scanning", "checking", "backup", "upload", "rewrite")
CANCELLABLE = ("scanning", "checking", "backup", "upload")  # do tej chwili żaden plik NPC się nie zmienił
UNEXPECTED = "Nieoczekiwany błąd. Szczegóły w pliku data/errors.log."
UNCHANGED = "Pliki NPC są bez zmian."
PICKER_TITLE = "Wybierz folder świata albo folder z klonami NPC"
NO_PICKER = "Nie udało się otworzyć okna wyboru folderu. Wklej ścieżkę folderu w pole obok przycisku."
PICKER_BUSY = "Okno wyboru folderu jest już otwarte. Jeśli go nie widać, sprawdź pasek zadań."
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW: bez czarnego okna (samo okno wyboru i tak się pokaże)

# Osobny proces: okno wyboru z biblioteki tkinter (w Windows to zwykłe okno systemowe wyboru folderu).
# Niewidoczne okno główne „zawsze na wierzchu” sprawia, że okno wyboru nie schowa się pod przeglądarką.
_PICKER = r"""
import sys
import tkinter
from tkinter import filedialog

root = tkinter.Tk()
root.withdraw()
root.attributes("-topmost", True)
root.update()
folder = filedialog.askdirectory(parent=root, title=sys.argv[1], initialdir=sys.argv[2] or None, mustexist=True)
root.destroy()
sys.stdout.buffer.write((folder or "").encode("utf-8"))
"""
_picking = threading.Lock()


class Conflict(Exception):
    """Druga migracja albo drugie okno wyboru naraz (serwer odpowiada 409)."""


class PickerError(UploadError):
    """Okna wyboru folderu nie da się pokazać (np. Python bez tkinter): wtedy wkleja się ścieżkę."""


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- foldery

def folder_from(text: str) -> Path:
    """Ścieżka z okna wyboru albo wklejona z Eksploratora („Kopiuj jako ścieżkę” dodaje cudzysłowy)."""
    cleaned = os.path.expandvars(text.strip().strip("\"'").strip())
    if not cleaned:
        raise UploadError("Wybierz folder albo wklej jego ścieżkę.")
    folder = Path(cleaned).expanduser()
    if not folder.is_absolute():
        raise UploadError("Podaj pełną ścieżkę folderu, np. C:\\Serwer\\world.")
    if folder.is_file() and folder.name.lower() == "level.dat":
        folder = folder.parent  # ktoś wskazał plik świata zamiast jego folderu
    if folder.is_file():
        raise UploadError(f"To plik, a nie folder: {folder}. Wybierz folder, w którym on leży.")
    if not folder.is_dir():
        raise UploadError(f"Nie ma takiego folderu: {folder}")
    return folder


def _children(folder: Path) -> list[Path]:
    try:
        return sorted(child for child in folder.iterdir() if child.is_dir())
    except OSError:
        return []


def game_folders(environ=None, home: Path | None = None) -> list[tuple[str, Path]]:
    """Foldery gry na tym komputerze: zwykły launcher (.minecraft), Prism Launcher, Modrinth i CurseForge."""
    environ = os.environ if environ is None else environ
    home = home or Path.home()
    roots: list[tuple[str, Path]] = []
    appdata = environ.get("APPDATA")
    if appdata:
        roots.append(("Minecraft", Path(appdata) / ".minecraft"))
        for instance in _children(Path(appdata) / "PrismLauncher" / "instances"):
            roots += [(f"Prism Launcher: {instance.name}", instance / name) for name in (".minecraft", "minecraft")]
        roots += [(f"Modrinth: {profile.name}", profile) for profile in _children(Path(appdata) / "ModrinthApp" / "profiles")]
    else:
        roots.append(("Minecraft", home / ".minecraft"))
    for instance in _children(home / "curseforge" / "minecraft" / "Instances"):
        roots.append((f"CurseForge: {instance.name}", instance))
    return [(label, root) for label, root in roots if root.is_dir()]


def _modified(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes")
    except OSError:
        return ""


def _newest_first(worlds: list[Path]) -> list[Path]:
    return sorted(worlds, key=lambda folder: _modified(folder / "level.dat"), reverse=True)


def _choice(folder: Path, kind: str, name: str = "") -> dict:
    return {"path": str(folder), "kind": kind, "name": name or folder.name}


def _clones_in(root: Path) -> list[dict]:
    clones = root / "customnpcs" / "clones"
    return [_choice(clones, "clones", str(Path("customnpcs") / "clones"))] if clones.is_dir() else []


class Recent:
    """Ostatnio sprawdzane foldery (np. świat pobrany z serwera), żeby nie wybierać ich za każdym razem."""

    def __init__(self, data_dir: Path):
        self.path = data_dir / "migracje" / "ostatnie.json"

    def load(self) -> list[Path]:
        try:
            items = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(items, list):
            return []
        return [Path(item) for item in items if isinstance(item, str) and Path(item).is_dir()][:RECENT_LIMIT]

    def add(self, folder: Path) -> None:
        key = os.path.normcase(str(folder))
        items = [str(folder)] + [str(item) for item in self.load() if os.path.normcase(str(item)) != key]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(items[:RECENT_LIMIT], ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass  # lista ostatnich to tylko wygoda


def places(settings: Settings, recent: Recent) -> list[dict]:
    """Foldery do wyboru jednym kliknięciem: ostatnio sprawdzane, światy i klony gry, NPC_FOLDER z .env."""
    found = []

    def add(folder: Path, kind: str, where: str, group: str) -> None:
        stamp = _modified(folder / "level.dat" if kind == "world" else folder)
        found.append({"path": str(folder), "name": folder.name, "kind": kind, "where": where, "group": group,
                      "modified": stamp})

    for folder in recent.load():
        kind = "world" if world.is_world(folder) else "clones" if folder.name.lower() == "clones" else "folder"
        add(folder, kind, "", "recent")
    for where, root in game_folders():
        for folder in _newest_first(world.worlds_inside(root / "saves"))[:WORLDS_LIMIT]:
            add(folder, "world", where, "worlds")
        if (root / "customnpcs" / "clones").is_dir():
            add(root / "customnpcs" / "clones", "clones", where, "clones")
    if settings.npc_folder and settings.npc_folder.is_dir():
        folder = settings.npc_folder
        add(folder, "world" if world.is_world(folder) else "clones", "NPC_FOLDER w pliku .env", "settings")
    unique, seen = [], set()
    for item in found:
        key = os.path.normcase(os.path.abspath(item["path"]))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def inspect(folder: Path) -> dict:
    """Co jest w wybranym folderze: świat, a jeśli nie, to światy i klony w środku do wyboru."""
    is_world = world.is_world(folder)
    choices = []
    if not is_world:
        choices = [_choice(item, "world") for item in world.worlds_inside(folder)]
        choices += [_choice(item, "world", str(Path("saves") / item.name))
                    for item in _newest_first(world.worlds_inside(folder / "saves"))[:WORLDS_LIMIT]]
        choices += _clones_in(folder)
        if folder.name.lower() == "customnpcs" and (folder / "clones").is_dir():
            choices.append(_choice(folder / "clones", "clones"))
    return {"folder": str(folder), "name": folder.name, "kind": "world" if is_world else "folder",
            "server": (folder / "server.properties").is_file(), "choices": choices}


def related(folder: Path, is_world: bool) -> list[dict]:
    """Co jeszcze warto naprawić obok: klony przy świecie albo pozostałe światy serwera."""
    if is_world:
        found = _clones_in(folder.parent) + _clones_in(folder.parent.parent)  # serwer: obok; gra: nad saves
        if (folder.parent / "server.properties").is_file():  # np. world_nether obok world
            found += [_choice(item, "world") for item in world.worlds_inside(folder.parent) if item != folder]
        return found
    root = folder.parent.parent if folder.parent.name.lower() == "customnpcs" else folder.parent
    if (root / "server.properties").is_file():
        return [_choice(item, "world") for item in world.worlds_inside(root)]
    return []


def choose_folder(initial: str = "", title: str = PICKER_TITLE) -> str:
    """Pokazuje okno wyboru folderu i czeka na wybór. Pusty napis: ktoś zamknął okno bez wyboru.
    Okno jest jedno naraz, także dla naprawy klonów."""
    if not _picking.acquire(blocking=False):
        raise Conflict(PICKER_BUSY)
    try:
        start = initial.strip().strip("\"'")
        start = start if start and Path(start).is_absolute() and Path(start).is_dir() else ""
        try:
            result = subprocess.run([sys.executable, "-I", "-c", _PICKER, title, start], capture_output=True,
                                    timeout=3600, creationflags=_NO_WINDOW if sys.platform == "win32" else 0)
        except (OSError, subprocess.SubprocessError) as error:
            raise PickerError(NO_PICKER) from error
        if result.returncode != 0:
            raise PickerError(NO_PICKER)
        chosen = result.stdout.decode("utf-8", errors="replace").strip()
        return str(Path(chosen)) if chosen else ""  # tkinter podaje ukośniki „/”
    finally:
        _picking.release()


def open_path(path: Path) -> None:
    """Folder w Eksploratorze albo plik (raport CSV) w domyślnym programie, np. w Excelu."""
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606 - ścieżka pochodzi z migracji, nie z przeglądarki
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- podsumowanie i wynik

def _where(plan: MigrationPlan, url: str) -> list[str]:
    return [place.label for place in plan.links[url][:3]]


def _skin(plan: MigrationPlan, url: str, item: Prepared) -> dict:
    return {"name": item.name, "url": url, "size": f"{item.width}×{item.height}", "places": len(plan.links[url]),
            "where": _where(plan, url)}


def _broken(plan: MigrationPlan, url: str, reason: str) -> dict:
    return {"url": url, "reason": reason, "places": len(plan.links[url]), "where": _where(plan, url)}


def describe(plan: MigrationPlan) -> dict:
    """To samo, co konsola pokazuje przed pytaniem „Zamienić linki?”, z listami do rozwinięcia."""
    standard, unusual = plan.selected(False), plan.unusual
    sample = next(iter(unusual.values()), None)
    return {
        "world": plan.world, "files": plan.files, "places": plan.places, "links": len(plan.links),
        "move": [_skin(plan, url, item) for url, item in list(standard.items())[:LIST_LIMIT]],
        "move_count": len(standard),
        "unusual": [_skin(plan, url, item) for url, item in list(unusual.items())[:LIST_LIMIT]],
        "unusual_count": len(unusual), "unusual_sample": f"{sample.width}×{sample.height}" if sample else "",
        "own": len(plan.own), "invalid": len(plan.invalid),
        "dead": [_broken(plan, url, reason) for url, reason in list(plan.dead.items())[:LIST_LIMIT]],
        "dead_count": len(plan.dead),
        "busy": [_broken(plan, url, reason) for url, reason in list(plan.busy.items())[:LIST_LIMIT]],
        "busy_count": len(plan.busy),
        "unreadable": [{"where": where, "reason": reason} for where, reason in plan.unreadable[:LIST_LIMIT]],
        "unreadable_count": len(plan.unreadable),
        "worlds_inside": [] if plan.world else [_choice(item, "world") for item in world.worlds_inside(plan.folder)],
    }


def outcome(plan: MigrationPlan, report: MigrationReport, nothing: bool = False) -> dict:
    def relative(path: Path) -> str:
        try:
            return str(path.relative_to(plan.folder))
        except ValueError:
            return str(path)

    return {
        "nothing": nothing, "world": plan.world, "moved": report.moved, "entries": report.entries,
        "files_changed": report.files_changed,
        "changed": [relative(path) for path in report.changed_files[:LIST_LIMIT]],
        "changed_count": len(report.changed_files),
        "failed": [{"file": relative(path), "reason": reason} for path, reason in list(report.failed.items())[:LIST_LIMIT]],
        "failed_count": len(report.failed),
        "backup": str(report.backup) if report.backup else "", "report": str(report.report) if report.report else "",
        "dead": len(plan.dead), "busy": len(plan.busy),
    }


# ---------------------------------------------------------------- praca w tle

@dataclass
class Job:
    folder: Path
    world: bool
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    stage: str = "scanning"  # RUNNING, potem: ready, done, failed, cancelled
    done: int = 0
    total: int = 0
    error: str = ""
    backup: str = ""  # kopia zrobiona przed przerwaniem albo błędem (pliki NPC bez zmian)
    plan: MigrationPlan | None = None
    summary: dict | None = None
    result: dict | None = None
    related: list[dict] = field(default_factory=list)
    stop: threading.Event = field(default_factory=threading.Event)


class Migrations:
    """Jedna migracja naraz, w osobnym wątku. Strona co chwilę pyta o stan (snapshot)."""

    def __init__(self, uploader: Uploader, data_dir: Path, on_error: Callable[[BaseException], None]):
        self.uploader = uploader
        self.recent = Recent(data_dir)
        self.on_error = on_error
        self.job: Job | None = None
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        with self._lock:
            return bool(self.job and self.job.stage in RUNNING)

    def snapshot(self) -> dict | None:
        with self._lock:
            job = self.job
            if job is None:
                return None
            return {
                "id": job.id, "folder": str(job.folder), "name": job.folder.name, "world": job.world,
                "stage": job.stage, "done": job.done, "total": job.total, "running": job.stage in RUNNING,
                "cancellable": job.stage in CANCELLABLE, "cancelling": job.stop.is_set() and job.stage in RUNNING,
                "error": job.error, "backup": job.backup, "result": job.result,
                "summary": job.summary if job.stage == "ready" else None,  # strona pyta co chwilę: bez list
                "related": job.related,
            }

    def scan(self, folder: Path) -> dict | None:
        """Sprawdza folder (nic nie zmienia). Zastępuje skończoną albo czekającą na potwierdzenie migrację."""
        with self._lock:
            if self.job and self.job.stage in RUNNING:
                raise Conflict("Inna migracja właśnie trwa. Poczekaj, aż się skończy, albo ją przerwij.")
            self.job = job = Job(folder, world.is_world(folder))
        self.recent.add(folder)
        threading.Thread(target=self._scan, args=(job,), daemon=True, name="migracja-sprawdzanie").start()
        return self.snapshot()

    def apply(self, job_id: str, include_unusual: bool) -> dict | None:
        with self._lock:
            job = self.job
            if job is None or job.id != job_id or job.stage != "ready":
                raise Conflict("Ta migracja nie czeka już na potwierdzenie. Sprawdź folder jeszcze raz.")
            job.stage, job.done, job.total = "backup", 0, 0
        threading.Thread(target=self._apply, args=(job, include_unusual), daemon=True, name="migracja-zmiany").start()
        return self.snapshot()

    def cancel(self) -> dict | None:
        """Przerywa sprawdzanie albo wysyłanie; po rozpoczęciu zamiany linków w plikach już się nie da."""
        with self._lock:
            if self.job and self.job.stage in CANCELLABLE:
                self.job.stop.set()
        return self.snapshot()

    def dismiss(self) -> None:
        with self._lock:
            if self.job and self.job.stage in RUNNING:
                raise Conflict("Migracja jeszcze trwa. Poczekaj, aż się skończy, albo ją przerwij.")
            self.job = None

    def target(self, what: str) -> Path | None:
        """Kopia, raport albo folder bieżącej migracji, do otwarcia w Eksploratorze (tylko te ścieżki)."""
        with self._lock:
            job = self.job
            if job is None:
                return None
            result = job.result or {}
            path = {"folder": str(job.folder), "backup": result.get("backup") or job.backup,
                    "report": result.get("report", "")}.get(what, "")
        return Path(path) if path and Path(path).exists() else None

    # ------------------------------------------------------------ wątki

    def _set(self, job: Job, **changes) -> None:
        with self._lock:
            for name, value in changes.items():
                setattr(job, name, value)

    def _progress(self, job: Job, stage: str, done: int, total: int) -> None:
        if job.stop.is_set():
            raise Cancelled
        self._set(job, stage=stage, done=done, total=total)

    def _fail(self, job: Job, error: BaseException, before_changes: bool) -> None:
        if isinstance(error, (UploadError, ImageError, GitHubError)):
            message = str(error)
        elif isinstance(error, OSError):
            message = f"Błąd dostępu do pliku: {error.strerror or error}" + (f" ({error.filename})" if error.filename else "")
        else:
            self.on_error(error)
            message = UNEXPECTED
        if before_changes:
            message += f" {UNCHANGED}"
        self._set(job, stage="failed", error=message, plan=None, backup=self._backup(job))

    @staticmethod
    def _backup(job: Job) -> str:
        return str(job.plan.backup) if job.plan and job.plan.backup else ""

    def _scan(self, job: Job) -> None:
        try:
            plan = migrate.analyze(self.uploader, job.folder,
                                   lambda done, total: self._progress(job, "checking", done, total),
                                   lambda done, total: self._progress(job, "scanning", done, total))
            if job.stop.is_set():
                raise Cancelled
            summary = describe(plan)
            if plan.selected(True):
                self._set(job, stage="ready", plan=plan, summary=summary, done=0, total=0)
                return
            report = migrate.apply(self.uploader, plan)  # nic do przeniesienia: sam raport, jak w konsoli
            self._set(job, stage="done", summary=summary, result=outcome(plan, report, nothing=True),
                      related=related(job.folder, job.world))
        except Cancelled:
            self._set(job, stage="cancelled")
        except Exception as error:  # noqa: BLE001 - każdy błąd ma trafić na stronę, a nie zabić wątek po cichu
            self._fail(job, error, before_changes=True)

    def _apply(self, job: Job, include_unusual: bool) -> None:
        def stage(name: str) -> None:
            if job.stop.is_set():  # ostatnia chwila przed zmianą plików NPC
                raise Cancelled
            self._set(job, stage=name, done=0, total=0)

        try:
            report = migrate.apply(self.uploader, job.plan, include_unusual,
                                   lambda done, total: self._progress(job, "upload", done, total), stage)
        except Cancelled:
            self._set(job, stage="cancelled", backup=self._backup(job), plan=None)
        except Exception as error:  # noqa: BLE001
            self._fail(job, error, before_changes=job.stage != "rewrite")
        else:
            self._set(job, stage="done", result=outcome(job.plan, report), plan=None,
                      related=related(job.folder, job.world))
