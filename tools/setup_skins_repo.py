"""Konfiguracja repozytorium skinów: pliki z skins_repo/, rulesety i ustawienia. Narzędzie tylko dla właściciela.

    uv run python tools/setup_skins_repo.py                    # pliki, rulesety i ustawienia repozytorium
    uv run python tools/setup_skins_repo.py --test-rules on    # dodatkowo tymczasowy ruleset dla test-*
    uv run python tools/setup_skins_repo.py --test-rules off   # usuwa ruleset dla test-*

Rulesety (lista obejść pusta, więc dotyczą też kluczy wystawionych z konta właściciela):
- "Ochrona main": main nie da się usunąć ani przepisać, a merge są zablokowane (strażnik ustala pierwszą
  wersję pliku z historii, a commit typu merge mógłby mu podsunąć podmienioną wersję jako oryginał);
- "Blokada nowych gałęzi": poza main nie da się utworzyć gałęzi (testy: create_test_branch, wyjątek na chwilę);
- "Blokada tagów": tagów nie da się tworzyć, przesuwać ani usuwać (tag może wskazywać dowolne pliki).
Ustawienia: bez Wiki i Projects; w Actions tylko akcje GitHuba przypięte do commita.

Klucz: zmienna GITHUB_TOKEN albo `gh auth token` (potrzebne uprawnienia administratora i workflow).
"""

import argparse
import base64
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import requests

TEMPLATE = Path(__file__).resolve().parents[1] / "skins_repo"
DEFAULT_REPO = "mikoslaf/Norundria_skins"
MAIN_RULESET = "Ochrona main"
BRANCHES_RULESET = "Blokada nowych gałęzi"
TAGS_RULESET = "Blokada tagów"
TEST_RULESET = "Test: ochrona test-*"
MAIN_RULES = ("deletion", "non_fast_forward", "required_linear_history")
TAG_RULES = ("creation", "update", "deletion")
REPOSITORY_SETTINGS = {"has_wiki": False, "has_projects": False}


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


def rule_body(kind):
    if kind == "update":  # jedyna z tych reguł, która wymaga parametru
        return {"type": kind, "parameters": {"update_allows_fetch_and_merge": False}}
    return {"type": kind}


def ruleset_body(name, refs, rules, target="branch", exclude=()):
    return {
        "name": name,
        "target": target,
        "enforcement": "active",
        "bypass_actors": [],
        "conditions": {"ref_name": {"include": list(refs), "exclude": list(exclude)}},
        "rules": [rule_body(kind) for kind in rules],
    }


def ensure_ruleset(session, api, name, refs, rules=("deletion", "non_fast_forward"), target="branch", exclude=()):
    body = ruleset_body(name, refs, rules, target, exclude)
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


def ensure_branch_block(session, api, allowed=()):
    """Blokada tworzenia gałęzi poza main; allowed: dokładne nazwy, które wolno utworzyć (na czas testu)."""
    ensure_ruleset(session, api, BRANCHES_RULESET, ["~ALL"], ["creation"],
                   exclude=["~DEFAULT_BRANCH", *(f"refs/heads/{name}" for name in allowed)])


@contextmanager
def allow_branch(session, api, branch):
    """Na czas testu pozwala utworzyć jedną gałąź o dokładnie tej nazwie, potem znów ją blokuje.
    Gdy blokady jeszcze nie ma (setup nie był uruchomiony), niczego nie zmienia."""
    if not find_ruleset(session, api, BRANCHES_RULESET):
        yield
        return
    ensure_branch_block(session, api, allowed=[branch])
    try:
        yield
    finally:
        ensure_branch_block(session, api)


def create_test_branch(session, api, branch, sha):
    """Gałąź testowa mimo blokady. Blokada dotyczy tylko tworzenia, więc wyjątek trwa tylko chwilę:
    zmiany i usunięcie gałęzi pod koniec testu działają już przy włączonej blokadzie."""
    with allow_branch(session, api, branch):
        for _ in range(5):
            response = call(session, "POST", f"{api}/git/refs", expected=(201, 422),
                            json={"ref": f"refs/heads/{branch}", "sha": sha})
            if response.status_code == 201:
                return
            time.sleep(2)  # zmiana rulesetu dociera do GitHuba z kilkusekundowym opóźnieniem
    raise SystemExit(f"Nie udało się utworzyć gałęzi {branch}: {response.text[:300]}")


def configure_repository(session, api):
    """Wyłącza nieużywane Wiki i Projects; w Actions dopuszcza tylko akcje GitHuba przypięte do commita.
    Strażnik musi już być przypięty (push_template), inaczej przestałby działać."""
    call(session, "PATCH", api, json=REPOSITORY_SETTINGS)
    call(session, "PUT", f"{api}/actions/permissions",
         json={"enabled": True, "allowed_actions": "selected", "sha_pinning_required": True})
    call(session, "PUT", f"{api}/actions/permissions/selected-actions",
         json={"github_owned_allowed": True, "verified_allowed": False, "patterns_allowed": []})
    print("ustawienia: bez Wiki i Projects; Actions: tylko akcje GitHuba przypięte do commita")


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
    # Reguły przed plikami: strażnik uruchomiony wgraniem pliku od razu sprawdza, czy wszystkie są włączone.
    ensure_ruleset(session, api, MAIN_RULESET, ["~DEFAULT_BRANCH"], MAIN_RULES)
    ensure_branch_block(session, api)
    ensure_ruleset(session, api, TAGS_RULESET, ["~ALL"], TAG_RULES, target="tag")
    push_template(session, api)
    configure_repository(session, api)  # po wgraniu przypiętego strażnika
    if args.test_rules == "on":
        ensure_ruleset(session, api, TEST_RULESET, ["refs/heads/test-*"])
    active = call(session, "GET", f"{api}/rules/branches/main").json()
    print("aktywne reguły na main:", ", ".join(sorted(rule["type"] for rule in active)) or "brak")


if __name__ == "__main__":
    main()
