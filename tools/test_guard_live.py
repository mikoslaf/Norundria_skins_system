"""Test strażnika i rulesetu na prawdziwym GitHubie, na tymczasowej gałęzi test-*. Nie pisze na main.

    uv run python tools/test_guard_live.py
"""

import base64
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from setup_skins_repo import (DEFAULT_REPO, TEST_RULESET, call, ensure_ruleset, owner_session,  # noqa: E402
                              remove_ruleset)

API = f"https://api.github.com/repos/{DEFAULT_REPO}"
PNG_HEADER = b"\x89PNG\r\n\x1a\n"


def wait_for(description, check, timeout=240):
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        value = check()
        if value:
            seconds = time.monotonic() - start
            print(f"  OK: {description} po {seconds:.0f} s")
            return value
        time.sleep(3)
    raise SystemExit(f"  BŁĄD: {description} - nie doczekano się w {timeout} s")


def main():
    session = owner_session()
    branch = f"test-guard-{int(time.time())}"
    path = "skins/test/straznik--000000000001.png"
    original = PNG_HEADER + os.urandom(64)

    def get_file():
        response = call(session, "GET", f"{API}/contents/{path}", expected=(200, 404), params={"ref": branch})
        return response.json() if response.status_code == 200 else None

    def content_is_original():
        data = get_file()
        return data is not None and base64.b64decode(data["content"]) == original

    head = call(session, "GET", f"{API}/git/ref/heads/main").json()["object"]["sha"]
    call(session, "POST", f"{API}/git/refs", json={"ref": f"refs/heads/{branch}", "sha": head})
    print(f"gałąź testowa: {branch}")
    try:
        added = call(session, "PUT", f"{API}/contents/{path}", json={
            "message": "test: dodanie pliku", "branch": branch,
            "content": base64.b64encode(original).decode()}).json()

        print("1. usunięcie pliku")
        call(session, "DELETE", f"{API}/contents/{path}",
             json={"message": "test: usunięcie pliku", "sha": added["content"]["sha"], "branch": branch})
        wait_for("plik przywrócony", content_is_original)

        print("2. podmiana pliku")
        call(session, "PUT", f"{API}/contents/{path}", json={
            "message": "test: podmiana pliku", "branch": branch, "sha": get_file()["sha"],
            "content": base64.b64encode(PNG_HEADER + b"podmiana").decode()})
        wait_for("pierwsza wersja przywrócona", content_is_original)

        print("3. blokady rulesetu na test-*")
        ensure_ruleset(session, API, TEST_RULESET, ["refs/heads/test-*"])
        time.sleep(3)
        force = call(session, "PATCH", f"{API}/git/refs/heads/{branch}", expected=(200, 422),
                     json={"sha": head, "force": True})
        print(f"  force-push: HTTP {force.status_code} ({'odrzucony' if force.status_code == 422 else 'PRZESZEDŁ!'})")
        delete = call(session, "DELETE", f"{API}/git/refs/heads/{branch}", expected=(204, 422))
        print(f"  usunięcie gałęzi: HTTP {delete.status_code} ({'odrzucone' if delete.status_code == 422 else 'PRZESZŁO!'})")
        if force.status_code != 422 or delete.status_code != 422:
            raise SystemExit("BŁĄD: ruleset nie blokuje")
    finally:
        print("sprzątanie")
        remove_ruleset(session, API, TEST_RULESET)
        time.sleep(3)
        call(session, "DELETE", f"{API}/git/refs/heads/{branch}", expected=(204, 422))
        issues = call(session, "GET", f"{API}/issues", params={"state": "open", "per_page": 100}).json()
        for issue in issues:
            if issue["title"].startswith("[TEST]"):
                print(f"  zamykam zgłoszenie #{issue['number']}: {issue['title']} (komentarzy: {issue['comments']})")
                call(session, "PATCH", f"{API}/issues/{issue['number']}", json={"state": "closed"})
    branches = [item["name"] for item in call(session, "GET", f"{API}/branches").json()]
    print("gałęzie po teście:", ", ".join(branches))


if __name__ == "__main__":
    main()
