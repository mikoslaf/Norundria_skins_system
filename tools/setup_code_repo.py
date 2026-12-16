"""Ochrona repozytorium z kodem programu: z jego wydań aktualizują się programy wszystkich użytkowników.
Narzędzie tylko dla właściciela.

    uv run python tools/setup_code_repo.py

Rulesety (lista obejść pusta, więc dotyczą też kluczy wystawionych z konta właściciela):
- "Ochrona main": main nie da się usunąć ani przepisać (force-push);
- "Ochrona tagów wydań": tagu v* nie da się przesunąć ani usunąć (nowy tag tworzy się jak dotąd).
Wydania niezmienne (immutable releases): paczki i tagu opublikowanego wydania nie da się już podmienić.
Actions: tylko akcje GitHuba i astral-sh/setup-uv. Przypięcie akcji do commita skrypt włącza dopiero wtedy,
gdy wszystkie workflow na main mają akcje przypięte (inaczej wydanie z main przestałoby działać), więc po
scaleniu takich zmian wystarczy uruchomić go jeszcze raz.
Środowisko "wydanie": publikacja w release.yml czeka na zgodę właściciela i działa tylko z tagów v*.

Klucz: zmienna GITHUB_TOKEN albo `gh auth token` (potrzebne uprawnienia administratora).
"""

import argparse
import base64
import re

from setup_skins_repo import call, ensure_ruleset, owner_session

DEFAULT_REPO = "mikoslaf/Norundria_skins_system"
MAIN_RULESET = "Ochrona main"
TAGS_RULESET = "Ochrona tagów wydań"
ENVIRONMENT = "wydanie"
ALLOWED_ACTIONS = ["astral-sh/setup-uv@*"]  # oprócz akcji GitHuba (actions/*)
_USES = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^\s'\"#]+)", re.MULTILINE)
_SHA = re.compile(r"[0-9a-f]{40}")


def unpinned_actions(session, api):
    """Akcje w workflow na głównej gałęzi, które nie są przypięte do pełnego SHA commita."""
    listing = call(session, "GET", f"{api}/contents/.github/workflows", expected=(200, 404))
    found = []
    for item in listing.json() if listing.status_code == 200 else []:
        if item["type"] != "file" or not item["name"].endswith((".yml", ".yaml")):
            continue
        text = base64.b64decode(call(session, "GET", item["url"]).json()["content"]).decode("utf-8")
        for action in _USES.findall(text):
            if not action.startswith(("./", "docker://")) and not _SHA.fullmatch(action.partition("@")[2]):
                found.append(f"{item['name']}: {action}")
    return found


def configure_actions(session, api):
    unpinned = unpinned_actions(session, api)
    call(session, "PUT", f"{api}/actions/permissions",
         json={"enabled": True, "allowed_actions": "selected", "sha_pinning_required": not unpinned})
    call(session, "PUT", f"{api}/actions/permissions/selected-actions",
         json={"github_owned_allowed": True, "verified_allowed": False, "patterns_allowed": ALLOWED_ACTIONS})
    print("Actions: tylko akcje GitHuba i " + ", ".join(ALLOWED_ACTIONS))
    if unpinned:
        print("Actions: przypinanie do commita jeszcze wyłączone, bo na main są akcje bez SHA:")
        for line in unpinned:
            print(f"  {line}")
        print("  po scaleniu przypiętych workflow uruchom ten skrypt jeszcze raz")
    else:
        print("Actions: akcje muszą być przypięte do commita")


def ensure_environment(session, api):
    """Środowisko z obowiązkową zgodą właściciela, dostępne tylko dla tagów v*."""
    owner = call(session, "GET", api).json()["owner"]["id"]
    call(session, "PUT", f"{api}/environments/{ENVIRONMENT}", json={
        "wait_timer": 0, "prevent_self_review": False, "can_admins_bypass": False,
        "reviewers": [{"type": "User", "id": owner}],
        "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True},
    })
    policies = call(session, "GET", f"{api}/environments/{ENVIRONMENT}/deployment-branch-policies").json()
    if not any(policy["name"] == "v*" and policy.get("type") == "tag" for policy in policies["branch_policies"]):
        call(session, "POST", f"{api}/environments/{ENVIRONMENT}/deployment-branch-policies",
             json={"name": "v*", "type": "tag"})
    print(f"środowisko „{ENVIRONMENT}”: publikacja czeka na zgodę właściciela, tylko z tagów v*")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    args = parser.parse_args()

    session = owner_session()
    api = f"https://api.github.com/repos/{args.repo}"
    ensure_ruleset(session, api, MAIN_RULESET, ["~DEFAULT_BRANCH"])
    ensure_ruleset(session, api, TAGS_RULESET, ["refs/tags/v*"], ["update", "deletion"], target="tag")
    call(session, "PUT", f"{api}/immutable-releases")
    print("wydania niezmienne (immutable releases): włączone")
    configure_actions(session, api)
    ensure_environment(session, api)
    active = call(session, "GET", f"{api}/rules/branches/main").json()
    print("aktywne reguły na main:", ", ".join(sorted(rule["type"] for rule in active)) or "brak")


if __name__ == "__main__":
    main()
