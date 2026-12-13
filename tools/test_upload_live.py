"""Test wysyłania na prawdziwym GitHubie, na tymczasowej gałęzi test-*. Nie pisze na main.

    uv run python tools/test_upload_live.py
"""

import io
import os
import random
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import requests  # noqa: E402
from PIL import Image  # noqa: E402

from norundria_skins.catalog import Catalog  # noqa: E402
from norundria_skins.config import Settings  # noqa: E402
from norundria_skins.github_store import GitHubStore  # noqa: E402
from norundria_skins.uploader import Uploader  # noqa: E402
from setup_skins_repo import DEFAULT_REPO, call, owner_session  # noqa: E402

API = f"https://api.github.com/repos/{DEFAULT_REPO}"
SAMPLE = f"https://raw.githubusercontent.com/{DEFAULT_REPO}/028204855be91fede80ca8a4a4c1e28a2fcfbc3d/skin1.png"


def random_skin() -> bytes:
    image = Image.frombytes("RGBA", (64, 64), os.urandom(64 * 64 * 4))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def status_of(url: str) -> str:
    response = requests.get(url, timeout=20)
    return f"HTTP {response.status_code}, {response.headers.get('Content-Type')}"


def main():
    session = owner_session()
    branch = f"test-upload-{int(time.time())}"
    token = session.headers["Authorization"].removeprefix("Bearer ")
    head = call(session, "GET", f"{API}/git/ref/heads/main").json()["object"]["sha"]
    call(session, "POST", f"{API}/git/refs", json={"ref": f"refs/heads/{branch}", "sha": head})
    print(f"gałąź testowa: {branch}")
    temporary = Path(tempfile.mkdtemp())

    def new_uploader(name: str) -> Uploader:
        settings = Settings(base_dir=temporary, token=token, branch=branch, skin_folder="test",
                            data_dir=temporary / name)
        store = GitHubStore(settings.repo, branch, token)
        return Uploader(settings, store, Catalog(store, settings.data_dir))

    assert branch != "main"
    try:
        uploader = new_uploader("a")
        first = uploader.add_url(SAMPLE, name="Próbka z linku")
        print(f"1. z linku: {first.seconds:.2f} s, duplikat={first.duplicate}, {status_of(first.link)}")
        again = uploader.add_url(SAMPLE)
        print(f"2. ten sam link: {again.seconds:.2f} s, duplikat={again.duplicate}, ten sam link: {again.link == first.link}")

        times = []
        for number in range(5):
            data = random_skin()
            result = uploader.add(lambda data=data: data, name=f"los {number}")
            times.append(result.seconds)
        print("3. pięć nowych skinów po kolei [s]:", ", ".join(f"{value:.2f}" for value in times))
        print(f"   ostatni link od razu: {status_of(result.link)}")

        others = [new_uploader("b"), new_uploader("c"), new_uploader("d")]
        outcomes = []

        def send(worker: Uploader):
            data = random_skin()
            try:
                outcomes.append(f"{worker.add(lambda: data).seconds:.2f} s")
            except Exception as error:
                outcomes.append(f"BŁĄD: {error}")

        threads = [threading.Thread(target=send, args=(worker,)) for worker in others]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        print("4. trzy wysyłki jednocześnie:", ", ".join(outcomes))

        started = time.monotonic()
        items = [uploader.prepare(random_skin(), name=f"partia {number}") for number in range(4)]
        skins = uploader.upload_many(items, "test: partia")
        commits = {skin.commit for skin in skins.values()}
        print(f"5. partia 4 skinów: {time.monotonic() - started:.2f} s, commitów: {len(commits)}")

        fresh = new_uploader("e").catalog
        fresh.refresh()
        fresh.load_details(fresh.skins())
        print(f"6. świeży katalog: {len(fresh.skins())} skinów, z metadanymi: "
              f"{sum(bool(skin.meta) for skin in fresh.skins())}")
        print(f"   link stały: {status_of(uploader.link(first.skin, 'commit'))}")
    finally:
        print("czekam na strażnika przed usunięciem gałęzi...")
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
    random.seed()
    main()
