"""Zamiana linków do skinów na linki z GitHuba: w plikach klonów CustomNPC albo w całym świecie.

Pliki klonów to tekstowy zapis NBT (np. 1b), nie czysty JSON, więc ich nie parsujemy. Podmieniamy
wyłącznie bajty adresu w polach "SkinUrl"; reszta pliku (kodowanie, końce linii) zostaje bez zmian.
Folder z plikiem level.dat to świat: NPC postawione w grze są w binarnym NBT (moduł world), a pliki
tekstowe w świecie (np. customnpcs/linkednpcs) zmieniamy tak jak klony.
"""

import os
import re
import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import history, imaging, mobs, nbt, world
from .catalog import WORLD
from .naming import is_own_link
from .uploader import Prepared, Uploader, UploadError

SKIN_URL = re.compile(rb'"SkinUrl"\s*:\s*"((?:[^"\\\r\n]|\\.)*)"')
ENTITY_NAME = re.compile(rb'"EntityName"\s*:\s*"((?:[^"\\\r\n]|\\.)*)"')
REPORT_FIELDS = ("plik", "stary link", "nowy link", "status")


@dataclass(frozen=True)
class Place:
    """Jedno miejsce z linkiem do skina: plik klonu albo NPC zapisany w pliku świata."""
    path: Path   # plik do zmiany
    label: str   # do raportu
    name: str    # nazwa NPC, z której powstaje nazwa skina
    entity: str | None = ""  # model NPC (NpcModelData.EntityName): pusty to gracz, None: nie wiadomo


def npc_name(path: Path) -> str:
    """Nazwa z pliku klonu bez znaków, którymi ktoś ustawiał kolejność w Mob Clonerze („!!!Kowal”, „.Kowal”)."""
    return path.stem.lstrip("!._-#~ ")


def name_source(places: list[Place]) -> Place:
    """Miejsce, z którego bierzemy nazwę: pierwsze z prawdziwą nazwą (nie same wykrzykniki)."""
    return next((place for place in places if any(char.isalnum() for char in place.name)), places[0])


def _url(raw: bytes) -> str:
    return re.sub(r"\\(.)", r"\1", raw.decode("utf-8", errors="replace")).strip()


def _file_entity(data: bytes) -> str | None:
    """Model NPC z pliku klonu: brak pola EntityName to model gracza; kilka różnych: nie wiadomo."""
    found = {_url(match[1]) for match in ENTITY_NAME.finditer(data)} - {""}
    if len(found) > 1:
        return None
    return found.pop() if found else ""


def npc_entity(places: list[Place], image) -> str | None:
    """Model skina według NPC, które go noszą. None: niech program rozpozna sam.

    Skin choć jednego NPC z modelem gracza zostaje skinem gracza (tekstury 2:1 nie wolno mu rozciągać).
    Skin, który wyraźnie jest skinem gracza, także na NPC z modelem moba zostaje skinem gracza (w galerii
    pokaże się taki, jaki jest); nie dotyczy to zombie, bo ich tekstura ma układ skina gracza."""
    entities = [place.entity for place in places]
    players = [entity for entity in entities if entity is not None and (not entity or mobs.player_model(entity))]
    if players:
        return players[0] if len(set(players)) == 1 else ""
    known = [entity for entity in entities if entity and mobs.ENTITY_ID.fullmatch(entity)]
    if not known:
        return None
    entity = max(known, key=known.count)
    model = mobs.model_for(entity)
    if model and model.detect:
        player, found = mobs.scores(image)
        own = next((score for score, candidate in found if candidate is model), 0.0)
        if player >= 0.9 and own < 0.6:
            return ""
    return entity


@dataclass
class MigrationPlan:
    folder: Path
    world: bool = False
    files: int = 0
    links: dict[str, list[Place]] = field(default_factory=dict)  # link -> miejsca, w których występuje
    unreadable: list[tuple[str, str]] = field(default_factory=list)  # (miejsce w świecie, powód)
    own: set[str] = field(default_factory=set)
    invalid: set[str] = field(default_factory=set)
    dead: dict[str, str] = field(default_factory=dict)          # link -> powód
    busy: dict[str, str] = field(default_factory=dict)          # serwer chwilowo nie odpowiadał: spróbować później
    ready: dict[str, Prepared] = field(default_factory=dict)
    backup: Path | None = None                                  # kopia zrobiona przez apply (także przerwane)

    @property
    def places(self) -> int:
        return sum(len(places) for places in self.links.values())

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
    entries: int = 0                                         # zmienione wpisy SkinUrl (w świecie: NPC)
    failed: dict[Path, str] = field(default_factory=dict)    # plik -> powód, gdy nie udało się go zmienić
    changed_files: list[Path] = field(default_factory=list)  # np. do wgrania z powrotem na serwer


def scan(folder: Path) -> tuple[int, dict[str, list[Place]]]:
    """(liczba plików, {link: miejsca}) dla wszystkich *.json w folderze i podfolderach."""
    files = sorted(path for path in folder.rglob("*.json") if path.is_file())
    links: dict[str, list[Place]] = {}
    for path in files:
        data = path.read_bytes()
        place = Place(path, str(path.relative_to(folder)), npc_name(path), _file_entity(data))
        for match in SKIN_URL.finditer(data):
            url = _url(match[1])
            if url and place not in links.setdefault(url, []):
                links[url].append(place)
    return len(files), links


def scan_world(folder: Path, progress: Callable[[int, int], None] | None = None
               ) -> tuple[int, dict[str, list[Place]], list[tuple[str, str]]]:
    """Jak scan(), ale dla świata: NPC z plików regionów i .dat, a potem pliki tekstowe."""
    count, found, problems = world.scan(folder, progress)
    links: dict[str, list[Place]] = {}
    for item in found:
        links.setdefault(item.url, []).append(Place(item.path, item.label, item.name, item.entity))
    text_count, text_links = scan(folder)
    for url, places in text_links.items():
        links.setdefault(url, []).extend(places)
    return count + text_count, links, problems


def analyze(uploader: Uploader, folder: Path, progress: Callable[[int, int], None] | None = None,
            scanning: Callable[[int, int], None] | None = None) -> MigrationPlan:
    """Pobiera i sprawdza wszystkie obrazki. Niczego nie zmienia. scanning: postęp przeglądania świata."""
    if not folder.is_dir():
        raise UploadError(f"Nie ma takiego folderu: {folder}")
    plan = MigrationPlan(folder, world=world.is_world(folder))
    if plan.world:
        with world.locked(folder):  # w otwartym świecie pliki są nieaktualne, więc od razu przerywamy
            plan.files, plan.links, plan.unreadable = scan_world(folder, scanning)
    else:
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

    kind = WORLD if plan.world else "migration"  # skiny ze świata mają w galerii osobną grupę

    def load(url: str) -> Prepared:
        place = name_source(plan.links[url])
        data = imaging.fetch_url(url, attempts=4)
        entity = npc_entity(plan.links[url], imaging.decode(data)[0])
        return uploader.prepare(data, name=place.name, entity=entity, source_type=kind, source_url=url,
                                npc_file=place.path.name, allow_unusual=True)

    if progress and wanted:
        progress(0, len(wanted))  # początek pobierania obrazków (w galerii: nowy etap na pasku postępu)
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {pool.submit(load, url): url for url in wanted}
        try:
            for done, task in enumerate(as_completed(tasks), start=1):
                url = tasks[task]
                try:
                    plan.ready[url] = task.result()
                except imaging.ImageError as error:
                    (plan.busy if error.temporary else plan.dead)[url] = str(error)
                except UploadError as error:
                    plan.dead[url] = str(error)
                if progress:
                    progress(done, len(wanted))  # może przerwać sprawdzanie wyjątkiem (np. przycisk w galerii)
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)  # przerwane: nie pobieramy już reszty obrazków
            raise
    plan.ready = {url: plan.ready[url] for url in wanted if url in plan.ready}  # stała kolejność
    return plan


def _backup_target(folder: Path) -> Path:
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    target = folder.with_name(f"{folder.name}_kopia_{stamp}")
    number = 2
    while target.exists():
        target = folder.with_name(f"{folder.name}_kopia_{stamp}_{number}")
        number += 1
    return target


def backup_folder(folder: Path) -> Path:
    target = _backup_target(folder)
    shutil.copytree(folder, target)
    return target


def backup_files(folder: Path, paths: list[Path]) -> Path:
    """Kopia tylko tych plików świata, które zmienimy, w tych samych podfolderach (świat bywa ogromny)."""
    target = _backup_target(folder)
    for path in paths:
        for source in world.files_to_back_up(path):
            destination = target / source.relative_to(folder)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    return target


def changed_on_disk(folder: Path, backup: Path, paths) -> list[Path]:
    """Pliki świata inne niż w kopii: także osobne chunki regionu (.mcc), które zmieniły się razem z nim."""
    result = set()
    for path in paths:
        for source in world.files_to_back_up(path):
            copy = backup / source.relative_to(folder)
            try:
                if not copy.is_file() or source.read_bytes() != copy.read_bytes():
                    result.add(source)
            except OSError:
                result.add(source)
    return sorted(result)


def rewrite(path: Path, links: dict[str, str]) -> int:
    """Podmienia adresy w jednym pliku tekstowym. Zapis przez plik tymczasowy, żeby nie zostawić połówki."""
    data = path.read_bytes()
    count = 0

    def replace(match: re.Match) -> bytes:
        nonlocal count
        new = links.get(_url(match[1]))
        if new is None:
            return match[0]
        count += 1
        start, end = match.start(1) - match.start(0), match.end(1) - match.start(0)
        return match[0][:start] + new.encode() + match[0][end:]

    changed = SKIN_URL.sub(replace, data)
    if changed == data:
        return 0
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(changed)
    os.replace(temporary, path)
    return count


def _rewrite_any(path: Path, links: dict[str, str]) -> int:
    return rewrite(path, links) if path.suffix == ".json" else world.rewrite(path, links)


def apply(uploader: Uploader, plan: MigrationPlan, include_unusual: bool = False,
          progress: Callable[[int, int], None] | None = None,
          stage: Callable[[str], None] | None = None) -> MigrationReport:
    """Kopia, wysłanie skinów i zamiana linków. stage dostaje kolejne etapy („backup”, „upload”, „rewrite”),
    np. dla paska postępu w galerii; wyjątek z niego albo z progress przerywa pracę, zanim zmieni się
    jakikolwiek plik NPC (zostaje tylko kopia)."""
    step = stage or (lambda name: None)
    selected = plan.selected(include_unusual)
    new_links: dict[str, str] = {}
    backup = None
    changed: dict[Path, int] = {}
    failed: dict[Path, str] = {}
    if selected:
        paths = sorted({place.path for url in selected for place in plan.links[url]})
        with world.locked(plan.folder) if plan.world else nullcontext():  # świat zajęty do końca zmian
            # najpierw kopia, dopiero potem jakiekolwiek zmiany
            step("backup")
            backup = backup_files(plan.folder, paths) if plan.world else backup_folder(plan.folder)
            plan.backup = backup
            step("upload")
            skins = uploader.upload_many(list(selected.values()),
                                         f"Migracja NPC: {len({item.skin_id for item in selected.values()})} skinów",
                                         progress)
            new_links = {url: uploader.link(skins[item.skin_id])
                         for url, item in selected.items() if item.skin_id in skins}
            step("rewrite")
            for path in sorted({place.path for url in new_links for place in plan.links[url]}):
                try:
                    count = _rewrite_any(path, new_links)
                except nbt.NbtError as error:
                    failed[path] = str(error)
                except OSError as error:
                    failed[path] = f"błąd zapisu ({error.strerror or error})"
                else:
                    if count:
                        changed[path] = count
        for url, link in new_links.items():
            item = selected[url]
            history.record(uploader.settings.data_dir, url, link, item.folder, item.name, "migracja")
    report = _write_report(uploader, plan, new_links, failed)
    files = changed_on_disk(plan.folder, backup, changed) if plan.world and backup else sorted(changed)
    return MigrationReport(len(new_links), len(changed), backup, report, sum(changed.values()), failed, files)


def _write_report(uploader: Uploader, plan: MigrationPlan, new_links: dict[str, str],
                  failed: dict[Path, str]) -> Path | None:
    rows = []
    for url, places in plan.links.items():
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
            status = "serwer nie odpowiadał: sprawdź ten folder jeszcze raz później"
        elif url in plan.unusual:
            item = plan.ready[url]
            status = f"pominięto: nietypowe wymiary {item.width}×{item.height}"
        else:
            status = "pominięto"
        for place in places:
            problem = failed.get(place.path) if url in new_links else None
            rows.append((place.label, url, new_links.get(url, ""),
                         f"nie zmieniono pliku: {problem}" if problem else status))
    rows += [(where, "", "", f"nie udało się odczytać: {reason}") for where, reason in plan.unreadable]
    if not rows:
        return None
    report = uploader.settings.data_dir / "migracje" / f"{datetime.now():%Y-%m-%d_%H%M%S}.csv"
    history.write_csv(report, REPORT_FIELDS, rows)
    return report
