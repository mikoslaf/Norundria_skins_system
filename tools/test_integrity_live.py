"""Test kontroli „nic nie znika” na prawdziwym GitHubie, na tymczasowej gałęzi test-*. Nie pisze na main.

Usuwa próbny plik z pominięciem strażnika ([skip ci]), po czym sprawdza, czy program to zauważy
i sam wgra plik z powrotem.

    uv run python tools/test_integrity_live.py
"""

import io
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from PIL import Image  # noqa: E402

from norundria_skins import integrity  # noqa: E402
from norundria_skins.catalog import Catalog, git_blob_sha  # noqa: E402
from norundria_skins.config import Settings  # noqa: E402
from norundria_skins.github_store import GitHubStore  # noqa: E402
from norundria_skins.uploader import Uploader  # noqa: E402
from setup_skins_repo import DEFAULT_REPO, call, owner_session  # noqa: E402

API = f"https://api.github.com/repos/{DEFAULT_REPO}"


def random_skin() -> bytes:
    image = Image.frombytes("RGBA", (64, 64), os.urandom(64 * 64 * 4))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def main():
    session = owner_session()
    branch = f"test-integrity-{int(time.time())}"
    assert branch != "main"
    token = session.headers["Authorization"].removeprefix("Bearer ")
    head = call(session, "GET", f"{API}/git/ref/heads/main").json()["object"]["sha"]
    call(session, "POST", f"{API}/git/refs", json={"ref": f"refs/heads/{branch}", "sha": head})
    print(f"gałąź testowa: {branch}")
    temporary = Path(tempfile.mkdtemp())
    settings = Settings(base_dir=temporary, token=token, branch=branch, skin_folder="test",
                        data_dir=temporary / "data", uploader_name="test")

    def start() -> tuple[GitHubStore, Catalog, Uploader]:
        """Jak nowe uruchomienie programu z tym samym folderem data."""
        store = GitHubStore(settings.repo, branch, token)
        catalog = Catalog(store, settings.data_dir, integrity.Registry(settings.data_dir, settings.repo, branch))
        return store, catalog, Uploader(settings, store, catalog)

    try:
        store, catalog, uploader = start()
        data = random_skin()
        skin = uploader.add(lambda: data, name="do usunięcia").skin
        print(f"1. wysłano: {skin.path}")
        call(session, "DELETE", f"{API}/contents/{skin.path}",
             json={"message": "test: usunięcie z pominięciem strażnika [skip ci]", "sha": skin.sha, "branch": branch})
        catalog.cache_file(skin.sha).unlink()  # bez kopii lokalnej: treść musi przyjść z historii repo

        for _ in range(12):
            store, catalog, uploader = start()
            report = integrity.check(store, catalog)
            if report.missing:
                break
            time.sleep(3)
        print(f"2. program widzi brak: {report.missing == [skin.path]}")

        restored, failed = integrity.restore(store, catalog)
        print(f"3. przywrócono: {restored == [skin.path]}, nieudane: {failed}")
        for _ in range(12):
            store, catalog, uploader = start()
            catalog.refresh()
            back = catalog.find(skin.id)
            if back:
                break
            time.sleep(3)
        print(f"4. plik w repo identyczny jak przed usunięciem: {bool(back) and back.sha == git_blob_sha(store.get_blob(skin.sha))}")
        report = integrity.check(store, catalog)
        print(f"   po przywróceniu nic nie brakuje: {report.missing == [] and report.total >= 1} (skinów: {report.total})")

        integrity.hide(store, catalog, catalog.find(skin.id), "test")
        time.sleep(3)
        _, fresh, _ = start()
        fresh.refresh()
        print(f"5. ukryty w nowym katalogu: {fresh.find(skin.id).hidden}, plik zostaje: {fresh.find(skin.id).path == skin.path}")

        target, count = integrity.backup(store, settings.data_dir)
        print(f"6. kopia zapasowa: {target.name}, skinów: {count}, rozmiar: {target.stat().st_size} B")
    finally:
        print("czekam na strażnika przed usunięciem gałęzi...")
        states = []
        for _ in range(60):
            time.sleep(5)
            runs = call(session, "GET", f"{API}/actions/runs", params={"branch": branch, "per_page": 50}).json()
            states = [run["conclusion"] or run["status"] for run in runs["workflow_runs"]]
            if states and all(run["status"] == "completed" for run in runs["workflow_runs"]):
                break
        print("   uruchomienia strażnika:", {state: states.count(state) for state in set(states)})
        call(session, "DELETE", f"{API}/git/refs/heads/{branch}")
        issues = call(session, "GET", f"{API}/issues", params={"state": "open"}).json()
        print("   otwarte zgłoszenia:", [issue["title"] for issue in issues])
        print("gałęzie po teście:", [item["name"] for item in call(session, "GET", f"{API}/branches").json()])


if __name__ == "__main__":
    main()
