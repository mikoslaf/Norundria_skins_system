"""Zamiana linków do skinów w plikach klonów CustomNPC na linki z GitHuba.

Pliki klonów to tekstowy zapis NBT (np. 1b), nie czysty JSON, więc ich nie parsujemy. Podmieniamy
wyłącznie bajty adresu w polach "SkinUrl"; reszta pliku (kodowanie, końce linii) zostaje bez zmian.
"""

import os
import re
import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import history, imaging
from .naming import is_own_link
from .uploader import Prepared, Uploader, UploadError

SKIN_URL = re.compile(rb'"SkinUrl"\s*:\s*"((?:[^"\\\r\n]|\\.)*)"')
REPORT_FIELDS = ("plik", "stary link", "nowy link", "status")


def npc_name(path: Path) -> str:
    """Nazwa z pliku klonu bez znaków, którymi ktoś ustawiał kolejność w Mob Clonerze („!!!Kowal”, „.Kowal”)."""
    return path.stem.lstrip("!._-#~ ")


def name_source(paths: list[Path]) -> Path:
    """Plik, z którego bierzemy nazwę: pierwszy z prawdziwą nazwą (nie same wykrzykniki)."""
    return next((path for path in paths if any(char.isalnum() for char in npc_name(path))), paths[0])


def _url(raw: bytes) -> str:
    return re.sub(r"\\(.)", r"\1", raw.decode("utf-8", errors="replace")).strip()


@dataclass
class MigrationPlan:
    folder: Path
    files: int = 0
    links: dict[str, list[Path]] = field(default_factory=dict)  # link -> pliki, w których występuje
    own: set[str] = field(default_factory=set)
    invalid: set[str] = field(default_factory=set)
    dead: dict[str, str] = field(default_factory=dict)          # link -> powód
    busy: dict[str, str] = field(default_factory=dict)          # serwer chwilowo nie odpowiadał: spróbować później
    ready: dict[str, Prepared] = field(default_factory=dict)

    @property
    def unusual(self) -> dict[str, Prepared]:
        return {url: item for url, item in self.ready.items()
                if not imaging.is_standard_size(item.width, item.height)}

    def selected(self, include_unusual: bool) -> dict[str, Prepared]:
        skipped = set() if include_unusual else set(self.unusual)
        return {url: item for url, item in self.ready.items() if url not in skipped}


@dataclass
class MigrationReport:
    moved: int
    files_changed: int
    backup: Path | None
    report: Path | None


def scan(folder: Path) -> tuple[int, dict[str, list[Path]]]:
    """(liczba plików, {link: pliki}) dla wszystkich *.json w folderze i podfolderach."""
    files = sorted(path for path in folder.rglob("*.json") if path.is_file())
    links: dict[str, list[Path]] = {}
    for path in files:
        for match in SKIN_URL.finditer(path.read_bytes()):
            url = _url(match[1])
            if url and path not in links.setdefault(url, []):
                links[url].append(path)
    return len(files), links


def analyze(uploader: Uploader, folder: Path, progress: Callable[[int, int], None] | None = None) -> MigrationPlan:
    """Pobiera i sprawdza wszystkie obrazki. Niczego nie zmienia."""
    if not folder.is_dir():
        raise UploadError(f"Nie ma takiego folderu: {folder}")
    plan = MigrationPlan(folder)
    plan.files, plan.links = scan(folder)
    repo = uploader.settings.repo
    wanted = []
    for url in plan.links:
        if is_own_link(url, repo):
            plan.own.add(url)
        elif not url.lower().startswith(("http://", "https://")):
            plan.invalid.add(url)
        else:
            wanted.append(url)

    def load(url: str) -> Prepared:
        npc = name_source(plan.links[url])
        return uploader.prepare(imaging.fetch_url(url, attempts=4), name=npc_name(npc), source_type="migration",
                                source_url=url, npc_file=npc.name, allow_unusual=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {pool.submit(load, url): url for url in wanted}
        for done, task in enumerate(as_completed(tasks), start=1):
            url = tasks[task]
            try:
                plan.ready[url] = task.result()
            except imaging.ImageError as error:
                (plan.busy if error.temporary else plan.dead)[url] = str(error)
            except UploadError as error:
                plan.dead[url] = str(error)
            if progress:
                progress(done, len(wanted))
    plan.ready = {url: plan.ready[url] for url in wanted if url in plan.ready}  # stała kolejność
    return plan


def backup_folder(folder: Path) -> Path:
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    target = folder.with_name(f"{folder.name}_kopia_{stamp}")
    number = 2
    while target.exists():
        target = folder.with_name(f"{folder.name}_kopia_{stamp}_{number}")
        number += 1
    shutil.copytree(folder, target)
    return target


def rewrite(path: Path, links: dict[str, str]) -> bool:
    """Podmienia adresy w jednym pliku. Zapis przez plik tymczasowy, żeby nie zostawić połówki."""
    data = path.read_bytes()

    def replace(match: re.Match) -> bytes:
        new = links.get(_url(match[1]))
        if new is None:
            return match[0]
        start, end = match.start(1) - match.start(0), match.end(1) - match.start(0)
        return match[0][:start] + new.encode() + match[0][end:]

    changed = SKIN_URL.sub(replace, data)
    if changed == data:
        return False
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(changed)
    os.replace(temporary, path)
    return True


def apply(uploader: Uploader, plan: MigrationPlan, include_unusual: bool = False,
          progress: Callable[[int, int], None] | None = None) -> MigrationReport:
    selected = plan.selected(include_unusual)
    new_links: dict[str, str] = {}
    backup = None
    changed: set[Path] = set()
    if selected:
        backup = backup_folder(plan.folder)  # najpierw kopia, dopiero potem jakiekolwiek zmiany
        skins = uploader.upload_many(list(selected.values()),
                                     f"Migracja NPC: {len({item.skin_id for item in selected.values()})} skinów",
                                     progress)
        new_links = {url: uploader.link(skins[item.skin_id])
                     for url, item in selected.items() if item.skin_id in skins}
        for path in sorted({path for url in new_links for path in plan.links[url]}):
            if rewrite(path, new_links):
                changed.add(path)
        for url, link in new_links.items():
            item = selected[url]
            history.record(uploader.settings.data_dir, url, link, item.folder, item.name, "migracja")
    return MigrationReport(len(new_links), len(changed), backup, _write_report(uploader, plan, new_links))


def _write_report(uploader: Uploader, plan: MigrationPlan, new_links: dict[str, str]) -> Path | None:
    rows = []
    for url, paths in plan.links.items():
        if url in new_links:
            status = "zamieniono"
            if any("WEBP" in warning or "JPEG" in warning for warning in plan.ready[url].warnings):
                status += " (źródło " + ("WEBP" if "WEBP" in plan.ready[url].warnings[0] else "JPEG") + ")"
        elif url in plan.own:
            status = "już z GitHuba"
        elif url in plan.invalid:
            status = "pominięto: to nie jest link"
        elif url in plan.dead:
            status = f"nie działa: {plan.dead[url]}"
        elif url in plan.busy:
            status = "serwer nie odpowiadał: uruchom :migruj jeszcze raz później"
        elif url in plan.unusual:
            item = plan.ready[url]
            status = f"pominięto: nietypowe wymiary {item.width}×{item.height}"
        else:
            status = "pominięto"
        rows += [(path.relative_to(plan.folder), url, new_links.get(url, ""), status) for path in paths]
    if not rows:
        return None
    report = uploader.settings.data_dir / "migracje" / f"{datetime.now():%Y-%m-%d_%H%M%S}.csv"
    history.write_csv(report, REPORT_FIELDS, rows)
    return report
