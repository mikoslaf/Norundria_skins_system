"""Konfiguracja repozytorium skinów: pliki z skins_repo/ i ochrona gałęzi. Narzędzie tylko dla właściciela.

    uv run python tools/setup_skins_repo.py                    # pliki + ruleset "Ochrona main"
    uv run python tools/setup_skins_repo.py --test-rules on    # dodatkowo tymczasowy ruleset dla test-*
    uv run python tools/setup_skins_repo.py --test-rules off   # usuwa ruleset dla test-*

Klucz: zmienna GITHUB_TOKEN albo `gh auth token` (potrzebne uprawnienia administratora i workflow).
"""

import argparse
import base64
import os
import subprocess
from pathlib import Path

import requests

TEMPLATE = Path(__file__).resolve().parents[1] / "skins_repo"
DEFAULT_REPO = "mikoslaf/Norundria_skins"
MAIN_RULESET = "Ochrona main"
TEST_RULESET = "Test: ochrona test-*"


def owner_session() -> requests.Session:
    token = os.environ.get("GITHUB_TOKEN") or subprocess.run(
        ["gh", "auth", "token"], check=True, capture_output=True, text=True
    ).stdout.strip()
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    return session


def call(session, method, url, expected=(200, 201, 204), **kwargs):
    response = session.request(method, url, timeout=30, **kwargs)
    if response.status_code not in expected:
        raise SystemExit(f"{method} {url} -> HTTP {response.status_code}: {response.text[:500]}")
    return response


def push_template(session, api):
    for source in sorted(path for path in TEMPLATE.rglob("*") if path.is_file()):
        target = source.relative_to(TEMPLATE).as_posix()
        content = source.read_bytes().replace(b"\r\n", b"\n")
        current = call(session, "GET", f"{api}/contents/{target}", expected=(200, 404))
        body = {"message": f"Konfiguracja repozytorium: {target}", "content": base64.b64encode(content).decode()}
        if current.status_code == 200:
            data = current.json()
            if base64.b64decode(data["content"]) == content:
                print(f"bez zmian: {target}")
                continue
            body["sha"] = data["sha"]
        call(session, "PUT", f"{api}/contents/{target}", json=body)
        print(f"zapisano:  {target}")


def find_ruleset(session, api, name):
    rulesets = call(session, "GET", f"{api}/rulesets").json()
    return next((ruleset["id"] for ruleset in rulesets if ruleset["name"] == name), None)


def ensure_ruleset(session, api, name, refs):
    body = {
        "name": name,
        "target": "branch",
        "enforcement": "active",
        "bypass_actors": [],
        "conditions": {"ref_name": {"include": refs, "exclude": []}},
        "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}],
    }
    existing = find_ruleset(session, api, name)
    if existing:
        call(session, "PUT", f"{api}/rulesets/{existing}", json=body)
        print(f"ruleset zaktualizowany: {name}")
    else:
        call(session, "POST", f"{api}/rulesets", json=body)
        print(f"ruleset utworzony: {name}")


def remove_ruleset(session, api, name):
    existing = find_ruleset(session, api, name)
    if existing:
        call(session, "DELETE", f"{api}/rulesets/{existing}")
        print(f"ruleset usunięty: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--test-rules", choices=["on", "off"])
    args = parser.parse_args()

    session = owner_session()
    api = f"https://api.github.com/repos/{args.repo}"
    if args.test_rules == "off":
        remove_ruleset(session, api, TEST_RULESET)
        return
    push_template(session, api)
    ensure_ruleset(session, api, MAIN_RULESET, ["~DEFAULT_BRANCH"])
    if args.test_rules == "on":
        ensure_ruleset(session, api, TEST_RULESET, ["refs/heads/test-*"])
    active = call(session, "GET", f"{api}/rules/branches/main").json()
    print("aktywne reguły na main:", ", ".join(sorted(rule["type"] for rule in active)) or "brak")


if __name__ == "__main__":
    main()
