"""Czy jest nowsza wersja programu (najnowsze wydanie w repozytorium z kodem)."""

import re
from dataclasses import dataclass

import requests

from . import CODE_REPO, __version__


@dataclass(frozen=True)
class Update:
    version: str
    url: str


def _numbers(version: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", version.strip())
    return tuple(int(part or 0) for part in match.groups()) if match else None


def newer(candidate: str, current: str = __version__) -> bool:
    new, old = _numbers(candidate), _numbers(current)
    return bool(new and old and new > old)


def check(timeout: float = 3) -> Update | None:
    """Nowsze wydanie albo None (także przy braku internetu: to nie jest błąd)."""
    try:
        response = requests.get(f"https://api.github.com/repos/{CODE_REPO}/releases/latest", timeout=timeout,
                                headers={"Accept": "application/vnd.github+json", "User-Agent": "norundria-skins"})
        if response.status_code != 200:
            return None
        data = response.json()
        tag, url = data.get("tag_name", ""), data.get("html_url", "")
    except (requests.RequestException, ValueError, AttributeError):
        return None
    if newer(tag) and url.startswith(f"https://github.com/{CODE_REPO}/"):
        return Update(tag.lstrip("v"), url)
    return None
