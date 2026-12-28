"""Nazwy plików, folderów i budowanie linków."""

import re
import unicodedata
from urllib.parse import quote, unquote, urlparse

_POLISH = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
_SEGMENT = re.compile(r"[a-z0-9_-]{1,32}")
_ID_SUFFIX = re.compile(r"^(?P<slug>.*?)--(?P<id>[0-9a-f]{12})$")
HIDDEN_PREFIX = "skins/.hidden/"
ARMOUR_PREFIX = "skins/.pancerze/"


def slugify(text: str, max_length: int = 32) -> str:
    """„Józef Łucznik (2)” -> „jozef-lucznik-2”. Pusty napis, gdy nie zostaje nic sensownego."""
    text = unicodedata.normalize("NFKD", text.translate(_POLISH))
    text = text.encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:max_length].strip("-")


def slug_from_source(source: str) -> str:
    """Nazwa z linku albo ze ścieżki pliku. Długie skróty heksadecymalne nic nie mówią, więc je pomijamy."""
    path = urlparse(source).path if "://" in source else source
    stem = unquote(path).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    slug = slugify(stem)
    return "" if re.fullmatch(r"[0-9a-f]{24,}", slug) else slug


def normalize_folder(folder: str) -> str:
    """Zwraca folder w postaci „a/b” (bez „skins/”) albo rzuca ValueError z podpowiedzią."""
    cleaned = folder.strip().replace("\\", "/").strip("/").lower()
    parts = cleaned.split("/") if cleaned else []
    if len(parts) > 1 and parts[0] == "skins":
        parts = parts[1:]
    if not parts or len(parts) > 3 or not all(_SEGMENT.fullmatch(part) for part in parts):
        suggestion = "/".join(filter(None, (slugify(part) for part in parts[:3]))) or "npc"
        raise ValueError(
            f"Nieprawidłowa nazwa folderu „{folder}”. Dozwolone są a-z, 0-9, „-” i „_”, "
            f"najwyżej 3 poziomy, np. „{suggestion}”."
        )
    return "/".join(parts)


def skin_path(folder: str, slug: str, skin_id: str) -> str:
    return f"skins/{folder}/{slug or 'skin'}--{skin_id}.png"


def hidden_path(skin_id: str) -> str:
    return f"{HIDDEN_PREFIX}{skin_id}.json"


def armour_path(build_id: str, version: int) -> str:
    """Zestaw pancerza. Plików nie da się zmieniać, więc każdy zapis zestawu to następna wersja w nowym pliku."""
    return f"{ARMOUR_PREFIX}{build_id}-{version}.json"


def parse_skin_path(path: str, blob_sha: str) -> tuple[str, str, str]:
    """(folder, slug, id) dla pliku w skins/. Pliki dodane ręcznie dostają id z sumy git."""
    folder, _, file_name = path.removeprefix("skins/").rpartition("/")
    stem = file_name.rsplit(".", 1)[0]
    match = _ID_SUFFIX.match(stem)
    if match:
        return folder, match["slug"], match["id"]
    return folder, stem, blob_sha[:12]


def raw_link(repo: str, ref: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{ref}/{quote(path)}"


def jsdelivr_link(repo: str, ref: str, path: str) -> str:
    return f"https://cdn.jsdelivr.net/gh/{repo}@{ref}/{quote(path)}"


def github_page(repo: str, branch: str, path: str) -> str:
    return f"https://github.com/{repo}/blob/{branch}/{quote(path)}"


def is_own_link(url: str, repo: str) -> bool:
    """Czy link już prowadzi do naszego repozytorium skinów."""
    lowered = url.lower()
    repo = repo.lower()
    return any(marker in lowered for marker in (
        f"://raw.githubusercontent.com/{repo}/",
        f"://cdn.jsdelivr.net/gh/{repo}@",
        f"://github.com/{repo}/",
    ))
